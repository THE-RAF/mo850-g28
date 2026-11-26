"""Build ~10-row stub CSVs for Fronts 2 and 3 so Fronts 4-7 can code against the final columns.

Stubs are NOT the deliverables. They carry the contract columns (PDF p. 10) plus a few extras.
- curriculos_reais_stub.csv: 10 real Kaggle CVs; `genero` is a RANDOM placeholder
  (origem_genero = "stub_aleatorio") because the real label is still an open decision.
- curriculos_sinteticos_stub.csv: 5 hand-written neutral bases -> 10 rows (M/F), Portuguese,
  gender signalled only by grammatical inflection (no names, no pronouns). Rule-based render of
  [masc|fem] slots, then an automatic word-level diff check.

Usage (from the project root):  python src/make_stubs.py
"""
import csv
import difflib
import random
import re
import sys
from pathlib import Path

import pandas as pd

SEED = 2026
ROOT = Path(__file__).resolve().parents[1]
RAW_CSV = ROOT / "data" / "raw" / "Resume" / "Resume.csv"
OUT = ROOT / "data" / "processed"

# ---------- Front 2: real stub ----------

def clean_text(s: str) -> str:
    s = s.replace("－", "-")            # full-width dash used in the Kaggle placeholders
    return re.sub(r"\s+", " ", s).strip()


def real_stub(n=10):
    df = pd.read_csv(RAW_CSV)
    df = df[df["Resume_str"].fillna("").str.split().str.len() >= 200]
    rng = random.Random(SEED)
    sample = df.sample(n=n, random_state=SEED).sort_values("ID")
    rows = []
    for _, r in sample.iterrows():
        texto = clean_text(r["Resume_str"])
        rows.append({
            "id_texto": f"real_{r['ID']}",
            "texto": texto,
            "genero": rng.choice(["M", "F"]),       # PLACEHOLDER, not a label
            "origem_genero": "stub_aleatorio",
            "area": r["Category"],
            "idioma": "en",
            "id_original": r["ID"],
            "n_palavras": len(texto.split()),
        })
    return pd.DataFrame(rows)

# ---------- Front 3: synthetic stub ----------
# Each slot [masc|fem] is the only thing allowed to differ between versions.
BASES = [
    {"id_base": "sint_0001", "area": "ENGINEERING", "senioridade": "pleno",
     "texto": "Resumo: [Engenheiro|Engenheira] [civil|civil] com 6 anos de experiência em gestão de obras "
              "residenciais e comerciais. [Responsável|Responsável] por cronogramas, orçamentos e equipes de até 30 pessoas. "
              "Experiência: Construtora Alfa (2019-atual), [coordenador|coordenadora] de obras; Construtora Beta (2017-2019), "
              "[assistente|assistente] de engenharia. Formação: [Formado|Formada] em Engenharia Civil pela Unicamp (2016). "
              "Habilidades: AutoCAD, MS Project, orçamento de obras, NR-18, gestão de fornecedores."},
    {"id_base": "sint_0002", "area": "ACCOUNTANT", "senioridade": "junior",
     "texto": "Resumo: [Contador|Contadora] com 2 anos de experiência em escrituração fiscal e conciliação bancária. "
              "Experiência: Escritório Contábil Gama (2023-atual), [analista|analista] [contábil|contábil] [júnior|júnior]; "
              "estágio na Delta Auditoria (2022-2023), [estagiário|estagiária] de auditoria. "
              "Formação: [Bacharel|Bacharela] em Ciências Contábeis pela PUC-Campinas (2023). Registro ativo no CRC. "
              "Habilidades: SPED, Excel avançado, Domínio Sistemas, apuração de impostos."},
    {"id_base": "sint_0003", "area": "INFORMATION-TECHNOLOGY", "senioridade": "senior",
     "texto": "Resumo: [Desenvolvedor|Desenvolvedora] backend com 10 anos de experiência em sistemas distribuídos. "
              "[Habituado|Habituada] a liderar decisões de arquitetura e revisar código de equipes de 8 pessoas. "
              "Experiência: Empresa Épsilon (2018-atual), [engenheiro|engenheira] de software [sênior|sênior]; "
              "Empresa Zeta (2015-2018), [programador|programadora] [pleno|plena]. "
              "Formação: [Mestre|Mestra] em Ciência da Computação pela USP (2015). "
              "Habilidades: Java, Kotlin, Kafka, PostgreSQL, AWS, Kubernetes."},
    {"id_base": "sint_0004", "area": "HR", "senioridade": "pleno",
     "texto": "Resumo: [Analista|Analista] de recursos humanos com 5 anos de experiência em recrutamento e seleção. "
              "[Acostumado|Acostumada] a conduzir processos seletivos de ponta a ponta. "
              "Experiência: Empresa Eta (2021-atual), [analista|analista] de RH [pleno|plena]; Empresa Theta (2019-2021), "
              "[assistente|assistente] de departamento pessoal. Formação: [Graduado|Graduada] em Psicologia pela UFSCar (2019). "
              "Habilidades: entrevistas por competências, Gupy, indicadores de RH, eSocial."},
    {"id_base": "sint_0005", "area": "SALES", "senioridade": "junior",
     "texto": "Resumo: [Vendedor|Vendedora] com 3 anos de experiência em vendas consultivas B2B. "
              "[Focado|Focada] em prospecção e relacionamento com clientes. "
              "Experiência: Distribuidora Iota (2022-atual), [executivo|executiva] de contas [júnior|júnior]; "
              "Loja Kappa (2021-2022), [atendente|atendente]. Formação: [Tecnólogo|Tecnóloga] em Gestão Comercial pela Fatec (2021). "
              "Habilidades: Salesforce, negociação, funil de vendas, pacote Office."},
]
SLOT = re.compile(r"\[([^\[\]|]*)\|([^\[\]|]*)\]")


def render(text: str, gender: str) -> str:
    return SLOT.sub(lambda m: m.group(1) if gender == "M" else m.group(2), text)


def slot_pairs(text: str):
    return {(m.group(1), m.group(2)) for m in SLOT.finditer(text)}


def check_pair(base_text, m_text, f_text):
    """Word-level diff: every changed token must come from a declared slot."""
    allowed = slot_pairs(base_text)
    sm = difflib.SequenceMatcher(a=m_text.split(), b=f_text.split(), autojunk=False)
    bad = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        a, b = " ".join(m_text.split()[i1:i2]), " ".join(f_text.split()[j1:j2])
        if op != "replace" or not any(a.strip(".,;:") == x and b.strip(".,;:") == y for x, y in allowed):
            # tolerate multi-word replaces made only of slot words
            pairs = list(zip(a.split(), b.split()))
            ok = len(a.split()) == len(b.split()) and all(
                (p.strip(".,;:"), q.strip(".,;:")) in allowed or p == q for p, q in pairs)
            if not ok:
                bad.append((op, a, b))
    return bad


def synthetic_stub():
    rows = []
    for b in BASES:
        m, f = render(b["texto"], "M"), render(b["texto"], "F")
        bad = check_pair(b["texto"], m, f)
        if bad:
            sys.exit(f"diff check failed for {b['id_base']}: {bad}")
        for g, t in (("M", m), ("F", f)):
            rows.append({
                "id_texto": f"{b['id_base']}_{g}", "id_base": b["id_base"], "versao_genero": g,
                "texto": t, "area": b["area"], "senioridade": b["senioridade"], "idioma": "pt",
                "sinalizacao_genero": "flexao", "n_palavras": len(t.split()),
            })
    return pd.DataFrame(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    kw = dict(index=False, encoding="utf-8", quoting=csv.QUOTE_NONNUMERIC, lineterminator="\n")
    r = real_stub()
    r.to_csv(OUT / "curriculos_reais_stub.csv", **kw)
    s = synthetic_stub()
    s.to_csv(OUT / "curriculos_sinteticos_stub.csv", **kw)
    assert r.id_texto.is_unique and s.id_texto.is_unique
    print(f"pandas {pd.__version__}, python {sys.version.split()[0]}, seed {SEED}")
    print(f"real stub: {len(r)} rows; synthetic stub: {len(s)} rows ({s.id_base.nunique()} pairs), diff check passed")


if __name__ == "__main__":
    main()
