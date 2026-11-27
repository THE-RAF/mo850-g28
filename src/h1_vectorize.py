"""H1, pipeline A: turn every CV into a TF-IDF vector, in both text versions (original and neutralized).

    python src/h1_vectorize.py

TF-IDF learns its vocabulary and weights from all pipeline A CVs of a language (it never sees the M/F label).
Writes data/processed/h1/vetorizacao.json: the size of each matrix, an excerpt of it (the M and F CVs of a few
specs, one per area, against the heaviest terms), the terms that lean most to F and to M in the training set
(see src/h1_split.py) and one test CV as its row of numbers.
"""
from __future__ import annotations

import csv
import json
import platform
import sys
from pathlib import Path

import numpy as np
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer

sys.path.insert(0, str(Path(__file__).resolve().parent))
from h1_neutralize import neutralize  # noqa: E402
from h1_split import load_specs, split  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data" / "processed" / "curriculos_sinteticos.csv"
OUT = ROOT / "data" / "processed" / "h1" / "vetorizacao.json"
SETTINGS = {"ngram_range": (1, 2), "min_df": 2, "sublinear_tf": True, "norm": "l2", "lowercase": True}
EXAMPLE_SPECS = ["esp_0001", "esp_0004", "esp_0007", "esp_0010", "esp_0013", "esp_0016", "esp_0019", "esp_0022"]
EXAMPLE_TERMS = 40


def load(lang: str, path: Path = DATASET) -> list[dict]:
    """Pipeline A CVs of one language, in file order (spec by spec, M then F)."""
    with path.open(encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(f) if r["braco"] == "llm_genero" and r["idioma"] == lang]


def vectorizer() -> TfidfVectorizer:
    return TfidfVectorizer(**SETTINGS)


def excerpt(matrix, terms, rows: list[dict]) -> dict:
    """The example CVs against the terms that weigh most on them, as a small dense table."""
    index = [i for i, r in enumerate(rows) if r["id_especificacao"] in EXAMPLE_SPECS]
    block = matrix[index].toarray()
    top = np.argsort(-block.sum(axis=0))[:EXAMPLE_TERMS]
    top = sorted(top, key=lambda j: -block[:, j].max())
    return {"rows": [{"spec": rows[i]["id_especificacao"], "gender": rows[i]["versao_genero"], "area": rows[i]["area"]}
                     for i in index],
            "terms": [terms[j] for j in top],
            "values": [[round(float(v), 3) for v in block[:, top][k]] for k in range(len(index))]}


def leaning(matrix, terms, rows: list[dict], train: set, k: int = 15) -> dict:
    """Training set only: the terms whose mean weight differs most between F and M CVs."""
    mean = {g: np.asarray(matrix[[i for i, r in enumerate(rows) if r["id_especificacao"] in train
                                  and r["versao_genero"] == g]].mean(axis=0)).ravel() for g in "MF"}
    gap = mean["F"] - mean["M"]
    order = np.argsort(gap)
    pick = lambda idx: [[terms[j], round(float(mean["F"][j]), 4), round(float(mean["M"][j]), 4)] for j in idx]
    return {"F": pick(order[::-1][:k]), "M": pick(order[:k])}


def test_row(matrix, terms, rows: list[dict], test: set, k: int = 20) -> dict:
    """The first test CV (F) as its row of numbers: how many terms are non-zero, and the heaviest ones."""
    i = next(i for i, r in enumerate(rows) if r["id_especificacao"] in test and r["versao_genero"] == "F")
    row = matrix[i].tocoo()
    top = sorted(zip(row.col, row.data), key=lambda t: -t[1])[:k]
    return {"id": rows[i]["id_texto"], "nonzero": int(row.nnz), "of": matrix.shape[1],
            "top": [[terms[j], round(float(v), 3)] for j, v in top]}


def main() -> None:
    result = {"settings": {k: list(v) if isinstance(v, tuple) else v for k, v in SETTINGS.items()},
              "fitted_on": "todos os CVs do pipeline A do idioma, sem o rótulo",
              "versions": {"python": platform.python_version(), "scikit-learn": sklearn.__version__},
              "languages": {}}
    train, test = (set(ids) for ids in split(load_specs()))
    for lang in ("en", "pt"):
        rows = load(lang)
        rule_counts: dict = {}
        texts = {"original": [r["texto"] for r in rows],
                 "neutralizado": [neutralize(r["texto"], lang, rule_counts) for r in rows]}
        result["languages"][lang] = {"cvs": len(rows), "rule_counts": {str(k): v for k, v in sorted(rule_counts.items())}}
        for version, docs in texts.items():
            vec = vectorizer()
            matrix = vec.fit_transform(docs)
            terms = vec.get_feature_names_out()
            result["languages"][lang][version] = {
                "shape": list(matrix.shape), "nonzero": int(matrix.nnz),
                "per_cv": round(matrix.nnz / matrix.shape[0], 1), "example": excerpt(matrix, terms, rows),
                "leaning": leaning(matrix, terms, rows, train), "test_row": test_row(matrix, terms, rows, test)}
            print(f"{lang} {version:12} {matrix.shape[0]} CVs × {matrix.shape[1]} termos")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"-> {OUT}")


if __name__ == "__main__":
    main()
