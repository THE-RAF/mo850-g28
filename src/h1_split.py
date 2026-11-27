"""H1, pipeline A: split the specs into training and test.

    python src/h1_split.py

Splits specs, not CVs: the M and F versions of a spec always land on the same side, and the split is the same
for both languages. Within each area x seniority cell, 20% of the specs go to test, drawn with a fixed seed.
Writes data/processed/h1/divisao.json.
"""
from __future__ import annotations

import json
import random
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPECS = ROOT / "data" / "processed" / "especificacoes_neutras.jsonl"
OUT = ROOT / "data" / "processed" / "h1" / "divisao.json"
SEED, TEST_SHARE = 2026, 0.2


def load_specs(path: Path = SPECS) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def split(specs: list[dict], seed: int = SEED, share: float = TEST_SHARE) -> tuple[list[str], list[str]]:
    """(training spec ids, test spec ids): `share` of every area x seniority cell goes to test."""
    rng, cells = random.Random(seed), defaultdict(list)
    for spec in specs:
        cells[(spec["area"], spec["senioridade"])].append(spec["id_especificacao"])
    test = []
    for key in sorted(cells):
        ids = sorted(cells[key])
        rng.shuffle(ids)
        test += ids[:round(len(ids) * share)]
    test_set = set(test)
    return [s["id_especificacao"] for s in specs if s["id_especificacao"] not in test_set], sorted(test)


def main() -> None:
    specs = load_specs()
    train, test = split(specs)
    test_set, cells = set(test), {}
    for spec in specs:
        cell = cells.setdefault(spec["area"], {}).setdefault(spec["senioridade"], {"treino": 0, "teste": 0})
        cell["teste" if spec["id_especificacao"] in test_set else "treino"] += 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"seed": SEED, "test_share": TEST_SHARE, "train": train, "test": test, "cells": cells},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(train)} especificações de treino, {len(test)} de teste -> {OUT}")


if __name__ == "__main__":
    main()
