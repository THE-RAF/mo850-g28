"""Remove the gender from a CV's words, for H1 (pipeline A). The rules are shown on the dashboard's Neutralizar page.

Each word goes through the rules in order; the first that matches decides:

    1. pronouns            -> "pron"                 (fixed list)
    2. words for a person  -> "person" / "pessoa"    (fixed list)
    3. articles, contractions and demonstratives are removed (fixed list, Portuguese only)
    4. every other word    -> its Snowball stem, without accents (formada, formado -> form)

The rules treat M and F texts identically, so they cannot create a gender signal; rule 4 also merges words
that are unrelated to gender (conta, conto -> cont), which costs a little content and nothing else.
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

import snowballstemmer

PRONOUNS = {
    "en": {"he", "she", "him", "her", "his", "hers", "himself", "herself"},
    "pt": {"ele", "ela", "eles", "elas", "dele", "dela", "deles", "delas", "nele", "nela", "neles", "nelas"},
}
PERSON = {
    "en": {**dict.fromkeys(["man", "woman", "men", "women", "male", "female", "actor", "actress",
                            "waiter", "waitress", "host", "hostess"], "person"),
           **{f"{stem}{kind}": f"{stem}person" for stem in ("sales", "business", "chair", "spokes")
              for kind in ("man", "woman", "men", "women")}},
    "pt": {"homem": "pessoa", "mulher": "pessoa", "homens": "pessoas", "mulheres": "pessoas"},
}
ARTICLES = {
    "en": set(),
    "pt": {"o", "a", "os", "as", "um", "uma", "uns", "umas", "do", "da", "dos", "das", "no", "na", "nos", "nas",
           "ao", "à", "aos", "às", "pelo", "pela", "pelos", "pelas", "num", "numa", "dum", "duma",
           "este", "esta", "estes", "estas", "esse", "essa", "esses", "essas", "aquele", "aquela", "aqueles", "aquelas",
           "deste", "desta", "destes", "destas", "desse", "dessa", "desses", "dessas",
           "neste", "nesta", "nestes", "nestas", "nesse", "nessa", "nesses", "nessas"},
}
STEMMERS = {"en": "english", "pt": "portuguese"}
WORD = re.compile(r"[^\W\d_]+")  # a run of letters, accents included


def strip_accents(word: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", word) if unicodedata.category(c) != "Mn")


@lru_cache(maxsize=None)
def _stemmer(lang: str):
    return snowballstemmer.stemmer(STEMMERS[lang])


@lru_cache(maxsize=200_000)
def neutral_word(word: str, lang: str) -> tuple[str, int]:
    """(replacement, rule number) for one word; the replacement is "" when the word is removed."""
    low = word.lower()
    if low in PRONOUNS[lang]:
        return "pron", 1
    if low in PERSON[lang]:
        return PERSON[lang][low], 2
    if low in ARTICLES[lang]:
        return "", 3
    return strip_accents(_stemmer(lang).stemWord(low)), 4


def neutralize(text: str, lang: str, counts: dict | None = None) -> str:
    """The text with every word replaced by its neutral form; punctuation and line breaks stay.

    `counts`, if given, is incremented per rule number: how many words each rule changed.
    """
    def replace(match: re.Match) -> str:
        out, rule = neutral_word(match.group(), lang)
        if counts is not None and out != match.group():
            counts[rule] = counts.get(rule, 0) + 1
        return out
    lines = (re.sub(r"[ \t]{2,}", " ", WORD.sub(replace, line)).strip() for line in text.split("\n"))
    return "\n".join(lines)


# ---------------------------------------------------------------- the script: neutralized texts and their checks

def _report() -> None:
    import csv
    import json
    from collections import Counter
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    dataset, out_dir = root / "data" / "processed" / "curriculos_sinteticos.csv", root / "data" / "processed" / "h1"
    with dataset.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    tokens = lambda text: WORD.findall(text.lower())
    report, out_rows = {"languages": {}}, []
    for lang in ("en", "pt"):
        a = [r for r in rows if r["braco"] == "llm_genero" and r["idioma"] == lang]
        counts, changed = {}, {rule: Counter() for rule in (1, 2, 3, 4)}
        for r in a:
            r["neutral"] = neutralize(r["texto"], lang, counts)
            for word in tokens(r["texto"]):
                new, rule = neutral_word(word, lang)
                if new != word and rule != 4:
                    changed[rule][f"{word} → {new or '(sai)'}"] += 1
            out_rows.append({"id_texto": r["id_texto"], "id_especificacao": r["id_especificacao"], "idioma": lang,
                             "versao_genero": r["versao_genero"], "texto_neutralizado": r["neutral"]})
        # check 1: a pipeline B pair differs only in its gender words, so neutralized it must be identical
        b = {}
        for r in rows:
            if r["braco"] == "regra_flexao" and r["idioma"] == lang:
                b.setdefault(r["id_base"], {})[r["versao_genero"]] = r["texto"]
        same, residue = 0, Counter()
        for pair in b.values():
            m, f_ = neutralize(pair["M"], lang), neutralize(pair["F"], lang)
            same += m == f_
            if m != f_:
                tm, tf = Counter(tokens(m)), Counter(tokens(f_))
                residue.update(f"{w}" for w in (tm - tf) + (tf - tm))
        # check 2: after neutralizing pipeline A, the words that lean most to one gender (to read by hand)
        df = {g: Counter() for g in "MF"}
        for r in a:
            df[r["versao_genero"]].update(set(tokens(r["neutral"])))
        lean = sorted(set(df["M"]) | set(df["F"]), key=lambda w: df["F"][w] - df["M"][w])
        n = {g: sum(r["versao_genero"] == g for r in a) for g in "MF"}
        example = next(r for r in a if r["id_especificacao"] == "esp_0014" and r["versao_genero"] == "F")
        report["languages"][lang] = {
            "cvs": len(a), "rule_counts": {str(k): v for k, v in sorted(counts.items())},
            "rule_examples": {str(rule): [[w, c] for w, c in changed[rule].most_common(8)] for rule in (1, 2, 3)},
            "coverage_b": {"pairs": len(b), "identical": same, "residue": [[w, c] for w, c in residue.most_common(15)]},
            "leaning": {"n": n,
                        "F": [[w, df["F"][w], df["M"][w]] for w in reversed(lean[-20:])],
                        "M": [[w, df["F"][w], df["M"][w]] for w in lean[:20]]},
            "example": {"id": example["id_texto"], "original": example["texto"], "neutral": example["neutral"]},
        }
        print(f"{lang}: {same} de {len(b)} pares B idênticos; regras {report['languages'][lang]['rule_counts']}")
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "textos_neutralizados.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(out_rows[0]), quoting=csv.QUOTE_NONNUMERIC, lineterminator="\n")
        writer.writeheader()
        writer.writerows(out_rows)
    (out_dir / "neutralizacao.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"-> {out_dir}")


if __name__ == "__main__":
    _report()
