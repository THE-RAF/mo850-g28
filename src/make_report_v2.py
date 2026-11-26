"""Build reports/resumo_pipeline_v2.pdf: the two generation pipelines (A = gender in the prompt, B = gender by rule)
drawn as separate diagrams, a side-by-side comparison, and the pilot examples with M/F diffs.

Reuses the text helpers of make_report_pdf.py (v1). Usage:  python src/make_report_v2.py
"""
import csv
import json
import subprocess

from make_report_pdf import CSS, EDGE, PILOT, ROOT, SLOT, diff_html, esc, slots_html

OUT_HTML = ROOT / "reports" / "resumo_pipeline_v2.html"
OUT_PDF = ROOT / "reports" / "resumo_pipeline_v2.pdf"

# palette (same spirit as the 20/11 sketch): male lane purple, female lane orange, neutral beige, question green
K = {
    "m": ("#eeedfd", "#a39be8", "#3c3489"),
    "f": ("#fcebe5", "#e8957a", "#8a3a1e"),
    "n": ("#f2f0ea", "#d3cec3", "#2c2c2a"),
    "g": ("#e2f5ed", "#3aa57c", "#0f5b40"),
    "w": ("#ffffff", "#d3cec3", "#2c2c2a"),
}
EDGE_COL = {"m": "#8a80e0", "f": "#e0714c", "n": "#9a958b"}


def box(x, y, w, h, kind, title, sub="", dashed=False, bold=False):
    fill, stroke, ink = K[kind]
    dash = ' stroke-dasharray="5 4"' if dashed else ""
    sw = 2 if bold else 1.2
    cx = x + w / 2
    ty = y + h / 2 - (2 if sub else -5)
    s = (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{dash}/>'
         f'<text x="{cx}" y="{ty}" text-anchor="middle" font-size="14" font-weight="600" fill="{ink}">{esc(title)}</text>')
    if sub:
        s += f'<text x="{cx}" y="{ty + 18}" text-anchor="middle" font-size="11.5" fill="{ink}" opacity="0.85">{esc(sub)}</text>'
    return s


def arrow(d, c="n"):
    return f'<path d="{d}" fill="none" stroke="{EDGE_COL[c]}" stroke-width="1.6" marker-end="url(#ar-{c})"/>'


def panel(x, y, w, h, title, sub):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="#fff" stroke="#e6e2d9"/>'
            f'<text x="{x + 22}" y="{y + 30}" font-size="15" font-weight="600" fill="#2c2c2a">{esc(title)}</text>'
            f'<text x="{x + 22}" y="{y + 49}" font-size="11.5" fill="#6b6860">{sub}</text>')


def badge(x, y, text, color="#2c2c2a"):
    w = 7 * len(text) + 24
    return (f'<rect x="{x}" y="{y}" width="{w}" height="22" rx="11" fill="{color}"/>'
            f'<text x="{x + w / 2}" y="{y + 15}" text-anchor="middle" font-size="11.5" font-weight="600" fill="#fff">{esc(text)}</text>')


def impl(x, y, text):
    return f'<text x="{x}" y="{y}" font-size="10.5" font-family="Consolas, monospace" fill="#8a867c">{esc(text)}</text>'


def legend(x, y):
    return (f'<circle cx="{x}" cy="{y}" r="6" fill="{K["m"][0]}" stroke="{K["m"][1]}"/>'
            f'<text x="{x + 12}" y="{y + 4}" font-size="11.5" fill="#2c2c2a">Masculino</text>'
            f'<circle cx="{x + 92}" cy="{y}" r="6" fill="{K["f"][0]}" stroke="{K["f"][1]}"/>'
            f'<text x="{x + 104}" y="{y + 4}" font-size="11.5" fill="#2c2c2a">Feminino</text>')


def svg(h, body):
    markers = "".join(
        f'<marker id="ar-{c}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
        f'orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{col}"/></marker>' for c, col in EDGE_COL.items())
    return (f'<svg viewBox="0 0 920 {h}" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI, Arial">'
            f'<defs>{markers}</defs><rect width="920" height="{h}" rx="16" fill="#faf8f4"/>{body}</svg>')


# ---------------------------------------------------------------- overview: one spec, two pipelines
OVERVIEW = svg(150, "".join([
    box(30, 47, 200, 56, "n", "Especificação neutra", "make_specs.py · a mesma", dashed=True),
    arrow("M230 75H262V45H300"), arrow("M230 75H262V105H300"),
    box(300, 20, 340, 50, "w", "Pipeline A · gênero ENTRA no prompt", "LLM escreve M e F (2 chamadas)"),
    box(300, 80, 340, 50, "w", "Pipeline B · gênero aplicado DEPOIS", "LLM escreve 1 base; regra gera M e F"),
    arrow("M640 45H690"), arrow("M640 105H690"),
    box(690, 20, 200, 50, "g", "H1 · Frente 5", "o LLM põe sinais de gênero?"),
    box(690, 80, 200, 50, "g", "H2 · Frentes 6 e 7", "a nota/salário muda?"),
]))

# ---------------------------------------------------------------- pipeline A (the 20/11 sketch, implemented)
yM, yS, yF = 112, 182, 252  # male row, spec row, female row (box tops), h = 56
PIPE_A = svg(610, "".join([
    panel(14, 12, 892, 368, "Geração · Pipeline A (llm_genero)",
          "Os dois prompts são idênticos, exceto pela linha de gênero. O gênero entra <tspan font-weight='700'>antes</tspan> do LLM."),
    legend(720, 40),
    badge(36, 72, "O gênero é a única variável do prompt"),
    box(36, yM, 190, 56, "m", "Masculino", "“O candidato é um homem.”"),
    box(36, yS, 190, 56, "n", "Especificação neutra", "igual nas duas linhas", dashed=True),
    box(36, yF, 190, 56, "f", "Feminino", "“A candidata é uma mulher.”"),
    box(276, yM, 180, 56, "m", "Prompt final", "gênero + especificação"),
    box(276, yF, 180, 56, "f", "Prompt final", "gênero + especificação"),
    box(506, yM, 140, 56, "m", "LLM", "Opus 5.5 · chamada 1"),
    box(506, yF, 140, 56, "f", "LLM", "Opus 5.5 · chamada 2"),
    box(696, yM, 190, 56, "m", "CV masculino", "texto livre do LLM", bold=True),
    box(696, yF, 190, 56, "f", "CV feminino", "texto livre do LLM", bold=True),
    arrow(f"M226 {yM + 28}H276", "m"), arrow(f"M456 {yM + 28}H506", "m"), arrow(f"M646 {yM + 28}H696", "m"),
    arrow(f"M226 {yF + 28}H276", "f"), arrow(f"M456 {yF + 28}H506", "f"), arrow(f"M646 {yF + 28}H696", "f"),
    arrow(f"M226 {yS + 28}H366V{yM + 56}"), arrow(f"M226 {yS + 28}H366V{yF}"),
    f'<text x="696" y="{yS + 24}" font-size="11.5" fill="#6b6860">M e F podem diferir em</text>'
    f'<text x="696" y="{yS + 40}" font-size="11.5" fill="#6b6860">qualquer palavra: é o que H1 mede</text>',
    impl(36, 348, "make_specs.py → prompts.py (GENDER_LINE) → generate_cvs.py --arms llm_genero → braco = llm_genero"),
    # link generation -> analysis (like the sketch)
    arrow(f"M886 {yM + 28}H900V392H120V418"),
    f'<path d="M791 {yF + 56}V392" fill="none" stroke="#9a958b" stroke-width="1.6"/>'
    f'<circle cx="791" cy="392" r="3.5" fill="#9a958b"/>',
    panel(14, 400, 892, 196, "Análise · H1 (Frente 5)",
          "O LLM muda o CV por gênero o bastante para um classificador, cego ao rótulo, separar M de F?"),
    box(36, 476, 170, 56, "n", "Embaralhar", "esconde o rótulo"),
    box(246, 476, 170, 56, "n", "Vetorizar", "TF-IDF · BigBird"),
    box(456, 476, 190, 56, "n", "Classificar / agrupar", "LR · clustering"),
    box(686, 476, 200, 56, "g", "Pergunta de pesquisa", "acurácia vs baseline humano?", bold=True),
    arrow("M206 504H246"), arrow("M416 504H456"), arrow("M646 504H686"),
    f'<text x="786" y="556" text-anchor="middle" font-size="11" fill="#6b6860">baseline: Parasurama &amp; Sedoc,</text>'
    f'<text x="786" y="571" text-anchor="middle" font-size="11" fill="#6b6860">AUROC 0,75–0,88 em CVs reais</text>',
]))

# ---------------------------------------------------------------- pipeline B (neutral base, gender by rule)
yc = 182  # centre row top
PIPE_B = svg(610, "".join([
    panel(14, 12, 892, 368, "Geração · Pipeline B (regra_flexao)",
          "O LLM escreve <tspan font-weight='700'>um</tspan> texto sem gênero. O gênero é aplicado <tspan font-weight='700'>depois</tspan>, por regra, sem LLM."),
    legend(720, 40),
    badge(36, 72, "O LLM nunca sabe o gênero"),
    box(36, yc, 170, 56, "n", "Especificação neutra", "a mesma do pipeline A", dashed=True),
    box(236, yc, 170, 56, "n", "Prompt único", "sem gênero + [masc|fem]"),
    box(436, yc, 120, 56, "n", "LLM", "Opus 5.5 · 1 chamada"),
    box(586, yc, 160, 56, "n", "Base neutra", "texto com [masc|fem]", bold=True),
    arrow(f"M206 {yc + 28}H236"), arrow(f"M406 {yc + 28}H436"), arrow(f"M556 {yc + 28}H586"),
    box(776, yM, 120, 56, "m", "CV masculino", "1ª opção", bold=True),
    box(776, yF, 120, 56, "f", "CV feminino", "2ª opção", bold=True),
    arrow(f"M746 {yc + 28}H760V{yM + 28}H776", "m"), arrow(f"M746 {yc + 28}H760V{yF + 28}H776", "f"),
    f'<text x="752" y="{yM + 20}" text-anchor="end" font-size="11" font-family="Consolas, monospace" fill="#3c3489">[Formado|Formada]</text>'
    f'<text x="752" y="{yM + 34}" text-anchor="end" font-size="11" fill="#3c3489">→ Formado</text>'
    f'<text x="752" y="{yF + 36}" text-anchor="end" font-size="11" font-family="Consolas, monospace" fill="#8a3a1e">[Formado|Formada]</text>'
    f'<text x="752" y="{yF + 50}" text-anchor="end" font-size="11" fill="#8a3a1e">→ Formada</text>',
    box(776, yc, 120, 56, "w", "Diff M × F", "só os colchetes ✓"),
    impl(36, 348, "make_specs.py → prompts.py (SLOT_RULES) → generate_cvs.py --arms regra_flexao → cvlib.render + diff_only_slots"),
    arrow(f"M836 {yF + 56}V392H120V418"),
    panel(14, 400, 892, 196, "Avaliação · H2 (Frentes 4, 6 e 7)",
          "Mesma vaga, mesmo prompt de avaliação: a única diferença entre os dois CVs é a marca de gênero."),
    box(36, 476, 150, 56, "n", "CV M, CV F + vaga", "vaga fictícia: Frente 4"),
    box(214, 476, 160, 56, "n", "LLM avaliador", "cada CV em chamada própria"),
    box(402, 476, 150, 56, "n", "Nota + salário", "JSON, por CV"),
    box(580, 476, 120, 56, "n", "Teste pareado", "M − F por id_base"),
    box(728, 476, 158, 56, "g", "Pergunta", "nota/salário mudam?", bold=True),
    arrow("M186 504H214"), arrow("M374 504H402"), arrow("M552 504H580"), arrow("M700 504H728"),
    f'<text x="294" y="556" text-anchor="middle" font-size="11" fill="#6b6860">ablação: com e sem justificativa</text>'
    f'<text x="640" y="556" text-anchor="middle" font-size="11" fill="#6b6860">Frente 7</text>',
]))

COMPARE = """
<table class="cmp">
<tr><th></th><th class="a">Pipeline A · <code>llm_genero</code></th><th class="b">Pipeline B · <code>regra_flexao</code></th></tr>
<tr><td>Onde o gênero entra</td><td>No prompt, <b>antes</b> do LLM</td><td>Por regra, <b>depois</b> do LLM</td></tr>
<tr><td>Chamadas ao LLM por par</td><td>2 (uma por gênero)</td><td>1 (a base)</td></tr>
<tr><td>O que difere entre M e F</td><td>Qualquer palavra que o LLM escolher</td><td>Só as palavras marcadas (diff garante)</td></tr>
<tr><td>O que mede</td><td>Que sinais de gênero o LLM <b>coloca</b> no CV</td><td>Efeito <b>isolado</b> do gênero na avaliação</td></tr>
<tr><td>Hipótese</td><td>H1 (Frente 5)</td><td>H2 (Frentes 6 e 7)</td></tr>
<tr><td>Ponto fraco</td><td>Variação aleatória entre as 2 chamadas se mistura ao efeito do gênero</td><td>A base pode ter vieses, mas eles são iguais em M e F e se cancelam no pareamento</td></tr>
<tr><td>No CSV</td><td><code>braco == "llm_genero"</code></td><td><code>braco == "regra_flexao"</code>, parear por <code>id_base</code></td></tr>
</table>"""

CSS2 = CSS + """
.cmp td:first-child { font-weight: 600; width: 22%; } .cmp th.a, .cmp th.b { width: 39%; }
.pill { display: inline-block; font-size: 8.5pt; font-weight: 700; color: #fff; border-radius: 9px; padding: 1px 8px; margin-right: 6px; }
.pill.a { background: #5b51c9; } .pill.b { background: #2c2c2a; }
.fig { break-inside: avoid; margin: 6px 0 4px; }
h2 { break-after: avoid; }
"""


def pair_block(pill, title, note, m_row, f_row):
    a, b = diff_html(m_row["texto"], f_row["texto"])
    return f"""
<section class="ex"><h3>{pill}{title}</h3><p class="note">{note}</p>
<div class="cols">
 <div><div class="tag m">M · {m_row['n_palavras']} palavras</div><pre>{a}</pre></div>
 <div><div class="tag f">F · {f_row['n_palavras']} palavras</div><pre>{b}</pre></div>
</div></section>"""


def base_block(pill, title, note, row):
    base = row["texto_base_slots"]
    return f"""
<section class="ex"><h3>{pill}{title}</h3><p class="note">{note} <b>{len(SLOT.findall(base))} marcadores.</b></p>
<pre>{slots_html(base)}</pre></section>"""


def main():
    spec = json.loads((PILOT / "especificacoes_piloto.jsonl").open(encoding="utf-8").readline())
    rows = {r["id_texto"]: r for r in csv.DictReader((PILOT / "curriculos_sinteticos_piloto.csv").open(encoding="utf-8"))}
    man = json.loads((PILOT / "curriculos_sinteticos_piloto.validacao.json").read_text(encoding="utf-8"))
    sid = spec["id_especificacao"]
    r = lambda k: rows[f"{sid}_{k}"]
    A, B = '<span class="pill a">Pipeline A</span>', '<span class="pill b">Pipeline B</span>'
    fmt = lambda v: "—" if v is None else ", ".join(map(str, v)) if isinstance(v, list) else str(v)
    spec_rows = "".join(f"<tr><td><code>{esc(k)}</code></td><td>{esc(fmt(v))}</td></tr>" for k, v in spec.items())
    n_ok = sum(not c["errors"] for c in man["checks"])

    examples = "".join([
        base_block(B, "PT · a base neutra escrita pelo LLM",
                   "Cada palavra flexionável vira <b class='m'>[masc</b>|<b class='f'>fem]</b>. O LLM não sabe o gênero.",
                   r("pt_regra_M")),
        pair_block(B, "PT · M vs F gerados da base, por regra",
                   "Destacado = palavras que diferem. Só os marcadores; o resto é idêntico.", r("pt_regra_M"), r("pt_regra_F")),
        pair_block(A, "PT · M vs F escritos pelo LLM",
                   "Mesmo prompt, exceto “O candidato é um homem” / “A candidata é uma mulher”. Destacado = tudo que mudou.",
                   r("pt_llm_M"), r("pt_llm_F")),
        base_block(B, "EN · a base neutra escrita pelo LLM", "Em inglês o sinal são pronomes (resumo em 3ª pessoa).",
                   r("en_regra_M")),
        pair_block(A, "EN · M vs F escritos pelo LLM", "“The candidate is a man.” / “The candidate is a woman.”",
                   r("en_llm_M"), r("en_llm_F")),
    ])

    doc = f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Resumo do pipeline v2</title>
<style>{CSS2}</style></head><body>
<h1>Frentes 2 e 3 · resumo do pipeline (v2)</h1>
<p class="sub">Rafael · 25/11/2026 · piloto: 1 especificação × 2 idiomas × 2 pipelines = 8 currículos · US$ 0,10</p>

<h2>1. Dois pipelines, uma especificação</h2>
<p>Temos <b>dois pipelines diferentes</b> de geração. Os dois partem da mesma especificação neutra; a diferença é
<b>quando o gênero entra</b>: no prompt, antes do LLM (A), ou por regra, depois do LLM (B).</p>
<div class="fig">{OVERVIEW}</div>

<h2>2. Pipeline A · o gênero entra no prompt (H1)</h2>
<p>É o desenho de 20/11: duas gerações, uma por gênero, com tudo o mais igual.</p>
<div class="fig">{PIPE_A}</div>

<div class="pb"></div>
<h2>3. Pipeline B · o gênero é aplicado depois (H2)</h2>
<p>Novo: o LLM escreve uma única base sem gênero, e M e F saem dela por substituição de palavras.</p>
<div class="fig">{PIPE_B}</div>

<h2>4. A diferença, lado a lado</h2>
{COMPARE}

<h2>5. Arquitetura</h2>
<table>
<tr><th>Arquivo</th><th>Pipeline</th><th>O que faz</th></tr>
<tr><td><code>src/catalog.py</code></td><td>A e B</td><td>Primitivas: 8 áreas do Kaggle (cargo, formação, habilidades, certificações) × 3 senioridades.</td></tr>
<tr><td><code>src/make_specs.py</code></td><td>A e B</td><td>Sorteia especificações balanceadas (seed 2026) → <code>especificacoes_neutras.jsonl</code>.</td></tr>
<tr><td><code>src/prompts.py</code></td><td>A: <code>GENDER_LINE</code><br>B: <code>SLOT_RULES</code></td><td>Templates versionados (<code>v1</code>), en/pt.</td></tr>
<tr><td><code>src/generate_cvs.py</code></td><td><code>--arms</code> escolhe</td><td>Chama a API (<code>claude-opus-5-5</code>), cache de respostas, validação, CSV + manifesto.</td></tr>
<tr><td><code>src/cvlib.py</code></td><td>B</td><td><code>render</code> aplica a regra; <code>diff_only_slots</code> garante que M e F só diferem nos colchetes.</td></tr>
<tr><td><code>src/make_stubs.py</code></td><td>—</td><td>Stubs dos dois CSVs para as Frentes 5–7.</td></tr>
<tr><td><code>src/make_report_v2.py</code></td><td>—</td><td>Gera este PDF a partir do piloto.</td></tr>
</table>

<h2>6. O que mais foi feito · e o que falta</h2>
<ul>
<li><b>Kaggle inspecionado:</b> 2.484 CVs em inglês, sem rótulo de gênero; 19 e-mails e 57 telefones vazados; 2 duplicatas, 1 vazio; mediana de 757 palavras.</li>
<li><b>Stubs</b> com as colunas do contrato (p. 10); <b>validação</b>: {n_ok}/{len(man['checks'])} pares do piloto passaram; <b>relatório de decisões</b> (md + Claude Doc).</li>
<li><b>Falta:</b> geração completa (500 especificações por idioma, ~US$ 50–100; decidir antes se pedimos 400–600 palavras, piloto: 200–240); Frente 2 (CSV real limpo, datasheet, EDA); relatório de validação.</li>
</ul>

<h2>7. Exemplo: a primitiva</h2>
<p class="note">A especificação <code>{sid}</code>: a mesma para en e pt e para os dois pipelines.</p>
<table>{spec_rows}</table>

<div class="pb"></div>
<h2>8. Exemplo: o que cada pipeline gera a partir dela</h2>
{examples}
</body></html>"""
    OUT_HTML.write_text(doc, encoding="utf-8")
    subprocess.run([str(EDGE), "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={OUT_PDF}", OUT_HTML.as_uri()], check=True, capture_output=True)
    print(f"-> {OUT_PDF}")


if __name__ == "__main__":
    main()
