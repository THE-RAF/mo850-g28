// Chapter "Neutralizar" (pipeline A, H1): every rule that turns a CV into its version without gender, in order.
import { html, Card } from "/static/ui.js";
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
    <${Card} title="Resultados">
      <div class="slots">
        <${Slot} title="Cobertura: pares do pipeline B que ficam idênticos"/>
        <${Slot} title="Palavras com gênero que sobraram (pipeline A)"/>
        <${Slot} title="Quantas vezes cada regra foi aplicada"/>
        <${Slot} title="Um CV inteiro antes e depois"/>
      </div>
    <//>`;
}
