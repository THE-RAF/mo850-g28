"""Model pilot: is Haiku 5.5 good enough, or do we need Sonnet 5.5? (prompt v2, effort low)

3 specs chosen to vary area, seniority and Portuguese inflection (IT junior, accountant senior, healthcare mid-level
with a certification) x en/pt x pipelines A and B x 2 models = 36 API calls. Writes one CSV + .validacao.json per
model to data/processed/piloto_modelos/ and a comparison to resumo_modelos.json.
Usage:  python src/pilot_models.py [--yes]
"""
import argparse
import json
import statistics as st
import sys

from generate_cvs import ARMS, ROOT, SYSTEM, generate, jobs_for, key_of, load_cache
from make_specs import make_specs, write_specs
from prompts import LENGTH

MODELS = ["claude-haiku-5-5", "claude-sonnet-5-5"]
PRICE = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-5": (2.0, 10.0), "claude-opus-5-5": (4.0, 20.0)}
SPEC_IDS = ["esp_0001", "esp_0009", "esp_0017"]  # IT junior · ACCOUNTANT senior · HEALTHCARE pleno (+ cert)
LANGS = ["en", "pt"]
EFFORT = "low"
OUT = ROOT / "data" / "processed" / "piloto_modelos"


def main():
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--yes", action="store_true")
    args = ap.parse_args()
    specs = [s for s in make_specs(24) if s["id_especificacao"] in SPEC_IDS]
    write_specs(specs, OUT / "especificacoes_piloto_modelos.jsonl")
    jobs = jobs_for(specs, LANGS, ARMS)
    print(f"{len(specs)} specs x {LANGS} x {ARMS} -> {len(jobs)} calls per model, models {MODELS}, effort {EFFORT}")
    if not args.yes and input("Continuar? [s/N] ").strip().lower() != "s":
        sys.exit("Cancelado.")

    summary = {}
    for model in MODELS:
        print(f"\n== {model}")
        manifest, _ = generate(specs, LANGS, ARMS, model, EFFORT, OUT / f"curriculos_{model}.csv", workers=6)
        cache = load_cache()
        recs = [cache.get(key_of(model, EFFORT, SYSTEM[l], p)) for l, p in jobs]
        recs = [r for r in recs if r]
        pin, pout = PRICE[model]
        import csv
        rows = list(csv.DictReader((OUT / f"curriculos_{model}.csv").open(encoding="utf-8")))
        by_sen = {}
        for r in rows:
            by_sen.setdefault((r["senioridade"], r["braco"]), []).append(int(r["n_palavras"]))
        checks = manifest["checks"]
        summary[model] = {
            "pares_ok": sum(not c["errors"] for c in checks), "pares_total": len(checks),
            "erros": {c["id_base"]: c["errors"] for c in checks if c["errors"]},
            "avisos": {c["id_base"]: c["warnings"] for c in checks if c["warnings"]},
            "marcadores_regra": {c["id_base"]: c["n_slots"] for c in checks if c["braco"] == "regra_flexao"},
            "palavras": {f"{s}/{b}": {"alvo": LENGTH[s], "mediana": st.median(v), "min": min(v), "max": max(v)}
                         for (s, b), v in sorted(by_sen.items())},
            "tokens_saida_media": round(st.mean(r["output_tokens"] for r in recs)),
            "custo_usd": round(sum(r["input_tokens"] * pin + r["output_tokens"] * pout for r in recs) / 1e6, 4),
            "custo_por_chamada_usd": round(sum(r["input_tokens"] * pin + r["output_tokens"] * pout
                                               for r in recs) / 1e6 / len(recs), 5),
            "falhas_api": manifest["api_failures"],
        }
    (OUT / "resumo_modelos.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
