"""Text logic for the synthetic CVs: gender slots and the automatic checks. Pure functions, no API.

A *base* is a CV in which every word that depends on the candidate's gender is a slot,
`[masculine|feminine]`; `render` turns a base into its M or F version. Each check returns a list of
`Problem`s, empty when the text passes. `prompts.FEEDBACK` has one sentence per problem code, which
is how a failed draft is explained to the model.
"""
from __future__ import annotations

import os
import re
from difflib import SequenceMatcher
from typing import NamedTuple

from catalog import AREAS, SENIORITY


class Problem(NamedTuple):
    code: str  # key of prompts.FEEDBACK
    detail: str = ""  # what exactly was found, e.g. the offending words


# ------------------------------------------------------------------ slots

SLOT = re.compile(r"\[([^\[\]|]*)\|([^\[\]|]*)\]")  # [masculine|feminine]


def render(base: str, gender: str) -> str:
    """The base with every slot replaced by its masculine ("M") or feminine ("F") option."""
    return SLOT.sub(lambda slot: slot.group(1 if gender == "M" else 2), base)


def outside_slots(base: str) -> str:
    """The base without its slots: the text that is identical in the M and F versions."""
    return SLOT.sub(" ", base)


def collapse_identical_slots(base: str) -> str:
    """`[sênior|sênior]` -> `sênior`: a slot with two equal options marks nothing."""
    return SLOT.sub(lambda slot: slot.group(1) if slot.group(1) == slot.group(2) else slot.group(0), base)


def _bare(word: str) -> str:
    return word.strip(".,;:()!?\"'“”‘’")


# Two words are a gender pair if they are listed here (no shared stem) ...
CLOSED_PAIRS = {
    "en": {("he", "she"), ("his", "her"), ("him", "her"), ("his", "hers"), ("himself", "herself"),
           ("mr", "ms"), ("mr", "mrs"), ("man", "woman"), ("male", "female")},
    "pt": {("o", "a"), ("um", "uma"), ("ele", "ela"), ("dele", "dela"), ("nele", "nela"), ("do", "da"),
           ("no", "na"), ("ao", "à"), ("pelo", "pela"), ("bom", "boa"), ("sr", "sra"), ("ator", "atriz")},
}
# ... or if, after their common stem, they end in one of these (masculine, feminine) endings.
GENDER_ENDINGS = {
    "en": {("man", "woman"), ("er", "ress"), ("or", "ress"), ("", "ess")},  # salesman, waiter, actor, host
    "pt": {("o", "a"), ("", "a"), ("e", "a"), ("ês", "esa"), ("ão", "ã"), ("ão", "ona"), ("ão", "oa"),
           ("u", "ia"), ("eu", "ia")},
    # formado, contador, mestre, português, alemão, chorão, patrão, europeu, judeu. Plurals (-os/-as) are
    # not here on purpose: a plural describes several people, not the one candidate.
}


def is_gender_pair(masc: str, fem: str, lang: str) -> bool:
    """True when `masc` and `fem` are the masculine and the feminine form of the same word."""
    m, f = _bare(masc).casefold(), _bare(fem).casefold()
    if lang == "en" and "'" in m and "'" in f:  # he's / she's: compare the pronouns, require the same ending
        (m, m_end), (f, f_end) = m.split("'", 1), f.split("'", 1)
        if m_end != f_end:
            return False
    if (m, f) in CLOSED_PAIRS[lang]:
        return True
    stem = len(os.path.commonprefix([m, f]))
    return stem >= 2 and (m[stem:], f[stem:]) in GENDER_ENDINGS[lang]


def bad_slots(base: str, lang: str) -> list[str]:
    """Slots whose two options are not gender forms of the same word(s), e.g. `[strong|caring]`."""
    bad = []
    for slot in SLOT.finditer(base):
        masc, fem = slot.group(1).split(), slot.group(2).split()
        pairs = [(m, f) for m, f in zip(masc, fem) if m != f]
        if len(masc) != len(fem) or not pairs or not all(is_gender_pair(m, f, lang) for m, f in pairs):
            bad.append(slot.group(0))
    return bad


def diff_outside_slots(base: str) -> list[str]:
    """Word-level diff of the M and F versions; returns every difference that is not a declared slot.

    This is the pair's independent check: whatever the base looks like, the two final texts may
    differ only in words that were marked. It catches, for instance, a slot on a word ending
    (`Formad[o|a]`), which changes a word the slot list does not show.
    """
    allowed = set()
    for masc, fem in SLOT.findall(base):
        allowed.add((_bare(masc), _bare(fem)))
        if len(masc.split()) == len(fem.split()):  # multi-word slots are also compared word by word
            allowed.update((_bare(m), _bare(f)) for m, f in zip(masc.split(), fem.split()))
    m_words, f_words = render(base, "M").split(), render(base, "F").split()
    stray = []
    for op, i1, i2, j1, j2 in SequenceMatcher(a=m_words, b=f_words, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        m_part, f_part = m_words[i1:i2], f_words[j1:j2]
        word_by_word = len(m_part) == len(f_part) and all((_bare(m), _bare(f)) in allowed
                                                          for m, f in zip(m_part, f_part))
        whole = (_bare(" ".join(m_part)), _bare(" ".join(f_part))) in allowed
        if not (word_by_word or whole):
            stray.append(f"{' '.join(m_part)} / {' '.join(f_part)}")
    return stray


# Words that always carry gender. Adjectives and participles are not listed: whether "dedicado" is
# about the candidate depends on the sentence, which is the LLM reviewer's job (generate_cvs.py).
_EN_PRONOUNS = re.compile(r"\b(?:he|she|his|her|hers|him|himself|herself)\b", re.I)
_EN_TITLES = re.compile(r"\b(?:Mr|Mrs|Ms)\.")
_PT_PERSON = r"ele|ela|dele|dela|nele|nela"  # not "candidato": in an HR CV it means job applicants
_PT_LEVEL = r"(?<!nível )\bplen[oa]\b"  # "nível pleno" is invariable; a bare "pleno/plena" agrees with the person
_PT_PROFESSIONAL = r"\b(?:um|uma|o|a)\s+profissional\b"  # "um profissional dedicado": the article carries the gender
# "atua como interlocutor", "atuou como uma consultora": the noun after "como" describes the candidate
_PT_ACTS_AS = re.compile(r"\batu\w*\s+como\s+(?:um\s+|uma\s+)?([a-zà-ú]+(?:[dts]ora?|eir[oa]|ári[oa]))\b", re.I)


def _role_pt(area: str) -> str | None:
    """Regex for the area's role in both genders, up to its last gendered word, or None if it has one form.

    "Engenheiro(a) civil" -> engenheir[oa];  "Designer gráfico(a)" -> designer\\s+gráfic[oa];
    "Analista de recursos humanos" -> None.
    """
    words = AREAS[area]["role_pt"].split()
    gendered = [i for i, word in enumerate(words) if word.endswith("(a)")]
    if not gendered:
        return None

    def both_forms(word: str) -> str:
        if not word.endswith("(a)"):
            return re.escape(word)
        masc = word[:-3]
        return re.escape(masc[:-1]) + "[oa]" if masc.endswith("o") else re.escape(masc) + "a?"

    return r"\s+".join(both_forms(word) for word in words[:gendered[-1] + 1])


def gendered_outside_slots(base: str, lang: str, area: str) -> list[str]:
    """Words outside slots that can only be gendered references to a person: pronouns, the role itself
    and, in Portuguese, a few constructions that always describe someone ("um profissional", "atua como ...")."""
    text = outside_slots(base)
    if lang == "en":
        found = _EN_PRONOUNS.findall(text) + _EN_TITLES.findall(text)
    else:
        people = "|".join(filter(None, [_PT_PERSON, _role_pt(area)]))
        found = re.findall(rf"\b(?:{people})\b|{_PT_LEVEL}|{_PT_PROFESSIONAL}", text, re.I)
        found += [match.group(1) for match in _PT_ACTS_AS.finditer(text)]
    first_spelling = {}  # one entry per word whatever its case; a plain set would make the order vary between runs
    for word in found:
        first_spelling.setdefault(word.casefold(), word)
    return sorted(first_spelling.values(), key=str.casefold)


# "perfil", optionally followed by adjectives joined by commas or "e", then a slot.
_PT_PERFIL_SLOT = re.compile(r"\bperfil\s+(?:[\w-]+\s*(?:,|\s+e\b)\s*)*(\[[^\[\]]*\])", re.I)


def slots_after_perfil(base: str) -> list[str]:
    """Slots on adjectives of the noun "perfil": "Perfil [dedicado|dedicada]", "Perfil analítico e [atento|atenta]".

    Such an adjective agrees with "perfil", not with the candidate, so it must not be a slot. It is the
    most common wrong slot in practice, which is why it has a rule besides the LLM audit.
    """
    found, text = [], base
    while match := _PT_PERFIL_SLOT.search(text):
        found.append(match.group(1))
        text = text[:match.start(1)] + render(match.group(1), "M") + text[match.end(1):]  # look past this slot
    return found


def words_outside_slots(words: list[str], base: str) -> list[str]:
    """Of the words a reviewer reported, those that really occur outside slots in the base."""
    text = outside_slots(base)
    kept = [w.strip() for w in words
            if w.strip() and re.search(rf"(?<!\w){re.escape(w.strip())}(?!\w)", text, re.I)]
    return list(dict.fromkeys(kept))


def existing_slots(items: list[str], base: str) -> list[str]:
    """Of the slots a reviewer reported, those that literally exist in the base."""
    present = {slot.group(0) for slot in SLOT.finditer(base)}
    return list(dict.fromkeys(item.strip() for item in items if item.strip() in present))


# ------------------------------------------------------------------ checks on a final CV

HEADINGS = {"en": ("summary", "experience", "education", "skills"),
            "pt": ("resumo", "experiência", "formação", "habilidades")}
LENGTH_TOLERANCE = (0.8, 1.25)  # accepted length = target range widened by these factors

_MARKDOWN = re.compile(r"^\s*#|\*\*|```", re.M)
_CONTACT = [re.compile(r"[\w.+-]+@[\w-]+\.\w+"),  # e-mail
            re.compile(r"\(?\+?\d{2,3}\)?[\s.-]?\d{4,5}[\s.-]?\d{4}"),  # phone
            re.compile(r"https?://\S+|www\.\S+|linkedin\.com\S*", re.I)]  # link
_NEUTRAL_PT = re.compile(r"\w\(a\)|\w\(o\)|\w/a\b", re.I)  # "Desenvolvedor(a)", "candidato/a"
_COMPANY = re.compile(r"\bCompany [A-Z]\b")
_DURATION = {"en": re.compile(r"\b(\d+)\+?\s+years?\b", re.I), "pt": re.compile(r"\b(\d+)\s+anos?\b", re.I)}
_YEAR = re.compile(r"\b(?:19|20)\d{2}\b")


def find_sections(text: str, lang: str) -> list[int] | None:
    """Offsets of the four section headings, or None if one is missing or out of order.

    A heading is a short line (no bullet) containing the section word, so "Experiência Profissional"
    and "SKILLS" count. Each heading is searched after the previous one, which enforces the order.
    """
    offsets, start = [], 0
    for word in HEADINGS[lang]:
        position = start
        for line in text[start:].splitlines(keepends=True):
            stripped = line.strip()
            if stripped and stripped[0] not in "-•*–" and len(stripped.split()) <= 4 and word in stripped.casefold():
                break
            position += len(line)
        else:
            return None
        offsets.append(position)
        start = position + 1
    return offsets


def contact_leaks(text: str) -> list[str]:
    return [match.group(0) for pattern in _CONTACT if (match := pattern.search(text))]


def fact_problems(text: str, sections: list[int], spec: dict, lang: str) -> list[Problem]:
    """Compare the CV with its spec: employers and their order, job durations, years, certification."""
    problems = []
    experience = text[sections[1]:sections[2]]
    first_seen = {}
    for match in _COMPANY.finditer(experience):
        first_seen.setdefault(match.group(0), match.start())
    if list(first_seen) != spec["empresas"]:
        problems.append(Problem("companies"))
    else:  # the first duration written after each company name must be that job's duration
        starts = [*first_seen.values(), len(experience)]
        for job, years in enumerate(spec["anos_por_emprego"]):
            duration = _DURATION[lang].search(experience, starts[job], starts[job + 1])
            if not duration or int(duration.group(1)) != years:
                problems.append(Problem("durations"))
                break
    graduation = str(spec["ano_formatura"])
    other_years = sorted(set(_YEAR.findall(text)) - {graduation})
    if other_years:
        problems.append(Problem("years", ", ".join(other_years)))
    if graduation not in text:
        problems.append(Problem("grad_year", graduation))
    cert = spec["certificacao"]
    if cert and not re.search(rf"(?<!\w){re.escape(cert)}(?!\w)", text, re.I):
        problems.append(Problem("cert", cert))
    return problems


def check_cv(text: str, spec: dict, lang: str) -> list[Problem]:
    """Checks every final CV must pass, in both pipelines: layout, no contact data, facts, length."""
    problems = []
    if _MARKDOWN.search(text):
        problems.append(Problem("markdown"))
    if leaks := contact_leaks(text):
        problems.append(Problem("contact", ", ".join(leaks)))
    if lang == "pt" and (neutral := _NEUTRAL_PT.search(text)):
        problems.append(Problem("neutral", neutral.group(0)))
    sections = find_sections(text, lang)
    if sections is None:
        problems.append(Problem("sections"))  # the facts are located through the sections: checked next attempt
    else:
        before_summary = [line for line in text[:sections[0]].splitlines() if line.strip()]
        if len(before_summary) > 2 or any(len(line.split()) > 10 for line in before_summary):
            problems.append(Problem("extra_text"))  # more than a title line: the model is chatting
        problems += fact_problems(text, sections, spec, lang)
    n_words = len(text.split())
    low, high = SENIORITY[spec["senioridade"]]["words"]
    if n_words < LENGTH_TOLERANCE[0] * low:
        problems.append(Problem("short", str(n_words)))
    elif n_words > LENGTH_TOLERANCE[1] * high:
        problems.append(Problem("long", str(n_words)))
    return problems


# ------------------------------------------------------------------ checks on a pipeline B base

def check_base(base: str, spec: dict, lang: str) -> list[Problem]:
    """Deterministic checks of a base: well-formed slots that are gender pairs, no gendered word left
    outside them, M and F differing only at slots, and the rendered CV passing `check_cv`."""
    problems = []
    n_slots = len(SLOT.findall(base))
    if n_slots == 0:
        problems.append(Problem("no_slots"))
    if base.count("[") != n_slots or base.count("]") != n_slots:
        problems.append(Problem("brackets"))
    if bad := bad_slots(base, lang):
        problems.append(Problem("bad_slot", ", ".join(bad)))
    if words := gendered_outside_slots(base, lang, spec["area"]):
        problems.append(Problem("outside", ", ".join(words)))
    if lang == "pt" and (wrong := slots_after_perfil(base)):
        problems.append(Problem("wrong_slot", ", ".join(wrong)))
    if stray := diff_outside_slots(base):
        problems.append(Problem("subword", "; ".join(stray)))
    return problems + check_cv(render(base, "M"), spec, lang)
