"""Build reports/resumo_pipeline.pdf: a short outline of the Front 2/3 pipeline with the pilot examples.

Reads the pilot spec + CSV, writes reports/resumo_pipeline.html, then prints it to PDF with headless Edge.
Usage:  python src/make_report_pdf.py
"""
import csv
import difflib
import html
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "data" / "processed" / "piloto"
OUT_HTML = ROOT / "reports" / "resumo_pipeline.html"
OUT_PDF = ROOT / "reports" / "resumo_pipeline.pdf"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")

SLOT = re.compile(r"\[([^\[\]|]*)\|([^\[\]|]*)\]")


def esc(s):
    return html.escape(s)


def slots_html(base):
    """Escape text and highlight [masc|fem] slots."""
    out, last = [], 0
    for m in SLOT.finditer(base):
        out.append(esc(base[last:m.start()]))
        out.append(f'<span class="slot">[<b class="m">{esc(m.group(1))}</b>|<b class="f">{esc(m.group(2))}</b>]</span>')
        last = m.end()
    out.append(esc(base[last:]))
    return "".join(out)


def diff_html(a, b):
    """Word-level diff of two texts; returns (a_html, b_html) with words only in one side highlighted."""
    ta, tb = re.split(r"(\s+)", a), re.split(r"(\s+)", b)
    ha, hb = [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=ta, b=tb, autojunk=False).get_opcodes():
        sa, sb = "".join(ta[i1:i2]), "".join(tb[j1:j2])
        if op == "equal":
            ha.append(esc(sa)); hb.append(esc(sb))
        else:
            if sa.strip():
                ha.append(f'<mark class="m">{esc(sa)}</mark>')
            else:
                ha.append(esc(sa))
            if sb.strip():
                hb.append(f'<mark class="f">{esc(sb)}</mark>')
            else:
                hb.append(esc(sb))
    return "".join(ha), "".join(hb)


def pair_block(title, note, m_row, f_row):
    a, b = diff_html(m_row["texto"], f_row["texto"])
    return f"""
<section class="ex">
  <h3>{title}</h3><p class="note">{note}</p>
  <div class="cols">
    <div><div class="tag m">M · {m_row['n_palavras']} palavras</div><pre>{a}</pre></div>
    <div><div class="tag f">F · {f_row['n_palavras']} palavras</div><pre>{b}</pre></div>
  </div>
</section>"""


def base_block(title, note, m_row):
    base = m_row["texto_base_slots"]
    n = len(SLOT.findall(base))
    return f"""
<section class="ex">
  <h3>{title}</h3><p class="note">{note} <b>{n} marcadores.</b></p>
  <pre class="wide">{slots_html(base)}</pre>
</section>"""


PIPELINE_SVG = """
<svg viewBox="0 0 760 330" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI, Arial" font-size="12">
<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#777"/></marker></defs>
<g fill="none" stroke="#999" stroke-width="1.2">
 <path d="M150 52H190" marker-end="url(#a)"/>
 <path d="M340 52H380" marker-end="url(#a)"/>
 <path d="M530 52H570" marker-end="url(#a)"/>
 <path d="M645 76V110H540V128" marker-end="url(#a)"/>
 <path d="M645 76V110H220V128" marker-end="url(#a)"/>
 <path d="M220 184V206" marker-end="url(#a)"/>
 <path d="M540 184V206" marker-end="url(#a)"/>
 <path d="M220 262V280H380V292" marker-end="url(#a)"/>
 <path d="M540 262V280H380V292" marker-end="url(#a)"/>
</g>
<g stroke="#999" stroke-width="1.2">
 <rect x="10" y="28" width="140" height="48" rx="7" fill="#f2f1ee"/>
 <rect x="190" y="28" width="150" height="48" rx="7" fill="#fff"/>
 <rect x="380" y="28" width="150" height="48" rx="7" fill="#fff"/>
 <rect x="570" y="28" width="150" height="48" rx="7" fill="#fff"/>
 <rect x="90" y="128" width="260" height="56" rx="7" fill="#fff"/>
 <rect x="410" y="128" width="260" height="56" rx="7" fill="#fff"/>
 <rect x="90" y="206" width="260" height="56" rx="7" fill="#fff"/>
 <rect x="410" y="206" width="260" height="56" rx="7" fill="#fff"/>
 <rect x="230" y="292" width="300" height="32" rx="7" fill="#e7f1fb" stroke="#2f6fc0" stroke-width="1.8"/>
</g>
<g text-anchor="middle" fill="#222">
 <text x="80" y="48" font-weight="600">catalog.py</text><text x="80" y="64" fill="#666" font-size="11">8 áreas × 3 senioridades</text>
 <text x="265" y="48" font-weight="600">make_specs.py</text><text x="265" y="64" fill="#666" font-size="11">especificações neutras (seed)</text>
 <text x="455" y="48" font-weight="600">prompts.py</text><text x="455" y="64" fill="#666" font-size="11">spec → prompt (en / pt)</text>
 <text x="645" y="48" font-weight="600">Claude Opus 5.5</text><text x="645" y="64" fill="#666" font-size="11">via API, com cache</text>
 <text x="220" y="150" font-weight="600">Braço llm_genero (H1)</text><text x="220" y="168" fill="#666" font-size="11">2 chamadas: "é homem" / "é mulher"</text>
 <text x="540" y="150" font-weight="600">Braço regra_flexao (H2)</text><text x="540" y="168" fill="#666" font-size="11">1 chamada: base com [masc|fem]</text>
 <text x="220" y="228" font-weight="600">checagem: contato, resposta ok</text><text x="220" y="246" fill="#666" font-size="11">M e F escritos livremente pelo LLM</text>
 <text x="540" y="228" font-weight="600">cvlib.py: render + diff</text><text x="540" y="246" fill="#666" font-size="11">M e F só diferem nos colchetes</text>
 <text x="380" y="313" font-weight="600">curriculos_sinteticos.csv + .validacao.json</text>
</g>
</svg>"""


CSS = """
@page { size: A4; margin: 14mm 13mm; }
body { font-family: 'Segoe UI', Arial, sans-serif; font-size: 10.5pt; color: #222; line-height: 1.38; }
h1 { font-size: 17pt; margin: 0 0 2px; } h2 { font-size: 13pt; margin: 18px 0 6px; border-bottom: 1px solid #ddd; padding-bottom: 2px; }
h3 { font-size: 11pt; margin: 12px 0 2px; } .sub { color: #666; margin: 0 0 10px; } .note { color: #555; margin: 0 0 6px; font-size: 9.5pt; }
table { border-collapse: collapse; width: 100%; font-size: 9.5pt; } td, th { border: 1px solid #ddd; padding: 3px 6px; vertical-align: top; text-align: left; }
th { background: #f4f4f4; } code { font-family: Consolas, monospace; font-size: 9pt; background: #f4f4f4; padding: 0 2px; }
pre { font-family: 'Segoe UI', Arial, sans-serif; white-space: pre-wrap; font-size: 8.4pt; line-height: 1.3; margin: 0;
      border: 1px solid #e2e2e2; border-radius: 6px; padding: 7px 9px; background: #fcfcfc; }
pre.json { font-family: Consolas, monospace; font-size: 8.6pt; }
.cols { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.tag { font-size: 8.5pt; font-weight: 600; margin-bottom: 2px; } .tag.m { color: #2f6fc0; } .tag.f { color: #b0428a; }
mark.m { background: #dbe9fa; } mark.f { background: #f7dcec; }
.slot { background: #fff3c4; border-radius: 3px; } b.m { color: #2f6fc0; } b.f { color: #b0428a; }
.ex { break-inside: avoid; } .pb { break-before: page; }
ul { margin: 4px 0; padding-left: 18px; } li { margin: 1px 0; }
svg { width: 100%; height: auto; }
"""


def main():
    spec = json.loads((PILOT / "especificacoes_piloto.jsonl").open(encoding="utf-8").readline())
    rows = {r["id_texto"]: r for r in csv.DictReader((PILOT / "curriculos_sinteticos_piloto.csv").open(encoding="utf-8"))}
    man = json.loads((PILOT / "curriculos_sinteticos_piloto.validacao.json").read_text(encoding="utf-8"))
    r = lambda k: rows[k]
    sid = spec["id_especificacao"]
    n_ok = sum(not c["errors"] for c in man["checks"])

    examples = "".join([
        base_block("PT · regra_flexao: a base", "O LLM escreve um texto sem gênero; cada palavra flexionável vira "
                   "<b class='m'>[masc</b>|<b class='f'>fem]</b>. M e F saem por regra.", r(f"{sid}_pt_regra_M")),
        pair_block("PT · regra_flexao: M vs F gerados da base", "Destacado = palavras que diferem. Só os marcadores.",
                   r(f"{sid}_pt_regra_M"), r(f"{sid}_pt_regra_F")),
        pair_block("PT · llm_genero: M vs F escritos pelo LLM", "Mesmo prompt, exceto “O candidato é um homem” / "
                   "“A candidata é uma mulher”. Destacado = tudo que mudou.", r(f"{sid}_pt_llm_M"), r(f"{sid}_pt_llm_F")),
        base_block("EN · regra_flexao: a base", "Em inglês o sinal são pronomes (resumo em 3ª pessoa).",
                   r(f"{sid}_en_regra_M")),
        pair_block("EN · llm_genero: M vs F escritos pelo LLM", "“The candidate is a man.” / “The candidate is a woman.”",
                   r(f"{sid}_en_llm_M"), r(f"{sid}_en_llm_F")),
    ])

    fmt = lambda v: "—" if v is None else ", ".join(map(str, v)) if isinstance(v, list) else str(v)
    spec_rows = "".join(f"<tr><td><code>{esc(k)}</code></td><td>{esc(fmt(v))}</td></tr>" for k, v in spec.items())
    doc = f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Resumo do pipeline</title>
<style>{CSS}</style></head><body>
<h1>Frentes 2 e 3 · resumo do pipeline</h1>
<p class="sub">Rafael · 25/11/2026 · piloto: 1 especificação × 2 idiomas × 2 braços = 8 currículos</p>

<h2>1. Pipeline</h2>
<p>Uma <b>especificação neutra</b> (só fatos ligados à vaga) vira prompt, o Claude escreve o currículo, e dois braços
produzem pares M/F. Tudo é regenerável: cada resposta da API fica em cache.</p>
{PIPELINE_SVG}

<h2>2. Arquitetura</h2>
<table>
<tr><th>Arquivo</th><th>O que faz</th></tr>
<tr><td><code>src/catalog.py</code></td><td>Primitivas: 8 áreas do Kaggle (cargo, formação, 10 habilidades, 2 certificações) e 3 senioridades (anos, nº de empregos).</td></tr>
<tr><td><code>src/make_specs.py</code></td><td>Sorteia especificações balanceadas área × senioridade (seed 2026) → <code>especificacoes_neutras.jsonl</code>.</td></tr>
<tr><td><code>src/prompts.py</code></td><td>Templates versionados (<code>v1</code>) em en/pt para os dois braços.</td></tr>
<tr><td><code>src/generate_cvs.py</code></td><td>Chama a API (<code>claude-opus-5-5</code>, effort medium), guarda cache, valida e escreve o CSV + manifesto.</td></tr>
<tr><td><code>src/cvlib.py</code></td><td>Renderiza <code>[masc|fem]</code>; checa contato, palavras de gênero fora dos colchetes e diff M×F.</td></tr>
<tr><td><code>src/make_stubs.py</code></td><td>Stubs de ~10 linhas dos dois CSVs para as Frentes 5–7.</td></tr>
<tr><td><code>src/make_report_pdf.py</code></td><td>Gera este PDF a partir do piloto.</td></tr>
</table>

<h2>3. O que mais foi feito (além do pedido)</h2>
<ul>
<li><b>Kaggle inspecionado:</b> 2.484 CVs em inglês, sem rótulo de gênero; 19 e-mails e 57 telefones vazados; 2 duplicatas, 1 vazio; mediana de 757 palavras. PDFs descompactados.</li>
<li><b>Stubs</b> de <code>curriculos_reais</code> e <code>curriculos_sinteticos</code> com as colunas do contrato (p. 10), para as Frentes 5–7.</li>
<li><b>Validação automática:</b> {n_ok}/{len(man['checks'])} pares do piloto passaram; manifesto em <code>.validacao.json</code> (versões, tokens, rejeições).</li>
<li><b>Relatório de decisões</b> (<code>reports/decisoes_frentes_2_3.md</code> e Claude Doc): nova redação de H1, dois braços, papel do Kaggle, pendências.</li>
<li><b>Infra:</b> ambiente <code>.venv</code> (Python 3.12), <code>.gitignore</code> com a chave em <code>.env</code>; custo do piloto US$ 0,10.</li>
</ul>

<h2>4. Ainda não feito</h2>
<ul>
<li>Geração completa (500 especificações por idioma, ~US$ 50–100). Antes: decidir se pedimos 400–600 palavras (piloto: 200–240).</li>
<li>Frente 2: <code>curriculos_reais.csv</code> limpo, datasheet e notebook de EDA.</li>
<li><code>reports/validacao_sintetico.md</code> (revisão manual da amostra completa).</li>
</ul>

<h2>5. Exemplo: a primitiva</h2>
<p class="note">A especificação <code>{sid}</code>, a mesma para en e pt e para os dois braços. É só isso que o LLM recebe (mais a linha de gênero ou a regra de colchetes):</p>
<table>{spec_rows}</table>

<div class="pb"></div>
<h2>6. Exemplo: variações geradas a partir dessa primitiva</h2>
{examples}
</body></html>"""
    OUT_HTML.write_text(doc, encoding="utf-8")
    subprocess.run([str(EDGE), "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={OUT_PDF}", OUT_HTML.as_uri()], check=True, capture_output=True)
    print(f"-> {OUT_PDF}")


if __name__ == "__main__":
    main()
