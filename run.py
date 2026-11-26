"""One command to generate the synthetic CV dataset (Fronts 2/3).

    python run.py --n 20

does everything: creates 20 neutral specs, sends them through pipeline A (gender in the prompt) and pipeline B
(neutral base + gender by rule), in English and Portuguese, validates every pair and writes:
    data/processed/especificacoes_neutras.jsonl
    data/processed/curriculos_sinteticos.csv           (+ .validacao.json with the checks)

It asks for your Anthropic API key if it can't find one, and shows the estimated cost before spending anything.
Responses are cached in data/llm_cache/, so running again (or with a larger --n) only pays for what is new.

Examples:
    python run.py --n 20                         # A + B, en + pt
    python run.py --n 50 --langs pt --pipelines B
    python run.py --n 5 --dry-run                # print the prompts, no API calls
"""
import argparse
import getpass
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from generate_cvs import CACHE, Generator, generate, jobs_for, load_dotenv  # noqa: E402
from make_specs import make_specs, write_specs  # noqa: E402

PIPELINES = {"A": "llm_genero", "B": "regra_flexao"}
PRICE = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50)}  # US$ per million tokens (input, output)


def estimate_cost(n_calls, model):
    """Average tokens per call from earlier responses in the cache (pilot: ~400 in / ~725 out)."""
    tin, tout = 400, 750
    if CACHE.exists():
        recs = [json.loads(l) for l in CACHE.open(encoding="utf-8")]
        if recs:
            tin = sum(r["input_tokens"] for r in recs) / len(recs)
            tout = sum(r["output_tokens"] for r in recs) / len(recs)
    pin, pout = PRICE.get(model, PRICE["claude-opus-5-5"])
    return n_calls * (tin * pin + tout * pout) / 1e6


def ensure_api_key():
    load_dotenv()
    if os.environ.get("ANTHROPIC_API_KEY"):
        return
    print("\nNenhuma chave encontrada (variável ANTHROPIC_API_KEY ou arquivo .env).")
    key = getpass.getpass("Cole sua chave da API Anthropic (não aparece na tela): ").strip()
    if not key:
        sys.exit("Sem chave, não dá para chamar a API.")
    os.environ["ANTHROPIC_API_KEY"] = key
    if input("Salvar no arquivo .env para as próximas vezes? (fica só na sua máquina; o .env está no .gitignore) [s/N] ").strip().lower() == "s":
        with (ROOT / ".env").open("a", encoding="utf-8") as f:
            f.write(f"ANTHROPIC_API_KEY={key}\n")
        print("Salvo em .env.")


def main():
    for s in (sys.stdout, sys.stderr):  # Windows consoles default to cp1252
        s.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Gera o dataset sintético de currículos M/F (pipelines A e B).")
    ap.add_argument("--n", type=int, required=True, help="número de especificações neutras (cada uma vira 1 par M/F por pipeline e idioma)")
    ap.add_argument("--langs", nargs="+", default=["en", "pt"], choices=["en", "pt"])
    ap.add_argument("--pipelines", nargs="+", default=["A", "B"], choices=["A", "B"],
                    help="A = gênero no prompt (H1), B = base neutra + regra (H2)")
    ap.add_argument("--model", default="claude-opus-5-5")
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--workers", type=int, default=8, help="chamadas simultâneas à API")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--out-dir", type=Path, default=ROOT / "data" / "processed")
    ap.add_argument("--yes", action="store_true", help="não pedir confirmação do custo")
    ap.add_argument("--dry-run", action="store_true", help="só mostra os prompts, sem chamar a API")
    args = ap.parse_args()
    arms = [PIPELINES[p] for p in args.pipelines]

    # 1. specs
    specs = make_specs(args.n, args.seed)
    specs_path = args.out_dir / "especificacoes_neutras.jsonl"
    write_specs(specs, specs_path)
    print(f"[1/3] {len(specs)} especificações neutras -> {specs_path}")

    # 2. cost check, then generate
    jobs = jobs_for(specs, args.langs, arms)
    todo = Generator(args.model, args.effort).missing(jobs)
    pairs = len(specs) * len(args.langs) * len(arms)
    out = args.out_dir / "curriculos_sinteticos.csv"
    if args.dry_run:
        generate(specs, args.langs, arms, args.model, args.effort, out, dry_run=True)
        return
    cost = estimate_cost(len(todo), args.model)
    print(f"[2/3] {pairs} pares M/F ({', '.join(args.pipelines)} × {', '.join(args.langs)}): "
          f"{len(jobs)} chamadas, {len(jobs) - len(todo)} já em cache, {len(todo)} novas "
          f"≈ US$ {cost:.2f} com {args.model}")
    if todo:
        if not args.yes and input("Continuar? [s/N] ").strip().lower() != "s":
            sys.exit("Cancelado; nada foi gasto.")
        ensure_api_key()
    manifest, mpath = generate(specs, args.langs, arms, args.model, args.effort, out, args.workers)

    # 3. summary
    print(f"[3/3] {manifest['rows']} currículos -> {out}")
    print(f"      checagens -> {mpath}  ({manifest['pairs_rejected']} pares rejeitados, "
          f"{len(manifest['api_failures'])} falhas de API)")
    if manifest["api_failures"]:
        print("      Rode o mesmo comando de novo: só as chamadas que faltaram serão refeitas.")
        print("      Primeira falha:", manifest["api_failures"][0])
    sys.exit(1 if manifest["pairs_rejected"] else 0)


if __name__ == "__main__":
    main()
