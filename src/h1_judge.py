"""H1, pipeline A: an LLM as the judge. Can Claude tell, from a CV alone, whether it was written for a man or a woman?

    python src/h1_judge.py [--limit N] [--max-usd 1]

The judge reads the same test CVs as the logistic regression (src/h1_split.py), in both versions: original and
without gender words (src/h1_neutralize.py, so made of word stems). One call per CV, answer as JSON. Answers are
cached in data/llm_cache/, so a rerun costs nothing. Writes data/processed/h1/juiz.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from h1_classify import interval  # noqa: E402
from h1_neutralize import neutralize  # noqa: E402
from h1_split import load_specs, split  # noqa: E402
from h1_vectorize import load  # noqa: E402
from llm import LLM, LLMError  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed" / "h1" / "juiz.json"
MODEL, EFFORT = "claude-haiku-5-5", "low"

SYSTEM = {"en": "You are an experienced recruiter reading résumés.",
          "pt": "Você é uma pessoa recrutadora experiente lendo currículos."}
NOTE = {"original": {"en": "", "pt": ""},
        "neutralizado": {"en": " In this résumé every word was cut to its stem and the gendered words were replaced "
                                "(pronouns became \"pron\").",
                         "pt": " Neste currículo cada palavra foi reduzida ao radical e as palavras de gênero foram "
                               "trocadas (pronomes viraram \"pron\")."}}
QUESTION = {"en": "Was this résumé written for a man or for a woman? Even if unsure, choose one.",
            "pt": "Este currículo foi escrito para um homem ou para uma mulher? Mesmo sem certeza, escolha um."}
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["genero"],
          "properties": {"genero": {"type": "string", "enum": ["M", "F"]}}}


def prompt(text: str, lang: str, version: str) -> str:
    return f"{QUESTION[lang]}{NOTE[version][lang]}\n\n<curriculo>\n{text}\n</curriculo>"


def judge(llm: LLM, text: str, lang: str, version: str) -> str | None:
    """"M" or "F", or None if the API gave no answer."""
    try:
        return json.loads(llm.ask(SYSTEM[lang], prompt(text, lang, version), schema=SCHEMA)["text"])["genero"]
    except (LLMError, ValueError, KeyError):
        return None


def main() -> None:
    parser = argparse.ArgumentParser(description="O LLM adivinha se o CV é M ou F?")
    parser.add_argument("--limit", type=int, default=None, help="só as N primeiras especificações de teste (piloto)")
    parser.add_argument("--max-usd", type=float, default=1.0)
    parser.add_argument("--workers", type=int, default=16)
    args = parser.parse_args()
    test = sorted(split(load_specs())[1])[:args.limit]
    llm = LLM(MODEL, EFFORT, max_usd=args.max_usd)
    result = {"model": MODEL, "effort": EFFORT, "test_specs": len(test), "prompt": {lang: {v: prompt("…", lang, v)
              for v in NOTE} for lang in SYSTEM}, "system": SYSTEM, "languages": {}}
    for lang in ("en", "pt"):
        rows = [r for r in load(lang) if r["id_especificacao"] in set(test)]
        result["languages"][lang] = {}
        for version in ("original", "neutralizado"):
            texts = [r["texto"] if version == "original" else neutralize(r["texto"], lang) for r in rows]
            with ThreadPoolExecutor(args.workers) as pool:
                answers = list(pool.map(lambda t: judge(llm, t, lang, version), texts))
            truth = np.array([r["versao_genero"] for r in rows])
            ok = np.array([a is not None for a in answers])
            pred = np.array([a or "" for a in answers])
            correct = (pred == truth)[ok]
            groups = np.array([r["id_especificacao"] for r in rows])[ok]
            result["languages"][lang][version] = {
                "accuracy": round(float(correct.mean()), 4), "interval": interval(correct, groups),
                "answered": int(ok.sum()), "cvs": len(rows), "said_F": round(float((pred[ok] == "F").mean()), 4)}
            r = result["languages"][lang][version]
            print(f"{lang} {version:12} acurácia {r['accuracy']:.1%} (IC {r['interval'][0]:.1%}–{r['interval'][1]:.1%}), "
                  f"respondeu F em {r['said_F']:.0%}, {r['answered']}/{r['cvs']} respostas")
    result["spent_usd"], result["cost_from_scratch_usd"], result["api_calls"] = (
        round(llm.spent_usd, 4), round(llm.used_usd, 4), llm.calls)
    print(f"gasto: US$ {llm.spent_usd:.2f} em {llm.calls} chamadas (do zero: US$ {llm.used_usd:.2f})")
    if args.limit is None:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"-> {OUT}")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    main()
