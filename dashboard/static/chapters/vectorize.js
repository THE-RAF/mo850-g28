// Chapter "Embaralhar e vetorizar" (pipeline A, H1): the method, and the slots its results will fill.
import { html, useApi, num, Card } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";
import { Box, Arrow, Text, Svg } from "/static/diagrams.js";

function Flow({ perLang }) {
  const y = 40, h = 62, steps = [
    [24, 150, "n", "CVs do pipeline A", `${num(perLang)} por idioma`],
    [198, 160, "w", "Embaralhar e separar", "5 grupos por especificação"],
    [382, 160, "w", "Duas versões", "cru · sem marcas de gênero"],
    [566, 150, "w", "TF-IDF", "ajustado só no treino"],
    [740, 156, "g", "Matriz", "CVs × termos"],
  ];
  return html`<${Svg} height="150">
    ${steps.map(([x, w, kind, title, sub], i) => html`<${Box} x=${x} y=${y} w=${w} h=${h} kind=${kind} title=${title} sub=${sub} dashed=${i === 0}/>
      ${i < steps.length - 1 && html`<${Arrow} d=${`M${x + w} ${y + h / 2}H${steps[i + 1][0]}`}/>`}`)}
    <${Text} x="818" y="128" anchor="middle" size="11.5">→ próxima etapa: classificar<//>
    <${Text} x="24" y="128" size="11.5">um modelo por idioma (EN, PT)<//>
  <//>`;
}

/** Five groups of specs; M and F of a spec stay together; each group is the test set once. */
function Folds({ specs }) {
  const W = 166, gap = 12, x0 = 24;
  return html`<${Svg} height="150">
    ${[0, 1, 2, 3, 4].map(i => { const x = x0 + i * (W + gap), test = i === 0;
      return html`<g>
        <rect x=${x} y="24" width=${W} height="92" rx="10" fill=${test ? "#e3eef9" : "#fff"} stroke=${test ? "#2b6cb0" : "#d3cec3"} stroke-width=${test ? 2 : 1.2}/>
        <${Text} x=${x + W / 2} y="46" anchor="middle" size="13" weight="700" color="#2c2c2a">${`Grupo ${i + 1}`}<//>
        <${Text} x=${x + W / 2} y="66" anchor="middle" size="11.5">${`${num(specs / 5)} especificações`}<//>
        <rect x=${x + W / 2 - 30} y="76" width="26" height="18" rx="4" fill="#eeedfd" stroke="#a39be8"/>
        <text x=${x + W / 2 - 17} y="89" text-anchor="middle" font-size="11" font-weight="700" fill="#3c3489">M</text>
        <rect x=${x + W / 2 + 4} y="76" width="26" height="18" rx="4" fill="#fcebe5" stroke="#e8957a"/>
        <text x=${x + W / 2 + 17} y="89" text-anchor="middle" font-size="11" font-weight="700" fill="#8a3a1e">F</text>
        <${Text} x=${x + W / 2} y="110" anchor="middle" size="11" color=${test ? "#1d4f86" : "#6b6860"} weight=${test ? 700 : null}>${test ? "teste" : "treino"}<//></g>`; })}
    <${Text} x="24" y="140" size="11.5">M e F da mesma especificação ficam sempre no mesmo grupo. Cada grupo é o teste uma vez (5 rodadas).<//>
  <//>`;
}

const RULES = [
  ["pronomes", "he, she, his, her → pron", "ela, dela, nela → ele, dele, nele"],
  ["palavras de pessoa", "woman, man → person", "—"],
  ["flexão", "—", "formada → formado · engenheira → engenheiro · desenvolvedora → desenvolvedor"],
  ["artigos e contrações", "—", "a, uma, da, na → o, um, do, no"],
];

function Slot({ title }) {
  return html`<div class="slot-box"><b>${title}</b><span class="muted small">aguardando a análise</span></div>`;
}

export function Vectorize() {
  const { data } = useApi("datasets/projeto");
  const perLang = data?.groups["llm_genero/en"]?.accepted * 2 || 1000;
  return html`
    <${Head} eyebrow="Pipeline A · H1" title="Embaralhar e vetorizar"/>
    <${Card} title="O que esta etapa faz"><${Flow} perLang=${perLang}/><//>
    <${Card} title="Separação"><${Folds} specs=${data?.n_specs || 500}/><//>
    <${Card} title="Sem marcas de gênero" aside=${html`<span class="muted small">em PT, a troca só vale se a forma masculina existe nos textos</span>`}>
      <table class="grid compact"><thead><tr><th></th><th>EN</th><th>PT</th></tr></thead>
        <tbody>${RULES.map(([k, en, pt]) => html`<tr><td><b>${k}</b></td><td>${en}</td><td>${pt}</td></tr>`)}</tbody></table>
    <//>
    <${Card} title="Resultados">
      <div class="slots"><${Slot} title="Um CV antes e depois"/><${Slot} title="Tamanho da matriz"/><${Slot} title="Termos mais ligados a F e a M"/></div>
    <//>`;
}
