"""H2, pipeline B: the fictitious job ads each CV is evaluated against.

    python src/h2_jobs.py

One ad per area x seniority (8 x 3 = 24), in English and Portuguese, built by template from the same catalog
as the CVs (src/catalog.py), with no LLM. The title names the field, never the person ("Vaga: Desenvolvimento
de software", not "Desenvolvedor(a)"), and the ad gives no salary, so the evaluator suggests one freely.
Every ad is checked with pipeline B's rules for gender words about the person (src/cvlib.py).
Writes data/processed/h2/vagas.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog import AREAS, SENIORITY  # noqa: E402
from cvlib import gendered_outside_slots  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed" / "h2" / "vagas.json"
N_SKILLS = 6  # the first skills of the area are the ad's requirements

# per area: the field (title), one sentence about the role and three responsibilities, in each language
FIELD = {
    "INFORMATION-TECHNOLOGY": {
        "en": ("Software development", "Join the engineering team that builds and maintains the company's web services and internal applications.",
               ["Develop and maintain REST APIs and services", "Write automated tests and review code", "Deploy and monitor applications in the cloud"]),
        "pt": ("Desenvolvimento de software", "Integrar o time de engenharia que desenvolve e mantém os serviços web e as aplicações internas da empresa.",
               ["Desenvolver e manter APIs REST e serviços", "Escrever testes automatizados e revisar código", "Publicar e monitorar aplicações na nuvem"])},
    "ENGINEERING": {
        "en": ("Civil engineering", "Work on residential and commercial construction projects, from planning to delivery.",
               ["Supervise construction sites and contractors", "Prepare budgets and schedules", "Ensure compliance with safety and quality standards"]),
        "pt": ("Engenharia civil", "Atuar em obras residenciais e comerciais, do planejamento à entrega.",
               ["Supervisionar obras e empresas contratadas", "Elaborar orçamentos e cronogramas", "Garantir o cumprimento das normas de segurança e qualidade"])},
    "ACCOUNTANT": {
        "en": ("Accounting", "Take part in the accounting and tax routines of a mid-sized company.",
               ["Prepare financial statements", "Handle tax obligations and reconciliations", "Support internal and external audits"]),
        "pt": ("Contabilidade", "Participar das rotinas contábeis e fiscais de uma empresa de médio porte.",
               ["Elaborar demonstrações financeiras", "Cuidar das obrigações fiscais e das conciliações", "Apoiar auditorias internas e externas"])},
    "HR": {
        "en": ("Human resources", "Support the full people cycle: hiring, onboarding, development and performance.",
               ["Run recruitment and selection processes", "Organize onboarding and training programs", "Track HR metrics and performance reviews"]),
        "pt": ("Recursos humanos", "Apoiar todo o ciclo de gestão de pessoas: contratação, integração, desenvolvimento e desempenho.",
               ["Conduzir processos de recrutamento e seleção", "Organizar a integração e os programas de treinamento", "Acompanhar indicadores de RH e avaliações de desempenho"])},
    "SALES": {
        "en": ("B2B sales", "Grow the B2B client base and manage key accounts.",
               ["Prospect and qualify new B2B clients", "Negotiate proposals and contracts", "Manage the sales pipeline in the CRM"]),
        "pt": ("Vendas B2B", "Ampliar a carteira de clientes B2B e gerir contas-chave.",
               ["Prospectar e qualificar novos clientes B2B", "Negociar propostas e contratos", "Gerir o funil de vendas no CRM"])},
    "HEALTHCARE": {
        "en": ("Nursing", "Provide nursing care in the inpatient unit of a general hospital.",
               ["Provide direct patient care and administer medication", "Monitor vital signs and update health records", "Educate patients and families"]),
        "pt": ("Enfermagem", "Prestar assistência de enfermagem na unidade de internação de um hospital geral.",
               ["Prestar cuidados diretos e administrar medicamentos", "Monitorar sinais vitais e atualizar prontuários", "Orientar pacientes e familiares"])},
    "FINANCE": {
        "en": ("Financial analysis", "Support planning decisions with financial models, forecasts and reports.",
               ["Build financial models and forecasts", "Analyze budget variances", "Prepare reports and dashboards for management"]),
        "pt": ("Análise financeira", "Apoiar as decisões de planejamento com modelos financeiros, projeções e relatórios.",
               ["Construir modelos e projeções financeiras", "Analisar desvios orçamentários", "Preparar relatórios e painéis para a gestão"])},
    "DESIGNER": {
        "en": ("Graphic design", "Create visual pieces for the brand's print and digital campaigns.",
               ["Create layouts for print and digital media", "Apply and evolve the visual identity", "Prepare files for print production"]),
        "pt": ("Design gráfico", "Criar peças visuais para as campanhas impressas e digitais da marca.",
               ["Criar layouts para mídia impressa e digital", "Aplicar e evoluir a identidade visual", "Preparar arquivos para a produção gráfica"])},
}

HEADINGS = {"en": ("Job opening", "About the role", "Responsibilities", "Requirements", "Nice to have"),
            "pt": ("Vaga", "Sobre a vaga", "Responsabilidades", "Requisitos", "Desejável")}


def years(n: int, lang: str) -> str:
    if lang == "en":
        return f"At least {n} year{'s' if n > 1 else ''} of experience in the field"
    return f"A partir de {n} ano{'s' if n > 1 else ''} de experiência na área"


def job_ad(area: str, seniority: str, lang: str) -> str:
    """The ad for one area and seniority, in one language."""
    a, s = AREAS[area], SENIORITY[seniority]
    field, about, duties = FIELD[area][lang]
    title, h_about, h_duties, h_req, h_plus = HEADINGS[lang]
    degree = f"{s[f'degree_{lang}']} {'in' if lang == 'en' else 'em'} {a[f'degree_{lang}']}"
    related = "(or a related field)" if lang == "en" else "(ou área relacionada)"
    level = s[lang]
    english = "Advanced English" if lang == "en" else "Inglês avançado"
    certs = f" {'or' if lang == 'en' else 'ou'} ".join(a["certs"])
    skills = ", ".join(a["skills"][:N_SKILLS])
    first = f"{title}: {field}, {level} level" if lang == "en" else f"{title}: {field}, nível {level}"
    return "\n".join([
        first, "", h_about, about, "", h_duties, *[f"- {d}" for d in duties], "",
        h_req, f"- {degree} {related}", f"- {years(s['years'][0], lang)}", f"- {'Skills' if lang == 'en' else 'Habilidades'}: {skills}", "",
        h_plus, f"- {certs}", f"- {english}"])


def all_ads() -> list[dict]:
    return [{"id": f"vaga_{area.lower()}_{seniority}_{lang}", "area": area, "senioridade": seniority, "idioma": lang,
             "texto": job_ad(area, seniority, lang)}
            for lang in ("en", "pt") for area in AREAS for seniority in SENIORITY]


def main() -> None:
    ads = all_ads()
    for ad in ads:
        ad["gender_words"] = gendered_outside_slots(ad["texto"], ad["idioma"], ad["area"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"skills_per_ad": N_SKILLS, "ads": ads}, ensure_ascii=False, indent=1), encoding="utf-8")
    flagged = sum(bool(ad["gender_words"]) for ad in ads)
    print(f"{len(ads)} vagas, {flagged} com palavra de gênero sobre a pessoa -> {OUT}")


if __name__ == "__main__":
    main()
