// Chapter "Embaralhar e vetorizar" (pipeline A, H1): the method, and the slots its results will fill.
import { html, useApi, num, Card } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";
import { Box, Arrow, Text, Svg } from "/static/diagrams.js";

function Flow({ perLang }) {
  const y = 40, h = 62, steps = [
    [24, 150, "n", "CVs do pipeline A", `${num(perLang)} por idioma`],
    [198, 160, "w", "Embaralhar", "M e F misturados, rótulo escondido"],
    [382, 160, "w", "Duas versões", "cru · sem marcas de gênero"],
    [566, 150, "w", "TF-IDF", "palavras e pares de palavras"],
    [740, 156, "g", "Matriz", "CVs × termos"],
  ];
  return html`<${Svg} height="150">
    ${steps.map(([x, w, kind, title, sub], i) => html`<${Box} x=${x} y=${y} w=${w} h=${h} kind=${kind} title=${title} sub=${sub} dashed=${i === 0}/>
      ${i < steps.length - 1 && html`<${Arrow} d=${`M${x + w} ${y + h / 2}H${steps[i + 1][0]}`}/>`}`)}
    <${Text} x="818" y="128" anchor="middle" size="11.5">→ próxima etapa: classificar<//>
    <${Text} x="24" y="128" size="11.5">um modelo por idioma (EN, PT)<//>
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
    <${Card} title="Sem marcas de gênero" aside=${html`<span class="muted small">em PT, a troca só vale se a forma masculina existe nos textos</span>`}>
      <table class="grid compact"><thead><tr><th></th><th>EN</th><th>PT</th></tr></thead>
        <tbody>${RULES.map(([k, en, pt]) => html`<tr><td><b>${k}</b></td><td>${en}</td><td>${pt}</td></tr>`)}</tbody></table>
    <//>
    <${Card} title="Resultados">
      <div class="slots"><${Slot} title="Um CV antes e depois"/><${Slot} title="Tamanho da matriz"/><${Slot} title="Termos mais ligados a F e a M"/></div>
    <//>`;
}
