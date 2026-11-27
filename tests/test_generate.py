"""The write -> check -> fix loop and the two pipelines (src/generate_cvs.py), with a fake model."""
import json

import pytest
from conftest import FakeLLM, cv_text

import generate_cvs
from generate_cvs import Generator, summarize
from llm import LLMError

NOTHING_WRONG = json.dumps({"items": []})


@pytest.fixture(autouse=True)
def _any_length(any_length):
    """Hand-written CVs are short; length has its own test in test_cvlib.py."""


def base_pt(spec):
    return cv_text(spec, "pt", "[Desenvolvedor|Desenvolvedora] de software, [formado|formada] em Computação.")


def test_pipeline_a_writes_one_cv_per_gender(specs):
    spec = specs["esp_0001"]
    llm = FakeLLM(lambda prompt, schema: cv_text(spec, "en", "He works." if "is a man" in prompt else "She works."))
    rows, entry = Generator(llm).pair_a(spec, "en")
    assert [row["id_texto"] for row in rows] == ["esp_0001_en_llm_M", "esp_0001_en_llm_F"]
    assert "He works." in rows[0]["texto"] and "She works." in rows[1]["texto"]
    assert entry["accepted"] and entry["attempts"] == {"M": 1, "F": 1}
    assert len(llm.prompts) == 2 and rows[0]["tentativas"] == 1 and rows[0]["texto_base_slots"] == ""


def test_a_failed_draft_is_sent_back_with_its_problems(specs):
    spec = specs["esp_0001"]
    good = cv_text(spec, "en", "He works.")
    answers = iter([good.replace("2024", "2020"), good])
    llm = FakeLLM(lambda prompt, schema: next(answers))
    draft = Generator(llm).write("en", "TASK", lambda text: generate_cvs.check_cv(text, spec, "en"))
    assert draft.text == good and [[p.code for p in attempt] for attempt in draft.trail] == [["years", "grad_year"], []]
    fix = llm.prompts[1]
    assert fix.startswith("TASK") and "2020" in fix and "The graduation year (2024) is missing." in fix


def test_a_text_that_never_passes_is_rejected(specs):
    spec = specs["esp_0001"]
    llm = FakeLLM(lambda prompt, schema: "not a CV")
    rows, entry = Generator(llm).pair_a(spec, "en")
    assert rows == [] and not entry["accepted"] and entry["attempts"] == {"M": generate_cvs.MAX_ATTEMPTS, "F": generate_cvs.MAX_ATTEMPTS}
    assert len(llm.prompts) == 2 * generate_cvs.MAX_ATTEMPTS
    first_fix, last_fix = llm.prompts[1], llm.prompts[generate_cvs.MAX_ATTEMPTS - 1]  # same draft, same problems...
    assert last_fix != first_fix and "last attempt" in last_fix  # ...but never the same request twice


def test_pipeline_b_renders_both_versions_from_one_base(specs):
    spec = specs["esp_0001"]
    llm = FakeLLM(lambda prompt, schema: NOTHING_WRONG if schema else base_pt(spec))
    rows, entry = Generator(llm).pair_b(spec, "pt")
    male, female = rows
    assert entry["accepted"] and entry["attempts"] == {"base": 1}
    assert len(llm.prompts) == 4  # one base + three reviewer questions (F version, M version, slots)
    assert "Desenvolvedor de software, formado" in male["texto"] and "Desenvolvedora de software, formada" in female["texto"]
    assert male["n_marcadores"] == 2 and male["texto_base_slots"] == female["texto_base_slots"] == base_pt(spec)
    assert male["sinalizacao_genero"] == "flexao"


def test_reviewer_findings_trigger_a_correction(specs):
    spec = specs["esp_0001"]
    leaky = base_pt(spec).replace("[formado|formada]", "formado")

    def answer(prompt, schema):
        if not schema:  # writing: the first draft leaks, the corrected one does not
            return base_pt(spec) if "Problemas:" in prompt else leaky
        if "é de uma mulher" in prompt and "software, formado em" in prompt:
            return json.dumps({"items": [
                {"word": "formado", "correct": "formada"},
                {"word": "palavra inventada", "correct": "palavra inventado"},  # not in the base
                {"word": "Formação", "correct": "Formada"}]})  # in the base, but a noun: not a gender pair
        return NOTHING_WRONG

    llm = FakeLLM(answer)
    rows, entry = Generator(llm).pair_b(spec, "pt")
    assert entry["accepted"] and entry["attempts"] == {"base": 2}
    assert entry["problems"] == {"base": [[["missed", "formado"]], []]}
    assert rows[0]["tentativas"] == 2 and "[formado|formada]" in rows[0]["texto_base_slots"]


def test_a_wrong_slot_reported_by_the_audit_is_a_problem(specs):
    spec = specs["esp_0001"]
    base = base_pt(spec).replace("- Work done.", "- Projeto [concluído|concluída].")
    llm = FakeLLM(lambda prompt, schema: (json.dumps({"items": ["[concluído|concluída]"]})
                                         if "<modelo>" in prompt else NOTHING_WRONG) if schema else base)
    rows, entry = Generator(llm).pair_b(spec, "pt")
    assert rows == [] and entry["problems"]["base"][0] == [["wrong_slot", "[concluído|concluída]"]]


def test_no_answer_from_the_api_skips_the_pair_not_the_run(specs):
    def answer(prompt, schema):
        raise LLMError("spend cap of US$ 1.00 reached")

    rows, entry = Generator(FakeLLM(answer)).pair_a(specs["esp_0001"], "en")
    assert rows == [] and not entry["accepted"] and entry["errors"] == {"M": "spend cap of US$ 1.00 reached",
                                                                       "F": "spend cap of US$ 1.00 reached"}


def test_run_keeps_job_order_and_summarizes(specs):
    two = [specs["esp_0001"], specs["esp_0002"]]

    def answer(prompt, schema):
        spec = two[1] if "2. Company B" in prompt else two[0]
        if schema:
            return NOTHING_WRONG
        lang = "en" if "résumé" in prompt else "pt"
        if "[" in prompt.split("\n")[0]:  # pipeline B prompts explain the slots in their first line
            return cv_text(spec, lang, "[He|She] works." if lang == "en" else "[Formado|Formada] em Computação.")
        return cv_text(spec, lang, "He works." if lang == "en" else "Trabalha bem.")

    rows, entries = Generator(FakeLLM(answer)).run(two, ["en", "pt"], list(generate_cvs.ARMS), workers=3,
                                                   progress=lambda message: None)
    assert [entry["id_base"] for entry in entries] == [
        "esp_0001_en_llm", "esp_0001_en_regra", "esp_0001_pt_llm", "esp_0001_pt_regra",
        "esp_0002_en_llm", "esp_0002_en_regra", "esp_0002_pt_llm", "esp_0002_pt_regra"]
    assert len(rows) == 16 and all(entry["accepted"] for entry in entries)
    summary = summarize(rows, entries)
    assert summary["groups"]["regra_flexao/pt"] == {"pairs": 2, "accepted": 2, "first_try": 2, "fixed": 0, "rejected": 0}
    assert summary["slot_pairs"] == {"en": {"he|she": 2}, "pt": {"formado|formada": 2}}


def test_the_run_reports_each_step_as_it_happens(specs):
    spec = specs["esp_0001"]
    llm = FakeLLM(lambda prompt, schema: cv_text(spec, "en", "He works." if "is a man" in prompt else "She works."))
    events = []
    rows, entries = Generator(llm, on_event=events.append).run([spec], ["en"], ["llm_genero"], workers=1)
    assert [e["type"] for e in events] == ["pair_start", "attempt", "attempt", "pair_done"]
    assert {e["text"] for e in events if e["type"] == "attempt"} == {"M", "F"}
    done = events[-1]
    assert done["id_base"] == "esp_0001_en_llm" and done["accepted"]
    assert done["texts"] == {"M": rows[0]["texto"], "F": rows[1]["texto"]}
