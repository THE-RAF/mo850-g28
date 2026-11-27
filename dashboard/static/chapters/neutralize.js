// Chapter "Neutralizar" (pipeline A, H1): how each rule turns a CV into its version without gender, one rule at a time.
import { html, Card } from "/static/ui.js";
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
        <${Box} x="614" y=${y} w="70" h=${h} kind=${yes ? "g" : "w"} title=${yes ? "sim" : "não"}/>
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
    en: "man, woman, men, women, male, female → person · salesman, saleswoman, businessman, businesswoman, chairman, chairwoman, spokesman, spokeswoman → sales-, business-, chair-, spokesperson",
    pt: "homem, mulher, homens, mulheres → pessoa",
    rows: [["saleswoman", "\"saleswoman\" está na lista de pessoa?", true, "salesperson"],
           ["human", "\"human\" está na lista de pessoa?", false, "human"]] },
  { title: "Artigos, contrações e demonstrativos saem",
    how: "Por lista, com a palavra inteira. Só em português, onde eles concordam com o gênero (o candidato, a candidata).",
    en: "—",
    pt: "o, a, os, as, um, uma, uns, umas, do, da, dos, das, no, na, nos, nas, ao, à, aos, às, pelo, pela, pelos, pelas, num, numa, este, esta, estes, estas, esse, essa, esses, essas, aquele, aquela, aqueles, aquelas",
    rows: [["a", "\"a\" está na lista de artigos?", true, "(sai)"],
           ["área", "\"área\" está na lista de artigos?", false, "área"]] },
  { title: "Palavras com par masculino/feminino viram o radical",
    how: "Antes de tudo, o script monta um dicionário: para cada palavra dos textos, troca a terminação pela do outro gênero (-a ↔ -o, -ora ↔ -or, -ã ↔ -ão, -esa ↔ -ês, -eia ↔ -eu, e plurais). Se a outra forma também aparece nos textos, as duas entram no dicionário com o mesmo radical. Depois, cada palavra do CV é procurada nele.",
    en: "pares -or/-ress e -er/-ress (actor, actress → act·)",
    pt: "-o/-a, -os/-as, -or/-ora, -ores/-oras, -ão/-ã, -ês/-esa, -eu/-eia",
    rows: [["formada", "\"formado\" também aparece nos textos?", true, "formad·"],
           ["empresa", "\"empreso\" também aparece nos textos?", false, "empresa"]],
    note: "Também junta pares que não falam da pessoa (nova e novo viram nov·). Isso não cria sinal de gênero: acontece igual em M e em F." },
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

const Slot = ({ title }) => html`<div class="slot-box"><b>${title}</b><span class="muted small">aguardando a análise</span></div>`;

export function Neutralize() {
  return html`
    <${Head} eyebrow="Pipeline A · H1" title="Neutralizar"/>
    <${Card} title="O que muda" aside=${html`<span class="muted small">a palavra fica, só o gênero sai · igual em M e em F</span>`}>
      <div class="two versions">
        <div><h4>Original</h4><pre class="cv small-cv"><mark class="f">She</mark> led the sales team…${"\n"}<mark class="f">Ela</mark> é <mark class="f">formada</mark> em Administração…</pre></div>
        <div><h4>Sem gênero</h4><pre class="cv small-cv"><mark class="info-mark">pron</mark> led the sales team…${"\n"}<mark class="info-mark">pron</mark> é <mark class="info-mark">formad·</mark> em Administração…</pre></div>
      </div>
      <p class="muted small">Cada palavra passa pelas regras na ordem abaixo; a primeira que casa decide, e a palavra que nenhuma regra pega fica como está.
        Pontuação e quebras de linha não mudam.</p>
    <//>
    ${RULES.map((rule, i) => html`<${Rule} n=${i + 1} rule=${rule}/>`)}
    <${Card} title="Resultados" aside=${html`<span class="muted small"><code>src/h1_neutralize.py</code> · testes em <code>tests/test_h1_neutralize.py</code></span>`}>
      <div class="slots">
        <${Slot} title="Cobertura: pares do pipeline B que ficam idênticos"/>
        <${Slot} title="Palavras com gênero que sobraram (pipeline A)"/>
        <${Slot} title="Quantas vezes cada regra foi aplicada"/>
        <${Slot} title="Um CV inteiro antes e depois"/>
      </div>
    <//>`;
}
