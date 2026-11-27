// Chapter "Separar treino e teste" (pipeline A, H1): the method, and the slots its results will fill.
import { html, useApi, num, Card } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";
import { Box, Arrow, Text, Svg, elbow } from "/static/diagrams.js";

/** The specs split 80/20; each side carries both CVs (M and F) of its specs. */
function SplitFlow({ specs, perSpec }) {
  const test = Math.round(specs * 0.2), train = specs - test;
  return html`<${Svg} height="200">
    <${Box} x="24" y="68" w="170" h="62" kind="n" dashed title=${`${num(specs)} especificações`} sub="sorteio com semente fixa"/>
    <${Arrow} d=${elbow(194, 99, 260, 58)}/><${Arrow} d=${elbow(194, 99, 260, 140)}/>
    <${Box} x="260" y="30" w="200" h="56" kind="w" bold title=${`Treino · ${num(train)} especificações`} sub="80%"/>
    <${Box} x="260" y="112" w="200" h="56" kind="i" bold title=${`Teste · ${num(test)} especificações`} sub="20%"/>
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

const Slot = ({ title }) => html`<div class="slot-box"><b>${title}</b><span class="muted small">aguardando a análise</span></div>`;

export function Split() {
  const { data } = useApi("datasets/projeto");
  return html`
    <${Head} eyebrow="Pipeline A · H1" title="Separar treino e teste"/>
    <${Card} title="O que esta etapa faz"><${SplitFlow} specs=${data?.n_specs || 500} perSpec="2"/><//>
    <${Card} title="Resultados">
      <div class="slots"><${Slot} title="Especificações de teste"/><${Slot} title="Treino × teste por área e senioridade"/><${Slot} title="Semente e arquivo da divisão"/></div>
    <//>`;
}
