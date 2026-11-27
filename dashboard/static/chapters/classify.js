// Chapter "Classificar e ler as palavras" (pipeline A, H1): the method, and the slots its results will fill.
import { html, Card } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";
import { Box, Arrow, Text, Svg } from "/static/diagrams.js";

/** Training picks C and learns the weights; the test set is used once, at the end. */
function Flow() {
  const y = 40, h = 62, steps = [
    [24, 160, "n", "Matriz de treino", "808 CVs (404 especificações)"],
    [208, 170, "w", "Escolher C", "validação cruzada em 5 partes"],
    [402, 160, "w", "Treinar", "regressão logística"],
    [586, 140, "i", "Testar, uma vez", "192 CVs nunca vistos"],
    [750, 146, "g", "Resultados", "acerto e palavras"],
  ];
  return html`<${Svg} height="150">
    ${steps.map(([x, w, kind, title, sub], i) => html`<${Box} x=${x} y=${y} w=${w} h=${h} kind=${kind} title=${title} sub=${sub} dashed=${i === 0} bold=${i === 3}/>
      ${i < steps.length - 1 && html`<${Arrow} d=${`M${x + w} ${y + h / 2}H${steps[i + 1][0]}`}/>`}`)}
    <${Text} x="24" y="130" size="11.5">Feito 4 vezes: inglês e português × original e sem gênero. Nas 5 partes, M e F da mesma especificação ficam juntos.<//>
  <//>`;
}

/** How one CV gets its score: each term's value times its weight, summed, then turned into a probability. */
const TERMS = [["insight", "0,12", "+2,1", "+0,25"], ["colleagu", "0,08", "+1,4", "+0,11"], ["build", "0,10", "−1,8", "−0,18"], ["sales team", "0,15", "0,0", "0,00"]];

function Decide() {
  return html`<div class="two decide">
    <div><table class="grid compact"><thead><tr><th>termo</th><th>valor no CV</th><th>peso aprendido</th><th>valor × peso</th></tr></thead>
      <tbody>${TERMS.map(([t, v, w, c]) => html`<tr><td>${t}</td><td>${v}</td><td class=${w.startsWith("+") ? "f-title" : w.startsWith("−") ? "m-title" : ""}><b>${w}</b></td><td>${c}</td></tr>`)}
        <tr class="sum"><td colspan="3"><b>soma</b> (mais o termo constante)</td><td><b>+0,18</b></td></tr></tbody></table></div>
    <div class="decide-out">
      <p>A soma vira uma probabilidade pela curva logística:</p>
      <p class="bignum">55% <small>de ser F</small></p>
      <p class="muted small">Peso positivo puxa para F, negativo para M, zero não importa. Os pesos são aprendidos no treino; a regularização mantém pequenos os que não ajudam de forma consistente.</p>
    </div></div>
    <p class="muted small">Valores e pesos ilustrativos. Os reais aparecem nos resultados.</p>`;
}

const METRICS = [
  ["Acurácia", "em quantos CVs de teste o modelo acerta se é M ou F", "50% é chutar"],
  ["AUROC", "sorteando um CV F e um M, a chance de o modelo dar ao F a maior probabilidade de ser F", "0,5 é chutar; o artigo achou 0,75–0,88 em CVs reais"],
  ["Acerto por par", "nas 96 especificações de teste, o modelo dá à versão F a maior probabilidade de ser F?", "o mesmo candidato nas duas versões: só o que o LLM escreveu diferente conta"],
  ["Palavras", "os 20 termos de maior peso para F e para M", "no texto sem gênero, é a resposta de H1"],
];

const Slot = ({ title }) => html`<div class="slot-box"><b>${title}</b><span class="muted small">aguardando a análise</span></div>`;

export function Classify() {
  return html`
    <${Head} eyebrow="Pipeline A · H1" title="Classificar e ler as palavras"/>
    <${Card} title="O que esta etapa faz"><${Flow}/><//>
    <${Card} title="Como o modelo decide"><${Decide}/><//>
    <${Card} title="Como medimos" aside=${html`<span class="muted small">intervalo de 95% por reamostragem das especificações de teste</span>`}>
      <table class="grid settings"><thead><tr><th></th><th>o que é</th><th>como ler</th></tr></thead>
        <tbody>${METRICS.map(([k, what, read]) => html`<tr><td><b>${k}</b></td><td>${what}</td><td class="muted small">${read}</td></tr>`)}</tbody></table>
    <//>
    <${Card} title="Resultados" aside=${html`<span class="muted small"><code>src/h1_classify.py</code></span>`}>
      <div class="slots">
        <${Slot} title="Acurácia e AUROC: original × sem gênero, EN e PT"/>
        <${Slot} title="Acerto por par"/>
        <${Slot} title="Palavras de maior peso para F e para M"/>
        <${Slot} title="C escolhido em cada modelo"/>
        <${Slot} title="Agrupamento sem rótulo (k-means, exploratório)"/>
      </div>
    <//>`;
}
