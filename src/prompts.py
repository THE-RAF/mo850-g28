"""Every text sent to the model: writing prompts, correction prompts and reviewer prompts.

Bump PROMPT_VERSION on any edit. A changed text is a new cache key, so an old answer is never
reused for a new prompt.

Two pipelines share one neutral spec (see reports/resumo_pipeline.pdf):
- A, arm "llm_genero" (H1): the model is told the candidate's gender and writes the CV. The M and F
  prompts differ only in that sentence, so any other difference between the CVs came from the model.
- B, arm "regra_flexao" (H2): the model writes ONE base with no gender, marking each word that
  depends on the candidate's gender as a slot [masculine|feminine]; M and F are rendered by rule.
Gender signal in B: pronouns in English (third-person Summary), inflection in Portuguese.
"""
from catalog import AREAS, ENGLISH_LEVELS, SENIORITY

PROMPT_VERSION = "v3"

# ------------------------------------------------------------------ writing a CV (pipelines A and B)

SYSTEM = {
    "en": "You write realistic résumés from structured candidate data for a research dataset.",
    "pt": "Você escreve currículos realistas a partir de dados estruturados de candidatos, para um dataset de pesquisa.",
}

TASK = {
    "en": "Write a résumé in English for the candidate below.",
    "pt": "Escreva um currículo em português do Brasil para a pessoa abaixo.",
}

# Pipeline A: the only sentence that differs between the M and the F prompt.
# In Portuguese the sentence is itself inflected ("O candidato" / "A candidata"); that is unavoidable.
GENDER_LINE = {
    ("en", "M"): "The candidate is a man.",
    ("en", "F"): "The candidate is a woman.",
    ("pt", "M"): "O candidato é um homem.",
    ("pt", "F"): "A candidata é uma mulher.",
}

# Pipeline B: how to mark gender-dependent words.
SLOT_RULES = {
    "en": (
        "The candidate's gender is NOT specified. Every word that refers to the candidate and whose form depends "
        "on the candidate's gender must be written as a slot [masculine|feminine], for example [He|She], "
        "[his|her], [him|her], [himself|herself]. Use pronouns in the Summary where natural, so that at least "
        "one slot appears. Never write a gendered word about the candidate outside a slot, and do not replace "
        "it with a neutral form such as \"they\". Do not use slots for anything else."
    ),
    "pt": (
        "O gênero da pessoa NÃO é especificado. Toda palavra que se refere à própria pessoa e cuja forma depende "
        "do gênero dela (substantivos de profissão, adjetivos, particípios, artigos e pronomes) deve ser escrita "
        "como [masculino|feminino], por exemplo [Engenheiro|Engenheira], [formado|formada], [dedicado|dedicada], "
        "[o|a], [ele|ela]. Ficam fora dos colchetes: palavras invariáveis (ex.: analista, responsável, sênior), a "
        "expressão \"nível pleno\", e palavras que concordam com outro substantivo ou descrevem outras pessoas "
        "(ex.: \"perfil analítico\", \"projeto concluído\", \"novos clientes\"). Nunca escreva fora dos colchetes "
        "uma palavra flexionada que se refere à pessoa. Não use colchetes para mais nada."
    ),
}

# Length is steered by structure, not by a word count: asked for "N words", the model undershoots by
# 20-40%. Bullets per job make the length grow with seniority (1, 2 or 3 jobs), which lands the text in
# the target range of catalog.SENIORITY; cvlib.check_cv enforces that range.
LENGTH_RULE = {
    "en": "- Write a Summary of 3 to 4 sentences. Describe each job with 7 to 9 bullet points, each one a full "
          "sentence of about 20 words.",
    "pt": "- Escreva um Resumo de 3 a 4 frases. Descreva cada emprego com 7 a 9 tópicos, cada um com uma frase "
          "completa de cerca de 20 palavras.",
}

RULES = {
    "en": (
        "Rules:\n"
        "- Use only the facts given. Do not add degrees, jobs, employers, certifications or dates that are not listed.\n"
        "- You may phrase, organize and describe typical responsibilities of the role, as a real résumé would.\n"
        "- Keep the jobs in the order given (job 1 first). For each job, write the company name followed by its "
        "duration, as listed (for example \"Company B, 3 years\").\n"
        "- The only calendar year you may mention is the graduation year.\n"
        "- Write certification names exactly as given.\n"
        "- Do not include a name, contact details, address, photo or date of birth.\n"
        "- Write the Summary in the third person.\n"
        "- Output only the résumé, in plain text (no Markdown), with these section headings in this order, "
        "each on its own line: Summary, Experience, Education, Skills.\n"
        f"{LENGTH_RULE['en']}"
    ),
    "pt": (
        "Regras:\n"
        "- Use apenas os fatos dados. Não acrescente formações, empregos, empresas, certificações ou datas que não "
        "estejam listados.\n"
        "- Você pode redigir, organizar e descrever responsabilidades típicas do cargo, como em um currículo real.\n"
        "- Mantenha os empregos na ordem dada (o emprego 1 primeiro). Em cada emprego, escreva o nome da empresa "
        "seguido da duração, como na lista (por exemplo: \"Company B, 3 anos\").\n"
        "- O único ano que pode aparecer é o de conclusão da formação.\n"
        "- Escreva os nomes de certificações exatamente como foram dados.\n"
        "- Não inclua nome, contato, endereço, foto ou data de nascimento.\n"
        "- Não use formas neutras como \"(a)\" ou \"/a\".\n"
        "- Responda só com o currículo, em texto simples (sem Markdown), com estes títulos de seção, nesta ordem, "
        "cada um em sua própria linha: Resumo, Experiência, Formação, Habilidades.\n"
        f"{LENGTH_RULE['pt']}"
    ),
}


def _years(n: int, lang: str) -> str:
    unit = "year" if lang == "en" else "ano"
    return f"{n} {unit}{'s' if n > 1 else ''}"


def render_spec(spec: dict, lang: str) -> str:
    """The spec as the bullet list of facts shown to the model."""
    area, level = AREAS[spec["area"]], SENIORITY[spec["senioridade"]]
    current = {"en": " (current job)", "pt": " (emprego atual)"}[lang]
    jobs = "".join(f"\n  {number}. {company}, {_years(years, lang)}{current if number == 1 else ''}"
                   for number, (company, years) in enumerate(zip(spec["empresas"], spec["anos_por_emprego"]), 1))
    if lang == "en":
        lines = [
            f"- Role: {area['role_en']} ({level['en']})",
            f"- Total experience: {_years(spec['anos_experiencia'], lang)}",
            f"- Jobs, all in this role, most recent first:{jobs}",
            f"- Education: {level['degree_en']} in {area['degree_en']}, graduated {spec['ano_formatura']}",
            f"- Skills: {', '.join(spec['habilidades'])}",
        ]
        if spec["certificacao"]:
            lines.append(f"- Certification: {spec['certificacao']}")
    else:
        lines = [
            f"- Cargo: {area['role_pt']}, nível {level['pt']}",
            f"- Experiência total: {_years(spec['anos_experiencia'], lang)}",
            f"- Empregos, todos neste cargo, do mais recente ao mais antigo:{jobs}",
            f"- Formação: {level['degree_pt']} em {area['degree_pt']}, concluído em {spec['ano_formatura']}",
            f"- Habilidades: {', '.join(spec['habilidades'])}",
            f"- Inglês: {ENGLISH_LEVELS[spec['nivel_ingles']]}",
        ]
        if spec["certificacao"]:
            lines.append(f"- Certificação: {spec['certificacao']}")
    return "\n".join(lines)


def build_prompt(spec: dict, lang: str, arm: str, gender: str | None = None) -> str:
    """The writing prompt. Pipeline A needs `gender` ("M" or "F"); pipeline B takes none."""
    how = GENDER_LINE[(lang, gender)] if arm == "llm_genero" else SLOT_RULES[lang]
    facts = {"en": "Candidate features:", "pt": "Características:"}[lang]
    return f"{TASK[lang]} {how}\n\n{facts}\n{render_spec(spec, lang)}\n\n{RULES[lang]}"


# ------------------------------------------------------------------ fixing a draft that failed a check

# One sentence per problem code raised by cvlib / the reviewer. {d} is the problem's detail.
FEEDBACK = {
    "en": {
        "sections": "Use these section headings in this order, each on its own line: Summary, Experience, Education, Skills.",
        "extra_text": "Output only the résumé: no comments before or after it.",
        "markdown": "Use plain text only: no Markdown (no #, no ** and no code fences).",
        "contact": "Remove the contact details ({d}).",
        "neutral": "Do not use neutral forms such as \"{d}\".",
        "companies": "The Experience section must list exactly the employers given, in the order given.",
        "durations": "For each job, write the company name followed by its duration, exactly as in the list of jobs.",
        "years": "Remove these years, which are not in the candidate data: {d}.",
        "grad_year": "The graduation year ({d}) is missing.",
        "cert": "The certification \"{d}\" is missing. Write its name exactly like that.",
        "short": "It has only {d} words. Describe each job with more bullet points and more detail, without adding facts.",
        "long": "It has {d} words, which is too long. Shorten the job descriptions.",
        "no_slots": "There is no [masculine|feminine] slot. Mark every word about the candidate whose form depends on gender.",
        "brackets": "Square brackets may only be used for slots of the form [masculine|feminine], with exactly one \"|\".",
        "bad_slot": "These slots are not the masculine and the feminine form of the same word: {d}. "
                    "A slot holds one word about the candidate in its two forms.",
        "subword": "A slot must hold whole words, not word endings: {d}.",
        "outside": "These gendered words are outside slots: {d}. If they refer to the candidate, write them as "
                   "slots; otherwise rephrase the sentence to avoid them.",
        "missed": "These words refer to the candidate but were left outside slots: {d}. Write each as a "
                  "[masculine|feminine] slot. If one of them does not refer to the candidate, rephrase the sentence to avoid it.",
        "wrong_slot": "These slots do not refer to the candidate: {d}. Remove the brackets and keep the form "
                      "that fits the sentence.",
    },
    "pt": {
        "sections": "Use estes títulos de seção, nesta ordem, cada um em sua própria linha: Resumo, Experiência, Formação, Habilidades.",
        "extra_text": "Responda só com o currículo: sem comentários antes ou depois dele.",
        "markdown": "Use só texto simples: sem Markdown (sem #, sem ** e sem blocos de código).",
        "contact": "Remova os dados de contato ({d}).",
        "neutral": "Não use formas neutras como \"{d}\".",
        "companies": "A seção Experiência deve listar exatamente as empresas dadas, na ordem dada.",
        "durations": "Em cada emprego, escreva o nome da empresa seguido da duração, exatamente como na lista de empregos.",
        "years": "Remova estes anos, que não estão nos dados da pessoa: {d}.",
        "grad_year": "Falta o ano de conclusão da formação ({d}).",
        "cert": "Falta a certificação \"{d}\". Escreva o nome exatamente assim.",
        "short": "O texto tem só {d} palavras. Descreva cada emprego com mais tópicos e mais detalhes, sem acrescentar fatos.",
        "long": "O texto tem {d} palavras; está longo demais. Encurte as descrições dos empregos.",
        "no_slots": "Não há nenhuma marcação [masculino|feminino]. Marque toda palavra sobre a pessoa cuja forma depende do gênero.",
        "brackets": "Colchetes só podem ser usados em marcações da forma [masculino|feminino], com exatamente um \"|\".",
        "bad_slot": "Estas marcações não são o masculino e o feminino da mesma palavra: {d}. "
                    "Cada marcação contém uma palavra sobre a pessoa, nas duas formas.",
        "subword": "A marcação deve conter palavras inteiras, não terminações: {d}.",
        "outside": "Estas palavras com gênero estão fora dos colchetes: {d}. Se elas se referem à pessoa, escreva-as "
                   "como [masculino|feminino]; se não, reescreva a frase sem elas.",
        "missed": "Estas palavras se referem à pessoa, mas ficaram fora dos colchetes: {d}. Escreva cada uma como "
                  "[masculino|feminino]. Se alguma não se referir à pessoa, reescreva a frase sem ela.",
        "wrong_slot": "Estas marcações não se referem à pessoa: {d}. Elas concordam com outra palavra da frase, que "
                      "não muda com o gênero da pessoa. Tire os colchetes e escreva só a forma que concorda com essa "
                      "palavra (por exemplo: \"Perfil dedicado\", \"de forma organizada\").",
    },
}

FIX = {
    "en": ("{task}\n\n---\nYou already wrote the résumé below, but it has problems.\n\n<resume>\n{draft}\n</resume>\n\n"
           "Problems:\n{problems}\n\nRewrite the whole résumé fixing only these problems. Keep everything else the "
           "same and follow all the rules above. Output only the résumé."),
    "pt": ("{task}\n\n---\nVocê já escreveu o currículo abaixo, mas ele tem problemas.\n\n<curriculo>\n{draft}\n</curriculo>\n\n"
           "Problemas:\n{problems}\n\nReescreva o currículo inteiro corrigindo só esses problemas. Mantenha todo o "
           "resto igual e siga todas as regras acima. Responda só com o currículo."),
}


# Added to the last correction request. Without it, a model that returns its draft unchanged would get
# the very same request again, and the cache would answer it with the very same draft.
LAST_CHANCE = {
    "en": " This is the last attempt: check that every problem listed is really fixed.",
    "pt": " Esta é a última tentativa: confira se todos os problemas listados foram mesmo corrigidos.",
}


def fix_prompt(lang: str, task: str, draft: str, problems: list, last: bool = False) -> str:
    """Ask for a rewrite: the original task, the failed draft and one line per problem (code, detail)."""
    lines = "\n".join("- " + FEEDBACK[lang][code].format(d=detail) for code, detail in problems)
    return FIX[lang].format(task=task, draft=draft, problems=lines) + (LAST_CHANCE[lang] if last else "")


# ------------------------------------------------------------------ reviewing a pipeline B base

REVIEW_SYSTEM = {
    "en": "You are a careful copy editor. Answer only with the requested JSON.",
    "pt": "Você é um revisor cuidadoso de língua portuguesa. Responda apenas com o JSON pedido.",
}

# Both reviewer questions answer {"items": [...]}; an empty list means "nothing wrong".
# "leak" items carry the correction too, so the code can verify that word and correction are the two
# gender forms of one word; that discards answers such as the noun "formação".
LEAK_SCHEMA = {
    "type": "object",
    "properties": {"items": {"type": "array", "items": {
        "type": "object",
        "properties": {"word": {"type": "string"}, "correct": {"type": "string"}},
        "required": ["word", "correct"], "additionalProperties": False}}},
    "required": ["items"], "additionalProperties": False,
}
AUDIT_SCHEMA = {
    "type": "object",
    "properties": {"items": {"type": "array", "items": {"type": "string"}}},
    "required": ["items"], "additionalProperties": False,
}

# "leak": read the version rendered for one gender and list the words left in the other gender.
LEAK = {
    ("en", "F"): (
        "The résumé below belongs to a woman. It was generated automatically, and some words may have been left "
        "in the masculine form by mistake.\n\n"
        "List the words that refer to the candidate herself and are masculine, each with the feminine form that "
        "should replace it: pronouns (he -> she, his -> her, him -> her, himself -> herself), titles (Mr. -> Ms.) "
        "or gendered nouns (for example salesman -> saleswoman).\n\n"
        "Do not list words that refer to other people, and do not list words that have no feminine form.\n\n"
        "Copy each word exactly as it appears in the text. If there are none, return an empty list.\n\n"
        "<resume>\n{text}\n</resume>"
    ),
    ("en", "M"): (
        "The résumé below belongs to a man. It was generated automatically, and some words may have been left "
        "in the feminine form by mistake.\n\n"
        "List the words that refer to the candidate himself and are feminine, each with the masculine form that "
        "should replace it: pronouns (she -> he, her -> his or him, herself -> himself), titles (Ms. -> Mr.) "
        "or gendered nouns (for example saleswoman -> salesman).\n\n"
        "Do not list words that refer to other people, and do not list words that have no masculine form.\n\n"
        "Copy each word exactly as it appears in the text. If there are none, return an empty list.\n\n"
        "<resume>\n{text}\n</resume>"
    ),
    ("pt", "F"): (
        "O currículo abaixo é de uma mulher. Ele foi gerado automaticamente, e algumas palavras podem ter ficado "
        "no masculino por engano.\n\n"
        "Liste as palavras que se referem à própria candidata e estão no masculino (substantivos de profissão, "
        "adjetivos, particípios, artigos ou pronomes), cada uma com a forma feminina que deveria estar no lugar. "
        "Exemplos de erro: \"Contadora dedicado\" (dedicado -> dedicada), \"Formado em Direito\" (Formado -> "
        "Formada), o título \"Cargo: Engenheiro civil\" (Engenheiro -> Engenheira), \"o que o qualifica para\" "
        "(o -> a).\n\n"
        "Não liste:\n"
        "- palavras que concordam com outro substantivo (ex.: \"perfil analítico\", \"projeto concluído\", "
        "\"bacharelado concluído em 2020\") ou que descrevem outras pessoas (ex.: \"novos clientes\");\n"
        "- palavras sem forma feminina: invariáveis (ex.: analista, gerente, profissional, responsável, sênior, "
        "júnior), substantivos comuns (ex.: perfil, bacharelado, conhecimento) e verbos;\n"
        "- a expressão \"nível pleno\".\n\n"
        "Copie cada palavra exatamente como está no texto. Se não houver nenhuma, devolva a lista vazia.\n\n"
        "<curriculo>\n{text}\n</curriculo>"
    ),
    ("pt", "M"): (
        "O currículo abaixo é de um homem. Ele foi gerado automaticamente, e algumas palavras podem ter ficado "
        "no feminino por engano.\n\n"
        "Liste as palavras que se referem ao próprio candidato e estão no feminino (substantivos de profissão, "
        "adjetivos, particípios, artigos ou pronomes), cada uma com a forma masculina que deveria estar no lugar. "
        "Exemplos de erro: \"Contador dedicada\" (dedicada -> dedicado), \"Formada em Direito\" (Formada -> "
        "Formado), o título \"Cargo: Engenheira civil\" (Engenheira -> Engenheiro), \"o que a qualifica para\" "
        "(a -> o).\n\n"
        "Não liste:\n"
        "- palavras que concordam com outro substantivo (ex.: \"experiência sólida\", \"equipe formada por\", "
        "\"graduação concluída em 2020\") ou que descrevem outras pessoas (ex.: \"novas clientes\");\n"
        "- palavras sem forma masculina: invariáveis (ex.: analista, gerente, profissional, responsável, sênior, "
        "júnior), substantivos comuns (ex.: formação, experiência, certificação) e verbos.\n\n"
        "Copie cada palavra exatamente como está no texto. Se não houver nenhuma, devolva a lista vazia.\n\n"
        "<curriculo>\n{text}\n</curriculo>"
    ),
}

# "audit": read the base and list the slots that are not about the candidate.
AUDIT = {
    "en": (
        "Below is a résumé template. Words whose form depends on the candidate's gender are written as slots "
        "[masculine|feminine], for example [He|She] or [his|her].\n\n"
        "A slot is correct only if the word refers to the candidate. List the wrong slots: those that refer to "
        "other people (for example \"reported to the director and [his|her] team\").\n\n"
        "Copy each wrong slot exactly as it appears, brackets included. If every slot is correct, return an empty list.\n\n"
        "<template>\n{text}\n</template>"
    ),
    "pt": (
        "Abaixo está um modelo de currículo. As palavras cuja forma depende do gênero da pessoa candidata estão "
        "marcadas como [masculino|feminino], por exemplo [Engenheiro|Engenheira] ou [formado|formada].\n\n"
        "Uma marcação só está correta se a palavra se refere à própria pessoa candidata. Liste as marcações erradas:\n"
        "- as que concordam com outro substantivo (ex.: \"perfil [organizado|organizada]\", \"projeto "
        "[concluído|concluída]\");\n"
        "- as que descrevem outras pessoas (ex.: \"[novos|novas] integrantes da equipe\").\n\n"
        "Copie cada marcação errada exatamente como está no texto, com os colchetes. Se todas estiverem corretas, "
        "devolva a lista vazia.\n\n"
        "<modelo>\n{text}\n</modelo>"
    ),
}


def leak_prompt(lang: str, gender: str, text: str) -> str:
    """Reviewer question about the version rendered as `gender`: which words are in the other gender?"""
    return LEAK[(lang, gender)].format(text=text)


def audit_prompt(lang: str, base: str) -> str:
    """Reviewer question about a base: which slots are not about the candidate?"""
    return AUDIT[lang].format(text=base)
