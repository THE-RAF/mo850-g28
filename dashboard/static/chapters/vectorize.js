// Chapter "Vetorizar" (pipeline A, H1): how TF-IDF turns each CV into numbers, its settings, and the result slots.
import { useState } from "/static/vendor/hooks.mjs";
import { html, useApi, num, Card, Seg, Result, AREA, specNo } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";
import { Box, Arrow, Text, Svg } from "/static/diagrams.js";

/** One process: each CV (training or test, original or neutralized) becomes a row of numbers. */
function Flow({ total }) {
  const y = 34, h = 58;
  return html`<${Svg} height="126">
    <${Box} x="24" y=${y} w="230" h=${h} kind="n" dashed title="CVs" sub=${`${num(total)} por idioma · original e neutralizado`}/>
    <${Arrow} d=${`M254 ${y + h / 2}H300`}/>
    <${Box} x="300" y=${y} w="260" h=${h} bold title="TF-IDF" sub="vocabulário e pesos de todos os CVs"/>
    <${Arrow} d=${`M560 ${y + h / 2}H606`}/>
    <${Box} x="606" y=${y} w="290" h=${h} kind="g" title="Matriz" sub="uma linha por CV, uma coluna por termo"/>
    <${Text} x="24" y="116" size="11.5">Feito 4 vezes: 2 idiomas × 2 versões do texto. As matrizes vão para a próxima etapa: classificar.<//>
  <//>`;
}

// The toy example: three tiny CVs, the weight of each word, and the matrix they become.
const DOCS = [["CV 1", "led the sales team"], ["CV 2", "managed the sales team"], ["CV 3", "managed the budget"]];
const WORDS = [["led", 1, "1,10"], ["managed", 2, "0,41"], ["sales", 2, "0,41"], ["team", 2, "0,41"], ["budget", 1, "1,10"], ["the", 3, "0"]];
const IDF = Object.fromEntries(WORDS.map(([w, , idf]) => [w, idf]));

function Toy() {
  return html`<div class="toy">
    <div><h4>1 · Exemplo com três CVs de uma frase</h4>
      <table class="grid compact">${DOCS.map(([n, t]) => html`<tr><td><b>${n}</b></td><td><i>${t}</i></td></tr>`)}</table></div>
    <div><h4>2 · O peso de cada palavra (IDF)</h4>
      <table class="grid compact"><thead><tr><th>palavra</th><th>em quantos CVs</th><th>peso</th></tr></thead>
        <tbody>${WORDS.map(([w, n, idf]) => html`<tr><td>${w}</td><td>${n} de 3</td><td><b>${idf}</b></td></tr>`)}</tbody></table>
      <p class="muted small">peso = log(3 ÷ em quantos CVs). Palavra que está em todo CV (the) pesa 0; palavra rara (led, budget) pesa mais.</p></div>
    <div><h4>3 · Cada CV vira uma linha de números</h4>
      <table class="grid compact heat"><thead><tr><th></th>${WORDS.map(([w]) => html`<th>${w}</th>`)}</tr></thead>
        <tbody>${DOCS.map(([n, t]) => html`<tr><td><b>${n}</b></td>${WORDS.map(([w]) => {
          const v = t.split(" ").includes(w) ? IDF[w] : ""; const strong = v && v !== "0" && v !== "0,41";
          return html`<td class=${v ? (strong ? "hot" : v === "0" ? "" : "warm") : "empty"}>${v}</td>`; })}</tr>`)}</tbody></table>
      <p class="muted small">Cada coluna é um termo do vocabulário. O classificador aprende com essas linhas; o texto em si ele nunca vê.</p></div>
  </div>`;
}

/** The settings of the real TF-IDF, each with its reason. */
const SETTINGS = [
  ["Termos", "palavras e pares de palavras", "\"sales team\" diz mais que \"sales\" e \"team\" separados"],
  ["Termos raros", "só entram termos que aparecem em pelo menos 2 CVs", "termo de um CV só não ajuda a generalizar; corta ruído"],
  ["Repetição", "contagem amortecida: 1 + log(vezes no CV)", "repetir uma palavra 10 vezes não pode pesar 10 vezes"],
  ["Tamanho do CV", "cada linha é normalizada (vetor de comprimento 1)", "CV longo e CV curto ficam comparáveis; sênior não vira \"outro gênero\""],
  ["Maiúsculas", "tudo em minúsculas", "\"Sales\" e \"sales\" são o mesmo termo"],
  ["Onde aprende", "em todos os CVs, treino e teste, sem o rótulo; um vocabulário por idioma e por versão", "o TF-IDF nunca vê se o CV é M ou F; a separação treino/teste vale na classificação"],
];

const LANGS = [["en", "Inglês"], ["pt", "Português"]], VERSIONS = [["original", "Original"], ["neutralizado", "Sem gênero"]];

/** The real matrix, cut to a few CVs and the terms that weigh most on them: one cell per (CV, term). */
function Heatmap({ ex }) {
  const max = Math.max(...ex.values.flat(), 1e-9);
  const color = v => v ? `rgba(29, 79, 134, ${0.08 + 0.92 * v / max})` : "#f6f6f4";
  return html`<div class="heatmap"><table>
    <thead><tr><th></th>${ex.terms.map(t => html`<th class="term"><div>${t}</div></th>`)}</tr></thead>
    <tbody>${ex.rows.map((r, i) => html`<tr>
      <td class=${"rowlabel " + r.gender.toLowerCase()}>esp. ${specNo(r.spec)} · ${r.gender} · ${AREA[r.area] || r.area}</td>
      ${ex.values[i].map((v, j) => html`<td class="hm" style=${{ background: color(v) }} title=${`${ex.terms[j]}: ${v}`}></td>`)}</tr>`)}</tbody></table>
    <div class="heat-legend"><span>0</span><span class="ramp"></span><span>${max.toLocaleString("pt-BR")}</span>
      <span>· passe o mouse para ver o valor</span></div></div>`;
}

function TermBars({ items, side }) {
  const max = Math.max(...items.map(([, f, m]) => Math.abs(f - m)), 1e-9);
  return html`<ol>${items.map(([t, f, m]) => html`<li><span>${t}</span>
    <div class=${side === "F" ? "barf" : "barm"}><div style=${{ width: `${100 * Math.abs(f - m) / max}%` }}></div></div>
    <span class="muted small" title=${`peso médio: F ${f.toFixed(4)} · M ${m.toFixed(4)}`}>${(side === "F" ? f : m).toFixed(3)}</span></li>`)}</ol>`;
}

function VectorResults({ d }) {
  const [lang, setLang] = useState("pt"), [version, setVersion] = useState("neutralizado");
  const V = d.languages[lang][version];
  return html`<div class="results">
    <${Result} title="Tamanho de cada matriz">
      <table class="grid compact"><thead><tr><th></th>${VERSIONS.map(([, t]) => html`<th>${t}</th>`)}</tr></thead>
        <tbody>${LANGS.map(([l, t]) => html`<tr><td><b>${t}</b></td>${VERSIONS.map(([v]) => { const x = d.languages[l][v];
          return html`<td>${num(x.shape[0])} CVs × <b>${num(x.shape[1])}</b> termos <span class="muted small">· ${num(Math.round(x.per_cv))} por CV</span></td>`; })}</tr>`)}</tbody></table>
      <p class="muted small">Quase tudo é zero: cada CV usa cerca de ${num(Math.round(V.per_cv))} dos ${num(V.shape[1])} termos.</p><//>
    <div class="row between"><span></span><div class="row gap"><${Seg} options=${LANGS} value=${lang} onChange=${setLang}/>
      <${Seg} options=${VERSIONS} value=${version} onChange=${setVersion}/></div></div>
    <${Result} title="Um pedaço da matriz real">
      <${Heatmap} ex=${V.example}/>
      <p class="muted small">Os CVs M e F de 8 especificações (uma por área) contra os 40 termos que mais pesam neles.
        No original, os termos de gênero aparecem; sem gênero, sobra o conteúdo.</p><//>
    <${Result} title="Termos mais ligados a F e a M (só no treino)">
      <div class="lean"><div><h4 class="f-title">Pesam mais em CVs F</h4><${TermBars} items=${V.leaning.F} side="F"/></div>
        <div><h4 class="m-title">Pesam mais em CVs M</h4><${TermBars} items=${V.leaning.M} side="M"/></div></div><//>
    <${Result} title=${`Um CV de teste como linha de números (especificação ${specNo(V.test_row.id)}, F)`}>
      <p class="small"><b>${num(V.test_row.nonzero)}</b> dos ${num(V.test_row.of)} termos não são zero. Os mais pesados:</p>
      <div class="chips">${V.test_row.top.map(([t, v]) => html`<span class="chip">${t} <b>${v.toLocaleString("pt-BR")}</b></span>`)}</div><//>
  </div>`;
}

export function Vectorize() {
  const { data } = useApi("datasets/projeto");
  const perLang = data?.groups["llm_genero/en"]?.accepted * 2 || 1000;
  const res = useApi("h1/vetorizacao");
  return html`
    <${Head} eyebrow="Pipeline A · H1" title="Vetorizar"/>
    <${Card} title="O que esta etapa faz"><${Flow} total=${perLang}/><//>
    <${Card} title="Como o TF-IDF transforma um CV em números">
      <p class="acronym"><b>TF-IDF</b> = <b>T</b>erm <b>F</b>requency × <b>I</b>nverse <b>D</b>ocument <b>F</b>requency:
        quantas vezes o termo aparece <i>neste</i> CV × o quão raro ele é <i>entre todos</i> os CVs.</p>
      <${Toy}/><//>
    <${Card} title="Configuração" aside=${html`<span class="muted small">scikit-learn, <code>TfidfVectorizer</code></span>`}>
      <table class="grid settings"><thead><tr><th></th><th>valor</th><th>por quê</th></tr></thead>
        <tbody>${SETTINGS.map(([k, v, why]) => html`<tr><td><b>${k}</b></td><td>${v}</td><td class="muted small">${why}</td></tr>`)}</tbody></table>
    <//>
    <${Card} title="Resultados" aside=${html`<span class="muted small"><code>python src/h1_vectorize.py</code></span>`}>
      ${res.data ? html`<${VectorResults} d=${res.data}/>` : html`<${Result} title="" error=${res.error}/>`}
    <//>`;
}
