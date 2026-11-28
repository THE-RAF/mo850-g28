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
