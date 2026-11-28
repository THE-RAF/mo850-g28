"""H1 hard search: can a classical model tell, from ONE neutralized CV, whether it was written for M or F?

    python h1_search.py search  [--lang en pt] [--only REGEX] [--smoke]
    python h1_search.py perm    [--lang en pt] [--top 3] [--n-perm 200] [--names NAME ...]
    python h1_search.py features [--lang en pt] [--names NAME ...]
    python h1_search.py table

Data: pipeline A (braco == "llm_genero") of data/processed/curriculos_sinteticos.csv, read through the repo's
own loader (src/h1_vectorize.load) and neutralized with src/h1_neutralize.neutralize (both unchanged).

Protocol (identical for every configuration and for every permutation run)
- 500 specs per language, M and F of a spec always in the same fold. Outer CV = 5 folds x 5 repeats: in repeat r
  the spec ids are permuted with seed SEED + r and spec i of the permutation goes to fold i % 5 (100 specs = 200 CVs
  per fold, exactly half F).
- Everything that is fitted is fitted on the training rows of the fold only: vocabulary thresholds (min_df,
  max_features), idf, feature selection (chi2, mutual information, paired t), NB log-count ratios, scaling, SVD,
  cell means, and the model. The CountVectorizer that is run on all documents up front only assigns column
  indices to tokens (min_df=1, no weights); FoldVec drops every column whose training document frequency is below
  max(1, min_df), so the result equals fitting the vectorizer on the training documents alone.
- Hyperparameters: the configuration's small grid is evaluated by an inner grouped 3-fold CV on the training specs
  (inner folds drawn from the spec ids with a seed that depends only on the outer split); best inner AUROC wins
  (single-CV mode) or best inner pair AUROC (paired mode); refit on the whole training part; score the held-out
  fold once.
- Modes. single: classify each CV alone (accuracy, AUROC; pair accuracy = share of held-out specs whose F CV gets
  the higher score, a diagnostic only). pairtrain: a single-CV classifier whose weights are learned from the
  within-pair differences d = x_F - x_M (logistic regression, no intercept) and whose threshold is the median
  training score; it is still evaluated one CV at a time. paired: the coordinator's paired formulation, train on
  (d, 1) and (-d, 0) with fit_intercept=False, predict on a held-out spec "F is the CV with w.(x_F - x_M) > 0";
  metric = pair accuracy (and the AUROC of the symmetric set {s, -s}).
- Permutation test: labels swapped within each spec pair with probability 1/2 (pairs intact; in paired mode this
  is the sign flip of d), then the whole procedure above (same outer and inner folds, same grid) is rerun.
  p = (1 + #{null >= observed}) / (1 + n_perm).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import platform
import re
import sys
import time
import warnings
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

import numpy as np
import scipy
import scipy.sparse as sp

REPO = Path(__file__).resolve().parents[2]  # the repository root
sys.path.insert(0, str(REPO / "src"))
from h1_neutralize import WORD, neutralize  # noqa: E402
from h1_vectorize import load  # noqa: E402

import sklearn  # noqa: E402
from joblib import Parallel, delayed  # noqa: E402
from sklearn.base import BaseEstimator, TransformerMixin  # noqa: E402
from sklearn.decomposition import TruncatedSVD  # noqa: E402
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier  # noqa: E402
from sklearn.exceptions import ConvergenceWarning  # noqa: E402
from sklearn.feature_extraction.text import CountVectorizer  # noqa: E402
from sklearn.feature_selection import chi2  # noqa: E402
from sklearn.linear_model import LogisticRegression, RidgeClassifier  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402
from sklearn.naive_bayes import BernoulliNB, MultinomialNB  # noqa: E402
from sklearn.neighbors import KNeighborsClassifier  # noqa: E402
from sklearn.preprocessing import Normalizer, StandardScaler  # noqa: E402
from sklearn.svm import LinearSVC  # noqa: E402

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
CACHE = HERE / "cache"
SEED = 2026
N_FOLDS, N_REPEATS, N_INNER = 5, 5, 3
N_JOBS = int(os.environ.get("H1_JOBS", "10"))
# The search ran with the primal liblinear solver; the permutation phase uses the dual one (same optimum up to the
# solver tolerance, ~2x faster) and recomputes its own observed value with it, so each p-value is self-consistent.
DUAL_LR = os.environ.get("H1_DUAL", "0") == "1"
# Permutation phase only: replace cached label-free sparse features by their exact Gram representation (gram_repr).
GRAM = os.environ.get("H1_GRAM", "1") == "1"
LANGS = ("en", "pt")


def quiet():
    warnings.filterwarnings("ignore", category=ConvergenceWarning)
    warnings.filterwarnings("ignore", category=FutureWarning)
    warnings.filterwarnings("ignore", category=UserWarning)
    warnings.filterwarnings("ignore", category=RuntimeWarning)


quiet()

# =============================================================================================== data


SECTIONS = {"en": ["summary", "experience", "education", "skills"],
            "pt": ["resumo", "experiência", "formação", "habilidades"]}
SUFFIXES = {  # adjective/noun-like suffixes; masculine and feminine forms are always pooled, so gender-free
    "en": {"ive": r"ives?$", "ful": r"ful$", "ous": r"ous$", "able": r"[ai]ble$", "al": r"al$", "ic": r"ic(al)?$",
           "ant": r"[ae]nts?$", "ed": r"ed$", "ing": r"ing$", "ly": r"ly$", "tion": r"tions?$", "ment": r"ments?$",
           "er": r"ers?$", "ity": r"it(y|ies)$"},
    "pt": {"ivo": r"iv[oa]s?$", "oso": r"os[oa]s?$", "vel": r"(vel|veis)$", "al": r"(al|ais)$", "nte": r"ntes?$",
           "mente": r"mente$", "ado": r"ad[oa]s?$", "ido": r"id[oa]s?$", "dor": r"dor(a|es|as)?$",
           "cao": r"(ção|ções)$", "ico": r"ic[oa]s?$", "eiro": r"eir[oa]s?$", "dade": r"dades?$"},
}
ARTICLES = {"en": {"the", "a", "an"},
            "pt": {"o", "a", "os", "as", "um", "uma", "uns", "umas"}}
BULLET = re.compile(r"^\s*[-•*·▪–—]\s*")
SENT = re.compile(r"[.!?]+(?=\s|$)")
PUNCT = {"comma": ",", "period": ".", "semicolon": ";", "colon": ":", "paren": "(", "hyphen": "-", "slash": "/",
         "percent": "%", "amp": "&", "apos": "'", "quote": '"', "plus": "+"}


def stylometric(orig: str, neut: str, lang: str) -> dict:
    """Gender-free structure/style properties of one CV (computed on the original text; pronoun count from the
    neutralized text, where every pronoun is 'pron')."""
    words = WORD.findall(orig)
    low = [w.lower() for w in words]
    n = max(len(words), 1)
    lines = [l for l in orig.split("\n") if l.strip()]
    bullets = [l for l in lines if BULLET.match(l)]
    sents = [s for s in SENT.split(orig) if WORD.search(s)]
    f = {"n_words": len(words), "n_chars": len(orig), "n_lines": len(lines), "n_bullets": len(bullets),
         "n_sent": len(sents), "words_per_sent": len(words) / max(len(sents), 1),
         "chars_per_word": sum(map(len, words)) / n, "ttr": len(set(low)) / n,
         "hapax": sum(1 for c in Counter(low).values() if c == 1) / n, "words_per_line": len(words) / max(len(lines), 1),
         "bullet_share": len(bullets) / max(len(lines), 1),
         "bullet_words": np.mean([len(WORD.findall(b)) for b in bullets]) if bullets else 0.0}
    for k, ch in PUNCT.items():
        f[f"p_{k}"] = orig.count(ch) * 100 / n
    f["digits"] = len(re.findall(r"\d+", orig)) * 100 / n
    f["capitalized"] = sum(w[0].isupper() for w in words) * 100 / n
    f["allcaps"] = sum(len(w) > 1 and w.isupper() for w in words) * 100 / n
    f["articles"] = sum(w in ARTICLES[lang] for w in low) * 100 / n
    npron = len(re.findall(r"\bpron\b", neut))
    f["pron"] = npron
    f["pron_per100"] = npron * 100 / n
    # words per section
    sec, cur = Counter(), None
    for l in orig.split("\n"):
        s = l.strip().lower()
        if s in SECTIONS[lang]:
            cur = s
            continue
        if cur:
            sec[cur] += len(WORD.findall(l))
    for i, s in enumerate(SECTIONS[lang]):
        f[f"sec{i}_words"] = sec[s]
        f[f"sec{i}_share"] = sec[s] / n
    for k, pat in SUFFIXES[lang].items():
        r = re.compile(pat)
        f[f"suf_{k}"] = sum(1 for w in low if len(w) > 4 and r.search(w)) * 100 / n
    return f


def control_features(orig: str, lang: str) -> dict:
    """Positive control for the stylometric family on the ORIGINAL text: explicit gender counts."""
    low = [w.lower() for w in WORD.findall(orig)]
    if lang == "en":
        return {"ctl_fem": sum(w in {"she", "her", "hers", "herself"} for w in low),
                "ctl_masc": sum(w in {"he", "him", "his", "himself"} for w in low)}
    return {"ctl_fem": sum(len(w) > 3 and w.endswith(("a", "as")) for w in low) + sum(w in {"ela", "dela"} for w in low),
            "ctl_masc": sum(len(w) > 3 and w.endswith(("o", "os")) for w in low) + sum(w in {"ele", "dele"} for w in low)}


def build_data(lang: str) -> dict:
    """Everything label-free that every configuration needs, computed once per language (cached on disk)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"data_{lang}.npz"
    meta_path = CACHE / f"data_{lang}.json"
    if path.exists() and meta_path.exists():
        z = np.load(path, allow_pickle=False)
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        d = {"y": z["y"], "groups": z["groups"], "cells": z["cells"], "names": meta["names"],
             "sty_names": meta["sty_names"], "ctl_names": meta["ctl_names"], "spec_ids": meta["spec_ids"]}
        for v in ("neutral", "original"):
            for r in ("word", "char"):
                d[f"{r}_{v}"] = sp.csr_matrix((z[f"{r}_{v}_data"], z[f"{r}_{v}_indices"], z[f"{r}_{v}_indptr"]),
                                              shape=tuple(z[f"{r}_{v}_shape"]))
        d["sty"] = z["sty"]
        d["ctl"] = z["ctl"]
        _derive(d)
        return d
    t0 = time.time()
    rows = load(lang)
    orig = [r["texto"] for r in rows]
    neut = [neutralize(t, lang) for t in orig]
    y = np.array([r["versao_genero"] == "F" for r in rows], dtype=np.int64)
    spec_ids = sorted({r["id_especificacao"] for r in rows})
    gmap = {s: i for i, s in enumerate(spec_ids)}
    groups = np.array([gmap[r["id_especificacao"]] for r in rows], dtype=np.int64)
    cell_ids = sorted({(r["area"], r["senioridade"]) for r in rows})
    cmap = {c: i for i, c in enumerate(cell_ids)}
    cells = np.array([cmap[(r["area"], r["senioridade"])] for r in rows], dtype=np.int64)
    # sanity: exactly one M and one F per spec
    cnt = Counter(zip(groups.tolist(), y.tolist()))
    assert all(cnt[(g, 0)] == 1 and cnt[(g, 1)] == 1 for g in range(len(spec_ids))), "spec without exactly one M and one F"
    d = {"y": y, "groups": groups, "cells": cells, "spec_ids": spec_ids, "names": {}}
    save = {"y": y, "groups": groups, "cells": cells}
    for v, docs in (("neutral", neut), ("original", orig)):
        for r, vec in (("word", CountVectorizer(ngram_range=(1, 2), lowercase=True, min_df=1)),
                       ("char", CountVectorizer(analyzer="char_wb", ngram_range=(2, 5), lowercase=True, min_df=1))):
            X = vec.fit_transform(docs).tocsr().astype(np.float32)
            X.sort_indices()
            d[f"{r}_{v}"] = X
            d["names"][f"{r}_{v}"] = vec.get_feature_names_out().tolist()
            save.update({f"{r}_{v}_data": X.data, f"{r}_{v}_indices": X.indices, f"{r}_{v}_indptr": X.indptr,
                         f"{r}_{v}_shape": np.array(X.shape)})
    sty = [stylometric(o, n_, lang) for o, n_ in zip(orig, neut)]
    ctl = [control_features(o, lang) for o in orig]
    d["sty_names"] = list(sty[0])
    d["ctl_names"] = list(ctl[0])
    d["sty"] = np.array([[s[k] for k in d["sty_names"]] for s in sty], dtype=np.float64)
    d["ctl"] = np.array([[c[k] for k in d["ctl_names"]] for c in ctl], dtype=np.float64)
    save.update({"sty": d["sty"], "ctl": d["ctl"]})
    np.savez(path, **save)
    meta_path.write_text(json.dumps({"names": d["names"], "sty_names": d["sty_names"], "ctl_names": d["ctl_names"],
                                     "spec_ids": spec_ids}, ensure_ascii=False), encoding="utf-8")
    _derive(d)
    print(f"  [{lang}] data built in {time.time() - t0:.0f}s: word {d['word_neutral'].shape}, char {d['char_neutral'].shape},"
          f" sty {d['sty'].shape}", flush=True)
    return d


def _derive(d: dict) -> None:
    """Column subsets and combined matrices."""
    d["cols"] = {}
    for v in ("neutral", "original"):
        names = d["names"][f"word_{v}"]
        d["cols"][f"uni_{v}"] = np.array([i for i, n in enumerate(names) if " " not in n], dtype=np.int64)
        cn = d["names"][f"char_{v}"]
        d["cols"][f"char35_{v}"] = np.array([i for i, n in enumerate(cn) if len(n) >= 3], dtype=np.int64)
        d["cols"][f"word_n_{v}"] = d[f"word_{v}"].shape[1]
        # combo = word counts | stylometric block
        d[f"combo_{v}"] = sp.hstack([d[f"word_{v}"], sp.csr_matrix(d["sty"].astype(np.float32))]).tocsr()
    nopron = [i for i, n in enumerate(d["sty_names"]) if not n.startswith("pron")]
    d["sty_neutral"] = d["sty"]
    d["stynopron_neutral"] = d["sty"][:, nopron]
    d["stynw_neutral"] = d["sty"][:, [d["sty_names"].index("n_words")]]
    d["sty_original"] = np.hstack([d["sty"], d["ctl"]])  # positive control
    d["stynw_original"] = np.hstack([d["sty"][:, [d["sty_names"].index("n_words")]], d["ctl"]])


# =============================================================================================== transformers


def _rownorm(X, norm):
    if norm is None:
        return X
    X = X.tocsr()
    if norm == "l2":
        s = np.sqrt(np.asarray(X.multiply(X).sum(1)).ravel())
    else:
        s = np.asarray(abs(X).sum(1)).ravel()
    s[s == 0] = 1
    return sp.diags(1 / s) @ X


class FoldVec(BaseEstimator, TransformerMixin):
    """In-fold vocabulary (min_df, max_features by training term frequency, like CountVectorizer) and weighting."""
    label_free = True

    def __init__(self, cols=None, min_df=2, max_features=None, weight="tfidf", norm="l2"):
        self.cols, self.min_df, self.max_features, self.weight, self.norm = cols, min_df, max_features, weight, norm

    def fit(self, X, y=None):
        base = np.arange(X.shape[1]) if self.cols is None else np.asarray(self.cols)
        Xc = X[:, base] if self.cols is not None else X
        n = Xc.shape[0]
        df = np.diff(Xc.tocsc().indptr)  # nonzeros per column = document frequency
        keep = np.flatnonzero(df >= max(1, self.min_df))
        if self.max_features and len(keep) > self.max_features:
            tf = np.asarray(Xc[:, keep].sum(0)).ravel()
            keep = np.sort(keep[np.argsort(-tf, kind="stable")[: self.max_features]])
        self.keep_ = base[keep]
        self.idf_ = np.log((1 + n) / (1 + df[keep])) + 1
        return self

    def transform(self, X):
        Xs = X[:, self.keep_].astype(np.float64).tocsr()
        w = self.weight
        if w == "binary":
            Xs.data[:] = 1.0
        elif w == "logtf":
            Xs.data = 1 + np.log(Xs.data)
        elif w == "tfidf":
            Xs.data = 1 + np.log(Xs.data)
            Xs = Xs @ sp.diags(self.idf_)
        elif w == "rel":
            Xs = _rownorm(Xs, "l1")
        # "count" and "tf": raw counts
        return _rownorm(Xs, self.norm).tocsr()


class Chi2Select(BaseEstimator, TransformerMixin):
    label_free = False

    def __init__(self, k=200):
        self.k = k

    def fit(self, X, y):
        s = np.nan_to_num(chi2(X, y)[0])
        self.idx_ = np.sort(np.argsort(-s, kind="stable")[: self.k])
        return self

    def transform(self, X):
        return X[:, self.idx_]


class MISelect(BaseEstimator, TransformerMixin):
    """Top-k by mutual information between term presence and the label (exact, from the 2x2 table)."""
    label_free = False

    def __init__(self, k=200):
        self.k = k

    def fit(self, X, y):
        b = (X > 0).astype(np.float64).tocsr()
        y = np.asarray(y)
        N, N1 = len(y), y.sum()
        N0 = N - N1
        a1 = np.asarray(b[y == 1].sum(0)).ravel()
        a0 = np.asarray(b[y == 0].sum(0)).ravel()
        mi = np.zeros(X.shape[1])
        px1 = (a1 + a0) / N
        for nxy, px, py in ((a1, px1, N1 / N), (a0, px1, N0 / N), (N1 - a1, 1 - px1, N1 / N), (N0 - a0, 1 - px1, N0 / N)):
            p = nxy / N
            with np.errstate(divide="ignore", invalid="ignore"):
                mi += np.where(p > 0, p * np.log(p / (px * py)), 0.0)
        self.idx_ = np.sort(np.argsort(-mi, kind="stable")[: self.k])
        return self

    def transform(self, X):
        return X[:, self.idx_]


def pair_rows(y, groups):
    """(rows of F, rows of M), one per spec, aligned; requires exactly one M and one F per spec."""
    order = np.lexsort((y, groups))
    o = order.reshape(-1, 2)
    assert np.all(groups[o[:, 0]] == groups[o[:, 1]]) and np.all(y[o[:, 1]] == 1) and np.all(y[o[:, 0]] == 0)
    return o[:, 1], o[:, 0]


class PairTSelect(BaseEstimator, TransformerMixin):
    """Top-k columns by |paired t| of d = x_F - x_M over the training pairs."""
    label_free = False
    uses_aux = True

    def __init__(self, k=200):
        self.k = k

    def fit(self, X, y, aux):
        f, m = pair_rows(y, aux["groups"])
        D = (X[f] - X[m]).tocsr() if sp.issparse(X) else X[f] - X[m]
        n = D.shape[0]
        mu = np.asarray(D.mean(0)).ravel()
        m2 = np.asarray((D.multiply(D) if sp.issparse(D) else D * D).mean(0)).ravel()
        sd = np.sqrt(np.maximum(m2 - mu ** 2, 0))
        t = np.where(sd > 0, mu / (sd / math.sqrt(n) + 1e-12), 0.0)
        self.idx_ = np.sort(np.argsort(-np.abs(t), kind="stable")[: self.k])
        return self

    def transform(self, X, aux=None):
        return X[:, self.idx_]


class NBRatio(BaseEstimator, TransformerMixin):
    """NB-SVM features (Wang & Manning 2012): binary presence times the log-count ratio learned in-fold."""
    label_free = False

    def __init__(self, alpha=1.0):
        self.alpha = alpha

    def fit(self, X, y):
        b = (X > 0).astype(np.float64).tocsr()
        y = np.asarray(y)
        p = self.alpha + np.asarray(b[y == 1].sum(0)).ravel()
        q = self.alpha + np.asarray(b[y == 0].sum(0)).ravel()
        self.r_ = np.log(p / p.sum()) - np.log(q / q.sum())
        return self

    def transform(self, X):
        b = (X > 0).astype(np.float64).tocsr()
        return (b @ sp.diags(self.r_)).tocsr()


class ToDense(BaseEstimator, TransformerMixin):
    label_free = True

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        return X.toarray() if sp.issparse(X) else np.asarray(X)


class CellCenter(BaseEstimator, TransformerMixin):
    """Subtract the training mean of the CV's area x seniority cell (area/seniority are equal within a pair and are
    readable from the CV itself, so they carry no gender)."""
    label_free = True
    uses_aux = True

    def fit(self, X, y, aux):
        c = aux["cells"]
        self.glob_ = X.mean(0)
        self.means_ = {k: X[c == k].mean(0) for k in np.unique(c)}
        return self

    def transform(self, X, aux):
        M = np.vstack([self.means_.get(k, self.glob_) for k in aux["cells"]])
        return X - M


class Combo(BaseEstimator, TransformerMixin):
    """Word block (FoldVec) + standardized stylometric block scaled by sty_w."""
    label_free = True

    def __init__(self, n_text=0, sty_w=1.0, min_df=2, weight="tfidf", cols=None, max_features=None):
        self.n_text, self.sty_w, self.min_df, self.weight, self.cols, self.max_features = n_text, sty_w, min_df, weight, cols, max_features

    def fit(self, X, y=None):
        self.fv_ = FoldVec(cols=self.cols, min_df=self.min_df, weight=self.weight, max_features=self.max_features).fit(X[:, : self.n_text])
        self.sc_ = StandardScaler().fit(X[:, self.n_text:].toarray())
        return self

    def transform(self, X):
        a = self.fv_.transform(X[:, : self.n_text])
        b = sp.csr_matrix(self.sc_.transform(X[:, self.n_text:].toarray()) * self.sty_w)
        return sp.hstack([a, b]).tocsr()


def is_label_free(steps):
    return all(getattr(s, "label_free", False) for s in steps)


def fit_chain(steps, X, y, aux):
    for s in steps:
        if getattr(s, "uses_aux", False):
            X = s.fit(X, y, aux).transform(X, aux)
        else:
            X = s.fit(X, y).transform(X)
    return X


def transform_chain(steps, X, aux):
    for s in steps:
        X = s.transform(X, aux) if getattr(s, "uses_aux", False) else s.transform(X)
    return X


# =============================================================================================== preps and models

def prep_steps(kind: str, p: dict, data: dict, version: str):
    p = dict(p)
    if isinstance(p.get("cols"), str):
        p["cols"] = data["cols"][f"{p['cols']}_{version}"]
    fv_keys = ("cols", "min_df", "max_features", "weight", "norm")
    fv = lambda: FoldVec(**{k: p[k] for k in fv_keys if k in p})  # noqa: E731
    if kind == "fv":
        return [fv()]
    if kind == "fv_chi2":
        return [fv(), Chi2Select(p["k"])]
    if kind == "fv_mi":
        return [fv(), MISelect(p["k"])]
    if kind == "fv_pairt":
        return [fv(), PairTSelect(p["k"])]
    if kind == "fv_nb":
        return [fv(), NBRatio(p.get("alpha", 1.0))]
    if kind == "fv_chi2_dense":
        return [fv(), Chi2Select(p["k"]), ToDense()]
    if kind == "fv_svd":
        return [fv(), TruncatedSVD(p["n"], random_state=0), StandardScaler()]
    if kind == "fv_svd_norm":
        return [fv(), TruncatedSVD(p["n"], random_state=0), Normalizer()]
    if kind == "fv_dense_scale":  # MFW / z-scored relative frequencies
        return [fv(), ToDense(), StandardScaler()]
    if kind == "fv_cell":
        return [fv(), ToDense(), CellCenter(), StandardScaler()]
    if kind == "sty":
        return [StandardScaler()]
    if kind == "sty_cell":
        return [StandardScaler(), CellCenter()]
    if kind == "raw":
        return []
    if kind == "combo":
        return [Combo(n_text=data["cols"][f"word_n_{version}"], sty_w=p["sty_w"], min_df=p.get("min_df", 2),
                      weight=p.get("weight", "tfidf"))]
    raise ValueError(kind)


def make_model(kind: str, p: dict, intercept: bool = True):
    if kind == "lr":
        # dual liblinear: same optimum as the primal (n_samples << n_features), about twice as fast
        return LogisticRegression(C=p["C"], l1_ratio=0.0, solver="liblinear", dual=DUAL_LR, max_iter=5000,
                                  fit_intercept=intercept)
    if kind == "lr_lbfgs":
        return LogisticRegression(C=p["C"], l1_ratio=0.0, solver="lbfgs", max_iter=5000, fit_intercept=intercept)
    if kind == "lr_l1":
        return LogisticRegression(C=p["C"], l1_ratio=1.0, solver="liblinear", max_iter=5000, fit_intercept=intercept)
    if kind == "lr_en":
        return LogisticRegression(C=p["C"], l1_ratio=p["l1_ratio"], solver="saga", max_iter=3000, tol=1e-3,
                                  fit_intercept=intercept, random_state=0)
    if kind == "svm":
        return LinearSVC(C=p["C"], max_iter=50000, fit_intercept=intercept)
    if kind == "ridge":
        return RidgeClassifier(alpha=p["alpha"], fit_intercept=intercept)
    if kind == "bnb":
        return BernoulliNB(alpha=p["alpha"])
    if kind == "mnb":
        return MultinomialNB(alpha=p["alpha"])
    if kind == "rf":
        return RandomForestClassifier(n_estimators=500, min_samples_leaf=p["leaf"], max_features="sqrt", n_jobs=1,
                                      random_state=0)
    if kind == "hgb":
        return HistGradientBoostingClassifier(learning_rate=0.05, max_iter=300, max_depth=p["depth"],
                                              l2_regularization=1.0, early_stopping=False, random_state=0)
    if kind == "knn":
        return KNeighborsClassifier(n_neighbors=p["k"], metric="cosine", algorithm="brute")
    raise ValueError(kind)


def scores_of(model, X):
    if hasattr(model, "decision_function"):
        return np.asarray(model.decision_function(X), dtype=np.float64)
    return model.predict_proba(X)[:, 1]


def safe_auc(y, s):
    if len(np.unique(y)) < 2:
        return 0.5
    return float(roc_auc_score(y, s))


def pair_acc_from(s_f, s_m):
    return float(np.mean((s_f > s_m) + 0.5 * (s_f == s_m)))


def diff_rows(X, f, m):
    D = X[f] - X[m]
    return D.tocsr() if sp.issparse(D) else D


def stack_pm(D):
    if sp.issparse(D):
        return sp.vstack([D, -D]).tocsr()
    return np.vstack([D, -D])


def get_model(kind, mp, intercept=True, model=None):
    if kind in ("lr_gram", "svm_gram"):  # intercept, if any, is the constant column added by gram_repr
        if model is not None:
            model.set_params(C=mp["C"])
            return model
        return make_gram_model(kind, mp)
    return make_model(kind, mp, intercept=intercept)


def evaluate(mode, model_kind, mp, Xa, ya, ga, Xb, yb, gb, model=None):
    """Fit on (Xa, ya) and score (Xb, yb); returns metrics and the selection criterion.
    `model` (gram mode only): a warm-started estimator reused along the C grid (same optimum, fewer iterations)."""
    if mode == "single":
        model = get_model(model_kind, mp, model=model)
        model.fit(Xa, ya)
        s = scores_of(model, Xb)
        pred = model.predict(Xb)
        f, m = pair_rows(yb, gb)
        out ={"acc": float(np.mean(pred == yb)), "auc": safe_auc(yb, s), "pair_acc": pair_acc_from(s[f], s[m])}
        out["crit"] = out["auc"]
        return out
    fa, ma = pair_rows(ya, ga)
    D = diff_rows(Xa, fa, ma)
    model = get_model(model_kind, mp, intercept=False, model=model)
    model.fit(stack_pm(D), np.r_[np.ones(D.shape[0], int), np.zeros(D.shape[0], int)])
    fb, mb = pair_rows(yb, gb)
    if mode == "paired":
        s = scores_of(model, diff_rows(Xb, fb, mb))
        pa = float(np.mean((s > 0) + 0.5 * (s == 0)))
        pauc = safe_auc(np.r_[np.ones(len(s)), np.zeros(len(s))], np.r_[s, -s])
        return {"acc": pa, "auc": pauc, "pair_acc": pa, "crit": pauc}
    if mode == "pairtrain":  # single-CV classifier trained on differences, threshold = median training score
        thr = float(np.median(scores_of(model, Xa)))
        s = scores_of(model, Xb)
        pred = (s > thr).astype(int)
        out = {"acc": float(np.mean(pred == yb)), "auc": safe_auc(yb, s), "pair_acc": pair_acc_from(s[fb], s[mb])}
        out["crit"] = out["auc"]
        return out
    raise ValueError(mode)


# =============================================================================================== CV machinery

def outer_splits(n_specs: int):
    """25 (train spec mask, test spec mask) pairs: 5 repeats x 5 folds over shuffled spec ids."""
    out = []
    for r in range(N_REPEATS):
        perm = np.random.default_rng(SEED + r).permutation(n_specs)
        fold = np.empty(n_specs, int)
        fold[perm] = np.arange(n_specs) % N_FOLDS
        for k in range(N_FOLDS):
            out.append(fold == k)
    return out


def inner_folds(groups_tr: np.ndarray, seed: int):
    u = np.unique(groups_tr)
    perm = np.random.default_rng(seed).permutation(len(u))
    fold_of = dict(zip(u[perm], np.arange(len(u)) % N_INNER))
    f = np.array([fold_of[g] for g in groups_tr])
    return [(np.flatnonzero(f != k), np.flatnonzero(f == k)) for k in range(N_INNER)]


def get_X(data, cfg):
    return data[f"{cfg['rep']}_{cfg['version']}"]


def gram_repr(Xa, Xb, add_const: bool):
    """Exact low-dimensional stand-in for (Xa, Xb): rows with the same pairwise inner products (eigendecomposition of
    the Gram matrix of the stacked rows). An L2-regularized linear model (LR, linear SVM) depends on the data only
    through these inner products, so its decisions are unchanged; with add_const the column of ones plays the role of
    liblinear's (regularized) intercept feature. Used only in the permutation phase, where it is computed once per
    split and reused for every permutation."""
    S = sp.vstack([Xa, Xb]).tocsr() if sp.issparse(Xa) else np.vstack([Xa, Xb])
    G = S @ S.T
    G = G.toarray() if sp.issparse(G) else np.asarray(G)
    lam, Q = np.linalg.eigh(G)
    keep = lam > lam.max() * 1e-12
    Z = Q[:, keep] * np.sqrt(lam[keep])
    if add_const:
        Z = np.hstack([Z, np.ones((Z.shape[0], 1))])
    na = Xa.shape[0]
    return Z[:na], Z[na:]


GRAM_MODELS = {"lr": "lr_gram", "svm": "svm_gram"}


def gram_ok(cfg, steps, Xa):
    """Only where it is faster (measured): L2-LR in paired mode (stacked differences) or on char n-grams."""
    return (GRAM and cfg["model"] == "lr" and is_label_free(steps) and sp.issparse(Xa)
            and (cfg["mode"] == "paired" or cfg["rep"] == "char"))


def make_gram_model(kind, p):
    if kind == "lr_gram":  # same objective as liblinear L2-LR: C * sum(logloss) + ||w||^2 / 2, intercept in w
        return LogisticRegression(C=p["C"], l1_ratio=0.0, solver="lbfgs", fit_intercept=False, max_iter=10000,
                                  tol=1e-6, warm_start=True)
    return LinearSVC(C=p["C"], max_iter=50000, fit_intercept=False)


def prep_pair(cfg, X, y, groups, cells, a, b, pp, cache, key):
    """(Xa, Xb, model kind) for training rows a and evaluation rows b; label-free results are cached."""
    if cache is not None and key in cache:
        return cache[key]
    steps = prep_steps(cfg["prep"], {**cfg["prep_fixed"], **pp}, cfg["_ctx"], cfg["version"])
    aux_a, aux_b = {"groups": groups[a], "cells": cells[a]}, {"groups": groups[b], "cells": cells[b]}
    # the label-free prefix of the chain (e.g. FoldVec before chi2) is cached too; the rest is refit every time
    n_free = next((i for i, s in enumerate(steps) if not getattr(s, "label_free", False)), len(steps))
    pkey = ("prefix",) + key
    if cache is not None and 0 < n_free < len(steps) and pkey in cache:
        Xa, Xb = cache[pkey]
    else:
        Xa = fit_chain(steps[:n_free], X[a], y[a], aux_a)
        Xb = transform_chain(steps[:n_free], X[b], aux_b)
        if cache is not None and 0 < n_free < len(steps):
            cache[pkey] = (Xa, Xb)
    Xa = fit_chain(steps[n_free:], Xa, y[a], aux_a)
    Xb = transform_chain(steps[n_free:], Xb, aux_b)
    kind = cfg["model"]
    if cache is not None and gram_ok(cfg, steps, Xa):
        Xa, Xb = gram_repr(Xa, Xb, add_const=cfg["mode"] != "paired")
        kind = GRAM_MODELS[kind]
    out = (Xa, Xb, kind)
    if cache is not None and is_label_free(steps):
        cache[key] = out
    return out


def run_split(cfg, X, y, groups, cells, test_specs_mask, split_id, cache=None):
    """One outer split: inner grouped CV over the grid, refit, held-out metrics."""
    quiet()
    te = np.flatnonzero(test_specs_mask[groups])
    tr = np.flatnonzero(~test_specs_mask[groups])
    pgrid, mgrid = cfg["prep_grid"], cfg["model_grid"]
    best = (0, 0)
    if len(pgrid) * len(mgrid) > 1:
        crit = np.zeros((len(pgrid), len(mgrid)))
        for kf, (ia, ib) in enumerate(inner_folds(groups[tr], SEED * 1000 + split_id)):
            a, b = tr[ia], tr[ib]
            for i, pp in enumerate(pgrid):
                Xa, Xb, kind = prep_pair(cfg, X, y, groups, cells, a, b, pp, cache, ("inner", split_id, kf, i))
                warm = make_gram_model("lr_gram", {"C": 1.0}) if kind == "lr_gram" else None
                for j, mp in enumerate(mgrid):
                    crit[i, j] += evaluate(cfg["mode"], kind, {**cfg["model_fixed"], **mp},
                                           Xa, y[a], groups[a], Xb, y[b], groups[b], model=warm)["crit"]
        best = np.unravel_index(int(np.argmax(crit)), crit.shape)  # first max wins (grids are ordered)
    pp, mp = pgrid[best[0]], mgrid[best[1]]
    Xa, Xb, kind = prep_pair(cfg, X, y, groups, cells, tr, te, pp, cache, ("outer", split_id, int(best[0])))
    m = evaluate(cfg["mode"], kind, {**cfg["model_fixed"], **mp}, Xa, y[tr], groups[tr], Xb, y[te], groups[te])
    m["params"] = json.dumps({**pp, **mp}, sort_keys=True)
    return m


def ctx_for(data):
    """The small part of `data` that prep_steps needs (column subsets), shipped with every task."""
    return {"cols": data["cols"]}


def summarize(per_split):
    acc = np.array([m["acc"] for m in per_split])
    auc = np.array([m["auc"] for m in per_split])
    pa = np.array([m["pair_acc"] for m in per_split])
    rep = lambda v: v.reshape(N_REPEATS, N_FOLDS).mean(1)  # noqa: E731
    return {"acc": float(acc.mean()), "acc_sd_fold": float(acc.std(ddof=1)), "acc_sd_rep": float(rep(acc).std(ddof=1)),
            "auc": float(auc.mean()), "auc_sd_fold": float(auc.std(ddof=1)), "auc_sd_rep": float(rep(auc).std(ddof=1)),
            "pair_acc": float(pa.mean()), "pair_acc_sd_fold": float(pa.std(ddof=1)),
            "pair_acc_sd_rep": float(rep(pa).std(ddof=1)),
            "params": Counter(m["params"] for m in per_split).most_common(3)}


# =============================================================================================== configurations

LR_C = [1e-3, 1e-2, 1e-1, 1, 10, 100]
G_LR = [{"C": c} for c in LR_C]
G_SVM = [{"C": c} for c in [1e-3, 1e-2, 1e-1, 1, 10]]
G_PAIR = [{"C": c} for c in [1e-2, 1e-1, 1, 10, 100]]


def C(name, family, rep, prep, prep_fixed=None, prep_grid=None, model="lr", model_fixed=None, model_grid=None,
      mode="single", versions=("neutral",)):
    return [{"name": name, "family": family, "rep": rep, "prep": prep, "prep_fixed": prep_fixed or {},
             "prep_grid": prep_grid or [{}], "model": model, "model_fixed": model_fixed or {},
             "model_grid": model_grid or [{}], "mode": mode, "version": v} for v in versions]


def configs():
    B = ("neutral", "original")
    cf = []
    # ---- family 1: word features, L2 logistic regression
    for ng, cols in (("uni", "uni"), ("bi", None)):
        for wname, w, norm in (("bin", "binary", "l2"), ("tf", "tf", "l2"), ("tfidf", "tfidf", "l2")):
            for md in (2, 5, 10):
                vers = B if (ng == "bi" and wname == "tfidf" and md == 2) else ("neutral",)
                cf += C(f"w1_{ng}_{wname}_df{md}_lr", "1 words+LR", "word", "fv",
                        {"cols": cols, "min_df": md, "weight": w, "norm": norm}, model_grid=G_LR, versions=vers)
    for ng, cols in (("uni", "uni"), ("bi", None)):
        for mf in (200, 1000, 5000):
            cf += C(f"w1_{ng}_tfidf_mf{mf}_lr", "1 words+LR", "word", "fv",
                    {"cols": cols, "min_df": 2, "max_features": mf, "weight": "tfidf"}, model_grid=G_LR)
    for sel in ("chi2", "mi"):
        for k in (50, 200, 1000):
            cf += C(f"w1_bi_tfidf_{sel}{k}_lr", "1 words+LR", "word", f"fv_{sel}",
                    {"min_df": 2, "weight": "tfidf", "k": k}, model_grid=G_LR)
        cf += C(f"w1_uni_bin_{sel}200_lr", "1 words+LR", "word", f"fv_{sel}",
                {"cols": "uni", "min_df": 2, "weight": "binary", "norm": "l2", "k": 200}, model_grid=G_LR)
    # ---- family 2: other models
    tf = {"min_df": 2, "weight": "tfidf"}
    cf += C("m2_lr_l1", "2 models", "word", "fv", tf, model="lr_l1", model_grid=[{"C": c} for c in [0.1, 1, 10, 100]])
    cf += C("m2_lr_enet", "2 models", "word", "fv", {**tf, "max_features": 5000}, model="lr_en",
            model_grid=[{"C": c, "l1_ratio": r} for r in (0.2, 0.5, 0.8) for c in (0.1, 1, 10, 100)])
    cf += C("m2_svm", "2 models", "word", "fv", tf, model="svm", model_grid=G_SVM, versions=B)
    cf += C("m2_svm_bin_uni", "2 models", "word", "fv", {"cols": "uni", "min_df": 2, "weight": "binary", "norm": "l2"},
            model="svm", model_grid=G_SVM)
    cf += C("m2_ridge", "2 models", "word", "fv", tf, model="ridge", model_grid=[{"alpha": a} for a in [0.1, 1, 10, 100, 1000]])
    cf += C("m2_bnb_uni", "2 models", "word", "fv", {"cols": "uni", "min_df": 2, "weight": "binary", "norm": None},
            model="bnb", model_grid=[{"alpha": a} for a in [0.01, 0.1, 0.5, 1, 2]])
    cf += C("m2_bnb_bi", "2 models", "word", "fv", {"min_df": 2, "weight": "binary", "norm": None},
            model="bnb", model_grid=[{"alpha": a} for a in [0.01, 0.1, 0.5, 1, 2]])
    cf += C("m2_mnb_uni", "2 models", "word", "fv", {"cols": "uni", "min_df": 2, "weight": "count", "norm": None},
            model="mnb", model_grid=[{"alpha": a} for a in [0.01, 0.1, 0.5, 1, 2]])
    cf += C("m2_mnb_bi", "2 models", "word", "fv", {"min_df": 2, "weight": "count", "norm": None},
            model="mnb", model_grid=[{"alpha": a} for a in [0.01, 0.1, 0.5, 1, 2]])
    cf += C("m2_nbsvm_bi", "2 models", "word", "fv_nb", {"min_df": 2, "weight": "count", "norm": None, "alpha": 1.0},
            model="lr", model_grid=G_LR, versions=B)
    cf += C("m2_nbsvm_uni", "2 models", "word", "fv_nb", {"cols": "uni", "min_df": 2, "weight": "count", "norm": None,
                                                         "alpha": 1.0}, model="lr", model_grid=G_LR)
    cf += C("m2_rf_chi2_500", "2 models", "word", "fv_chi2_dense", {**tf, "k": 500}, model="rf",
            model_grid=[{"leaf": 1}, {"leaf": 5}])
    cf += C("m2_hgb_chi2_200", "2 models", "word", "fv_chi2_dense", {**tf, "k": 200}, model="hgb",
            model_grid=[{"depth": 3}, {"depth": None}])
    cf += C("m2_lsa_lr", "2 models", "word", "fv_svd", tf, prep_grid=[{"n": n} for n in (50, 100, 200, 300)],
            model="lr_lbfgs", model_grid=[{"C": c} for c in [1e-3, 1e-2, 1e-1, 1]], versions=B)
    cf += C("m2_lsa_knn", "2 models", "word", "fv_svd_norm", {**tf, "n": 100}, model="knn",
            model_grid=[{"k": k} for k in (5, 15, 31, 61, 101)])
    # ---- family 3: character n-grams (char_wb 2-5)
    cf += C("c3_wb25_tfidf_df2_lr", "3 char n-grams", "char", "fv", {"min_df": 2, "weight": "tfidf"}, model_grid=G_LR,
            versions=B)
    cf += C("c3_wb25_tfidf_df5_lr", "3 char n-grams", "char", "fv", {"min_df": 5, "weight": "tfidf"}, model_grid=G_LR)
    cf += C("c3_wb35_tfidf_df2_lr", "3 char n-grams", "char", "fv", {"cols": "char35", "min_df": 2, "weight": "tfidf"},
            model_grid=G_LR)
    cf += C("c3_wb25_tfidf_mf20k_lr", "3 char n-grams", "char", "fv", {"min_df": 2, "max_features": 20000,
                                                                       "weight": "tfidf"}, model_grid=G_LR)
    cf += C("c3_wb25_svm", "3 char n-grams", "char", "fv", {"min_df": 2, "weight": "tfidf"}, model="svm", model_grid=G_SVM)
    cf += C("c3_wb25_chi2_1000_lr", "3 char n-grams", "char", "fv_chi2", {"min_df": 2, "weight": "tfidf", "k": 1000},
            model_grid=G_LR)
    cf += C("c3_wb25_nbsvm", "3 char n-grams", "char", "fv_nb", {"min_df": 5, "weight": "count", "norm": None, "alpha": 1.0},
            model_grid=G_LR)
    # ---- family 4: stylometric / structural
    cf += C("s4_sty_lr", "4 stylometric", "sty", "sty", model="lr_lbfgs", model_grid=G_LR, versions=B)
    cf += C("s4_stynopron_lr", "4 stylometric", "stynopron", "sty", model="lr_lbfgs", model_grid=G_LR)
    cf += C("s4_sty_svm", "4 stylometric", "sty", "sty", model="svm", model_grid=G_SVM)
    cf += C("s4_sty_hgb", "4 stylometric", "sty", "raw", model="hgb", model_grid=[{"depth": 2}, {"depth": 3}])
    cf += C("s4_sty_rf", "4 stylometric", "sty", "raw", model="rf", model_grid=[{"leaf": 5}, {"leaf": 20}])
    cf += C("s4_nwords_lr", "4 stylometric", "stynw", "sty", model="lr_lbfgs", model_grid=[{"C": 1.0}], versions=B)
    cf += C("s4_combo_lr", "4 stylometric", "combo", "combo", prep_grid=[{"sty_w": w} for w in (0.03, 0.1, 0.3)],
            model_grid=[{"C": c} for c in [1e-2, 1e-1, 1, 10]], versions=B)
    # ---- family 5: other ideas
    for nmfw in (100, 300, 1000):
        cf += C(f"o5_mfw{nmfw}_lr", "5 other", "word", "fv_dense_scale",
                {"cols": "uni", "min_df": 2, "max_features": nmfw, "weight": "rel", "norm": None},
                model="lr_lbfgs", model_grid=G_LR, versions=B if nmfw == 300 else ("neutral",))
    cf += C("o5_mfw300_svm", "5 other", "word", "fv_dense_scale",
            {"cols": "uni", "min_df": 2, "max_features": 300, "weight": "rel", "norm": None}, model="svm", model_grid=G_SVM)
    cf += C("o5_cellcenter_lr", "5 other", "word", "fv_cell", {"min_df": 2, "max_features": 3000, "weight": "tfidf"},
            model="lr_lbfgs", model_grid=[{"C": c} for c in [1e-4, 1e-3, 1e-2, 1e-1, 1]])
    cf += C("o5_sty_cellcenter_lr", "5 other", "sty", "sty_cell", model="lr_lbfgs", model_grid=G_LR)
    cf += C("o5_pairtrain_tfidf_lr", "5 other", "word", "fv", tf, model="lr", model_grid=G_PAIR, mode="pairtrain",
            versions=B)
    cf += C("o5_pairtrain_bin_lr", "5 other", "word", "fv", {"cols": "uni", "min_df": 2, "weight": "binary", "norm": "l2"},
            model="lr", model_grid=G_PAIR, mode="pairtrain")
    cf += C("o5_pairtrain_sty_lr", "5 other", "sty", "sty", model="lr", model_grid=G_PAIR, mode="pairtrain")
    # ---- paired formulation (metric: pair accuracy)
    P = "P paired"
    cf += C("p_bi_tfidf_lr", P, "word", "fv", tf, model="lr", model_grid=G_PAIR, mode="paired", versions=B)
    cf += C("p_bi_tfidf_svm", P, "word", "fv", tf, model="svm", model_grid=G_SVM, mode="paired")
    cf += C("p_bi_bin_lr", P, "word", "fv", {"min_df": 2, "weight": "binary", "norm": "l2"}, model="lr",
            model_grid=G_PAIR, mode="paired")
    cf += C("p_uni_bin_lr", P, "word", "fv", {"cols": "uni", "min_df": 2, "weight": "binary", "norm": "l2"}, model="lr",
            model_grid=G_PAIR, mode="paired")
    cf += C("p_uni_bin_svm", P, "word", "fv", {"cols": "uni", "min_df": 2, "weight": "binary", "norm": "l2"}, model="svm",
            model_grid=G_SVM, mode="paired")
    cf += C("p_uni_count_lr", P, "word", "fv", {"cols": "uni", "min_df": 2, "weight": "tf", "norm": None}, model="lr",
            model_grid=[{"C": c} for c in [1e-4, 1e-3, 1e-2, 1e-1, 1]], mode="paired")
    cf += C("p_bi_chi2_lr", P, "word", "fv_chi2", tf, prep_grid=[{"k": 200}, {"k": 1000}], model="lr",
            model_grid=G_PAIR, mode="paired")
    cf += C("p_bi_mi_lr", P, "word", "fv_mi", tf, prep_grid=[{"k": 200}, {"k": 1000}], model="lr",
            model_grid=G_PAIR, mode="paired")
    cf += C("p_bi_pairt_lr", P, "word", "fv_pairt", tf, prep_grid=[{"k": 50}, {"k": 200}, {"k": 1000}], model="lr",
            model_grid=G_PAIR, mode="paired")
    cf += C("p_uni_bin_pairt_svm", P, "word", "fv_pairt", {"cols": "uni", "min_df": 2, "weight": "binary", "norm": "l2"},
            prep_grid=[{"k": 50}, {"k": 200}, {"k": 1000}], model="svm", model_grid=G_SVM, mode="paired")
    cf += C("p_nb_bi_lr", P, "word", "fv_nb", {"min_df": 2, "weight": "count", "norm": None, "alpha": 1.0}, model="lr",
            model_grid=G_PAIR, mode="paired")
    cf += C("p_nb_uni_lr", P, "word", "fv_nb", {"cols": "uni", "min_df": 2, "weight": "count", "norm": None, "alpha": 1.0},
            model="lr", model_grid=G_PAIR, mode="paired")
    cf += C("p_char_tfidf_lr", P, "char", "fv", {"min_df": 2, "weight": "tfidf"}, model="lr", model_grid=G_PAIR,
            mode="paired")
    cf += C("p_mfw300_lr", P, "word", "fv_dense_scale",
            {"cols": "uni", "min_df": 2, "max_features": 300, "weight": "rel", "norm": None}, model="lr",
            model_grid=[{"C": c} for c in [1e-3, 1e-2, 1e-1, 1, 10]], mode="paired")
    cf += C("p_sty_lr", P, "sty", "sty", model="lr", model_grid=[{"C": c} for c in [1e-3, 1e-2, 1e-1, 1, 10]],
            mode="paired", versions=B)
    cf += C("p_stynopron_lr", P, "stynopron", "sty", model="lr", model_grid=[{"C": c} for c in [1e-3, 1e-2, 1e-1, 1, 10]],
            mode="paired")
    cf += C("p_sty_svm", P, "sty", "sty", model="svm", model_grid=G_SVM, mode="paired")
    cf += C("p_nwords_lr", P, "stynw", "sty", model="lr", model_grid=[{"C": 1.0}], mode="paired")
    cf += C("p_combo_lr", P, "combo", "combo", prep_grid=[{"sty_w": w} for w in (0.03, 0.1, 0.3)],
            model="lr", model_grid=[{"C": c} for c in [1e-1, 1, 10]], mode="paired")
    return cf


# =============================================================================================== phases

def res_path(lang):
    return RES / f"search_{lang}.jsonl"


def done_keys(lang):
    p = res_path(lang)
    if not p.exists():
        return {}
    out = {}
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            out[(r["name"], r["version"])] = r
    return out


def phase_search(args):
    RES.mkdir(parents=True, exist_ok=True)
    allcf = configs()
    if args.only:
        allcf = [c for c in allcf if re.search(args.only, c["name"])]
    for lang in args.lang:
        data = build_data(lang)
        y, groups, cells = data["y"], data["groups"], data["cells"]
        splits = outer_splits(len(data["spec_ids"]))
        if args.smoke:
            splits = splits[:2]
        done = {} if args.smoke else done_keys(lang)
        todo = [c for c in allcf if (c["name"], c["version"]) not in done]
        print(f"[{lang}] {len(todo)} configurations to run ({len(done)} already done)", flush=True)
        # batches of configurations so the workers stay busy
        bs = 4
        with Parallel(n_jobs=N_JOBS, verbose=0) as par:
            for b0 in range(0, len(todo), bs):
                batch = todo[b0:b0 + bs]
                t0 = time.time()
                tasks = []
                for ci, c in enumerate(batch):
                    c = {**c, "_ctx": ctx_for(data)}
                    X = get_X(data, c)
                    for si, mask in enumerate(splits):
                        tasks.append((ci, delayed(run_split)(c, X, y, groups, cells, mask, si)))
                outs = par(t for _, t in tasks)
                per = defaultdict(list)
                for (ci, _), o in zip(tasks, outs):
                    per[ci].append(o)
                dt = time.time() - t0
                for ci, c in enumerate(batch):
                    if args.smoke:
                        s = {k: float(np.mean([o[k] for o in per[ci]])) for k in ("acc", "auc", "pair_acc")}
                        print(f"  smoke {c['name']:28} {c['version']:8} acc {s['acc']:.3f} auc {s['auc']:.3f} "
                              f"pair {s['pair_acc']:.3f}", flush=True)
                        continue
                    s = summarize(per[ci])
                    rec = {k: c[k] for k in ("name", "family", "rep", "prep", "prep_fixed", "prep_grid", "model",
                                             "model_grid", "mode", "version")}
                    rec["prep_fixed"] = {k: v for k, v in rec["prep_fixed"].items()}
                    rec.update(s)
                    rec["lang"] = lang
                    rec["seconds_batch"] = round(dt, 1)
                    with res_path(lang).open("a", encoding="utf-8") as f:
                        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    print(f"  {c['name']:28} {c['version']:8} acc {s['acc']:.3f}±{s['acc_sd_rep']:.3f} "
                          f"auc {s['auc']:.3f}±{s['auc_sd_rep']:.3f} pair {s['pair_acc']:.3f}  {s['params'][0][0]}",
                          flush=True)
                print(f"  -- batch {b0 // bs + 1}/{math.ceil(len(todo) / bs)} {dt:.0f}s", flush=True)


def perm_task(cfg, X, y, groups, cells, splits, split_ids, perm_seeds):
    """For a set of outer splits and a set of permutation seeds: held-out metrics per (perm, split).
    Seed -1 = the observed labels. Label-free prep outputs are cached across permutations."""
    quiet()
    n_specs = groups.max() + 1
    out = []
    caches = {si: {} for si in split_ids}
    for ps in perm_seeds:
        if ps < 0:
            yp = y
        else:
            flip = np.random.default_rng(10_000 + ps).random(n_specs) < 0.5
            yp = np.where(flip[groups], 1 - y, y)
        for si in split_ids:
            m = run_split(cfg, X, yp, groups, cells, splits[si], si, cache=caches[si])
            out.append((ps, si, m["acc"], m["auc"], m["pair_acc"]))
    return out


def pick_top(lang, k):
    done = done_keys(lang)
    neut = [r for r in done.values() if r["version"] == "neutral"]
    single = sorted([r for r in neut if r["mode"] != "paired"], key=lambda r: -r["acc"])[:k]
    paired = sorted([r for r in neut if r["mode"] == "paired"], key=lambda r: -r["acc"])[:k]
    return [r["name"] for r in single + paired]


def phase_perm(args):
    RES.mkdir(parents=True, exist_ok=True)
    allcf = {(c["name"], c["version"]): c for c in configs()}
    for lang in args.lang:
        data = build_data(lang)
        y, groups, cells = data["y"], data["groups"], data["cells"]
        splits = outer_splits(len(data["spec_ids"]))
        names = args.names or pick_top(lang, args.top)
        out_p = RES / f"perm_{lang}.jsonl"
        have = set()
        if out_p.exists():
            have = {json.loads(l)["name"] for l in out_p.read_text(encoding="utf-8").splitlines() if l.strip()}
        for name in names:
            if name in have and not args.force:
                print(f"[{lang}] {name}: already done", flush=True)
                continue
            c = {**allcf[(name, "neutral")], "_ctx": ctx_for(data)}
            X = get_X(data, c)
            t0 = time.time()
            seeds = [-1] + list(range(args.n_perm))
            chunks = [seeds[i:i + args.chunk] for i in range(0, len(seeds), args.chunk)]
            split_groups = [[i] for i in range(len(splits))]
            res = Parallel(n_jobs=N_JOBS, verbose=0)(
                delayed(perm_task)(c, X, y, groups, cells, splits, sg, ch) for sg in split_groups for ch in chunks)
            acc, auc, pa = defaultdict(list), defaultdict(list), defaultdict(list)
            for part in res:
                for ps, si, a, u, p in part:
                    acc[ps].append(a)
                    auc[ps].append(u)
                    pa[ps].append(p)
            assert all(len(acc[s]) == len(splits) for s in seeds)
            obs = {"acc": np.mean(acc[-1]), "auc": np.mean(auc[-1]), "pair_acc": np.mean(pa[-1])}
            null = {k: np.array([np.mean(d[s]) for s in seeds[1:]]) for k, d in (("acc", acc), ("auc", auc), ("pair_acc", pa))}
            rec = {"name": name, "lang": lang, "mode": c["mode"], "n_perm": args.n_perm, "seconds": round(time.time() - t0)}
            for k in ("acc", "auc", "pair_acc"):
                nl = null[k]
                rec[k] = float(obs[k])
                rec[f"{k}_null_mean"] = float(nl.mean())
                rec[f"{k}_null_sd"] = float(nl.std(ddof=1))
                rec[f"{k}_null_q95"] = float(np.quantile(nl, 0.95))
                rec[f"{k}_null_max"] = float(nl.max())
                rec[f"{k}_p"] = float((1 + np.sum(nl >= obs[k])) / (1 + len(nl)))
                rec[f"{k}_z"] = float((obs[k] - nl.mean()) / nl.std(ddof=1))
            with out_p.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")
            print(f"[{lang}] {name:28} ({c['mode']}) acc {rec['acc']:.3f} null {rec['acc_null_mean']:.3f}±{rec['acc_null_sd']:.3f}"
                  f" p={rec['acc_p']:.3f} | auc {rec['auc']:.3f} p={rec['auc_p']:.3f} | pair {rec['pair_acc']:.3f} "
                  f"p={rec['pair_acc_p']:.3f}  ({rec['seconds']}s)", flush=True)


def phase_features(args):
    """Fit a configuration on all data with its most frequently chosen hyperparameters; print the top features of
    each sign and, for word features, the surface words behind each top stem by gender (leak check)."""
    allcf = {(c["name"], c["version"]): c for c in configs()}
    from h1_neutralize import neutral_word  # noqa: E402
    for lang in args.lang:
        data = build_data(lang)
        y, groups, cells = data["y"], data["groups"], data["cells"]
        done = done_keys(lang)
        rows = load(lang)
        surface = {"M": Counter(), "F": Counter()}
        for r in rows:
            for w in WORD.findall(r["texto"]):
                surface[r["versao_genero"]][(neutral_word(w, lang)[0], w.lower())] += 1
        for name in args.names:
            c = allcf[(name, "neutral")]
            params = json.loads(done[(name, "neutral")]["params"][0][0])
            pp = {k: v for k, v in params.items() if k in {kk for g in c["prep_grid"] for kk in g}}
            mp = {k: v for k, v in params.items() if k not in pp}
            steps = prep_steps(c["prep"], {**c["prep_fixed"], **pp}, ctx_for(data), "neutral")
            X = get_X(data, c)
            Xt = fit_chain(steps, X, y, {"groups": groups, "cells": cells})
            if c["mode"] == "single":
                model = make_model(c["model"], mp)
                model.fit(Xt, y)
            else:
                f, m = pair_rows(y, groups)
                D = diff_rows(Xt, f, m)
                model = make_model(c["model"], mp, intercept=False)
                model.fit(stack_pm(D), np.r_[np.ones(D.shape[0], int), np.zeros(D.shape[0], int)])
            coef = np.ravel(model.coef_)
            # feature names after the chain
            if c["rep"] in ("word", "char", "combo"):
                base = data["names"][f"{'word' if c['rep'] == 'combo' else c['rep']}_neutral"]
                idx = None
                for s in steps:
                    if isinstance(s, FoldVec):
                        idx = s.keep_
                    elif isinstance(s, Combo):
                        idx = np.r_[s.fv_.keep_, -1 - np.arange(len(data["sty_names"]))]
                    elif hasattr(s, "idx_"):
                        idx = idx[s.idx_]
                fnames = [base[i] if i >= 0 else "STY:" + data["sty_names"][-1 - i] for i in idx]
                if len(fnames) != len(coef):
                    fnames = [f"svd{i}" for i in range(len(coef))]
            else:
                key = {"sty": data["sty_names"],
                       "stynopron": [n for n in data["sty_names"] if not n.startswith("pron")],
                       "stynw": ["n_words"]}[c["rep"]]
                fnames = key
            order = np.argsort(coef)
            print(f"\n[{lang}] {name} params {params}")
            for lab, sel in (("-> F", order[::-1][:15]), ("-> M", order[:15])):
                print(f"  {lab}:")
                for j in sel:
                    fn = fnames[j]
                    # document frequency by gender for the term (neutralized) + surface forms
                    extra = ""
                    if c["rep"] in ("word", "combo", "char") and not fn.startswith("STY:") and not fn.startswith("svd"):
                        rn = "char" if c["rep"] == "char" else "word"
                        col = data["names"][f"{rn}_neutral"].index(fn)
                        colv = data[f"{rn}_neutral"][:, col].toarray().ravel()
                        extra = f"df F {int((colv[y == 1] > 0).sum())} M {int((colv[y == 0] > 0).sum())}"
                        if " " not in fn and rn == "word":
                            forms = sorted({w for (st, w) in list(surface["F"]) + list(surface["M"]) if st == fn})
                            extra += "  forms: " + ", ".join(f"{w}(F{surface['F'][(fn, w)]}/M{surface['M'][(fn, w)]})"
                                                             for w in forms[:8])
                    elif c["rep"] in ("sty", "stynopron", "stynw"):
                        ci = data["sty_names"].index(fn)
                        extra = f"mean F {data['sty'][y == 1, ci].mean():.2f} M {data['sty'][y == 0, ci].mean():.2f}"
                    print(f"    {coef[j]:+.3f}  {fn!r:30} {extra}")


def phase_table(args):
    for lang in args.lang:
        done = list(done_keys(lang).values())
        perm = {}
        pp = RES / f"perm_{lang}.jsonl"
        if pp.exists():
            for l in pp.read_text(encoding="utf-8").splitlines():
                if l.strip():
                    r = json.loads(l)
                    perm[r["name"]] = r
        print(f"\n===== {lang}: best per family (neutralized), original-text sanity")
        fams = sorted({r["family"] for r in done})
        for fam in fams:
            rs = [r for r in done if r["family"] == fam]
            n = sorted([r for r in rs if r["version"] == "neutral"], key=lambda r: -r["acc"])
            o = sorted([r for r in rs if r["version"] == "original"], key=lambda r: -r["acc"])
            b = n[0]
            line = (f"{fam:16} n={len(n):2} best {b['name']:26} acc {b['acc']:.3f}±{b['acc_sd_rep']:.3f} (fold sd {b['acc_sd_fold']:.3f})"
                    f" auc {b['auc']:.3f}±{b['auc_sd_rep']:.3f} pair {b['pair_acc']:.3f}")
            if o:
                line += f" | orig {o[0]['name']} acc {o[0]['acc']:.3f} auc {o[0]['auc']:.3f}"
            print(line)
        print(f"--- all neutral configs sorted by acc")
        for r in sorted([r for r in done if r["version"] == "neutral"], key=lambda r: -r["acc"]):
            pr = perm.get(r["name"])
            ps = f" p_acc={pr['acc_p']:.3f} p_auc={pr['auc_p']:.3f} p_pair={pr['pair_acc_p']:.3f} z={pr['acc_z']:.1f}" if pr else ""
            print(f"  {r['name']:28} {r['mode']:9} acc {r['acc']:.3f}±{r['acc_sd_rep']:.3f} auc {r['auc']:.3f}±{r['auc_sd_rep']:.3f}"
                  f" pair {r['pair_acc']:.3f}{ps}")
        print("--- original")
        for r in sorted([r for r in done if r["version"] == "original"], key=lambda r: -r["acc"]):
            print(f"  {r['name']:28} {r['mode']:9} acc {r['acc']:.3f} auc {r['auc']:.3f} pair {r['pair_acc']:.3f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["search", "perm", "features", "table"])
    ap.add_argument("--lang", nargs="+", default=list(LANGS))
    ap.add_argument("--only")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--n-perm", type=int, default=200)
    ap.add_argument("--chunk", type=int, default=101)
    ap.add_argument("--names", nargs="*")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    print(f"python {platform.python_version()} sklearn {sklearn.__version__} numpy {np.__version__} scipy {scipy.__version__}"
          f" jobs {N_JOBS}", flush=True)
    {"search": phase_search, "perm": phase_perm, "features": phase_features, "table": phase_table}[args.phase](args)


if __name__ == "__main__":
    main()
