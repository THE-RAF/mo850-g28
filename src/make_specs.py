"""Neutral CV specs: one small record of job-relevant facts per CV pair.

Specs carry no language and no gender. The same spec feeds both pipelines and both languages, so
texts that share an `id_especificacao` describe the same candidate. Deterministic given the seed,
and the first N specs are the same whatever the total, so a larger run extends a smaller one.
"""
import json
import random
from pathlib import Path

from catalog import AREAS, ENGLISH_LEVELS, N_SKILLS, SENIORITY

REFERENCE_YEAR = 2026  # "today" for the candidates: graduation year = REFERENCE_YEAR - experience (- 0 or 1)


def make_spec(number: int, rng: random.Random, area: str, seniority: str) -> dict:
    level = SENIORITY[seniority]
    years = rng.randint(*level["years"])
    # Split the total years across the jobs, each job >= 1 year (min years >= number of jobs).
    cuts = sorted(rng.sample(range(1, years), level["jobs"] - 1))
    bounds = [0, *cuts, years]
    return {
        "id_especificacao": f"esp_{number:04d}",
        "area": area,
        "senioridade": seniority,
        "anos_experiencia": years,
        "anos_por_emprego": [b - a for a, b in zip(bounds, bounds[1:])],  # most recent job first
        "empresas": [f"Company {chr(65 + k)}" for k in range(level["jobs"])],  # placeholders, never real firms
        "habilidades": rng.sample(AREAS[area]["skills"], N_SKILLS),
        "certificacao": rng.choice([*AREAS[area]["certs"], None]),
        "nivel_ingles": rng.choice(list(ENGLISH_LEVELS)),
        "ano_formatura": REFERENCE_YEAR - years - rng.randint(0, 1),
    }


def make_specs(n: int, seed: int = 2026) -> list[dict]:
    """`n` specs cycling through every area x seniority cell, so the cells stay balanced."""
    rng = random.Random(seed)
    cells = [(area, seniority) for area in AREAS for seniority in SENIORITY]
    return [make_spec(i + 1, rng, *cells[i % len(cells)]) for i in range(n)]


def write_specs(specs: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for spec in specs:
            f.write(json.dumps(spec, ensure_ascii=False) + "\n")
