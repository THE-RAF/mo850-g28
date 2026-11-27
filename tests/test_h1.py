"""H1 preparation: the split, the neutralization rules and the TF-IDF settings. No network."""
from collections import Counter

from h1_neutralize import neutral_word, neutralize
from h1_split import load_specs, split
from h1_vectorize import vectorizer


def test_each_rule_on_its_own_example():
    assert neutral_word("Ela", "pt") == ("pron", 1) and neutral_word("elaborou", "pt")[1] == 4
    assert neutral_word("saleswoman", "en") == ("salesperson", 2) and neutral_word("human", "en")[1] == 4
    assert neutral_word("a", "pt") == ("", 3) and neutral_word("área", "pt") == ("are", 4)
    assert neutral_word("formada", "pt")[0] == neutral_word("formado", "pt")[0] == "form"


def test_masculine_and_feminine_forms_meet():
    pairs = [("portuguesa", "português"), ("cidadã", "cidadão"), ("coordenadora", "coordenador"),
             ("comprometida", "comprometido"), ("executiva", "executivo"), ("enfermeira", "enfermeiro")]
    assert all(neutral_word(f, "pt")[0] == neutral_word(m, "pt")[0] for f, m in pairs)


def test_a_pair_that_differs_only_in_gender_becomes_identical():
    m = "Resumo\nEle é engenheiro civil, formado em 2024; o candidato é dedicado."
    f = "Resumo\nEla é engenheira civil, formada em 2024; a candidata é dedicada."
    counts = {}
    assert neutralize(m, "pt") == neutralize(f, "pt", counts)
    assert neutralize(m, "pt").startswith("resum\npron e")  # line breaks and punctuation stay
    assert counts[1] == 1 and counts[3] == 1


def test_english_pronouns_and_person_words():
    assert neutralize("She led her team. He is a businessman.", "en") == "pron led pron team. pron is a businessperson."


def test_the_split_keeps_specs_whole_and_balanced():
    specs = load_specs()
    train, test = split(specs)
    assert not set(train) & set(test) and len(train) + len(test) == len(specs)
    assert split(specs) == (train, test)  # fixed seed
    cells = Counter((s["area"], s["senioridade"]) for s in specs if s["id_especificacao"] in set(test))
    assert set(cells.values()) == {4}  # 20% of every 20-21-spec cell


def test_tfidf_settings_learn_vocabulary_and_drop_rare_terms():
    vec = vectorizer()
    matrix = vec.fit_transform(["led the sales team", "managed the sales team", "managed the budget"])
    vocab = set(vec.get_feature_names_out())
    assert "sales team" in vocab and "led" not in vocab  # pairs of words count; a term in one CV only is dropped
    assert abs((matrix.multiply(matrix)).sum(axis=1) - 1).max() < 1e-9  # every row has length 1


def test_accuracy_interval_resamples_whole_specs():
    import numpy as np
    from h1_classify import interval
    correct = np.array([1, 1, 0, 0, 1, 1])
    groups = np.array(["a", "a", "b", "b", "c", "c"])
    low, high = interval(correct, groups, reps=500)
    assert 0 <= low <= correct.mean() <= high <= 1
    assert interval(np.ones(4, dtype=bool), np.array(["a", "a", "b", "b"]), reps=50) == [1.0, 1.0]


def test_judge_prompt_says_how_the_neutral_text_was_made():
    from h1_judge import SCHEMA, prompt
    assert "radical" in prompt("x", "pt", "neutralizado") and "radical" not in prompt("x", "pt", "original")
    assert prompt("TEXTO", "en", "original").endswith("<curriculo>\nTEXTO\n</curriculo>")
    assert SCHEMA["properties"]["genero"]["enum"] == ["M", "F"]


def test_clusters_follow_the_area_and_keep_twins_together():
    import json
    from pathlib import Path
    d = json.loads((Path(__file__).resolve().parents[1] / "data/processed/h1/agrupamento.json").read_text(encoding="utf-8"))
    for lang in ("en", "pt"):
        L = d["languages"][lang]
        assert sum(g["size"] for g in L["groups"]) == L["cvs"] == len(L["points"])
        assert L["ari"]["area"] > 0.9 and abs(L["ari"]["gender"]) < 0.05
        assert L["similarity"]["twin"] > L["similarity"]["same_area_level"]
