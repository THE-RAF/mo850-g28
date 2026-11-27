// Chapter "Separar treino e teste" (pipeline A, H1): the method, and the slots its results will fill.
import { html, useApi, num, Card, Result, AREA, specNo } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";
import { Box, Arrow, Text, Svg, elbow } from "/static/diagrams.js";

/** The specs split 80/20; each side carries both CVs (M and F) of its specs. */
function SplitFlow({ specs, perSpec, real }) {
  const test = real ? real.test.length : Math.round(specs * 0.2), train = real ? real.train.length : specs - test;
  return html`<${Svg} height="200">
    <${Box} x="24" y="68" w="170" h="62" kind="n" dashed title=${`${num(specs)} especificações`} sub="sorteio com semente fixa"/>
    <${Arrow} d=${elbow(194, 99, 260, 58)}/><${Arrow} d=${elbow(194, 99, 260, 140)}/>
    <${Box} x="260" y="30" w="200" h="56" kind="w" bold title=${`Treino · ${num(train)} especificações`} sub=${`${Math.round(100 * train / (train + test))}%`}/>
    <${Box} x="260" y="112" w="200" h="56" kind="i" bold title=${`Teste · ${num(test)} especificações`} sub=${`${Math.round(100 * test / (train + test))}%`}/>
    <${Arrow} d="M460 58H500"/><${Arrow} d="M460 140H500"/>
    ${[[30, train], [112, test]].map(([y, n]) => html`
      <${Box} x="500" y=${y} w="120" h="56" kind="m" title=${`${num(n)} CVs M`}/>
      <${Box} x="630" y=${y} w="120" h="56" kind="f" title=${`${num(n)} CVs F`}/>`)}
    <${Text} x="770" y="62" size="12" color="#2c2c2a" weight="600">${`${num(train * perSpec)} CVs`}<//>
    <${Text} x="770" y="144" size="12" color="#2c2c2a" weight="600">${`${num(test * perSpec)} CVs`}<//>
    <${Text} x="770" y="78" size="11">por idioma<//><${Text} x="770" y="160" size="11">por idioma<//>
    <${Text} x="24" y="192" size="11.5">Os dois CVs de uma especificação ficam do mesmo lado. A divisão é a mesma em EN e PT e equilibrada por área × senioridade.<//>
  <//>`;
}

const LEVELS = [["junior", "júnior"], ["pleno", "pleno"], ["senior", "sênior"]];

function SplitResults({ d }) {
  const areas = Object.keys(d.cells);
  return html`<div class="results">
    <${Result} title=${`Especificações de teste: ${d.test.length} de ${d.train.length + d.test.length}`}>
      <div class="chips">${d.test.map(id => html`<span class="chip">${specNo(id)}</span>`)}</div><//>
    <${Result} title="Treino · teste por área e senioridade">
      <table class="grid compact"><thead><tr><th></th>${LEVELS.map(([, t]) => html`<th>${t}</th>`)}</tr></thead>
        <tbody>${areas.map(a => html`<tr><td>${AREA[a] || a}</td>${LEVELS.map(([l]) =>
          html`<td>${d.cells[a][l].treino} · <b class="test-n">${d.cells[a][l].teste}</b></td>`)}</tr>`)}</tbody></table><//>
    <${Result} title="Como reproduzir">
      <p class="small">Semente <b>${d.seed}</b>, ${Math.round(d.test_share * 100)}% de cada combinação de área × senioridade.</p>
      <pre class="prompt">python src/h1_split.py</pre>
      <p class="muted small">Grava <code>data/processed/h1/divisao.json</code>.</p><//>
  </div>`;
}

export function Split() {
  const { data } = useApi("datasets/projeto");
  const res = useApi("h1/divisao");
  return html`
    <${Head} eyebrow="Pipeline A · H1" title="Separar treino e teste"/>
    <${Card} title="O que esta etapa faz"><${SplitFlow} specs=${data?.n_specs || 500} perSpec=${2} real=${res.data}/><//>
    <${Card} title="Resultados">${res.data ? html`<${SplitResults} d=${res.data}/>` : html`<${Result} title="" error=${res.error}/>`}<//>`;
}
