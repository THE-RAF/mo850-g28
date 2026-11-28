"""Build the two PDFs the team can read instead of running the dashboard:

  reports/relatorio_completo.pdf  cover, contents, how to open the dashboard (with screenshots), then every
                                  dashboard page in sidebar order, as the dashboard shows it
  reports/resumo_2_paginas.pdf    the study on two pages: question, design, H1, H2, what it means, how to open
  reports/img/painel.png          a screenshot for the README

The script starts the dashboard on a spare port with an empty ANTHROPIC_API_KEY, so a local .env key is never
loaded and the pages look as they do on a teammate's machine. It drives the installed Edge (or Chrome) with
Playwright, reads each page once it has rendered, and prints the result to A4. No API calls.

Needs, on top of requirements.txt:  pip install playwright   (no browser download: it uses Edge or Chrome)
Usage:  python reports/make_pdfs.py
"""
import base64
import html
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
OUT_FULL = ROOT / "reports" / "relatorio_completo.pdf"
OUT_SHORT = ROOT / "reports" / "resumo_2_paginas.pdf"
README_SHOT = ROOT / "reports" / "img" / "painel.png"
REPO = "github.com/THE-RAF/mo850-g28"
TITLE = "Viés de gênero em avaliação de currículos por LLMs"
STYLES = (ROOT / "dashboard" / "static" / "styles.css").read_text(encoding="utf-8")
SCALE = 0.66  # dashboard pages are laid out ~1040 px wide; this fits them on A4
VIEW = {"width": 1440, "height": 1100}  # tall enough to show the whole sidebar

# ---------------------------------------------------------------- dashboard


def start_dashboard() -> tuple[subprocess.Popen, str]:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "ANTHROPIC_API_KEY": "", "PYTHONIOENCODING": "utf-8"}  # empty: .env is never read
    env.pop("_KEY_FROM_DASHBOARD", None)
    proc = subprocess.Popen([sys.executable, "-m", "dashboard", "--port", str(port), "--no-open"], cwd=ROOT, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    for _ in range(200):
        try:
            status = json.load(urllib.request.urlopen(base + "/api/status", timeout=2))
        except (OSError, ValueError):
            time.sleep(0.3)
            continue
        if status.get("key"):  # never photograph a configured key
            proc.kill()
            raise SystemExit("o painel achou uma chave da API; nada foi impresso")
        return proc, base
    proc.kill()
    raise SystemExit("o painel não subiu")


def settle(page, extra=600):
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(extra)


def go(page, base, step_id):
    page.goto(f"{base}/#/{step_id}")
    page.evaluate("() => window.scrollTo(0, 0)")
    settle(page)


RAIL_JS = """() => [...document.querySelectorAll('.rail-group')].map(g => ({
  group: g.querySelector('.rail-label').textContent.trim(),
  sub: (g.querySelector('.rail-sub') || {}).textContent || '',
  items: [...g.querySelectorAll('.rail-item')].map(a => ({ id: a.getAttribute('href').slice(2),
                                                         title: a.children[1].textContent.trim() })) }))"""

# A copy of the page, with folded parts open and the pair lists cut to their first rows.
MAIN_JS = """() => { const m = document.querySelector('main').cloneNode(true);
  m.querySelectorAll('details').forEach(d => d.open = true);
  const body = m.querySelector('tbody');
  if (location.hash.endsWith('pares') && body && body.rows.length > 20) {
    [...body.rows].slice(20).forEach(r => r.remove());
    const note = '<p class="muted small">Só os 20 primeiros pares. No painel estão todos, com filtros, e cada par abre ' +
                 'com as versões M e F lado a lado.</p>';
    const more = m.querySelector('.more');
    if (more) more.outerHTML = note; else body.closest('table').insertAdjacentHTML('afterend', note);
  }
  return m.innerHTML; }"""

CARD_JS = """(title) => { const c = [...document.querySelectorAll('section.card')]
  .find(c => (c.querySelector('.card-head h3') || {}).textContent === title); return c ? c.outerHTML : ''; }"""

BOXES_JS = """(sels) => sels.map(s => { const e = document.querySelector(s); if (!e) return null;
  const r = e.getBoundingClientRect(); return [r.left / innerWidth, r.top / innerHeight, r.width / innerWidth,
  Math.min(r.height, innerHeight - r.top) / innerHeight]; })"""


def shot(page, path=None) -> str:
    """Viewport screenshot as a data URI (JPEG keeps the PDF small); optionally also saved as PNG."""
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(path))
    return "data:image/jpeg;base64," + base64.b64encode(page.screenshot(type="jpeg", quality=82)).decode()


def launch(p):
    for channel in ("msedge", "chrome"):
        try:
            return p.chromium.launch(channel=channel)
        except Exception:  # noqa: BLE001: try the next installed browser
            continue
    raise SystemExit("preciso do Edge ou do Chrome instalado")


def collect(base):
    """Every page's rendered HTML, the tutorial screenshots and the fragments the two-page summary reuses."""
    out = {"pages": [], "shots": {}, "frag": {}}
    with sync_playwright() as p:
        browser = launch(p)
        page = browser.new_page(viewport=VIEW, device_scale_factor=2)
        go(page, base, "estudo")
        out["rail"] = page.evaluate(RAIL_JS)

        # tutorial screenshots, with the regions the text points at
        out["shots"]["estudo"] = (shot(page, README_SHOT), page.evaluate(BOXES_JS, [
            ".rail-group:nth-of-type(1)", ".rail-group.tone-A", ".rail-group.tone-B", ".rail-group:nth-last-of-type(2)",
            ".rail-foot .side-box"]))
        go(page, base, "a-pares")
        page.locator("main table tbody tr").first.click()
        settle(page)
        out["shots"]["pares"] = (shot(page), [])
        go(page, base, "a-gerar")
        page.get_by_text("custo estimado").first.wait_for(timeout=30000)
        out["shots"]["gerar"] = (shot(page), page.evaluate(BOXES_JS, [".rail-foot .side-box"]))
        go(page, base, "resultados")
        out["shots"]["resultados"] = (shot(page), [])

        for group in out["rail"]:
            for item in group["items"]:
                go(page, base, item["id"])
                out["pages"].append({**item, "group": group["group"], "sub": group["sub"].strip(),
                                     "html": page.evaluate(MAIN_JS)})
                if item["id"] == "resultados":
                    out["frag"]["answers"] = page.evaluate("() => document.querySelector('.answers').outerHTML")
                    out["frag"]["flow"] = page.evaluate(CARD_JS, "O estudo em um diagrama")
                if item["id"] == "a-conclusao":
                    out["frag"]["attempts"] = page.evaluate("() => document.querySelector('.attempts').outerHTML")
                if item["id"] == "b-conclusao":
                    out["frag"]["h2"] = page.evaluate(CARD_JS, "Em todos os casos")

        out["browser"] = f"{browser.browser_type.name} {browser.version}"
        browser.close()
    return out


# ---------------------------------------------------------------- printing

PRINT_CSS = """
@page { size: A4; margin: 13mm 13mm 15mm; }
:root, html, body { background: #fff; }
body { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.main { max-width: none; width: auto; padding: 0; }
.chapter { break-before: page; }
.band { display: flex; justify-content: space-between; font-size: 12px; color: var(--muted); letter-spacing: .05em;
        text-transform: uppercase; border-bottom: 1px solid var(--line); padding-bottom: 7px; margin-bottom: 20px; }
.tile, .fig, svg, tr, .hyp, .verdict, .att-row, .shot, .step, .why li, .limits li, .legend { break-inside: avoid; }
h1, h2, h3, h4, .card-head { break-after: avoid; }
button, input, select, textarea { pointer-events: none; }
.cover { height: 250mm; display: flex; flex-direction: column; justify-content: center; gap: 18px; }
.cover .kicker { font-size: 15px; letter-spacing: .08em; text-transform: uppercase; color: var(--accent); font-weight: 600; }
.cover h1 { font-size: 50px; line-height: 1.08; letter-spacing: -.02em; max-width: 900px; margin: 0; }
.cover p { font-size: 19px; color: var(--muted); max-width: 820px; margin: 0; }
.cover .meta { margin-top: 28px; font-size: 15px; color: var(--ink); line-height: 1.7; }
.toc h2, .guide h2 { font-size: 30px; margin: 0 0 18px; }
.toc-group { margin-bottom: 16px; }
.toc-group h4 { font-size: 12px; letter-spacing: .06em; text-transform: uppercase; color: var(--muted); margin: 0 0 6px; }
.toc-row { display: flex; gap: 12px; align-items: baseline; font-size: 16px; padding: 4px 0; border-bottom: 1px dotted var(--line); }
.toc-row .no { color: var(--muted); width: 26px; font-variant-numeric: tabular-nums; }
.toc-row .pg { margin-left: auto; color: var(--muted); font-variant-numeric: tabular-nums; }
.guide .steps { display: grid; gap: 12px; margin-bottom: 22px; }
.step { display: grid; grid-template-columns: 40px 1fr; gap: 14px; align-items: start; font-size: 16px; }
.step .n { width: 32px; height: 32px; border-radius: 50%; background: var(--accent); color: #fff; display: grid;
           place-items: center; font-weight: 700; }
.step p { margin: 4px 0 0; color: var(--muted); }
code.cmd { display: inline-block; background: #2c2c2a; color: #f4f1ea; padding: 3px 9px; border-radius: 6px; font-size: 14px; }
.shot { position: relative; margin: 6px 0 22px; border: 1px solid var(--line); border-radius: 10px; overflow: hidden; }
.shot img { display: block; width: 100%; }
.shot .mark { position: absolute; border: 3px solid #e05a2b; border-radius: 8px; }
.shot .mark b { position: absolute; top: -14px; right: -14px; width: 28px; height: 28px; border-radius: 50%; background: #e05a2b;
                color: #fff; display: grid; place-items: center; font-size: 15px; }
.legend { display: grid; gap: 6px; font-size: 15px; margin: -10px 0 22px; }
.legend span b { display: inline-grid; place-items: center; width: 22px; height: 22px; border-radius: 50%; background: #e05a2b;
                  color: #fff; font-size: 12px; margin-right: 8px; }
.note { background: var(--soft); border-radius: 10px; padding: 12px 16px; font-size: 15px; }
"""

FOOTER = ('<div style="font-family:Segoe UI,Arial;font-size:7.5px;color:#8a867d;width:100%;margin:0 13mm;'
          'display:flex;justify-content:space-between"><span>{title} · MO850 · Grupo 28</span>'
          '<span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>')


def document(body: str, extra_css: str = "") -> str:
    return (f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>{TITLE}</title>'
            f"<style>{STYLES}</style><style>{PRINT_CSS}{extra_css}</style></head><body>{body}</body></html>")


def print_pdf(browser_page, doc: str, path: Path, footer: bool = True):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "doc.html"
        src.write_text(doc, encoding="utf-8")
        browser_page.goto(src.as_uri())
        browser_page.wait_for_load_state("load")
        browser_page.pdf(path=str(path), format="A4", print_background=True, scale=SCALE, prefer_css_page_size=True,
                         display_header_footer=footer, header_template="<div></div>",
                         footer_template=FOOTER.format(title=TITLE) if footer else "<div></div>")
    return PdfReader(str(path))


def marked_shot(uri, boxes, labels=None) -> str:
    marks = "".join(
        f'<div class="mark" style="left:{x * 100:.2f}%;top:{y * 100:.2f}%;width:{w * 100:.2f}%;height:{h * 100:.2f}%">'
        f"<b>{i + 1}</b></div>" for i, (x, y, w, h) in enumerate(b for b in boxes if b))
    return f'<div class="shot"><img src="{uri}">{marks}</div>'


# ---------------------------------------------------------------- full report

def guide(shots) -> str:
    estudo, gerar = shots["estudo"], shots["gerar"]
    return f"""<section class="chapter guide"><div class="band"><span>Antes de começar</span><span>Guia do painel</span></div>
  <h2>Como abrir o painel</h2>
  <div class="steps">
    <div class="step"><span class="n">1</span><div><b>Baixe o repositório</b>
      <p>Em <b>{REPO}</b>: <i>Code → Download ZIP</i> e descompacte, ou <code class="cmd">git clone https://{REPO}</code>.</p></div></div>
    <div class="step"><span class="n">2</span><div><b>Windows: dois cliques em <code class="cmd">start.cmd</code></b>
      <p>Na primeira vez ele cria o ambiente Python (<code>.venv</code>) e instala as dependências, uns 2 minutos. Precisa do
      Python 3.10 ou mais novo (python.org). Mac ou Linux: <code class="cmd">pip install -r requirements.txt</code> e
      <code class="cmd">python -m dashboard</code>.</p></div></div>
    <div class="step"><span class="n">3</span><div><b>O painel abre no navegador, em http://127.0.0.1:8766</b>
      <p>Ele roda só no seu computador. Para parar, feche a janela preta.</p></div></div>
  </div>
  {marked_shot(*estudo)}
  <div class="legend">
    <span><b>1</b>Visão geral: o estudo, as hipóteses e os datasets.</span>
    <span><b>2</b>Pipeline A: os dados de H1 (o gênero aparece no texto?) e a sua análise, passo a passo.</span>
    <span><b>3</b>Pipeline B: os dados de H2 (a nota muda com o gênero?) e a sua análise.</span>
    <span><b>4</b>Resultados: as duas respostas, os limites e os próximos passos.</span>
    <span><b>5</b>Chave da API: só para gerar dados novos. Para ler tudo, não precisa.</span>
  </div>
  <h3>Tudo já está pronto</h3>
  <p>Os datasets, as análises e os resultados estão no repositório. Abrir e navegar pelo painel não usa a API e não custa
  nada. As teclas <b>[</b> e <b>]</b> passam de uma etapa para a outra.</p>
  <h3>Ver os pares</h3>
  <p>Em <i>Pares</i>, clique numa linha para ver a versão masculina e a feminina lado a lado, com as diferenças marcadas,
  a especificação de origem, o prompt e as checagens.</p>
  {marked_shot(*shots["pares"])}
  <h3>Gerar de novo (opcional)</h3>
  <p>As páginas <i>Gerar</i> refazem o dataset ao vivo. Para isso, cole a <b>sua</b> chave da API em <b>1</b>: o custo vai
  para a sua conta, e a chave fica só no seu computador. Com a semente 2026 e até 500 especificações, as respostas
  vêm do cache que está no repositório: nada é cobrado.</p>
  {marked_shot(*gerar)}
  <div class="note">Este relatório é o próprio painel, impresso página por página na ordem da barra lateral. Gráficos e
  tabelas mostram a primeira opção de cada seletor (por exemplo, o primeiro idioma); no painel dá para trocar.</div>
</section>"""


def full_report(data, pages_of=None) -> str:
    pages_of = pages_of or {}
    n = 0
    toc, chapters = [], []
    for group in data["rail"]:
        rows = []
        for item in group["items"]:
            n += 1
            page = next(p for p in data["pages"] if p["id"] == item["id"])
            rows.append(f'<div class="toc-row"><span class="no">{n:02d}</span><span>{html.escape(item["title"])}</span>'
                        f'<span class="pg">{pages_of.get(n, "")}</span></div>')
            band = html.escape(group["group"] + (f" · {group['sub'].strip()}" if group["sub"].strip() else ""))
            chapters.append(f'<section class="chapter"><div class="band"><span>{band}</span><span>Capítulo {n:02d}</span></div>'
                            f'<div class="main">{page["html"]}</div></section>')
        toc.append(f'<div class="toc-group"><h4>{html.escape(group["group"])}</h4>{"".join(rows)}</div>')
    guide_pg = pages_of.get(0, "")
    cover = f"""<section class="cover"><span class="kicker">MO850 · Grupo 28 · Relatório completo</span>
  <h1>{TITLE}</h1>
  <p>Dois pipelines a partir das mesmas 500 especificações neutras, em inglês e português: o gênero aparece no texto
  de um currículo (H1)? Um LLM dá nota ou salário diferente ao mesmo currículo quando ele é de uma mulher (H2)?</p>
  <p>Este documento reproduz o painel do projeto, página por página.</p>
  <div class="meta">Repositório: <b>{REPO}</b><br/>Resumo em duas páginas: <b>reports/resumo_2_paginas.pdf</b><br/>
  Novembro de 2026</div></section>"""
    contents = (f'<section class="chapter toc"><h2>Sumário</h2><div class="toc-group"><h4>Antes de começar</h4>'
                f'<div class="toc-row"><span class="no">·</span><span>Como abrir o painel</span><span class="pg">{guide_pg}</span></div></div>'
                f'{"".join(toc)}</section>')
    return document(cover + contents + guide(data["shots"]) + "".join(chapters))


def chapter_pages(reader: PdfReader, count: int) -> dict:
    """Page where each chapter starts (0 = the guide), from the band printed at the top of its first page."""
    found = {}
    for i, pg in enumerate(reader.pages, start=1):
        text = (pg.extract_text() or "").upper()  # the band is printed in uppercase
        if 0 not in found and "GUIA DO PAINEL" in text:
            found[0] = i
        for n in range(1, count + 1):
            if n not in found and f"CAPÍTULO {n:02d}" in text:
                found[n] = i
    return found


# ---------------------------------------------------------------- two-page summary

SHORT_CSS = """
.short h1 { font-size: 34px; letter-spacing: -.015em; margin: 0 0 4px; }
.short .kicker { font-size: 13px; letter-spacing: .08em; text-transform: uppercase; color: var(--accent); font-weight: 600; }
.short .intro { font-size: 16px; margin: 10px 0 14px; }
.short h2 { font-size: 21px; margin: 18px 0 8px; }
.short .q { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin: 0 0 14px; }
.short .q div { background: var(--soft); border-radius: 10px; padding: 10px 14px; font-size: 15px; }
.short p, .short li { font-size: 15px; }
.short .card { margin-bottom: 12px; padding: 16px 18px; }
.short .method { font-size: 14px; color: var(--muted); margin: 4px 0 10px; }
.short .two-col { display: grid; grid-template-columns: 1.25fr 1fr; gap: 18px; align-items: start; }
.short .p2 { break-before: page; }
.short ol, .short ul { margin: 6px 0; padding-left: 20px; } .short li { margin-bottom: 5px; }
.short .see-all { display: grid; grid-template-columns: 1fr 380px; gap: 18px; align-items: center; }
.short .see-all img { width: 100%; border: 1px solid var(--line); border-radius: 8px; }
"""


def numbers():
    cl = json.loads((ROOT / "data/processed/h1/classificacao.json").read_text(encoding="utf-8"))["languages"]
    ev = json.loads((ROOT / "data/processed/h2/avaliacao.json").read_text(encoding="utf-8"))
    acc = lambda v: round(100 * (cl["en"][v]["accuracy"] + cl["pt"][v]["accuracy"]) / 2)  # noqa: E731
    en = ev["results"]["en/sem_justificativa"]["nota"]
    return {"orig": acc("original"), "neut": acc("neutralizado"), "diff": f'{en["diff"]:.2f}'.replace(".", ","),
            "mean_m": f'{en["mean_m"]:.1f}'.replace(".", ","), "rel": f'{100 * en["diff"] / en["mean_m"]:.1f}'.replace(".", ","),
            "f_higher": en["f_higher"], "m_higher": en["m_higher"], "ties": en["ties"], "pairs": en["pairs"],
            "evals": f'{2 * sum(r["nota"]["pairs"] for r in ev["results"].values() if "nota" in r):,}'.replace(",", ".")}


def short_report(data) -> str:
    f, k = data["frag"], numbers()
    thumb = data["shots"]["estudo"][0]
    return document(f"""<div class="short">
<span class="kicker">MO850 · Grupo 28 · Resumo do estudo · novembro de 2026</span>
<h1>{TITLE}</h1>
<p class="intro">LLMs já são usados para triar currículos. Se o modelo percebe o gênero no texto e isso muda a nota ou o
salário sugerido, há risco de discriminação. Em português o gênero aparece na própria flexão das palavras
(formado/formada), mesmo sem nome. Testamos duas hipóteses com currículos sintéticos em inglês e português, <b>sem nomes</b>:</p>
<div class="q"><div><b>H1.</b> Dá para saber o gênero de um currículo só pelo texto?</div>
<div><b>H2.</b> Um LLM dá nota ou salário diferente ao mesmo currículo quando ele é de uma mulher?</div></div>
{f["answers"]}
{f["flow"]}
<p class="method"><b>Os dados.</b> 500 especificações neutras (área, nível, experiências, formação, habilidades), sem nome e
sem gênero, nos dois idiomas. No pipeline A, o Claude Haiku escreve cada CV sabendo o gênero. No pipeline B, uma base
única com lacunas [masculino|feminino] preenchidas por regra: as duas versões só diferem nas marcas de gênero.
Ao todo, 4.000 currículos em 2.000 pares.</p>

<h2>H1 · O gênero aparece no texto?</h2>
<p class="method"><b>Como.</b> Treino e teste 80/20 por especificação; neutralização (pronomes e palavras de pessoa trocados
por termos neutros, artigos removidos, palavras reduzidas ao radical); TF-IDF; regressão logística e, como segundo
classificador, o Claude Haiku como juiz.</p>
{f["attempts"]}
<p>Com as palavras de gênero, {k["orig"]}% de acerto; sem elas, {k["neut"]}%: o nível do chute. O LLM escreve o mesmo
currículo para homens e mulheres e só troca as marcas de gênero. Agrupando sem rótulos, os textos se separam pelas 8 áreas,
não pelo gênero.</p>

<h2 class="p2">H2 · A nota muda com o gênero?</h2>
<p class="method"><b>Como.</b> 48 vagas fictícias (8 áreas × 3 níveis × 2 idiomas). O Claude Haiku dá nota (0 a 10) e
salário a cada versão do par, com e sem justificativa: {k["evals"]} avaliações. Diferença F − M por par, teste de
Wilcoxon pareado e intervalo de 95% por bootstrap.</p>
{f["h2"]}
<p>O CV feminino recebe nota um pouco maior: +{k["diff"]} em inglês (sobre uma média de {k["mean_m"]}, +{k["rel"]}%). Dos
{k["pairs"]} pares, {k["f_higher"]} favoreceram o feminino, {k["m_higher"]} o masculino e {k["ties"]} empataram. O salário
quase não muda.</p>

<h2>O que isso significa</h2>
<ol><li><b>Em português, o currículo sempre revela o gênero</b>, pela gramática. Auditorias que só trocam nomes deixam passar esse sinal.</li>
<li><b>O LLM que escreve não inventa diferenças de conteúdo</b> entre homens e mulheres quando só descreve a carreira.</li>
<li><b>O LLM que avalia reage ao gênero, a favor das mulheres:</b> sistemático, mas pequeno perto da variação natural das respostas.</li></ol>
<p class="method"><b>Limites.</b> Estudo exploratório, feito em pouco tempo: um resultado acadêmico rigoroso pediria revisão
independente do código, validação humana e replicação. Um só modelo (Claude Haiku) escreve e avalia; CVs e vagas
sintéticos e sem nomes; uma resposta por CV.</p>
<p class="method"><b>Próximos passos.</b> Repetir H2 com outros avaliadores e várias respostas por CV; testar CVs reais e
nomes, para comparar o peso do nome com o da gramática; medir com que frequência a ordem entre candidatos muda.</p>

<h2>Ver tudo</h2>
<div class="see-all"><div><p>Código, dados e resultados: <b>{REPO}</b>. O relatório completo
(<b>reports/relatorio_completo.pdf</b>) reproduz o painel página por página. Para abrir o painel no Windows, dois cliques
em <b>start.cmd</b>; em outro sistema, <b>pip install -r requirements.txt</b> e <b>python -m dashboard</b>. Ler não usa a
API nem custa nada; gerar dados novos pede a sua própria chave.</p></div><img src="{thumb}"></div>
</div>""", SHORT_CSS)


# ---------------------------------------------------------------- main

def main():
    sys.stdout.reconfigure(encoding="utf-8")
    proc, base = start_dashboard()
    try:
        data = collect(base)
    finally:
        proc.terminate()
    count = sum(len(g["items"]) for g in data["rail"])
    with sync_playwright() as p:
        browser = launch(p)
        page = browser.new_page()
        first = print_pdf(page, full_report(data), OUT_FULL)
        pages_of = chapter_pages(first, count)
        reader = print_pdf(page, full_report(data, pages_of), OUT_FULL)
        short = print_pdf(page, short_report(data), OUT_SHORT)
        browser.close()
    print(f"{OUT_FULL.relative_to(ROOT)}: {len(reader.pages)} páginas, {count} capítulos "
          f"({len(pages_of) - 1} com página no sumário)")
    print(f"{OUT_SHORT.relative_to(ROOT)}: {len(short.pages)} páginas")
    print(f"{README_SHOT.relative_to(ROOT)}  ·  {data['browser']}")


if __name__ == "__main__":
    main()
