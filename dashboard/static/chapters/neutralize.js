// Chapter "Neutralizar" (pipeline A, H1): every rule that turns a CV into its version without gender, in order.
import { html, Card } from "/static/ui.js";
import { Box, Arrow, Text, Svg, elbow } from "/static/diagrams.js";
import { Head } from "/static/chapters/study.js";

/** The rules, applied in this order to every CV, M and F alike. Capital letters do not matter. */
const RULES = [
  ["Pronomes viram pron", "lista fixa",
    "he, she, him, her, his, hers, himself, herself",
    "ele, ela, eles, elas, dele, dela, deles, delas, nele, nela, neles, nelas",
    ["Ela é formada", "pron é formada"]],
  ["Palavras de pessoa viram person / pessoa", "lista fixa",
    "man, woman, men, women, male, female → person · salesman, saleswoman → salesperson (todo -man/-woman)",
    "homem, mulher, homens, mulheres → pessoa",
    ["a dedicated woman", "a dedicated person"]],
  ["Artigos, contrações e demonstrativos saem", "lista fixa",
    "—",
    "o, a, os, as, um, uma, uns, umas, do, da, dos, das, no, na, nos, nas, ao, à, aos, às, pelo, pela, pelos, pelas, num, numa, este, esta, esse, essa, aquele, aquela (e plurais e contrações)",
    ["a candidata", "candidata"]],
  ["Palavras com par masculino/feminino viram o radical", "regra pelas terminações",
    "actor/actress, waiter/waitress (-or/-ress, -er/-ress) → act·, wait·",
    "-o/-a, -os/-as, -or/-ora, -ores/-oras, -ão/-ã, -ês/-esa, -eu/-eia, quando as duas formas aparecem nos textos",
    ["formada, formado", "formad·, formad·"]],
];

/** Rule 4 needs a dictionary of pairs, built once per language from the words of all texts (no label used).
 *  Then each CV is split into words and each word goes through the rules in order; the first that matches wins. */
function How() {
  const y = 132, h = 50, rules = [["1", "pronome?", "→ pron"], ["2", "pessoa?", "→ person / pessoa"], ["3", "artigo?", "→ sai"], ["4", "no dicionário?", "→ radical"]];
  return html`<${Svg} height="290">
    <${Text} x="24" y="30" size="12.5" color="#2c2c2a" weight="600">Uma vez por idioma<//>
    <${Box} x="170" y="44" w="200" h=${h} kind="n" dashed title="Todos os textos" sub="treino e teste, sem o rótulo"/>
    <${Arrow} d="M370 69H400"/>
    <${Box} x="400" y="44" w="236" h=${h} title="Achar pares por terminação" sub="formado + formada: os dois existem"/>
    <${Arrow} d="M636 69H664"/>
    <${Box} x="664" y="44" w="200" h=${h} kind="g" title="Dicionário de pares" sub="formado, formada → formad·"/>
    <${Text} x="24" y=${y - 10} size="12.5" color="#2c2c2a" weight="600">Para cada CV<//>
    <${Box} x="24" y=${y} w="120" h=${h} kind="n" dashed title="CV" sub="M ou F"/>
    <${Arrow} d=${`M144 ${y + h / 2}H166`}/>
    <${Box} x="166" y=${y} w="120" h=${h} title="Separar palavras" sub="minúsculas"/>
    <${Arrow} d=${`M286 ${y + h / 2}H308`}/>
    ${rules.map(([n, q, a], i) => html`<${Box} x=${308 + i * 132} y=${y} w="120" h=${h} title=${`${n} · ${q}`} sub=${a}/>
      ${i < 3 && html`<${Arrow} d=${`M${428 + i * 132} ${y + h / 2}H${440 + i * 132}`}/>`}`)}
    <path d=${`M764 94V${y}`} fill="none" stroke="#3aa57c" stroke-width="1.6" stroke-dasharray="4 4" marker-end="url(#ar)"/>
    <${Arrow} d=${`M824 ${y + h / 2}H848V${y + 101}H760`}/>
    <${Box} x="560" y=${y + 76} w="200" h=${h} kind="g" title="CV sem gênero" sub="palavras de volta na ordem"/>
    <${Text} x="24" y=${y + 100} size="11.5">A primeira regra que casa decide; se nenhuma casa, a palavra fica como está.<//>
    <${Text} x="24" y=${y + 118} size="11.5">Pontuação e quebras de linha ficam onde estavam.<//>
  <//>`;
}

const CODE = [
  ["src/h1_neutralize.py", "as listas das regras 1–3, build_pairs(textos, idioma) e neutralize(texto, idioma, pares)"],
  ["data/processed/h1/", "os textos neutralizados e o relatório de cobertura, regerados pelo script"],
  ["tests/test_h1_neutralize.py", "um teste por regra e o teste de cobertura com o pipeline B"],
];

const Slot = ({ title }) => html`<div class="slot-box"><b>${title}</b><span class="muted small">aguardando a análise</span></div>`;

export function Neutralize() {
  return html`
    <${Head} eyebrow="Pipeline A · H1" title="Neutralizar"/>
    <${Card} title="O que muda" aside=${html`<span class="muted small">a palavra fica, só o gênero sai · igual em M e em F</span>`}>
      <div class="two versions">
        <div><h4>Original</h4><pre class="cv small-cv"><mark class="f">She</mark> led the sales team…${"\n"}<mark class="f">Ela</mark> é <mark class="f">formada</mark> em Administração…</pre></div>
        <div><h4>Sem gênero</h4><pre class="cv small-cv"><mark class="info-mark">pron</mark> led the sales team…${"\n"}<mark class="info-mark">pron</mark> é <mark class="info-mark">formad·</mark> em Administração…</pre></div>
      </div>
    <//>
    <${Card} title="Regras, na ordem em que são aplicadas">
      <table class="grid rules"><thead><tr><th>#</th><th>regra</th><th>EN</th><th>PT</th><th>exemplo</th></tr></thead>
        <tbody>${RULES.map(([title, kind, en, pt, [before, after]], i) => html`<tr>
          <td><span class="walk-n small-n">${i + 1}</span></td>
          <td><b>${title}</b><div class="muted small">${kind}</div></td>
          <td class="small">${en}</td><td class="small">${pt}</td>
          <td class="small nowrap"><span class="muted">${before}</span><br/>→ <b>${after}</b></td></tr>`)}</tbody></table>
      <p class="muted small">Maiúsculas não importam. A regra 4 também junta pares que não falam da pessoa (novo/nova); isso não cria sinal de gênero.</p>
    <//>
    <${Card} title="Como é implementado">
      <${How}/>
      <table class="grid compact code-map"><tbody>${CODE.map(([f, what]) => html`<tr><td><code>${f}</code></td><td class="small">${what}</td></tr>`)}</tbody></table>
    <//>
    <${Card} title="Resultados">
      <div class="slots">
        <${Slot} title="Cobertura: pares do pipeline B que ficam idênticos"/>
        <${Slot} title="Palavras com gênero que sobraram (pipeline A)"/>
        <${Slot} title="Quantas vezes cada regra foi aplicada"/>
        <${Slot} title="Um CV inteiro antes e depois"/>
      </div>
    <//>`;
}
