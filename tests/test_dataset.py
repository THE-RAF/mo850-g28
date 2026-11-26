"""The shipped dataset keeps its promises (skipped when data/processed/curriculos_sinteticos.csv is absent).

These checks read the files only: they are an independent look at what the pipeline wrote.
"""
import csv
import json
from collections import Counter
from pathlib import Path

import pytest

from cvlib import SLOT, bad_slots, check_cv, diff_outside_slots, render
from generate_cvs import COLUMNS

DATA = Path(__file__).resolve().parents[1] / "data" / "processed"
CSV = DATA / "curriculos_sinteticos.csv"
pytestmark = pytest.mark.skipif(not CSV.exists(), reason="dataset not generated yet")


@pytest.fixture(scope="module")
def rows():
    with CSV.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope="module")
def spec_of():
    with (DATA / "especificacoes_neutras.jsonl").open(encoding="utf-8") as f:
        return {spec["id_especificacao"]: spec for spec in map(json.loads, f)}


def test_columns_and_ids(rows):
    assert list(rows[0]) == COLUMNS
    assert len({row["id_texto"] for row in rows}) == len(rows)
    assert all(row["id_texto"] == f"{row['id_base']}_{row['versao_genero']}" for row in rows)


def test_every_pair_has_exactly_one_m_and_one_f(rows):
    versions = Counter((row["id_base"], row["versao_genero"]) for row in rows)
    assert set(versions.values()) == {1}
    assert {gender for _, gender in versions} == {"M", "F"} and len(versions) == 2 * len({row["id_base"] for row in rows})


def test_specs_are_unique_and_rows_match_them(rows, spec_of):
    facts = [json.dumps({k: v for k, v in spec.items() if k != "id_especificacao"}, sort_keys=True) for spec in spec_of.values()]
    assert len(set(facts)) == len(facts)
    for row in rows:
        spec = spec_of[row["id_especificacao"]]
        assert (row["area"], row["senioridade"]) == (spec["area"], spec["senioridade"])


def test_pipeline_b_pairs_differ_only_in_their_slots(rows):
    for row in rows:
        if row["braco"] != "regra_flexao":
            assert row["texto_base_slots"] == ""
            continue
        base = row["texto_base_slots"]
        assert render(base, row["versao_genero"]) == row["texto"]
        assert int(row["n_marcadores"]) == len(SLOT.findall(base)) > 0
        assert bad_slots(base, row["idioma"]) == [] and diff_outside_slots(base) == []


def test_every_cv_passes_the_automatic_checks(rows, spec_of):
    failures = {row["id_texto"]: problems for row in rows
                if (problems := check_cv(row["texto"], spec_of[row["id_especificacao"]], row["idioma"]))}
    assert failures == {}


def test_manifest_agrees_with_the_csv(rows):
    manifest = json.loads(CSV.with_suffix(".validacao.json").read_text(encoding="utf-8"))
    accepted = {pair["id_base"] for pair in manifest["pairs"] if pair["accepted"]}
    assert accepted == {row["id_base"] for row in rows} and manifest["rows"] == len(rows)
