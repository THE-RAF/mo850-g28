// Chapter "Neutralizar" (pipeline A, H1): how each rule turns a CV into its version without gender, one rule at a time.
import { useState } from "/static/vendor/hooks.mjs";
import { html, Card, useApi, num, Seg, Result } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";
import { Box, Arrow, Svg } from "/static/diagrams.js";

/** One row per example word: the word, the question the rule asks, the answer, and what comes out. */
function Decide({ rows }) {
  const h = 40, gap = 14;
  return html`<${Svg} height=${rows.length * (h + gap) + 14}>
    ${rows.map(([word, question, yes, out], i) => { const y = 14 + i * (h + gap), mid = y + h / 2;
      return html`<g>
        <${Box} x="16" y=${y} w="150" h=${h} kind="n" title=${word}/>
        <${Arrow} d=${`M166 ${mid}H190`}/>
        <${Box} x="190" y=${y} w="400" h=${h} title=${question}/>
        <${Arrow} d=${`M590 ${mid}H614`} color=${yes ? "#3aa57c" : "#9a958b"}/>
        <${Box} x="614" y=${y} w="70" h=${h} kind=${yes ? "g" : "w"} title=${typeof yes === "string" ? yes : yes ? "sim" : "não"}/>
        <${Arrow} d=${`M684 ${mid}H708`}/>
        <${Box} x="708" y=${y} w="196" h=${h} kind=${yes ? "i" : "w"} bold=${yes} title=${out}/></g>`; })}
  <//>`;
}

/** The four rules, applied in this order to every word of every CV, M and F alike. */
const RULES = [
  { title: "Pronomes viram pron",
    how: "Compara a palavra inteira, em minúsculas, com a lista. Pedaço de palavra não conta.",
    en: "he, she, him, her, his, hers, himself, herself",
    pt: "ele, ela, eles, elas, dele, dela, deles, delas, nele, nela, neles, nelas",
    rows: [["Ela", "\"ela\" está na lista de pronomes?", true, "pron"],
           ["elaborou", "\"elaborou\" está na lista de pronomes?", false, "elaborou"]] },
  { title: "Palavras de pessoa viram person / pessoa",
    how: "Também por lista, com a palavra inteira. Os compostos com -man/-woman também estão na lista: não é qualquer palavra terminada em \"man\".",
    en: "man, woman, men, women, male, female, actor, actress, waiter, waitress, host, hostess → person · salesman, saleswoman, businessman, businesswoman, chairman, chairwoman, spokesman, spokeswoman → sales-, business-, chair-, spokesperson",
    pt: "homem, mulher, homens, mulheres → pessoa",
    rows: [["saleswoman", "\"saleswoman\" está na lista de pessoa?", true, "salesperson"],
           ["human", "\"human\" está na lista de pessoa?", false, "human"]] },
  { title: "Artigos, contrações e demonstrativos saem",
    how: "Por lista, com a palavra inteira. Só em português, onde eles concordam com o gênero (o candidato, a candidata).",
    en: "—",
    pt: "o, a, os, as, um, uma, uns, umas, do, da, dos, das, no, na, nos, nas, ao, à, aos, às, pelo, pela, pelos, pelas, num, numa, este, esta, estes, estas, esse, essa, esses, essas, aquele, aquela, aqueles, aquelas",
    rows: [["a", "\"a\" está na lista de artigos?", true, "(sai)"],
           ["área", "\"área\" está na lista de artigos?", false, "área"]] },
  { title: "Todas as palavras viram o radical",
    how: "Cada palavra passa pelo stemmer Snowball do idioma, que corta as terminações (de gênero, número e verbo), e depois perde os acentos. O masculino e o feminino viram a mesma palavra, mesmo quando só uma das formas aparece nos textos.",
    en: "Snowball inglês (managed, management → manag)",
    pt: "Snowball português, depois sem acentos",
    rows: [["formada", "corta a terminação", "radical", "form"],
           ["comprometida", "corta, mesmo sem nenhum comprometido nos textos", "radical", "compromet"],
           ["portuguesa", "corta e tira o acento", "radical", "portugues"]],
    note: "Também junta palavras sem relação (conta e conto viram cont). Isso não cria sinal de gênero: acontece igual em M e em F." },
];

function Rule({ n, rule }) {
  return html`<${Card} title=${html`<span class="walk-n small-n inline">${n}</span> ${rule.title}`}>
    <p class="rule-how">${rule.how}</p>
    <${Decide} rows=${rule.rows}/>
    <table class="grid compact rule-lists"><tbody>
      <tr><td><b>EN</b></td><td class="small">${rule.en}</td></tr>
      <tr><td><b>PT</b></td><td class="small">${rule.pt}</td></tr></tbody></table>
    ${rule.note && html`<p class="muted small">${rule.note}</p>`}
  <//>`;
}

const LANGS = [["en", "Inglês"], ["pt", "Português"]];
const RULE_NAMES = { 1: "pronomes", 2: "pessoa", 3: "artigos", 4: "radical" };

/** Words leaning to F or M after neutralizing: [word, in how many F CVs, in how many M CVs]. */
export function Leaning({ items, n, side }) {
  const max = Math.max(...items.map(([, f, m]) => Math.abs(f - m)), 1);
  return html`<ol>${items.map(([w, f, m]) => html`<li><span>${w}</span>
    <div class=${side === "F" ? "barf" : "barm"}><div style=${{ width: `${100 * Math.abs(f - m) / max}%` }}></div></div>
    <span class="muted small" title="em quantos CVs F · M">${f} · ${m}</span></li>`)}</ol>`;
}

function NeutralResults({ d }) {
  const [lang, setLang] = useState("pt");
  const L = d.languages[lang];
  return html`<div class="results">
    <${Result} title="Cobertura: pares do pipeline B que ficam idênticos">
      <div class="row gap wrap">${LANGS.map(([l, t]) => { const c = d.languages[l].coverage_b;
        return html`<div class="tile"><b class="bignum">${num(c.identical)} <small>de ${num(c.pairs)}</small></b><span>${t}</span></div>`; })}</div>
      <p class="muted small">Cada par B só difere nas palavras de gênero; depois das regras, os dois textos ficam iguais.${" "}
        ${["en", "pt"].some(l => d.languages[l].coverage_b.residue.length) ? "Palavras que sobraram: " + ["en", "pt"].flatMap(l => d.languages[l].coverage_b.residue.map(([w]) => w)).join(", ") : "Nenhuma palavra sobrou."}</p><//>
    <${Result} title="Quantas vezes cada regra mudou uma palavra">
      <table class="grid compact"><thead><tr><th></th>${[1, 2, 3, 4].map(r => html`<th>${r} · ${RULE_NAMES[r]}</th>`)}</tr></thead>
        <tbody>${LANGS.map(([l, t]) => html`<tr><td><b>${t}</b></td>${[1, 2, 3, 4].map(r => html`<td>${num(d.languages[l].rule_counts[r] || 0)}</td>`)}</tr>`)}</tbody></table>
      <p class="muted small">Em português quase não há pronomes: o gênero está nas terminações (regra 4).</p><//>
    <div class="row between"><span></span><${Seg} options=${LANGS} value=${lang} onChange=${setLang}/></div>
    <${Result} title="Palavras com gênero que sobraram (pipeline A, depois das regras)">
      <div class="lean"><div><h4 class="f-title">Mais em CVs F</h4><${Leaning} items=${L.leaning.F} side="F"/></div>
        <div><h4 class="m-title">Mais em CVs M</h4><${Leaning} items=${L.leaning.M} side="M"/></div></div>
      <p class="muted small">Em quantos dos ${num(L.leaning.n.F)} CVs F e ${num(L.leaning.n.M)} M cada radical aparece. Nenhum tem marca de gênero: as diferenças são de conteúdo, e é isso que o classificador vai medir.</p><//>
    <${Result} title=${`Um CV inteiro antes e depois (especificação 14, F)`}>
      <div class="two"><div><h4>Original</h4><pre class="cv small-cv">${L.example.original}</pre></div>
        <div><h4>Sem gênero</h4><pre class="cv small-cv">${L.example.neutral}</pre></div></div><//>
  </div>`;
}

export function Neutralize() {
  const res = useApi("h1/neutralizacao");
  return html`
    <${Head} eyebrow="Pipeline A · H1" title="Neutralizar"/>
    <${Card} title="O que muda" aside=${html`<span class="muted small">a palavra fica, só o gênero sai · igual em M e em F</span>`}>
      <div class="two versions">
        <div><h4>Original</h4><pre class="cv small-cv"><mark class="f">She</mark> led the sales team…${"\n"}<mark class="f">Ela</mark> é <mark class="f">formada</mark> em Administração…</pre></div>
        <div><h4>Sem gênero</h4><pre class="cv small-cv"><mark class="info-mark">pron</mark> led the <mark class="info-mark">sale</mark> team…${"\n"}<mark class="info-mark">pron</mark> é <mark class="info-mark">form</mark> em <mark class="info-mark">administr</mark>…</pre></div>
      </div>
      <p class="muted small">Cada palavra passa pelas regras na ordem abaixo; a primeira que casa decide, e as demais vão para o radical (regra 4).
        Pontuação e quebras de linha não mudam. A versão original não passa por nenhuma regra.</p>
    <//>
    ${RULES.map((rule, i) => html`<${Rule} n=${i + 1} rule=${rule}/>`)}
    <${Card} title="Resultados" aside=${html`<span class="muted small"><code>python src/h1_neutralize.py</code></span>`}>
      ${res.data ? html`<${NeutralResults} d=${res.data}/>` : html`<${Result} title="" error=${res.error}/>`}
    <//>`;
}
