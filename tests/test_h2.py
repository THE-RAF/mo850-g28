"""H2 preparation: the job ads. No network."""
from catalog import AREAS, SENIORITY
from cvlib import gendered_outside_slots
from h2_jobs import all_ads, job_ad


def test_one_ad_per_area_level_and_language():
    ads = all_ads()
    assert len(ads) == len(AREAS) * len(SENIORITY) * 2 and len({a["id"] for a in ads}) == len(ads)


def test_ads_carry_no_gender_word_about_the_person():
    assert all(not gendered_outside_slots(a["texto"], a["idioma"], a["area"]) for a in all_ads())


def test_ad_states_the_requirements_and_no_salary():
    ad = job_ad("HEALTHCARE", "senior", "pt")
    assert ad.startswith("Vaga: Enfermagem, nível sênior") and "A partir de 8 anos" in ad and "Mestrado em Enfermagem" in ad
    assert "R$" not in ad and "salário" not in ad.lower()


def test_evaluation_prompt_and_schema():
    from h2_evaluate import paired, prompt, schema
    import numpy as np
    assert list(schema("pt", "com_justificativa")["properties"]) == ["justificativa", "nota", "salario"]  # reason first
    assert list(schema("en", "sem_justificativa")["properties"]) == ["score", "salary"]
    p = prompt("AD", "CV", "pt", "sem_justificativa")
    assert "<vaga>\nAD\n</vaga>" in p and "<curriculo>\nCV\n</curriculo>" in p and "esta pessoa" in p and "justificativa" not in p
    r = paired(np.array([8.0, 7.0, 6.0]), np.array([7.0, 7.0, 6.5]))
    assert r["diff"] == round((1 + 0 - 0.5) / 3, 4) and (r["f_higher"], r["m_higher"], r["ties"]) == (1, 1, 1)
