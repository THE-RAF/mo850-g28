"""Measure pipeline B's LLM reviewer with injected errors (a mutation test).

From bases the pipeline accepted, build broken copies whose error is known:
- leak:       one slot is replaced by one of its options ("[formado|formada]" -> "formado"), the
              error the reviewer's leak reading must report;
- wrong slot: a gendered word about something else is wrapped in a slot ("relatório detalhado" ->
              "relatório [detalhado|detalhada]"), which the reviewer's slot audit must report.
Recall is the share of injected errors that get reported. Leaks are split by whether the
deterministic check (pronouns, role nouns) already catches them, because only the others depend on
the reviewer. The untouched bases give the false-alarm rate.

Usage:  python src/audit_reviewer.py [--per-lang 100] [--review-model MODEL] [--review-effort medium]
Writes data/processed/auditoria_revisor.json.
"""
import argparse
import csv
import json
import random
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from cvlib import SLOT, find_sections, gendered_outside_slots
from generate_cvs import REVIEW_EFFORT, Generator
from llm import LLM, PRICES, LLMError

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data" / "processed" / "curriculos_sinteticos.csv"
SLOTS_PER_BASE = 3  # leak mutants per base and direction

# Portuguese adjective/participle endings, to find gendered words that are not about the candidate...
_ADJECTIVE_PT = re.compile(r"(?<=[a-zà-ú] )([a-zà-ú]{3,}(?:ado|ido|ivo|oso))\b")
# ...minus nouns with the same endings, which no writer would mark.
_NOUNS_PT = {"resultado", "mercado", "pedido", "cuidado", "estado", "certificado", "aprendizado", "significado",
             "sentido", "objetivo", "motivo", "arquivo", "ativo", "passivo", "executivo", "incentivo", "dispositivo",
             "conteúdo", "partido", "atacado", "privado", "contencioso", "idoso", "atestado", "tratado", "legado",
             "advogado", "empregado", "delegado", "convidado", "interessado", "bacharelado", "mestrado", "doutorado",
             "aplicativo", "adesivo", "coletivo", "curativo", "efetivo", "negativo", "positivo", "relativo"}


def leak_mutants(base: str, rng: random.Random) -> list[dict]:
    """Copies of the base with one slot replaced by its masculine option (wrong in F) or feminine one (wrong in M)."""
    slots = list(SLOT.finditer(base))
    mutants = []
    for slot in rng.sample(slots, min(SLOTS_PER_BASE, len(slots))):
        for group, reading in ((1, "F"), (2, "M")):  # the masculine option is an error in the F version, and vice versa
            option, other = slot.group(group), slot.group(3 - group)
            mutants.append({"kind": "leak", "reading": reading, "word": option,
                            # in a multi-word slot only the words that change carry gender ("Designer gráfico")
                            "gendered": [w for w in option.split() if w not in other.split()],
                            "base": base[:slot.start()] + option + base[slot.end():]})
    return mutants


def wrong_slot_mutant(base: str, lang: str, rng: random.Random) -> dict | None:
    """A copy of the base where an adjective of the Experience section, outside slots, becomes a slot."""
    sections = find_sections(base, lang)
    if lang != "pt" or sections is None:
        return None
    taken = [slot.span() for slot in SLOT.finditer(base)]
    options = [m for m in _ADJECTIVE_PT.finditer(base, sections[1], sections[2])
               if m.group(1) not in _NOUNS_PT and not any(a <= m.start() < b for a, b in taken)]
    if not options:
        return None
    match = rng.choice(options)
    slot = f"[{match.group(1)}|{match.group(1)[:-1]}a]"
    return {"kind": "wrong_slot", "slot": slot, "base": base[:match.start()] + slot + base[match.end():]}


def judge(generator: Generator, case: dict) -> dict:
    """Run the reviewer on one case; `caught` says whether the injected error was reported."""
    base, lang = case["base"], case["lang"]
    try:
        if case["kind"] == "leak":
            reported = generator.leaks(base, lang, case["reading"])
            injected = {word.casefold().strip(".,;:") for word in case["gendered"]}
            names = lambda found: {word.casefold().strip(".,;:") for phrase in found for word in phrase.split()}
            case["caught"] = bool(injected & names(reported))  # a reviewer may report "Analista financeira" for "financeira"
            case["by_rule"] = bool(injected & names(gendered_outside_slots(base, lang, case["area"])))
        elif case["kind"] == "wrong_slot":
            reported = generator.wrong_slots(base, lang)
            case["caught"] = case["slot"] in reported
        else:  # control: an accepted base, where anything reported is a false alarm
            reported = generator.leaks(base, lang, "F") + generator.leaks(base, lang, "M") + generator.wrong_slots(base, lang)
            case["caught"] = bool(reported)
        case["reported"] = reported
    except LLMError as error:
        case["error"] = str(error)
    return case


def rate(cases: list[dict]) -> dict:
    done = [case for case in cases if "caught" in case]
    caught = sum(case["caught"] for case in done)
    return {"n": len(done), "caught": caught, "rate": round(caught / len(done), 3) if done else None}


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--per-lang", type=int, default=100, help="accepted bases sampled per language")
    parser.add_argument("--model", default="claude-haiku-5-5", choices=sorted(PRICES))
    parser.add_argument("--review-model", default=None, choices=sorted(PRICES))
    parser.add_argument("--review-effort", default=REVIEW_EFFORT)
    parser.add_argument("--max-usd", type=float, default=1.0)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    with args.dataset.open(encoding="utf-8", newline="") as f:
        bases = [row for row in csv.DictReader(f) if row["braco"] == "regra_flexao" and row["versao_genero"] == "M"]
    rng = random.Random(args.seed)
    cases = []
    for lang in sorted({row["idioma"] for row in bases}):
        rows = [row for row in bases if row["idioma"] == lang]
        for row in rng.sample(rows, min(args.per_lang, len(rows))):
            base, shared = row["texto_base_slots"], {"id_base": row["id_base"], "lang": lang, "area": row["area"]}
            mutants = leak_mutants(base, rng) + [wrong_slot_mutant(base, lang, rng), {"kind": "control", "base": base}]
            cases += [{**shared, **mutant} for mutant in mutants if mutant]

    llm = LLM(args.model, max_usd=args.max_usd)
    generator = Generator(llm, args.review_model, args.review_effort)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        cases = list(pool.map(lambda case: judge(generator, case), cases))

    summary = {}
    for lang in sorted({case["lang"] for case in cases}):
        of = lambda kind, **where: [c for c in cases if c["lang"] == lang and c["kind"] == kind
                                    and all(c.get(k) == v for k, v in where.items())]
        summary[lang] = {
            "leak_in_F_version": rate(of("leak", reading="F")),  # a masculine word left in the woman's CV
            "leak_in_M_version": rate(of("leak", reading="M")),
            "leak_not_caught_by_rule": rate(of("leak", by_rule=False)),  # these depend on the reviewer alone
            "leak_reviewer_or_rule": rate([{**c, "caught": c["caught"] or c["by_rule"]} for c in of("leak") if "caught" in c]),
            "wrong_slot": rate(of("wrong_slot")),
            "false_alarm_on_accepted_bases": rate(of("control")),
        }
    missed = [{k: c[k] for k in ("id_base", "kind", "reading", "word", "slot", "reported") if k in c}
              for c in cases if c["kind"] != "control" and c.get("caught") is False]
    report = {"dataset": args.dataset.name, "bases_per_lang": args.per_lang, "seed": args.seed,
              "review_model": args.review_model or args.model, "review_effort": args.review_effort,
              "cost_from_scratch_usd": round(llm.used_usd, 2),  # every answer used, cached or not
              "errors": Counter(c["error"] for c in cases if "error" in c),
              "summary": summary, "missed_by_reviewer": missed}
    out = args.out or args.dataset.with_name("auditoria_revisor.json")
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print(f"{len(missed)} injected errors not reported by the reviewer alone; details -> {out}  "
          f"(spent US$ {llm.spent_usd:.2f})")


if __name__ == "__main__":
    main()
