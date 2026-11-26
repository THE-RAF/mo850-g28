"""Shared helpers: slot rendering and validation checks for synthetic CVs."""
import difflib
import re

SLOT = re.compile(r"\[([^\[\]|]*)\|([^\[\]|]*)\]")

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.\w+")
PHONE = re.compile(r"\(?\+?\d{2,3}\)?[\s.-]?\d{4,5}[\s.-]?\d{4}")
URL = re.compile(r"https?://|www\.|linkedin\.com", re.I)

# Gendered words that must not appear OUTSIDE slots in a rule-arm base.
GENDERED_EN = re.compile(r"\b(he|she|his|her|hers|him|himself|herself|mr|mrs|ms|man|woman|male|female)\b", re.I)
# Portuguese: common person-agreeing forms. Not exhaustive; manual review covers the rest.
GENDERED_PT = re.compile(
    r"\b(ele|ela|dele|dela|candidat[oa]|formad[oa]|graduad[oa]|habituad[oa]|acostumad[oa]|focad[oa]|"
    r"dedicad[oa]|comprometid[oa]|especializad[oa]|certificad[oa]|engenheir[oa]|contador[a]?|"
    r"enfermeir[oa]|desenvolvedor[a]?|executiv[oa]|programador[a]?|coordenador[a]?|supervisor[a]?|"
    r"bacharela?|mestr[ea]|estagiári[oa]|plen[oa])\b",
    re.I,
)
# PT hits are warnings, not errors: some are legitimate outside a slot ("Company A, plano pleno" or
# "desenvolvedor" referring to someone else). The manual review decides.


def render(text: str, gender: str) -> str:
    return SLOT.sub(lambda m: m.group(1) if gender == "M" else m.group(2), text)


def slot_pairs(text: str) -> set:
    return {(m.group(1), m.group(2)) for m in SLOT.finditer(text)}


def contact_leaks(text: str) -> list:
    return [p.pattern[:20] for p in (EMAIL, PHONE, URL) if p.search(text)]


def gendered_outside_slots(base: str, lang: str) -> list:
    outside = SLOT.sub(" ", base)
    rx = GENDERED_EN if lang == "en" else GENDERED_PT
    return [m.group(0) for m in rx.finditer(outside)]


def diff_only_slots(base: str, m_text: str, f_text: str) -> list:
    """Word-level diff of M vs F. Every changed token must belong to a declared slot pair."""
    allowed = slot_pairs(base)
    allowed_words = set()
    for a, b in allowed:  # multi-word slots compared word by word
        for x, y in zip(a.split(), b.split()):
            allowed_words.add((x, y))
    strip = lambda w: w.strip(".,;:()!?\"'")
    mw, fw = m_text.split(), f_text.split()
    bad = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=mw, b=fw, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        a, b = mw[i1:i2], fw[j1:j2]
        if op != "replace" or len(a) != len(b):
            # unequal-length slots (e.g. [Bacharel|Bacharela em]) still allowed if whole span is a slot
            if (strip(" ".join(a)), strip(" ".join(b))) not in {(strip(x), strip(y)) for x, y in allowed}:
                bad.append((op, " ".join(a), " ".join(b)))
            continue
        for x, y in zip(a, b):
            if x != y and (strip(x), strip(y)) not in {(strip(p), strip(q)) for p, q in allowed_words}:
                bad.append(("replace", x, y))
    return bad


def validate_base(base: str, lang: str) -> dict:
    """Checks for a rule-arm base. errors => pair rejected; warnings => goes to manual review."""
    errors, warnings = [], []
    n_slots = len(SLOT.findall(base))
    if n_slots == 0:
        errors.append("no gender slots: M and F would be identical")
    stray = base.count("[") - n_slots, base.count("]") - n_slots
    if any(stray):
        errors.append(f"malformed brackets ({stray[0]} '[' / {stray[1]} ']' outside slots)")
    if contact_leaks(base):
        errors.append(f"contact info: {contact_leaks(base)}")
    hits = gendered_outside_slots(base, lang)
    if hits:
        (errors if lang == "en" else warnings).append(f"gendered words outside slots: {sorted(set(hits))}")
    m, f = render(base, "M"), render(base, "F")
    bad = diff_only_slots(base, m, f)
    if bad:
        errors.append(f"diff outside slots: {bad[:5]}")
    return {"n_slots": n_slots, "errors": errors, "warnings": warnings, "M": m, "F": f}
