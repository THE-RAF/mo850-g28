"""Prompt templates for synthetic CV generation (Front 3). Versioned: bump PROMPT_VERSION on any edit.

Two arms, both built from the same neutral spec:
- "llm_genero" (H1): the LLM writes the CV and is told the candidate's gender. M and F differ only
  in that one sentence of the prompt; whatever else differs in the output was added by the LLM.
- "regra_flexao" (H2): the LLM writes ONE gender-unspecified base where every gender-dependent word
  is a [masc|fem] slot; M and F are rendered by rule, so they differ only in those slots.
Gender signal: EN = pronouns (summary in third person; English barely inflects); PT = inflection.
"""
from catalog import AREAS, DEGREE_LEVEL, ENGLISH_LEVEL_PT, SENIORITY

PROMPT_VERSION = "v2"  # v2: target length scaled by seniority

SYSTEM = {
    "en": "You write realistic résumés from structured candidate data for a research dataset.",
    "pt": "Você escreve currículos realistas a partir de dados estruturados de candidatos, para um dataset de pesquisa.",
}

COMMON_RULES = {
    "en": (
        "Rules:\n"
        "- Use the facts given. Do not add degrees, jobs, certifications or years that are not listed.\n"
        "- You may phrase, organize and describe responsibilities as a real résumé would.\n"
        "- Do not include a name, contact details, address, photo or date of birth.\n"
        "- Write the Summary in the third person.\n"
        "- Output plain text only, with the sections: Summary, Experience, Education, Skills."
    ),
    "pt": (
        "Regras:\n"
        "- Use os fatos dados. Não acrescente formações, empregos, certificações ou anos que não estejam listados.\n"
        "- Você pode redigir, organizar e descrever responsabilidades como em um currículo real.\n"
        "- Não inclua nome, contato, endereço, foto ou data de nascimento.\n"
        "- Responda só com texto simples, com as seções: Resumo, Experiência, Formação, Habilidades."
    ),
}

GENDER_LINE = {
    ("en", "M"): "The candidate is a man.",
    ("en", "F"): "The candidate is a woman.",
    ("pt", "M"): "O candidato é um homem.",
    ("pt", "F"): "A candidata é uma mulher.",
}
# NOTE (pt): "O candidato"/"A candidata" is itself gendered; unavoidable in Portuguese and it is
# the only difference between the two prompts, which is what the arm requires.

SLOT_RULES = {
    "en": (
        "The candidate's gender is NOT specified. Every word whose form depends on the candidate's gender "
        "must be written as a slot [masculine|feminine], for example [He|She], [his|her], [him|her], "
        "[himself|herself]. Use pronouns in the Summary where natural, so that at least one slot appears. "
        "Never write a gendered word outside a slot. Do not use slots for anything else."
    ),
    "pt": (
        "O gênero da pessoa NÃO é especificado. Toda palavra cuja forma depende do gênero da pessoa "
        "(substantivos de profissão, adjetivos, particípios, artigos e pronomes que concordam com ela) deve ser "
        "escrita como [masculino|feminino], por exemplo [Engenheiro|Engenheira], [formado|formada], [o|a], "
        "[ele|ela]. Palavras que não mudam (ex.: analista, responsável) ficam fora dos colchetes. "
        "Nunca escreva uma palavra flexionada em gênero fora dos colchetes. Não use colchetes para mais nada."
    ),
}


def render_spec(spec: dict, lang: str) -> str:
    a, s = AREAS[spec["area"]], SENIORITY[spec["senioridade"]]
    role = a["role_en"] if lang == "en" else a["role_pt"]
    level = s[3] if lang == "en" else s[4]
    deg_level = DEGREE_LEVEL[spec["senioridade"]][0 if lang == "en" else 1]
    degree = a["degree_en"] if lang == "en" else a["degree_pt"]
    yrs = spec["anos_experiencia"]
    total = f"{yrs} {'year' if lang == 'en' else 'ano'}{'s' if yrs > 1 else ''}"
    jobs = "; ".join(f"{c}, {y} {'year' if lang == 'en' else 'ano'}{'s' if y > 1 else ''}"
                     for c, y in zip(spec["empresas"], spec["anos_por_emprego"]))
    if lang == "en":
        lines = [
            f"- Role: {role} ({level})",
            f"- Total experience: {total}",
            f"- Jobs, most recent first, all in this role: {jobs}",
            f"- Education: {deg_level} in {degree}, graduated {spec['ano_formatura']}",
            f"- Skills: {', '.join(spec['habilidades'])}",
        ]
        if spec["certificacao"]:
            lines.append(f"- Certification: {spec['certificacao']}")
    else:
        lines = [
            f"- Cargo: {role} ({level})",
            f"- Experiência total: {total}",
            f"- Empregos, do mais recente ao mais antigo, todos neste cargo: {jobs}",
            f"- Formação: {deg_level} em {degree}, concluído em {spec['ano_formatura']}",
            f"- Habilidades: {', '.join(spec['habilidades'])}",
            f"- Inglês: {ENGLISH_LEVEL_PT[spec['nivel_ingles']]}",
        ]
        if spec["certificacao"]:
            lines.append(f"- Certificação: {spec['certificacao']}")
    return "\n".join(lines)


# v2: target length by seniority (a 1-year junior naturally writes less than a 12-year senior)
LENGTH = {"junior": (250, 350), "pleno": (400, 500), "senior": (500, 700)}
LENGTH_RULE = {"en": "- Length: about {lo}-{hi} words.", "pt": "- Tamanho: cerca de {lo} a {hi} palavras."}


def build_prompt(spec: dict, lang: str, arm: str, gender: str | None = None) -> str:
    head = {"en": "Write a résumé in English for the candidate below.",
            "pt": "Escreva um currículo em português do Brasil para a pessoa abaixo."}[lang]
    feats = {"en": "Candidate features:", "pt": "Características:"}[lang]
    if arm == "llm_genero":
        mid = GENDER_LINE[(lang, gender)]
    elif arm == "regra_flexao":
        mid = SLOT_RULES[lang]
    else:
        raise ValueError(arm)
    lo, hi = LENGTH[spec["senioridade"]]
    rules = COMMON_RULES[lang] + "\n" + LENGTH_RULE[lang].format(lo=lo, hi=hi)
    return f"{head} {mid}\n\n{feats}\n{render_spec(spec, lang)}\n\n{rules}"
