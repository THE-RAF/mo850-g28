"""H1, pipeline A, exploratory: group the CVs without any label and see what the groups capture.

    python src/h1_cluster.py

Per language, on the text without gender words (src/h1_neutralize.py): TF-IDF (src/h1_vectorize.py), reduced to
30 dimensions (LSA), then mean shift, which picks the number of groups by itself. For each group: size, the
area x seniority mix, the words that set it apart (from the original text, so they are readable) and the share
of F CVs with a 95% interval. A 2D t-SNE map places every CV for the dashboard.
Writes data/processed/h1/agrupamento.json.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from scipy import stats
from sklearn.cluster import MeanShift, estimate_bandwidth
from sklearn.decomposition import TruncatedSVD
from sklearn.manifold import TSNE
from sklearn.metrics import adjusted_rand_score
from sklearn.preprocessing import Normalizer

sys.path.insert(0, str(Path(__file__).resolve().parent))
from h1_neutralize import neutralize  # noqa: E402
from h1_split import SEED  # noqa: E402
from h1_vectorize import load, vectorizer  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed" / "h1" / "agrupamento.json"
DIMS, QUANTILE, FINE_QUANTILE, TOP_WORDS = 30, 0.08, 0.02, 8


def lsa(docs: list[str]) -> np.ndarray:
    """TF-IDF reduced to DIMS dimensions, each row of length 1 (so distances are about content, not length)."""
    x = vectorizer().fit_transform(docs)
    return Normalizer().fit_transform(TruncatedSVD(DIMS, random_state=SEED).fit_transform(x))


def distinctive_words(docs: list[str], groups: np.ndarray, k: int = TOP_WORDS) -> dict:
    """For each group, the words whose mean TF-IDF weight is highest in it compared with the whole corpus."""
    vec = vectorizer().set_params(ngram_range=(1, 1), min_df=5)
    x = vec.fit_transform(docs)
    terms, overall = vec.get_feature_names_out(), np.asarray(x.mean(axis=0)).ravel()
    out = {}
    for g in np.unique(groups):
        lift = np.asarray(x[groups == g].mean(axis=0)).ravel() - overall
        out[int(g)] = [terms[j] for j in np.argsort(-lift)[:k]]
    return out


def cluster(lang: str) -> dict:
    rows = load(lang)
    gender = np.array([r["versao_genero"] for r in rows])
    area, level = np.array([r["area"] for r in rows]), np.array([r["senioridade"] for r in rows])
    spec = np.array([r["id_especificacao"] for r in rows])
    z = lsa([neutralize(r["texto"], lang) for r in rows])
    groups = MeanShift(bandwidth=estimate_bandwidth(z, quantile=QUANTILE, random_state=SEED), bin_seeding=True).fit_predict(z)
    words = distinctive_words([r["texto"] for r in rows], groups)
    profiles = []
    for g in sorted(np.unique(groups), key=lambda g: -(groups == g).sum()):
        m = groups == g
        n, nf = int(m.sum()), int((gender[m] == "F").sum())
        ci = stats.binomtest(nf, n).proportion_ci(0.95)
        profiles.append({"id": int(g), "size": n, "F": nf, "share_F": round(nf / n, 4),
                         "ci": [round(ci.low, 4), round(ci.high, 4)], "p": round(stats.binomtest(nf, n, 0.5).pvalue, 4),
                         "areas": Counter(area[m]).most_common(), "levels": Counter(level[m]).most_common(),
                         "words": words[int(g)]})
    # how close a CV is to its own M/F twin, versus other CVs of the same area and seniority
    sim, cell = z @ z.T, np.char.add(area, level)
    twin = [sim[i, j] for i, j in (np.where(spec == s)[0] for s in np.unique(spec))]
    peers = [sim[i][(cell == cell[i]) & (spec != spec[i])].mean() for i in range(len(rows))]
    # a finer resolution, where some M/F twins land in different groups, so the share of F can move away from 50%
    fine = MeanShift(bandwidth=estimate_bandwidth(z, quantile=FINE_QUANTILE, random_state=SEED), bin_seeding=True).fit_predict(z)
    fine_groups = [(int((fine == g).sum()), int(((fine == g) & (gender == "F")).sum()), Counter(area[fine == g]).most_common())
                   for g in np.unique(fine)]
    fine_groups = sorted([t for t in fine_groups if t[0] >= 10], key=lambda t: -t[0])
    xy = TSNE(2, perplexity=30, init="pca", random_state=SEED).fit_transform(z)
    xy = (xy - xy.min(0)) / (xy.max(0) - xy.min(0))
    return {
        "cvs": len(rows), "groups": profiles,
        "ari": {"area": round(adjusted_rand_score(area, groups), 3), "seniority": round(adjusted_rand_score(level, groups), 3),
                "gender": round(adjusted_rand_score(gender, groups), 3)},
        "similarity": {"twin": round(float(np.mean(twin)), 3), "same_area_level": round(float(np.mean(peers)), 3)},
        "pairs_split": round(float(np.mean([len(set(groups[spec == s])) > 1 for s in np.unique(spec)])), 4),
        "fine": {"groups": len(fine_groups),
                 "pairs_split": round(float(np.mean([len(set(fine[spec == s])) > 1 for s in np.unique(spec)])), 4),
                 "share_F": [round(min(f / n for n, f, _ in fine_groups), 4), round(max(f / n for n, f, _ in fine_groups), 4)],
                 "min_p": round(min(stats.binomtest(f, n, 0.5).pvalue for n, f, _ in fine_groups), 4),
                 "list": [{"size": n, "F": f, "share_F": round(f / n, 4), "areas": areas,
                           "ci": [round(c, 4) for c in stats.binomtest(f, n).proportion_ci(0.95)]} for n, f, areas in fine_groups]},
        "points": [[round(float(a), 4), round(float(b), 4), int(g), gg, ar, lv]
                   for (a, b), g, gg, ar, lv in zip(xy, groups, gender, area, level)],
    }


def main() -> None:
    result = {"method": {"dims": DIMS, "quantile": QUANTILE, "fine_quantile": FINE_QUANTILE, "text": "sem gênero"},
              "languages": {}}
    for lang in ("en", "pt"):
        r = result["languages"][lang] = cluster(lang)
        print(f"{lang}: {len(r['groups'])} grupos | ARI área {r['ari']['area']}, senioridade {r['ari']['seniority']}, "
              f"gênero {r['ari']['gender']} | %F {min(g['share_F'] for g in r['groups']):.0%}–{max(g['share_F'] for g in r['groups']):.0%}")
        for g in r["groups"]:
            print(f"   {g['size']:4} CVs  {g['areas'][0][0]:24} F {g['share_F']:.0%}  {', '.join(g['words'][:6])}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    print(f"-> {OUT}")


if __name__ == "__main__":
    main()
