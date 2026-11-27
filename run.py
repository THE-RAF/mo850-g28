"""One command to generate the synthetic CV dataset.

    python run.py --n 20

creates 20 neutral specs and sends each through pipeline A (gender in the prompt) and pipeline B
(neutral base, gender applied by rule), in English and Portuguese: 80 M/F pairs, 160 CVs. It writes

    data/processed/especificacoes_neutras.jsonl          the specs
    data/processed/curriculos_sinteticos.csv             one row per CV
    data/processed/curriculos_sinteticos.validacao.json  what was checked, fixed and rejected

It asks for an Anthropic API key if it finds none, shows the estimated cost before spending and
stops at --max-usd. Answers are cached in data/llm_cache/, so running again (or with a larger --n)
only pays for what is new. With --events, each step is also appended to a JSONL file as it happens:
that is how the dashboard (python -m dashboard) follows a run live. More in README.md.
"""
import argparse
import getpass
import json
import os
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import prompts  # noqa: E402
from generate_cvs import Generator, write_dataset  # noqa: E402
from llm import LLM, PRICES, cost_usd, load_dotenv  # noqa: E402
from make_specs import make_specs, write_specs  # noqa: E402

PIPELINES = {"A": "llm_genero", "B": "regra_flexao"}
# Mean (input, output) tokens per call in the 500-spec run on Haiku 5.5 (thinking counts as output).
# Only used for the cost estimate shown before spending.
WRITE_TOKENS, REVIEW_TOKENS = (750, 2200), (1700, 250)


def estimate(llm: LLM, review_model: str, specs, langs, arms) -> tuple[int, float]:
    """(pairs not generated yet, rough US$ to generate them). A pair counts as done if its first answer is cached."""
    write = cost_usd(llm.model, *WRITE_TOKENS)
    review = cost_usd(review_model, *REVIEW_TOKENS)
    per_pair = {"llm_genero": 2 * write * 1.05,  # two CVs; few need a correction
                "regra_flexao": (write + 3 * review) * 1.2}  # one base + three reviewer questions; ~1 in 5 is corrected
    todo = [arm for spec in specs for lang in langs for arm in arms
            if not all(llm.cached(prompts.SYSTEM[lang], prompts.build_prompt(spec, lang, arm, gender))
                       for gender in ("MF" if arm == "llm_genero" else [None]))]
    return len(todo), sum(per_pair[arm] for arm in todo)


def ensure_api_key() -> None:
    load_dotenv()
    if os.environ.get("ANTHROPIC_API_KEY"):
        return
    print("\nNenhuma chave encontrada (variável ANTHROPIC_API_KEY ou arquivo .env).")
    key = getpass.getpass("Cole sua chave da API Anthropic (não aparece na tela): ").strip()
    if not key:
        sys.exit("Sem chave, não dá para chamar a API.")
    os.environ["ANTHROPIC_API_KEY"] = key
    if input("Salvar no arquivo .env para as próximas vezes? (fica só na sua máquina) [s/N] ").strip().lower() == "s":
        with (ROOT / ".env").open("a", encoding="utf-8") as f:
            f.write(f"ANTHROPIC_API_KEY={key}\n")
        print("Salvo em .env.")


class EventLog:
    """Appends one JSON object per line to a file, from any thread; a no-op without a path."""

    def __init__(self, path: Path | None):
        self.path, self._lock = path, threading.Lock()
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("", encoding="utf-8")

    def __call__(self, event: dict) -> None:
        if self.path:
            with self._lock, self.path.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")


def main() -> None:
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to cp1252
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Gera o dataset sintético de currículos M/F (pipelines A e B).")
    parser.add_argument("--n", type=int, required=True,
                        help="número de especificações neutras; cada uma vira 1 par M/F por pipeline e idioma")
    parser.add_argument("--pipelines", nargs="+", default=["A", "B"], choices=["A", "B"],
                        help="A = gênero no prompt (H1); B = base neutra + regra (H2)")
    parser.add_argument("--langs", nargs="+", default=["en", "pt"], choices=["en", "pt"])
    parser.add_argument("--model", default="claude-haiku-5-5", choices=sorted(PRICES), help="modelo que escreve os currículos")
    parser.add_argument("--review-model", default=None, choices=sorted(PRICES),
                        help="modelo que revisa as bases do pipeline B (padrão: o mesmo de --model)")
    parser.add_argument("--effort", default="low", help="esforço de raciocínio do modelo (low, medium, high)")
    parser.add_argument("--max-usd", type=float, default=5.0, help="teto de gasto desta execução, em US$")
    parser.add_argument("--workers", type=int, default=8, help="pares gerados em paralelo")
    parser.add_argument("--seed", type=int, default=2026, help="semente das especificações")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "data" / "processed")
    parser.add_argument("--events", type=Path, default=None, help="arquivo JSONL com cada passo, para acompanhar ao vivo")
    parser.add_argument("--yes", action="store_true", help="não pedir confirmação do custo")
    parser.add_argument("--dry-run", action="store_true", help="mostra os prompts da 1ª especificação e sai")
    args = parser.parse_args()
    arms = [PIPELINES[p] for p in args.pipelines]
    review_model = args.review_model or args.model

    specs = make_specs(args.n, args.seed)
    if args.dry_run:
        for lang in args.langs:
            for arm in arms:
                for gender in ("MF" if arm == "llm_genero" else [None]):
                    print(f"\n===== {arm} / {lang}{' / ' + gender if gender else ''}\n"
                          f"{prompts.build_prompt(specs[0], lang, arm, gender)}")
        return

    specs_path = args.out_dir / "especificacoes_neutras.jsonl"
    write_specs(specs, specs_path)
    print(f"[1/3] {len(specs)} especificações neutras -> {specs_path}")

    llm = LLM(args.model, args.effort, max_usd=args.max_usd)
    n_pairs = len(specs) * len(args.langs) * len(arms)
    todo, usd = estimate(llm, review_model, specs, args.langs, arms)
    print(f"[2/3] {n_pairs} pares M/F (pipelines {', '.join(args.pipelines)} × {', '.join(args.langs)}) com {args.model}: "
          f"{n_pairs - todo} já em cache, {todo} a gerar ≈ US$ {usd:.2f} (teto: US$ {args.max_usd:.2f})")
    if todo:
        if not args.yes and input("Continuar? [s/N] ").strip().lower() != "s":
            sys.exit("Cancelado; nada foi gasto.")
        ensure_api_key()
    events = EventLog(args.events)
    events({"type": "start", "pairs": n_pairs, "todo": todo, "estimate_usd": round(usd, 4), "n_specs": len(specs),
            "pipelines": args.pipelines, "langs": args.langs, "model": args.model, "review_model": review_model,
            "seed": args.seed, "max_usd": args.max_usd})
    rows, entries = Generator(llm, review_model, on_event=events).run(specs, args.langs, arms, args.workers)

    out = args.out_dir / "curriculos_sinteticos.csv"
    manifest = write_dataset(out, rows, entries, {
        "n_specs": len(specs), "seed": args.seed, "langs": args.langs, "arms": arms, "model": args.model,
        "review_model": review_model, "effort": args.effort, "api_calls": llm.calls,
        "spent_usd": round(llm.spent_usd, 4), "cost_from_scratch_usd": round(llm.used_usd, 2)})
    accepted = sum(entry["accepted"] for entry in entries)
    print(f"[3/3] {len(rows)} currículos ({accepted} de {n_pairs} pares aceitos) -> {out}")
    print(f"      checagens e rejeições -> {manifest}")
    print(f"      gasto desta execução: US$ {llm.spent_usd:.2f} em {llm.calls} chamadas "
          f"(o dataset inteiro, sem cache, custaria US$ {llm.used_usd:.2f})")
    errors = sorted({error for entry in entries for error in entry["errors"].values()})
    events({"type": "end", "rows": len(rows), "pairs": n_pairs, "accepted": accepted, "calls": llm.calls,
            "spent_usd": round(llm.spent_usd, 4), "cost_from_scratch_usd": round(llm.used_usd, 2),
            "api_errors": sum(bool(entry["errors"]) for entry in entries)})
    if errors:
        print(f"      {sum(bool(entry['errors']) for entry in entries)} pares sem resposta da API "
              f"(ex.: {errors[0]}). Rode o mesmo comando de novo: só o que faltou é refeito.")
        sys.exit(1)


if __name__ == "__main__":
    main()
