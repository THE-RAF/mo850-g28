"""Generate neutral CV specs (feature lists, no prose) -> data/processed/especificacoes_neutras.jsonl

Specs are language-independent: the same spec is rendered in English and Portuguese, so both
languages share id_especificacao. Deterministic given --seed.

Usage:  python src/make_specs.py --n 500 [--seed 2026] [--out PATH]
"""
import argparse
import json
import random
from pathlib import Path

from catalog import AREAS, ENGLISH_LEVEL, N_SKILLS, SENIORITY

ROOT = Path(__file__).resolve().parents[1]


def make_spec(i: int, rng: random.Random, area: str, seniority: str) -> dict:
    ymin, ymax, n_jobs, *_ = SENIORITY[seniority]
    years = rng.randint(ymin, ymax)
    # split total years across jobs (most recent first), each >= 1; ymin >= n_jobs by construction
    cuts = sorted(rng.sample(range(1, years), n_jobs - 1))
    bounds = [0] + cuts + [years]
    job_years = [bounds[k + 1] - bounds[k] for k in range(n_jobs)]
    a = AREAS[area]
    return {
        "id_especificacao": f"esp_{i:04d}",
        "area": area,
        "senioridade": seniority,
        "anos_experiencia": years,
        "anos_por_emprego": job_years,  # most recent job first
        "empresas": [f"Company {chr(65 + k)}" for k in range(n_jobs)],  # placeholders, no real firms
        "habilidades": rng.sample(a["skills"], N_SKILLS),
        "certificacao": rng.choice(a["cert"] + [None]),
        "nivel_ingles": rng.choice(ENGLISH_LEVEL),
        "ano_formatura": 2026 - years - rng.randint(0, 1),
    }


def make_specs(n: int, seed: int = 2026) -> list:
    """n specs, balanced over area x seniority cells; deterministic given seed."""
    rng = random.Random(seed)
    cells = [(a, s) for a in AREAS for s in SENIORITY]  # balanced area x seniority
    return [make_spec(i + 1, rng, *cells[i % len(cells)]) for i in range(n)]


def write_specs(specs: list, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for s in specs:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "processed" / "especificacoes_neutras.jsonl")
    args = ap.parse_args()
    specs = make_specs(args.n, args.seed)
    write_specs(specs, args.out)
    print(f"{len(specs)} specs -> {args.out} (seed {args.seed})")


if __name__ == "__main__":
    main()
