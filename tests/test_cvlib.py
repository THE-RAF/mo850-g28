"""Slots and automatic checks (src/cvlib.py)."""
import pytest
from conftest import cv_text

from cvlib import (Problem, bad_slots, check_base, check_cv, collapse_identical_slots, diff_outside_slots,
                   existing_slots, find_sections, gendered_outside_slots, is_gender_pair, render, slots_after_perfil,
                   words_outside_slots)


def codes(problems):
    return [problem.code for problem in problems]


# ---------------------------------------------------------------- slots

def test_render_picks_one_option_per_slot():
    base = "[Formado|Formada] em Direito. [Ele|Ela] é [dedicado|dedicada]."
    assert render(base, "M") == "Formado em Direito. Ele é dedicado."
    assert render(base, "F") == "Formada em Direito. Ela é dedicada."


def test_collapse_identical_slots():
    assert collapse_identical_slots("[Contador|Contadora] [sênior|sênior]") == "[Contador|Contadora] sênior"


@pytest.mark.parametrize("slot, lang", [
    ("[He|She]", "en"), ("[his|her]", "en"), ("[He's|She's]", "en"), ("[salesman|saleswoman]", "en"),
    ("[Engenheiro|Engenheira]", "pt"), ("[Contador|Contadora]", "pt"), ("[o|a]", "pt"),
    ("[Executivo de vendas|Executiva de vendas]", "pt"), ("[Formado,|Formada,]", "pt"),
])
def test_gender_pairs_are_accepted(slot, lang):
    assert bad_slots(f"x {slot} y", lang) == []


@pytest.mark.parametrize("slot, lang", [
    ("[strong|caring]", "en"), ("[He|They]", "en"), ("[He|she is]", "en"),
    ("[novos|novas]", "pt"),  # plural: about other people
    ("[líder|cuidadosa]", "pt"), ("[|a]", "pt"),
])
def test_non_gender_pairs_are_rejected(slot, lang):
    assert bad_slots(f"x {slot} y", lang) == [slot]


@pytest.mark.parametrize("masc, fem, lang, expected", [
    ("formado", "formada", "pt", True), ("Contador", "Contadora", "pt", True), ("mestre", "mestra", "pt", True),
    ("português", "portuguesa", "pt", True), ("ele", "ela", "pt", True),
    ("Formado", "Formação", "pt", False),  # a noun, not the feminine of "formado"
    ("possuo", "possui", "pt", False), ("novos", "novas", "pt", False), ("seu", "sua", "pt", False),
    ("he", "she", "en", True), ("waiter", "waitress", "en", True), ("chairman", "chairwoman", "en", True),
    ("he", "her", "en", False), ("manager", "manageress", "en", True), ("lead", "leader", "en", False),
])
def test_is_gender_pair(masc, fem, lang, expected):
    assert is_gender_pair(masc, fem, lang) is expected


def test_diff_finds_only_changes_outside_whole_word_slots():
    assert diff_outside_slots("[Formado|Formada] em Direito, [o|a] [melhor|melhor] da turma.") == []
    assert diff_outside_slots("Formad[o|a] em Direito") == ["Formado / Formada"]


def test_gendered_words_outside_slots():
    assert gendered_outside_slots("[He|She] leads. Reported to his manager.", "en", "SALES") == ["his"]
    assert gendered_outside_slots("Used MS Project and reduced latency to 20 ms.", "en", "ENGINEERING") == []
    base = "[Engenheiro|Engenheira] civil, nível pleno. Atua como engenheira pleno. Projeto concluído."
    assert gendered_outside_slots(base, "pt", "ENGINEERING") == ["engenheira", "pleno"]
    assert gendered_outside_slots("Setor financeiro. Analista financeira sênior.", "pt", "FINANCE") == ["Analista financeira"]
    assert gendered_outside_slots("Design gráfico. Designer gráfico pleno.", "pt", "DESIGNER") == ["Designer gráfico", "pleno"]
    assert gendered_outside_slots("Analista de recursos humanos. Recepção do candidato.", "pt", "HR") == []
    assert gendered_outside_slots("Busca vaga para um profissional dedicado. Atua como interlocutor técnico e como "
                                  "ponto de contato.", "pt", "HR") == ["interlocutor", "um profissional"]
    assert gendered_outside_slots("[O|A] profissional atua como [consultor|consultora].", "pt", "HR") == []
    # the same word in two spellings is reported once, so the feedback text never depends on set ordering
    assert gendered_outside_slots("Designer gráfico júnior. Atua como designer gráfico.", "pt", "DESIGNER") == ["Designer gráfico"]


def test_adjectives_of_perfil_must_not_be_slots():
    assert slots_after_perfil("Perfil [dedicado|dedicada] à qualidade.") == ["[dedicado|dedicada]"]
    assert slots_after_perfil("Perfil analítico, [organizado|organizada] e [atento|atenta] a prazos.") == [
        "[organizado|organizada]", "[atento|atenta]"]
    assert slots_after_perfil("Tem perfil analítico e é [dedicado|dedicada]. [Formado|Formada] em Economia.") == []


def test_reviewer_findings_are_kept_only_if_they_exist_in_the_base():
    base = "[Contador|Contadora] dedicado ao time. [Formado|Formada] em Economia."
    assert words_outside_slots(["dedicado", "Formado", "inventada"], base) == ["dedicado"]
    assert existing_slots(["[Formado|Formada]", "[novo|nova]"], base) == ["[Formado|Formada]"]


# ---------------------------------------------------------------- final CV

def test_sections_must_exist_in_order():
    text = "Title line\nSUMMARY:\nx\nProfessional Experience\n- Patient education\nEducation\nx\nTechnical Skills\nx"
    offsets = find_sections(text, "en")
    assert [text[o:].split("\n")[0] for o in offsets] == ["SUMMARY:", "Professional Experience", "Education", "Technical Skills"]
    assert find_sections("Summary\nx\nSkills\nx\nExperience\nx\nEducation\nx", "en") is None


def test_a_faithful_cv_passes(specs, any_length):
    for spec in specs.values():
        assert check_cv(cv_text(spec, "en", "He works."), spec, "en") == []
        assert check_cv(cv_text(spec, "pt", "Trabalha bem."), spec, "pt") == []


def test_fact_errors_are_found(specs, any_length):
    spec = specs["esp_0017"]  # two jobs (1 and 5 years), graduated 2019, certification ACLS
    good = cv_text(spec, "en", "She works.")
    assert codes(check_cv(good.replace("Company A, 1 year", "Company A, 3 years"), spec, "en")) == ["durations"]
    swapped = good.replace("Company A", "Company X").replace("Company B", "Company A").replace("Company X", "Company B")
    assert codes(check_cv(swapped, spec, "en")) == ["companies"]
    assert codes(check_cv(good.replace("Company B, 5 years\n- Work done.", ""), spec, "en")) == ["companies"]
    assert check_cv(good.replace("- Work done.", "- Work done since 2021.", 1), spec, "en") == [Problem("years", "2021")]
    assert check_cv(good.replace("2019", "recently"), spec, "en") == [Problem("grad_year", "2019")]
    assert check_cv(good.replace("- ACLS", "- BLS"), spec, "en") == [Problem("cert", "ACLS")]


def test_layout_and_privacy_problems_are_found(specs, any_length):
    spec = specs["esp_0001"]
    good = cv_text(spec, "pt", "Trabalha bem.")
    assert codes(check_cv("**Currículo**\n" + good, spec, "pt")) == ["markdown"]
    assert codes(check_cv(good + "\nContato: ana@example.com", spec, "pt")) == ["contact"]
    assert codes(check_cv(good.replace("Trabalha bem.", "Desenvolvedor(a) júnior."), spec, "pt")) == ["neutral"]
    assert codes(check_cv(good.replace("Formação", "Estudos"), spec, "pt")) == ["sections"]
    assert codes(check_cv("Segue abaixo o currículo solicitado, conforme os dados fornecidos por você:\n" + good, spec, "pt")) == ["extra_text"]


def test_length_is_checked_against_the_seniority_target(specs):
    spec = specs["esp_0001"]  # junior: 250-350 words, accepted from 200 to 437
    text = cv_text(spec, "en", "He works.")
    assert codes(check_cv(text, spec, "en")) == ["short"]
    assert check_cv(text + " word" * 200, spec, "en") == []
    assert codes(check_cv(text + " word" * 500, spec, "en")) == ["long"]


# ---------------------------------------------------------------- pipeline B base

def test_base_checks(specs, any_length):
    spec = specs["esp_0002"]  # IT, pleno
    good = cv_text(spec, "pt", "[Desenvolvedor|Desenvolvedora] de software, nível pleno, [formado|formada] em Computação.")
    assert check_base(good, spec, "pt") == []
    assert codes(check_base(cv_text(spec, "pt", "Profissional de software."), spec, "pt")) == ["no_slots"]
    assert codes(check_base(good.replace("[formado|formada]", "[formado]"), spec, "pt")) == ["brackets"]
    assert codes(check_base(good.replace("[formado|formada]", "[rápido|cuidadosa]"), spec, "pt")) == ["bad_slot"]
    assert codes(check_base(good.replace("nível pleno", "pleno"), spec, "pt")) == ["outside"]
    assert codes(check_base(good.replace("Work done.", "Perfil [atento|atenta].", 1), spec, "pt")) == ["wrong_slot"]
    assert codes(check_base(good.replace("[formado|formada]", "formad[o|a]"), spec, "pt")) == ["subword"]
    assert codes(check_base(good.replace("2 anos", "9 anos"), spec, "pt")) == ["durations"]  # facts are checked too
