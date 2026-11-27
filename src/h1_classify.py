"""H1, pipeline A: can a model tell, from the text alone, whether a CV was written for a man or a woman?

    python src/h1_classify.py

For each language and text version (original, neutralized): TF-IDF (src/h1_vectorize.py), then a logistic
regression trained on the training specs (src/h1_split.py). Its regularization C is chosen by 5-fold
cross-validation inside training, M and F of a spec always in the same fold. The test specs are used once.
The 95% interval of the test accuracy comes from resampling test specs (both CVs of a spec together).
Writes data/processed/h1/classificacao.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, GroupKFold

sys.path.insert(0, str(Path(__file__).resolve().parent))
from h1_neutralize import neutralize  # noqa: E402
from h1_split import SEED, load_specs, split  # noqa: E402
from h1_vectorize import load, vectorizer  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed" / "h1" / "classificacao.json"
C_GRID = [0.01, 0.1, 1, 10, 100]
BOOTSTRAP = 2000


def interval(correct: np.ndarray, groups: np.ndarray, reps: int = BOOTSTRAP, seed: int = SEED) -> list[float]:
    """95% interval of the accuracy, resampling whole specs."""
    rng, specs = np.random.default_rng(seed), np.unique(groups)
    per_spec = {s: correct[groups == s] for s in specs}
    stats = [np.concatenate([per_spec[s] for s in rng.choice(specs, len(specs))]).mean() for _ in range(reps)]
    return [round(float(np.percentile(stats, 2.5)), 4), round(float(np.percentile(stats, 97.5)), 4)]


def evaluate(docs: list[str], rows: list[dict], train: set) -> dict:
    """Fit TF-IDF on all CVs, tune C on training, train, and score the test CVs once."""
    x = vectorizer().fit_transform(docs)
    y = np.array([r["versao_genero"] == "F" for r in rows], dtype=int)
    groups = np.array([r["id_especificacao"] for r in rows])
    is_train = np.array([g in train for g in groups])
    search = GridSearchCV(LogisticRegression(max_iter=5000), {"C": C_GRID}, cv=GroupKFold(n_splits=5), scoring="accuracy",
                          return_train_score=True)
    search.fit(x[is_train], y[is_train], groups=groups[is_train])
    correct = search.predict(x[~is_train]) == y[~is_train]
    return {"accuracy": round(float(correct.mean()), 4), "interval": interval(correct, groups[~is_train]),
            "test_cvs": int((~is_train).sum()), "train_cvs": int(is_train.sum()),
            "C": search.best_params_["C"], "cv_accuracy": round(float(search.best_score_), 4),
            "matrix": [int(is_train.sum()), int(x.shape[1])],
            # the training curve: for each C, mean accuracy on the 4 training parts and on the held-out part
            "curve": [{"C": c, "train": round(float(t), 4), "validation": round(float(v), 4)} for c, t, v in
                      zip(C_GRID, search.cv_results_["mean_train_score"], search.cv_results_["mean_test_score"])]}


def main() -> None:
    train = set(split(load_specs())[0])
    result = {"c_grid": C_GRID, "seed": SEED, "languages": {}}
    for lang in ("en", "pt"):
        rows = load(lang)
        result["languages"][lang] = {
            "original": evaluate([r["texto"] for r in rows], rows, train),
            "neutralizado": evaluate([neutralize(r["texto"], lang) for r in rows], rows, train)}
        for version, r in result["languages"][lang].items():
            print(f"{lang} {version:12} acurácia {r['accuracy']:.1%}  (IC 95% {r['interval'][0]:.1%}–{r['interval'][1]:.1%}, C={r['C']})")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"-> {OUT}")


if __name__ == "__main__":
    main()
