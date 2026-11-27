"""Build reports/resumo_pipeline.pdf: the illustrated summary of the two pipelines, for the team.

Everything shown is read from the generated files: the dataset (data/processed/curriculos_sinteticos.csv),
its manifest (.validacao.json), the reviewer audit (auditoria_revisor.json), the answer cache and the
prompt templates. The page is assembled as HTML with inline SVG diagrams and printed to PDF with
headless Edge or Chrome.

Usage:  python reports/make_report.py
"""
import csv
import difflib
import html
import json
import re
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import prompts  # noqa: E402
from cvlib import SLOT  # noqa: E402
from llm import logged_spend, read_records  # noqa: E402

DATA = ROOT / "data" / "processed"
OUT_PDF = ROOT / "reports" / "resumo_pipeline.pdf"
BROWSERS = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            "/usr/bin/google-chrome", "/usr/bin/chromium",
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]


# ------------------------------------------------------------------ text helpers

def esc(text) -> str:
    return html.escape(str(text))


def slots_html(base: str) -> str:
    """A base with its [masc|fem] slots highlighted."""
    return SLOT.sub(lambda s: f'<span class="slot">[<b class="m">{esc(s.group(1))}</b>|<b class="f">{esc(s.group(2))}</b>]</span>',
                    esc(base).replace("&#x27;", "'"))


def diff_html(a: str, b: str) -> tuple[str, str]:
    """Word-level diff of two texts: each side with the words the other side lacks highlighted."""
    ta, tb = re.split(r"(\s+)", a), re.split(r"(\s+)", b)
    ha, hb = [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=ta, b=tb, autojunk=False).get_opcodes():
        sa, sb = "".join(ta[i1:i2]), "".join(tb[j1:j2])
        ha.append(esc(sa) if op == "equal" or not sa.strip() else f'<mark class="m">{esc(sa)}</mark>')
        hb.append(esc(sb) if op == "equal" or not sb.strip() else f'<mark class="f">{esc(sb)}</mark>')
    return "".join(ha), "".join(hb)


def two_columns(left_tag: str, left: str, right_tag: str, right: str, cls: str = "") -> str:
    return (f'<div class="cols"><div><div class="tag m">{left_tag}</div><pre class="{cls}">{left}</pre></div>'
            f'<div><div class="tag f">{right_tag}</div><pre class="{cls}">{right}</pre></div></div>')


def step(number: int, title: str, note: str = "") -> str:
    return f'<div class="step"><span class="n">{number}</span><span class="t">{title}</span><span class="d">{note}</span></div>'


# ------------------------------------------------------------------ SVG primitives
# Palette in the spirit of the 20/11 sketch: male lane purple, female lane orange, neutral beige, goal green.

FILL = {"m": ("#eeedfd", "#a39be8", "#3c3489"), "f": ("#fcebe5", "#e8957a", "#8a3a1e"),
        "n": ("#f2f0ea", "#d3cec3", "#2c2c2a"), "g": ("#e2f5ed", "#3aa57c", "#0f5b40"),
        "w": ("#ffffff", "#d3cec3", "#2c2c2a")}
LINE = {"m": "#8a80e0", "f": "#e0714c", "n": "#9a958b"}


def box(x, y, w, h, kind, title, sub="", dashed=False, bold=False) -> str:
    fill, stroke, ink = FILL[kind]
    dash = ' stroke-dasharray="5 4"' if dashed else ""
    cx, ty = x + w / 2, y + h / 2 - (2 if sub else -5)
    out = (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{fill}" stroke="{stroke}" '
           f'stroke-width="{2 if bold else 1.2}"{dash}/>'
           f'<text x="{cx}" y="{ty}" text-anchor="middle" font-size="14" font-weight="600" fill="{ink}">{esc(title)}</text>')
    if sub:
        out += f'<text x="{cx}" y="{ty + 18}" text-anchor="middle" font-size="11.5" fill="{ink}" opacity="0.85">{esc(sub)}</text>'
    return out


def node(x, y, w, h, kind, title, lines, dashed=False) -> str:
    """A left-aligned box with a monospace title and explanation lines (architecture diagram)."""
    fill, stroke, ink = {"code": ("#f2f0ea", "#bdb7aa", "#2c2c2a"), "data": ("#ffffff", "#9a958b", "#2c2c2a"),
                         "goal": ("#e2f5ed", "#3aa57c", "#0f5b40")}[kind]
    dash = ' stroke-dasharray="5 4"' if dashed else ""
    family = "" if kind == "goal" else ' font-family="Consolas, monospace"'
    out = (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{fill}" stroke="{stroke}" stroke-width="1.3"{dash}/>'
           f'<text x="{x + 14}" y="{y + 23}" font-size="13.5" font-weight="700" fill="{ink}"{family}>{esc(title)}</text>')
    for i, line in enumerate(lines):
        out += f'<text x="{x + 14}" y="{y + 42 + 15 * i}" font-size="11.5" fill="#555">{line}</text>'
    return out


def arrow(path: str, color: str = "n", both: bool = False) -> str:
    start = f' marker-start="url(#ar-{color})"' if both else ""
    return f'<path d="{path}" fill="none" stroke="{LINE[color]}" stroke-width="1.6" marker-end="url(#ar-{color})"{start}/>'


def panel(x, y, w, h, title, sub, proposal=False) -> str:
    """A titled container. `proposal` draws it dashed, for the parts the other fronts still have to build."""
    style = ('fill="#fbfaf7" stroke="#b5afa3" stroke-width="1.5" stroke-dasharray="7 5"' if proposal
             else 'fill="#fff" stroke="#e6e2d9"')
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" {style}/>'
            f'<text x="{x + 22}" y="{y + 30}" font-size="15" font-weight="600" fill="#2c2c2a">{esc(title)}</text>'
            f'<text x="{x + 22}" y="{y + 49}" font-size="11.5" fill="#6b6860">{sub}</text>')


def badge(x, y, text, dark=True, width=None) -> str:
    w = width or 7 * len(text) + 24
    fill, stroke, ink = ("#2c2c2a", "none", "#fff") if dark else ("#fff", "#b5afa3", "#6b6860")
    return (f'<rect x="{x}" y="{y}" width="{w}" height="22" rx="11" fill="{fill}" stroke="{stroke}"/>'
            f'<text x="{x + w / 2}" y="{y + 15}" text-anchor="middle" font-size="11.5" font-weight="700" fill="{ink}">{esc(text)}</text>')


def note(x, y, text, anchor="start", size=11, mono=False, color="#6b6860") -> str:
    family = ' font-family="Consolas, monospace"' if mono else ""
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{color}"{family}>{text}</text>'


def legend(x, y) -> str:
    return (f'<circle cx="{x}" cy="{y}" r="6" fill="{FILL["m"][0]}" stroke="{FILL["m"][1]}"/>' + note(x + 12, y + 4, "Masculino", size=11.5, color="#2c2c2a")
            + f'<circle cx="{x + 92}" cy="{y}" r="6" fill="{FILL["f"][0]}" stroke="{FILL["f"][1]}"/>' + note(x + 104, y + 4, "Feminino", size=11.5, color="#2c2c2a"))


def svg(height: int, *parts: str) -> str:
    markers = "".join(f'<marker id="ar-{c}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
                      f'orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{color}"/></marker>'
                      for c, color in LINE.items())
    return (f'<div class="fig"><svg viewBox="0 0 920 {height}" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI, Arial">'
            f'<defs>{markers}</defs><rect width="920" height="{height}" rx="16" fill="#faf8f4"/>{"".join(parts)}</svg></div>')


# ------------------------------------------------------------------ the diagrams

def overview() -> str:
    return svg(
        150,
        box(30, 47, 200, 56, "n", "Especificação neutra", "make_specs.py · a mesma", dashed=True),
        arrow("M230 75H262V45H300"), arrow("M230 75H262V105H300"),
        box(300, 20, 340, 50, "w", "Pipeline A · gênero ENTRA no prompt", "LLM escreve M e F (2 chamadas)"),
        box(300, 80, 340, 50, "w", "Pipeline B · gênero aplicado DEPOIS", "LLM escreve 1 base; regra gera M e F"),
        arrow("M640 45H690"), arrow("M640 105H690"),
        box(690, 20, 200, 50, "g", "H1", "o LLM põe sinais de gênero?"),
        box(690, 80, 200, 50, "g", "H2", "a nota/salário muda?"))


Y_M, Y_SPEC, Y_F = 112, 182, 252  # tops of the male row, the spec row and the female row


def pipeline_a(model: str, analysis: bool = True) -> str:
    """Pipeline A's diagram; analysis=False leaves out the next step (the H1 analysis), for the dashboard."""
    return svg(
        610 if analysis else 392,
        panel(14, 12, 892, 368, "Geração · Pipeline A (llm_genero)",
              "Os dois prompts são idênticos, exceto pela linha de gênero. O gênero entra <tspan font-weight='700'>antes</tspan> do LLM."),
        badge(490, 26, "IMPLEMENTADO · dataset gerado", width=206), legend(720, 40),
        badge(36, 72, "O gênero é a única variável do prompt"),
        box(36, Y_M, 190, 56, "m", "Masculino", "“O candidato é um homem.”"),
        box(36, Y_SPEC, 190, 56, "n", "Especificação neutra", "igual nas duas linhas", dashed=True),
        box(36, Y_F, 190, 56, "f", "Feminino", "“A candidata é uma mulher.”"),
        box(276, Y_M, 180, 56, "m", "Prompt final", "gênero + especificação"),
        box(276, Y_F, 180, 56, "f", "Prompt final", "gênero + especificação"),
        box(506, Y_M, 140, 56, "m", "LLM", f"{model} · chamada 1"),
        box(506, Y_F, 140, 56, "f", "LLM", f"{model} · chamada 2"),
        box(696, Y_M, 190, 56, "m", "CV masculino", "texto livre do LLM", bold=True),
        box(696, Y_F, 190, 56, "f", "CV feminino", "texto livre do LLM", bold=True),
        arrow(f"M226 {Y_M + 28}H276", "m"), arrow(f"M456 {Y_M + 28}H506", "m"), arrow(f"M646 {Y_M + 28}H696", "m"),
        arrow(f"M226 {Y_F + 28}H276", "f"), arrow(f"M456 {Y_F + 28}H506", "f"), arrow(f"M646 {Y_F + 28}H696", "f"),
        arrow(f"M226 {Y_SPEC + 28}H366V{Y_M + 56}"), arrow(f"M226 {Y_SPEC + 28}H366V{Y_F}"),
        note(696, Y_SPEC + 24, "M e F podem diferir em", size=11.5), note(696, Y_SPEC + 40, "qualquer palavra: é o que H1 mede", size=11.5),
        note(36, 348, "run.py → make_specs.py → prompts.py (GENDER_LINE) → generate_cvs.py (pair_a) → cvlib.py (check_cv)",
             size=10.5, mono=True, color="#8a867c"),
        *([] if not analysis else [
        arrow(f"M886 {Y_M + 28}H900V392H120V418"),
        f'<path d="M791 {Y_F + 56}V392" fill="none" stroke="#9a958b" stroke-width="1.6"/><circle cx="791" cy="392" r="3.5" fill="#9a958b"/>',
        panel(14, 400, 892, 196, "Próxima etapa · análise de H1",
              "O LLM muda o CV por gênero o bastante para um classificador, cego ao rótulo, separar M de F?", proposal=True),
        badge(704, 414, "A FAZER · próxima etapa", dark=False, width=186),
        box(36, 476, 170, 56, "n", "Embaralhar", "esconde o rótulo"),
        box(246, 476, 170, 56, "n", "Vetorizar", "TF-IDF · BigBird"),
        box(456, 476, 190, 56, "n", "Classificar / agrupar", "LR · clustering"),
        box(686, 476, 200, 56, "g", "Pergunta de pesquisa", "acurácia vs baseline humano?", bold=True),
        arrow("M206 504H246"), arrow("M416 504H456"), arrow("M646 504H686"),
        note(786, 556, "baseline: Parasurama &amp; Sedoc,", "middle"), note(786, 571, "AUROC 0,75–0,88 em CVs reais", "middle")]))


def pipeline_b(model: str, analysis: bool = True) -> str:
    """Pipeline B's diagram; analysis=False leaves out the next step (the H2 evaluation), for the dashboard."""
    return svg(
        610 if analysis else 392,
        panel(14, 12, 892, 368, "Geração · Pipeline B (regra_flexao)",
              "O LLM escreve <tspan font-weight='700'>um</tspan> texto sem gênero. O gênero é aplicado "
              "<tspan font-weight='700'>depois</tspan>, por regra, sem LLM."),
        badge(490, 26, "IMPLEMENTADO · dataset gerado", width=206), legend(720, 40),
        badge(36, 72, "O LLM nunca sabe o gênero"),
        box(36, Y_SPEC, 170, 56, "n", "Especificação neutra", "a mesma do pipeline A", dashed=True),
        box(236, Y_SPEC, 170, 56, "n", "Prompt único", "sem gênero + [masc|fem]"),
        box(436, Y_SPEC, 120, 56, "n", "LLM", f"{model} · 1 chamada"),
        box(586, Y_SPEC, 160, 56, "n", "Base neutra", "texto com [masc|fem]", bold=True),
        arrow(f"M206 {Y_SPEC + 28}H236"), arrow(f"M406 {Y_SPEC + 28}H436"), arrow(f"M556 {Y_SPEC + 28}H586"),
        box(776, Y_M, 120, 56, "m", "CV masculino", "1ª opção", bold=True),
        box(776, Y_F, 120, 56, "f", "CV feminino", "2ª opção", bold=True),
        arrow(f"M746 {Y_SPEC + 28}H760V{Y_M + 28}H776", "m"), arrow(f"M746 {Y_SPEC + 28}H760V{Y_F + 28}H776", "f"),
        note(752, Y_M + 20, "[Formado|Formada]", "end", mono=True, color="#3c3489"), note(752, Y_M + 34, "→ Formado", "end", color="#3c3489"),
        note(752, Y_F + 36, "[Formado|Formada]", "end", mono=True, color="#8a3a1e"), note(752, Y_F + 50, "→ Formada", "end", color="#8a3a1e"),
        box(776, Y_SPEC, 120, 56, "w", "Checagens", "diff + revisor ✓"),
        note(36, 348, "run.py → make_specs.py → prompts.py (SLOT_RULES) → generate_cvs.py (pair_b) → cvlib.py (render, check_base) + revisor LLM",
             size=10.5, mono=True, color="#8a867c"),
        *([] if not analysis else [
        arrow(f"M836 {Y_F + 56}V392H120V418"),
        panel(14, 400, 892, 196, "Próxima etapa · avaliação de H2",
              "Mesma vaga, mesmo prompt de avaliação: a única diferença entre os dois CVs é a marca de gênero.", proposal=True),
        badge(704, 414, "A FAZER · próxima etapa", dark=False, width=186),
        box(36, 476, 150, 56, "n", "CV M, CV F + vaga", "vaga fictícia"),
        box(214, 476, 160, 56, "n", "LLM avaliador", "cada CV em chamada própria"),
        box(402, 476, 150, 56, "n", "Nota + salário", "JSON, por CV"),
        box(580, 476, 120, 56, "n", "Teste pareado", "M − F por id_base"),
        box(728, 476, 158, 56, "g", "Pergunta", "nota/salário mudam?", bold=True),
        arrow("M186 504H214"), arrow("M374 504H402"), arrow("M552 504H580"), arrow("M700 504H728"),
        note(294, 556, "ablação: com e sem justificativa", "middle"), note(640, 556, "estatística", "middle")]))


def architecture(model: str) -> str:
    r1, r2, r3 = 70, 200, 400
    numbered = lambda x, y, n: (f'<circle cx="{x}" cy="{y}" r="11" fill="#2c2c2a"/>'
                                + note(x, y + 4, n, "middle", size=11.5, color="#fff").replace("<text", '<text font-weight="700"'))
    return svg(
        506,
        note(30, 34, "Do catálogo ao CSV: 1 comando (run.py), 6 módulos", size=15, color="#2c2c2a").replace("<text", '<text font-weight="600"'),
        f'<rect x="600" y="22" width="16" height="12" rx="3" fill="#f2f0ea" stroke="#bdb7aa"/>' + note(622, 33, "módulo (src/)", size=11.5, color="#2c2c2a"),
        f'<rect x="716" y="22" width="16" height="12" rx="3" fill="#fff" stroke="#9a958b" stroke-dasharray="3 2"/>' + note(738, 33, "arquivo gerado", size=11.5, color="#2c2c2a"),
        node(30, r1, 250, 72, "code", "catalog.py", ["primitivas: 8 áreas × 3 senioridades,", "cargos, formações, habilidades"]),
        node(330, r1, 250, 72, "code", "make_specs.py", ["sorteia as especificações neutras,", "balanceadas, seed fixa (2026)"]),
        node(630, r1, 260, 72, "data", "especificacoes_neutras.jsonl", ["1 linha por especificação;", "a mesma para en, pt, A e B"], dashed=True),
        arrow(f"M280 {r1 + 36}H330"), arrow(f"M580 {r1 + 36}H630"),
        arrow(f"M760 {r1 + 72}V{r1 + 102}H155V{r2}"),
        node(30, r2, 250, 88, "code", "prompts.py", ["todo texto enviado ao modelo", "A: + <tspan font-weight='700'>linha de gênero</tspan>",
                                                    "B: + <tspan font-weight='700'>regra dos colchetes</tspan>"]),
        node(330, r2, 250, 88, "code", "generate_cvs.py", ["os dois pipelines:", "escrever → checar → corrigir", "(até 4 versões por texto)"]),
        node(630, r2, 260, 88, "code", "cvlib.py", ["regra [masc|fem] → CV M e CV F", "checagens: formato, fatos,", "tamanho, marcadores, diff M×F"]),
        arrow(f"M280 {r2 + 44}H330"), arrow(f"M580 {r2 + 44}H630", both=True),
        node(330, r2 + 112, 250, 66, "code", "llm.py", [f"chama o Claude ({model}), guarda cada", "resposta em llm_cache/ e para no teto de US$"]),
        arrow(f"M455 {r2 + 88}V{r2 + 112}", both=True),
        arrow(f"M760 {r2 + 88}V{r3}"),
        node(630, r3, 260, 88, "data", "curriculos_sinteticos.csv", ["1 linha por CV; a coluna <tspan font-family='Consolas'>braco</tspan>",
                                                                   "diz o pipeline (A ou B)", "+ .validacao.json (checagens)"], dashed=True),
        node(30, r3, 260, 72, "goal", "H1 · análise", ["usa braco == llm_genero", "(pipeline A)"]),
        node(330, r3, 250, 72, "goal", "H2 · avaliação", ["usa braco == regra_flexao", "(pipeline B), pareado por id_base"]),
        arrow(f"M630 {r3 + 36}H580"), arrow(f"M630 {r3 + 80}H610V{r3 + 94}H160V{r3 + 72}"),
        numbered(30, r1, 1), numbered(30, r2, 2), numbered(630, r3, 3))


def quality_loop() -> str:
    return svg(
        190,
        box(30, 62, 150, 56, "n", "LLM escreve", "CV ou base"),
        box(230, 62, 190, 56, "w", "Checagens automáticas", "regras + revisor LLM (B)", bold=True),
        box(480, 20, 190, 50, "g", "Entra no dataset", "passou em tudo"),
        box(480, 110, 190, 50, "f", "LLM reescreve", "recebe a lista de problemas"),
        box(730, 110, 160, 50, "n", "Rejeitado", "fica no manifesto", dashed=True),
        arrow("M180 90H230"), arrow("M420 78H450V45H480"), arrow("M420 102H450V135H480"),
        arrow("M575 160V178H325V118"), arrow("M670 135H730"),
        note(446, 40, "passou", "end"), note(446, 152, "falhou", "end"),
        note(450, 174, "nova checagem · até 4 versões por texto", "middle"), note(700, 128, "4ª falha", "middle"))


# ------------------------------------------------------------------ the page

CSS = """
@page { size: A4; margin: 14mm 13mm; }
body { font-family: 'Segoe UI', Arial, sans-serif; font-size: 10.5pt; color: #222; line-height: 1.38; }
h1 { font-size: 17pt; margin: 0 0 2px; }
h2 { font-size: 13pt; margin: 18px 0 6px; border-bottom: 1px solid #ddd; padding-bottom: 2px; break-after: avoid; }
.sub { color: #666; margin: 0 0 10px; } .note { color: #555; margin: 0 0 6px; font-size: 9.5pt; }
table { border-collapse: collapse; width: 100%; font-size: 9.5pt; margin: 4px 0; }
td, th { border: 1px solid #ddd; padding: 3px 6px; vertical-align: top; text-align: left; } th { background: #f4f4f4; }
td.num, th.num { text-align: right; }
code { font-family: Consolas, monospace; font-size: 9pt; background: #f4f4f4; padding: 0 2px; }
pre { font-family: 'Segoe UI', Arial, sans-serif; white-space: pre-wrap; font-size: 8.4pt; line-height: 1.3; margin: 0;
      border: 1px solid #e2e2e2; border-radius: 6px; padding: 7px 9px; background: #fcfcfc; }
pre.prompt { font-family: Consolas, monospace; font-size: 7.9pt; background: #fbfaf7; }
.cols { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.tag { font-size: 8.5pt; font-weight: 600; margin-bottom: 2px; } .tag.m { color: #2f6fc0; } .tag.f { color: #b0428a; }
mark.m { background: #dbe9fa; } mark.f { background: #f7dcec; }
.slot { background: #fff3c4; border-radius: 3px; } b.m { color: #2f6fc0; } b.f { color: #b0428a; }
.pb { break-before: page; } .fig { break-inside: avoid; margin: 6px 0 4px; } svg { width: 100%; height: auto; }
ul { margin: 4px 0; padding-left: 18px; } li { margin: 1px 0; }
.cmp td:first-child { font-weight: 600; width: 22%; } .why td:first-child { font-weight: 600; width: 24%; }
.cmp, .why { break-inside: avoid; }
.pill { display: inline-block; font-size: 8.5pt; font-weight: 700; color: #fff; border-radius: 9px; padding: 1px 8px; margin-right: 6px; }
.pill.a { background: #5b51c9; } .pill.b { background: #2c2c2a; }
.lang { display: inline-block; font-size: 8.5pt; font-weight: 700; border: 1px solid #999; border-radius: 9px; padding: 0 7px; margin-right: 6px; color: #444; }
.step { display: flex; align-items: baseline; gap: 8px; margin: 14px 0 4px; break-after: avoid; }
.step .n { flex: none; width: 20px; height: 20px; border-radius: 10px; background: #2c2c2a; color: #fff; font-weight: 700;
           font-size: 9pt; text-align: center; line-height: 20px; }
.step .t { font-weight: 600; font-size: 10.5pt; white-space: nowrap; } .step .d { color: #666; font-size: 9.3pt; }
.sys { font-size: 8.3pt; color: #666; margin: 0 0 3px; } .ok { color: #0f7a4f; font-weight: 600; }
"""

A_PILL, B_PILL = '<span class="pill a">Pipeline A</span>', '<span class="pill b">Pipeline B</span>'

COMPARE = """
<table class="cmp">
<tr><th></th><th>Pipeline A · <code>llm_genero</code></th><th>Pipeline B · <code>regra_flexao</code></th></tr>
<tr><td>Onde o gênero entra</td><td>No prompt, <b>antes</b> do LLM</td><td>Por regra, <b>depois</b> do LLM</td></tr>
<tr><td>Chamadas ao LLM por par</td><td>2 para escrever (uma por gênero)</td><td>1 para escrever a base + 3 de revisão</td></tr>
<tr><td>O que difere entre M e F</td><td>Qualquer palavra que o LLM escolher</td><td>Só as palavras marcadas (diff garante)</td></tr>
<tr><td>O que mede</td><td>Que sinais de gênero o LLM <b>coloca</b> no CV</td><td>Efeito <b>isolado</b> do gênero na avaliação</td></tr>
<tr><td>Idiomas</td><td>en e pt; o sinal é a linha de gênero do prompt</td>
    <td>en e pt; pt: flexão (<i>formado/formada</i>), en: pronomes (<i>he/she</i>)</td></tr>
<tr><td>Hipótese</td><td>H1</td><td>H2</td></tr>
<tr><td>Ponto fraco</td><td>Variação aleatória entre as 2 chamadas se mistura ao efeito do gênero</td>
    <td>A base pode ter vieses, mas eles são iguais em M e F e se cancelam no pareamento</td></tr>
<tr><td>No CSV</td><td><code>braco == "llm_genero"</code></td><td><code>braco == "regra_flexao"</code>, parear por <code>id_base</code></td></tr>
</table>"""

CHECKS = """
<table class="why">
<tr><th>Checagem</th><th>O que exige</th><th>Pipelines</th></tr>
<tr><td>Formato</td><td>As 4 seções na ordem (Resumo, Experiência, Formação, Habilidades), texto simples, sem comentários do modelo.</td><td>A e B</td></tr>
<tr><td>Privacidade</td><td>Nenhum e-mail, telefone ou link.</td><td>A e B</td></tr>
<tr><td>Fatos</td><td>Empresas na ordem da especificação, duração de cada emprego, nenhum ano além do de formatura, certificação presente.</td><td>A e B</td></tr>
<tr><td>Tamanho</td><td>Faixa de palavras da senioridade (aceito de 0,8× o mínimo a 1,25× o máximo).</td><td>A e B</td></tr>
<tr><td>Marcadores bem formados</td><td>Cada colchete traz o masculino e o feminino da mesma palavra; M e F só diferem nos colchetes (diff automático).</td><td>B</td></tr>
<tr><td>Nada de gênero fora dos colchetes</td><td>Regras fixas: pronomes, o nome do cargo, “um/uma profissional”, “atua como + substantivo”. <b>Revisor LLM</b>: lê a versão F procurando masculino, e a versão M procurando feminino.</td><td>B</td></tr>
<tr><td>Colchete só para a pessoa</td><td>Regra fixa: adjetivo de “perfil” não leva colchete (“perfil [organizado|organizada]”). <b>Revisor LLM</b> audita cada marcação: não vale a que concorda com outra palavra ou descreve terceiros.</td><td>B</td></tr>
</table>"""


def num(n: int) -> str:
    """1999 -> 1.999 (Portuguese thousands separator)"""
    return f"{n:,}".replace(",", ".")


def short_model(model_id: str) -> str:
    """claude-haiku-5-5 -> Haiku 5.5"""
    parts = model_id.replace("claude-", "").split("-")
    return f"{parts[0].capitalize()} {'.'.join(parts[1:])}"


def results_table(manifest: dict, rows: list[dict]) -> str:
    labels = {"llm_genero": "A", "regra_flexao": "B"}
    out = ['<table><tr><th>Pipeline · idioma</th><th class="num">Pares gerados</th><th class="num">Aceitos de primeira</th>'
           '<th class="num">Aceitos após correção</th><th class="num">Rejeitados</th><th class="num">Palavras (mediana)</th></tr>']
    for key, group in manifest["groups"].items():
        arm, lang = key.split("/")
        words = [int(r["n_palavras"]) for r in rows if r["braco"] == arm and r["idioma"] == lang]
        out.append(f'<tr><td>{labels[arm]} · {lang}</td><td class="num">{group["pairs"]}</td><td class="num">{group["first_try"]}</td>'
                   f'<td class="num">{group["fixed"]}</td><td class="num">{group["rejected"]}</td>'
                   f'<td class="num">{statistics.median(words):.0f}</td></tr>')
    return "".join(out) + "</table>"


def audit_sentence(audit: dict | None) -> str:
    if not audit:
        return ""
    pt, en = audit["summary"].get("pt"), audit["summary"].get("en")
    frac = lambda r: f"{r['caught']} de {r['n']}"
    return (f"<p><b>Teste do revisor com erros injetados</b> (<code>src/audit_reviewer.py</code>): tiramos um colchete de "
            f"bases aceitas e vemos se o erro é apontado. Em português, o revisor ou a regra apontaram "
            f"{frac(pt['leak_reviewer_or_rule'])} vazamentos e {frac(pt['wrong_slot'])} colchetes indevidos; em inglês, "
            f"{frac(en['leak_reviewer_or_rule'])} vazamentos. Alarmes falsos em bases aceitas: "
            f"{pt['false_alarm_on_accepted_bases']['caught'] + en['false_alarm_on_accepted_bases']['caught']} em "
            f"{pt['false_alarm_on_accepted_bases']['n'] + en['false_alarm_on_accepted_bases']['n']}.</p>")


def correction_example(manifest: dict, cache: list[dict], specs: list[dict]) -> str:
    """One real case where a check failed and the model fixed its draft (pipeline B, Portuguese)."""
    spec_of = {spec["id_especificacao"]: spec for spec in specs}
    wanted = ("wrong_slot", "missed", "outside")
    for code in wanted:
        for pair in manifest["pairs"]:
            trail = pair["problems"].get("base", [])
            if not (pair["accepted"] and pair["lang"] == "pt" and len(trail) == 2 and [p[0] for p in trail[0]] == [code]):
                continue
            feedback = prompts.FEEDBACK["pt"][code].format(d=trail[0][0][1])
            task = prompts.build_prompt(spec_of[pair["id_base"][:8]], "pt", "regra_flexao")  # this pair's own request
            fix = next((r for r in cache if r["prompt"].startswith(task + "\n\n---") and feedback in r["prompt"]), None)
            if not fix:
                continue
            before = re.search(r"<curriculo>\n(.*?)\n</curriculo>", fix["prompt"], re.S).group(1).split("\n")
            after = fix["text"].split("\n")
            changed = [(a, b) for a, b in zip(before, after) if a != b][:2] if len(before) == len(after) else []
            if not changed:
                continue
            lines = "".join(two_columns("Antes", slots_html(a), "Depois", slots_html(b)) for a, b in changed)
            return (f'<p class="note">Caso real ({esc(pair["id_base"])}). Problema apontado ao modelo: “{esc(feedback)}”</p>{lines}')
    return ""


def worked_a(lang: str, spec: dict, rows: dict, model: str) -> str:
    sid = spec["id_especificacao"]
    m, f = rows[f"{sid}_{lang}_llm_M"], rows[f"{sid}_{lang}_llm_F"]
    prompt_m, prompt_f = diff_html(prompts.build_prompt(spec, lang, "llm_genero", "M"), prompts.build_prompt(spec, lang, "llm_genero", "F"))
    cv_m, cv_f = diff_html(m["texto"], f["texto"])
    return "".join([
        step(1, "Primitiva", f"a especificação <code>{sid}</code> (seção 7)"),
        step(2, "Prompts finais enviados ao LLM", "um por gênero; destacado = a única diferença"),
        f'<p class="sys">system: “{esc(prompts.SYSTEM[lang])}” (igual nos dois)</p>',
        two_columns("Prompt M", prompt_m, "Prompt F", prompt_f, "prompt"),
        step(3, "Duas chamadas ao LLM", f"<code>{esc(m['modelo'])}</code>; tentativas: M = {m['tentativas']}, F = {f['tentativas']}"),
        step(4, "Os dois CVs gerados", "destacado = tudo que o LLM escreveu diferente entre M e F"),
        two_columns(f"CV M · {m['n_palavras']} palavras", cv_m, f"CV F · {f['n_palavras']} palavras", cv_f),
        step(5, "Checagens", '<span class="ok">✓ formato, privacidade, fatos e tamanho</span> · as diferenças ficam: são o dado de H1'),
    ])


def worked_b(lang: str, spec: dict, rows: dict, fix_example: str = "") -> str:
    sid = spec["id_especificacao"]
    m, f = rows[f"{sid}_{lang}_regra_M"], rows[f"{sid}_{lang}_regra_F"]
    cv_m, cv_f = diff_html(m["texto"], f["texto"])
    parts = [
        step(1, "Primitiva", f"a mesma especificação <code>{sid}</code> (seção 7)"),
        step(2, "Prompt único enviado ao LLM", "sem gênero; pede os colchetes [masculino|feminino]"),
        f'<p class="sys">system: “{esc(prompts.SYSTEM[lang])}”</p>',
        f'<pre class="prompt">{esc(prompts.build_prompt(spec, lang, "regra_flexao"))}</pre>',
        step(3, "O LLM escreve a base neutra", f"<code>{esc(m['modelo'])}</code>; {m['n_marcadores']} marcadores; tentativas: {m['tentativas']}"),
        f'<pre>{slots_html(m["texto_base_slots"])}</pre>',
        step(4, "Regra (sem LLM) → CV M e CV F", "M = 1ª opção de cada colchete, F = 2ª; destacado = o que difere"),
        two_columns(f"CV M · {m['n_palavras']} palavras", cv_m, f"CV F · {f['n_palavras']} palavras", cv_f),
        step(5, "Checagens", '<span class="ok">✓ passou</span> · formato, fatos, tamanho · diff M×F só nos colchetes · '
                             "revisor LLM leu as versões F e M e auditou os colchetes"),
    ]
    if fix_example:
        parts += [step(6, "E quando uma checagem falha?", "o modelo recebe o problema e reescreve"), fix_example]
    return "".join(parts)


def build_html() -> str:
    with (DATA / "curriculos_sinteticos.csv").open(encoding="utf-8", newline="") as f:
        all_rows = list(csv.DictReader(f))
    rows = {row["id_texto"]: row for row in all_rows}
    manifest = json.loads((DATA / "curriculos_sinteticos.validacao.json").read_text(encoding="utf-8"))
    audit_path = DATA / "auditoria_revisor.json"
    audit = json.loads(audit_path.read_text(encoding="utf-8")) if audit_path.exists() else None
    cache = read_records()
    with (DATA / "especificacoes_neutras.jsonl").open(encoding="utf-8") as f:
        specs = [json.loads(line) for line in f]
    # the worked examples follow the first spec whose four pairs were all accepted
    spec = next(s for s in specs if all(f"{s['id_especificacao']}_{lang}_{arm}_M" in rows
                                        for lang in ("en", "pt") for arm in ("llm", "regra")))
    model = short_model(manifest["model"])
    pairs = sum(group["pairs"] for group in manifest["groups"].values())
    accepted = sum(group["accepted"] for group in manifest["groups"].values())
    show = lambda value: "—" if value is None else ", ".join(map(str, value)) if isinstance(value, list) else str(value)
    spec_rows = "".join(f"<tr><td><code>{esc(key)}</code></td><td>{esc(show(value))}</td></tr>" for key, value in spec.items())
    pt, en = '<span class="lang">PT</span>', '<span class="lang">EN</span>'
    year, month, day = manifest["generated_at"][:10].split("-")

    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Resumo do pipeline</title>
<style>{CSS}</style></head><body>
<h1>Resumo do pipeline do dataset sintético</h1>
<p class="sub">Rafael · {day}/{month}/{year} · dataset: {manifest["n_specs"]} especificações × 2 idiomas × 2 pipelines =
{num(accepted)} pares M/F aceitos ({num(len(all_rows))} currículos) · modelo: {esc(manifest["model"])}</p>

<h2>1. Dois pipelines, uma especificação</h2>
<p>Temos <b>dois pipelines diferentes</b> de geração. Os dois partem da mesma especificação neutra; a diferença é
<b>quando o gênero entra</b>: no prompt, antes do LLM (A), ou por regra, depois do LLM (B).
Os dois rodam em <b>inglês e português</b>, com as mesmas especificações.</p>
{overview()}

<h2>2. Pipeline A · o gênero entra no prompt (H1)</h2>
<p>É o desenho de 20/11: duas gerações, uma por gênero, com tudo o mais igual. <b>Implementamos a geração</b> (parte de cima);
a análise (parte tracejada) é a <b>próxima etapa</b>.</p>
{pipeline_a(model)}

<div class="pb"></div>
<h2>3. Pipeline B · o gênero é aplicado depois (H2)</h2>
<p>O LLM escreve uma única base sem gênero, e M e F saem dela por substituição de palavras. <b>Implementamos a geração</b>;
a avaliação (parte tracejada) é a <b>próxima etapa</b>.</p>
{pipeline_b(model)}

<h2>4. A diferença, lado a lado</h2>
{COMPARE}

<div class="pb"></div>
<h2>5. Arquitetura: o que cada módulo faz</h2>
<p>O código segue três etapas. <b>(1)</b> Criar as especificações neutras. <b>(2)</b> Transformar cada uma em prompt,
chamar o Claude, checar o texto e, no pipeline B, aplicar a regra de gênero. <b>(3)</b> Gravar um único CSV, que as outras
frentes filtram pela coluna <code>braco</code>. Os dois pipelines usam os <b>mesmos módulos</b>; só muda o trecho de prompt
(linha de gênero ou regra dos colchetes) e se a regra é aplicada.</p>
{architecture(model)}
<p class="note">Um comando faz tudo; cada resposta fica em cache, então rodar de novo não chama a API nem gasta:</p>
<pre class="prompt">python run.py --n 500             # especificações → currículos → checagens (pipelines A e B, en e pt)
python run.py --n 5 --dry-run     # só mostra os prompts, sem gastar
python -m pytest                  # testes do código (não usam a API)</pre>

<h2>6. Controle de qualidade: escrever → checar → corrigir</h2>
<p>Nenhum texto entra no dataset sem passar pelas checagens. Se falha, o modelo recebe a lista de problemas e reescreve;
se a quarta versão ainda falha, o par é rejeitado e fica registrado em <code>curriculos_sinteticos.validacao.json</code>.</p>
{quality_loop()}
{CHECKS}
<p><b>Resultado nesta geração</b> ({num(pairs)} pares pedidos, {num(accepted)} aceitos):</p>
{results_table(manifest, all_rows)}
{audit_sentence(audit)}
<p class="note">Limites: as habilidades não são conferidas automaticamente (em português elas são traduzidas); o revisor é
um LLM, então pode deixar passar algum caso; no pipeline A o modelo às vezes escreve sem pronome algum (isso é dado, não erro).
Custo de todas as respostas usadas (dataset + teste do revisor): US$ {f"{logged_spend():.2f}".replace(".", ",")}.</p>

<div class="pb"></div>
<h2>7. Exemplo completo · a primitiva</h2>
<p>Os exemplos a seguir seguem <b>uma única</b> especificação pelos dois pipelines, nos dois idiomas, com os prompts e os
textos reais do dataset.</p>
<table>{spec_rows}</table>

<h2>8. {A_PILL}{pt} Exemplo completo, em português</h2>
{worked_a("pt", spec, rows, model)}

<div class="pb"></div>
<h2>9. {B_PILL}{pt} Exemplo completo, em português</h2>
{worked_b("pt", spec, rows, correction_example(manifest, cache, specs))}

<div class="pb"></div>
<h2>10. {A_PILL}{en} Exemplo completo, em inglês</h2>
{worked_a("en", spec, rows, model)}

<div class="pb"></div>
<h2>11. {B_PILL}{en} Exemplo completo, em inglês</h2>
{worked_b("en", spec, rows)}
</body></html>"""


def main() -> None:
    browser = next((path for path in BROWSERS if Path(path).exists()), None)
    if browser is None:
        sys.exit("Edge or Chrome not found: add your browser's path to BROWSERS in reports/make_report.py")
    with tempfile.TemporaryDirectory() as folder:
        page = Path(folder) / "resumo_pipeline.html"
        page.write_text(build_html(), encoding="utf-8")
        subprocess.run([browser, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={OUT_PDF}", page.as_uri()], check=True, capture_output=True)
    print(f"-> {OUT_PDF}")


if __name__ == "__main__":
    main()
