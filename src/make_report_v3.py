"""Build reports/resumo_pipeline_v3.pdf.

v3 = v2 sections 1-4 (overview, pipeline A, pipeline B, comparison) + an architecture diagram, the "why" behind
the extra work, and full step-by-step worked examples (spec -> exact prompts sent -> outputs -> checks) for both
pipelines in Portuguese and English. Prompts are read from the API response cache, so they are exactly what was sent.
Usage:  python src/make_report_v3.py
"""
import csv
import json
import subprocess

from make_report_pdf import EDGE, PILOT, ROOT, SLOT, diff_html, esc, slots_html
from make_report_v2 import CSS2, COMPARE, OVERVIEW, PIPE_A, PIPE_B, arrow, svg

# The analysis (A) / evaluation (B) halves are NOT implemented by Fronts 2/3: mark them as proposals.
_SOLID = '<rect x="14" y="400" width="892" height="196" rx="14" fill="#fff" stroke="#e6e2d9"/>'
_PROPOSAL = ('<rect x="14" y="400" width="892" height="196" rx="14" fill="#fbfaf7" stroke="#b5afa3" '
             'stroke-width="1.5" stroke-dasharray="7 5"/>'
             '<rect x="704" y="414" width="186" height="24" rx="12" fill="#fff" stroke="#b5afa3"/>'
             '<text x="797" y="430" text-anchor="middle" font-size="11.5" font-weight="700" fill="#6b6860">'
             'PROPOSTA · não implementado</text>')
_DONE = ('<rect x="490" y="26" width="186" height="22" rx="11" fill="#2c2c2a"/>'
         '<text x="583" y="41" text-anchor="middle" font-size="11.5" font-weight="700" fill="#fff">'
         'IMPLEMENTADO · piloto ok</text>')


def as_proposal(fig, old_title, new_title):
    assert _SOLID in fig and old_title in fig
    fig = fig.replace(_SOLID, _PROPOSAL).replace(old_title, new_title)
    return fig.replace("</svg>", _DONE + "</svg>")


PIPE_A = as_proposal(PIPE_A, "Análise · H1 (Frente 5)", "Proposta para a Frente 5 · análise de H1")
PIPE_B = as_proposal(PIPE_B, "Avaliação · H2 (Frentes 4, 6 e 7)", "Proposta para as Frentes 4, 6 e 7 · avaliação de H2")

OUT_HTML = ROOT / "reports" / "resumo_pipeline_v3.html"
OUT_PDF = ROOT / "reports" / "resumo_pipeline_v3.pdf"
CACHE = ROOT / "data" / "llm_cache" / "responses.jsonl"

# ---------------------------------------------------------------- architecture diagram
CODE = ("#f2f0ea", "#bdb7aa", "#2c2c2a")
DATA = ("#ffffff", "#9a958b", "#2c2c2a")
GOAL = ("#e2f5ed", "#3aa57c", "#0f5b40")


def node(x, y, w, h, style, title, lines, mono=True, dashed=False):
    fill, stroke, ink = style
    dash = ' stroke-dasharray="5 4"' if dashed else ""
    fam = ' font-family="Consolas, monospace"' if mono else ""
    s = (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{fill}" stroke="{stroke}" stroke-width="1.3"{dash}/>'
         f'<text x="{x + 14}" y="{y + 23}" font-size="13.5" font-weight="700" fill="{ink}"{fam}>{esc(title)}</text>')
    for i, ln in enumerate(lines):
        s += f'<text x="{x + 14}" y="{y + 42 + 15 * i}" font-size="11.5" fill="#555">{ln}</text>'
    return s


def step_no(x, y, n):
    return (f'<circle cx="{x}" cy="{y}" r="11" fill="#2c2c2a"/>'
            f'<text x="{x}" y="{y + 4}" text-anchor="middle" font-size="11.5" font-weight="700" fill="#fff">{n}</text>')


R1, R2, R3, H = 70, 200, 384, 72
ARCH = svg(494, "".join([
    f'<text x="30" y="34" font-size="15" font-weight="600" fill="#2c2c2a">Do catálogo ao CSV: 5 scripts, 3 arquivos</text>',
    f'<rect x="600" y="22" width="16" height="12" rx="3" fill="{CODE[0]}" stroke="{CODE[1]}"/>'
    f'<text x="622" y="33" font-size="11.5" fill="#2c2c2a">script (src/)</text>'
    f'<rect x="712" y="22" width="16" height="12" rx="3" fill="#fff" stroke="#9a958b" stroke-dasharray="3 2"/>'
    f'<text x="734" y="33" font-size="11.5" fill="#2c2c2a">arquivo gerado</text>',
    # row 1: specs
    node(30, R1, 250, H, CODE, "catalog.py", ["primitivas: 8 áreas × 3 senioridades,", "cargos, formações, habilidades"]),
    node(330, R1, 250, H, CODE, "make_specs.py", ["sorteia as especificações neutras,", "balanceadas, seed fixa (2026)"]),
    node(630, R1, 260, H, DATA, "especificacoes_neutras.jsonl", ["1 linha por especificação;", "a mesma para en, pt, A e B"], dashed=True),
    arrow(f"M280 {R1 + 36}H330"), arrow(f"M580 {R1 + 36}H630"),
    # row 2: generation
    arrow(f"M760 {R1 + H}V{R1 + H + 30}H155V{R2}"),
    node(30, R2, 250, H + 16, CODE, "prompts.py", ["especificação → texto do prompt", "A: + <tspan font-weight='700'>linha de gênero</tspan>",
                                                   "B: + <tspan font-weight='700'>regra dos colchetes</tspan>"]),
    node(330, R2, 250, H + 16, CODE, "generate_cvs.py", ["envia o prompt ao Claude (Opus 5.5)", "A: 2 chamadas por par",
                                                         "B: 1 chamada por par"]),
    node(630, R2, 260, H + 16, CODE, "cvlib.py", ["B: aplica a regra → CV M e CV F", "A e B: rejeita contato e textos",
                                                  "com gênero fora dos colchetes"]),
    arrow(f"M280 {R2 + 44}H330"), arrow(f"M580 {R2 + 44}H630"),
    node(330, R2 + H + 40, 250, 50, DATA, "llm_cache/responses.jsonl", ["cada resposta guardada: rerodar é grátis"], dashed=True),
    f'<path d="M455 {R2 + H + 16}V{R2 + H + 40}" fill="none" stroke="#9a958b" stroke-width="1.6" '
    f'marker-end="url(#ar-n)" marker-start="url(#ar-n)"/>',
    # row 3: outputs + consumers
    arrow(f"M760 {R2 + H + 16}V{R3}"),
    node(630, R3, 260, H + 16, DATA, "curriculos_sinteticos.csv", ["1 linha por CV; a coluna <tspan font-family='Consolas'>braco</tspan>",
                                                                   "diz o pipeline (A ou B)", "+ .validacao.json (checagens)"], dashed=True),
    node(30, R3, 260, H, GOAL, "Frente 5 · H1", ["usa braco == llm_genero", "(pipeline A)"], mono=False),
    node(330, R3, 250, H, GOAL, "Frentes 6 e 7 · H2", ["usa braco == regra_flexao", "(pipeline B), pareado por id_base"], mono=False),
    arrow(f"M630 {R3 + 36}H580"),
    arrow(f"M630 {R3 + 80}H610V{R3 + H + 22}H160V{R3 + H}"),
    step_no(30, R1, 1), step_no(30, R2, 2), step_no(630, R3, 3),
]))

COMPARE3 = COMPARE.replace(
    "<tr><td>Hipótese</td>",
    "<tr><td>Idiomas</td><td>en e pt; o sinal é a linha de gênero do prompt</td>"
    "<td>en e pt; pt: flexão (<i>formado/formada</i>), en: pronomes (<i>he/she</i>)</td></tr>\n<tr><td>Hipótese</td>")

CSS3 = CSS2 + """
.step { display: flex; align-items: baseline; gap: 8px; margin: 14px 0 4px; break-after: avoid; }
.step .n { flex: none; width: 20px; height: 20px; border-radius: 10px; background: #2c2c2a; color: #fff; font-weight: 700;
           font-size: 9pt; text-align: center; line-height: 20px; }
.step .t { font-weight: 600; font-size: 10.5pt; white-space: nowrap; } .step .d { color: #666; font-size: 9.3pt; }
pre.prompt { font-family: Consolas, monospace; font-size: 7.9pt; background: #fbfaf7; }
.sys { font-size: 8.3pt; color: #666; margin: 0 0 3px; } .ok { color: #0f7a4f; font-weight: 600; }
.why td:first-child { width: 28%; font-weight: 600; }
.lang { display: inline-block; font-size: 8.5pt; font-weight: 700; border: 1px solid #999; border-radius: 9px; padding: 0 7px; margin-right: 6px; color: #444; }
.arrowdown { text-align: center; color: #999; font-size: 13pt; line-height: 1; margin: 2px 0; }
"""


def step(n, title, desc=""):
    return f'<div class="step"><span class="n">{n}</span><span class="t">{title}</span><span class="d">{desc}</span></div>'


def two(left_tag, left, right_tag, right, cls=""):
    return (f'<div class="cols"><div><div class="tag m">{left_tag}</div><pre class="{cls}">{left}</pre></div>'
            f'<div><div class="tag f">{right_tag}</div><pre class="{cls}">{right}</pre></div></div>')


def worked_a(lang, spec_ref, rows, cache, sid):
    m, f = rows[f"{sid}_{lang}_llm_M"], rows[f"{sid}_{lang}_llm_F"]
    pm, pf = cache[m["texto"]], cache[f["texto"]]
    a, b = diff_html(pm["prompt"], pf["prompt"])
    ca, cb = diff_html(m["texto"], f["texto"])
    return "".join([
        step(1, "Primitiva", f"a especificação <code>{sid}</code> ({spec_ref})"),
        step(2, "Prompts finais enviados ao LLM", "um por gênero; destacado = a única diferença"),
        f'<p class="sys">system: “{esc(pm["system"])}” (igual nos dois)</p>',
        two("Prompt M", a, "Prompt F", b, "prompt"),
        step(3, "Duas chamadas ao LLM", f"<code>{esc(pm['model'])}</code>, effort {esc(pm['effort'])}, "
             f"{pm['output_tokens']} e {pf['output_tokens']} tokens de saída"),
        step(4, "Os dois CVs gerados", "destacado = tudo que o LLM escreveu diferente entre M e F"),
        two(f"CV M · {m['n_palavras']} palavras", ca, f"CV F · {f['n_palavras']} palavras", cb),
        step(5, "Checagem", '<span class="ok">✓ sem contato, resposta completa</span> · as diferenças ficam: são o dado de H1'),
    ])


def worked_b(lang, spec_ref, rows, cache, checks, sid):
    m, f = rows[f"{sid}_{lang}_regra_M"], rows[f"{sid}_{lang}_regra_F"]
    rec = cache[m["texto_base_slots"]]
    chk = checks[f"{sid}_{lang}_regra"]
    ca, cb = diff_html(m["texto"], f["texto"])
    status = ('<span class="ok">✓ passou</span>' if not chk["errors"] else f"✗ {esc(str(chk['errors']))}")
    return "".join([
        step(1, "Primitiva", f"a mesma especificação <code>{sid}</code> ({spec_ref})"),
        step(2, "Prompt único enviado ao LLM", "sem gênero; pede os colchetes [masculino|feminino]"),
        f'<p class="sys">system: “{esc(rec["system"])}”</p>',
        f'<pre class="prompt">{esc(rec["prompt"])}</pre>',
        step(3, "Uma chamada ao LLM → base neutra", f"<code>{esc(rec['model'])}</code>, {rec['output_tokens']} tokens de saída; "
             f"{chk['n_slots']} marcadores"),
        f'<pre>{slots_html(m["texto_base_slots"])}</pre>',
        step(4, "Regra (sem LLM) → CV M e CV F", "M = 1ª opção de cada colchete, F = 2ª; destacado = o que difere"),
        two(f"CV M · {m['n_palavras']} palavras", ca, f"CV F · {f['n_palavras']} palavras", cb),
        step(5, "Checagem automática (cvlib)", f"{status} · diff M×F só nos colchetes · sem contato · "
             "sem palavra de gênero fora dos colchetes"),
    ])


def main():
    spec = json.loads((PILOT / "especificacoes_piloto.jsonl").open(encoding="utf-8").readline())
    rows = {r["id_texto"]: r for r in csv.DictReader((PILOT / "curriculos_sinteticos_piloto.csv").open(encoding="utf-8"))}
    man = json.loads((PILOT / "curriculos_sinteticos_piloto.validacao.json").read_text(encoding="utf-8"))
    checks = {c["id_base"]: c for c in man["checks"]}
    cache = {r["text"]: r for r in map(json.loads, CACHE.open(encoding="utf-8"))}  # response text -> record (prompt sent)
    sid = spec["id_especificacao"]
    fmt = lambda v: "—" if v is None else ", ".join(map(str, v)) if isinstance(v, list) else str(v)
    spec_rows = "".join(f"<tr><td><code>{esc(k)}</code></td><td>{esc(fmt(v))}</td></tr>" for k, v in spec.items())
    A, B = '<span class="pill a">Pipeline A</span>', '<span class="pill b">Pipeline B</span>'
    PT, EN = '<span class="lang">PT</span>', '<span class="lang">EN</span>'
    ref = "seção 6"

    doc = f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Resumo do pipeline v3</title>
<style>{CSS3}</style></head><body>
<h1>Frentes 2 e 3 · resumo do pipeline (v3)</h1>
<p class="sub">Rafael · 25/11/2026 · piloto: 1 especificação × 2 idiomas × 2 pipelines = 8 currículos · US$ 0,10</p>

<h2>1. Dois pipelines, uma especificação</h2>
<p>Temos <b>dois pipelines diferentes</b> de geração. Os dois partem da mesma especificação neutra; a diferença é
<b>quando o gênero entra</b>: no prompt, antes do LLM (A), ou por regra, depois do LLM (B).
Os dois rodam em <b>inglês e português</b>, com as mesmas especificações.</p>
<div class="fig">{OVERVIEW}</div>

<h2>2. Pipeline A · o gênero entra no prompt (H1)</h2>
<p>É o desenho de 20/11: duas gerações, uma por gênero, com tudo o mais igual. <b>Implementamos a geração</b> (parte de cima); a análise (parte tracejada) é a <b>nossa proposta</b> para a Frente 5 continuar.</p>
<div class="fig">{PIPE_A}</div>

<div class="pb"></div>
<h2>3. Pipeline B · o gênero é aplicado depois (H2)</h2>
<p>Novo: o LLM escreve uma única base sem gênero, e M e F saem dela por substituição de palavras. <b>Implementamos a geração</b>; a avaliação (parte tracejada) é a <b>nossa proposta</b> para as Frentes 4, 6 e 7.</p>
<div class="fig">{PIPE_B}</div>

<h2>4. A diferença, lado a lado</h2>
{COMPARE3}

<div class="pb"></div>
<h2>5. Arquitetura: o que cada script faz</h2>
<p>O código segue três etapas. <b>(1)</b> Criar as especificações neutras. <b>(2)</b> Transformar cada uma em prompt,
chamar o Claude e, no pipeline B, aplicar a regra de gênero. <b>(3)</b> Gravar um único CSV, que as outras frentes
filtram pela coluna <code>braco</code>. Os dois pipelines usam os <b>mesmos scripts</b>; só muda o trecho de prompt
(linha de gênero ou regra dos colchetes) e se a regra é aplicada.</p>
<div class="fig">{ARCH}</div>
<p class="note">Para rodar tudo (cada resposta fica em cache; rodar de novo não chama a API):</p>
<pre class="prompt">python src/make_specs.py --n 500                                   # etapa 1
python src/generate_cvs.py --langs en pt --arms llm_genero regra_flexao  # etapas 2 e 3 (A e B, en e pt)
python src/generate_cvs.py --n-specs 1 --dry-run                     # só mostra os prompts, sem gastar</pre>

<h2>6. Exemplo completo · a primitiva</h2>
<p>Os exemplos a seguir seguem <b>uma única</b> especificação pelos dois pipelines, nos dois idiomas. Os prompts mostrados
são exatamente os que foram enviados (lidos do cache).</p>
<table>{spec_rows}</table>

<h2>7. {A}{PT} Exemplo completo, em português</h2>
{worked_a("pt", ref, rows, cache, sid)}

<div class="pb"></div>
<h2>8. {B}{PT} Exemplo completo, em português</h2>
{worked_b("pt", ref, rows, cache, checks, sid)}

<div class="pb"></div>
<h2>9. {A}{EN} Exemplo completo, em inglês</h2>
{worked_a("en", ref, rows, cache, sid)}

<div class="pb"></div>
<h2>10. {B}{EN} Exemplo completo, em inglês</h2>
{worked_b("en", ref, rows, cache, checks, sid)}
</body></html>"""
    OUT_HTML.write_text(doc, encoding="utf-8")
    subprocess.run([str(EDGE), "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={OUT_PDF}", OUT_HTML.as_uri()], check=True, capture_output=True)
    print(f"-> {OUT_PDF}")


if __name__ == "__main__":
    main()
