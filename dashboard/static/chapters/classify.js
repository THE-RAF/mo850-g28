// Chapter "Classificar" (pipeline A, H1): one question, can a model tell M from F above chance? And its answer.
import { useState } from "/static/vendor/hooks.mjs";
import { html, Card, useApi, num, Result, Seg } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";
import { Box, Arrow, Text, Svg } from "/static/diagrams.js";

/** Training picks C and learns the weights; the test set is used once, at the end. */
function Flow() {
  const y = 40, h = 62, steps = [
    [24, 160, "n", "Matriz de treino", "808 CVs (404 especificações)"],
    [208, 170, "w", "Escolher C", "validação cruzada em 5 partes"],
    [402, 160, "w", "Treinar", "regressão logística"],
    [586, 140, "i", "Testar, uma vez", "192 CVs nunca vistos"],
    [750, 146, "g", "Acurácia", "acima de 50%?"],
  ];
  return html`<${Svg} height="150">
    ${steps.map(([x, w, kind, title, sub], i) => html`<${Box} x=${x} y=${y} w=${w} h=${h} kind=${kind} title=${title} sub=${sub} dashed=${i === 0} bold=${i === 3}/>
      ${i < steps.length - 1 && html`<${Arrow} d=${`M${x + w} ${y + h / 2}H${steps[i + 1][0]}`}/>`}`)}
    <${Text} x="24" y="130" size="11.5">Feito 4 vezes: inglês e português × original e sem gênero.<//>
  <//>`;
}

// ---------------------------------------------------------------- what logistic regression is

const TERMS = [["insight", "0,12", "+2,1", "+0,25"], ["colleagu", "0,08", "+1,4", "+0,11"], ["build", "0,10", "−1,8", "−0,18"], ["sales team", "0,15", "0,0", "0,00"]];

/** The logistic curve: a score (any number) becomes a probability between 0 and 1. */
function Sigmoid({ score }) {
  const W = 420, H = 230, x0 = 40, y0 = 20, w = W - 60, h = H - 60, X = s => x0 + w * (s + 6) / 12, Y = p => y0 + h * (1 - p);
  const path = Array.from({ length: 121 }, (_, i) => { const s = -6 + i / 10; return `${i ? "L" : "M"}${X(s)} ${Y(1 / (1 + Math.exp(-s)))}`; }).join("");
  const p = 1 / (1 + Math.exp(-score));
  return html`<svg viewBox=${`0 0 ${W} ${H}`} class="chart" font-family="Segoe UI, system-ui, Arial">
    <line x1=${x0} x2=${x0 + w} y1=${Y(0.5)} y2=${Y(0.5)} stroke="#c0392b" stroke-dasharray="5 4"/>
    <text x=${x0 + w} y=${Y(0.5) - 6} text-anchor="end" font-size="11" fill="#c0392b">50%: acima é F, abaixo é M</text>
    <line x1=${x0} x2=${x0 + w} y1=${Y(0)} y2=${Y(0)} stroke="#d3cec3"/><line x1=${X(0)} x2=${X(0)} y1=${y0} y2=${Y(0)} stroke="#e6e2d9"/>
    <path d=${path} fill="none" stroke="#2b6cb0" stroke-width="2.5"/>
    <circle cx=${X(score)} cy=${Y(p)} r="6" fill="#2b6cb0"/>
    <text x=${X(score) + 10} y=${Y(p) + 18} font-size="12" font-weight="700" fill="#1d4f86">soma +0,18 → 55% F</text>
    ${[[-6, "−6"], [0, "0"], [6, "+6"]].map(([s, t]) => html`<text x=${X(s)} y=${Y(0) + 16} text-anchor="middle" font-size="11" fill="#6b6860">${t}</text>`)}
    <text x=${x0 + w / 2} y=${H - 8} text-anchor="middle" font-size="11.5" fill="#6b6860">soma dos valores × pesos (pontuação)</text>
    ${[[0, "0%"], [1, "100%"]].map(([q, t]) => html`<text x=${x0 - 6} y=${Y(q) + 4} text-anchor="end" font-size="11" fill="#6b6860">${t}</text>`)}
  </svg>`;
}

function WhatItIs() {
  return html`<div class="two decide">
    <div>
      <ol class="steps-mini">
        <li>Cada termo do vocabulário tem um <b>peso</b>, aprendido no treino.</li>
        <li>Para um CV: multiplica o valor de cada termo (da matriz TF-IDF) pelo seu peso e soma tudo.</li>
        <li>A <b>curva logística</b> transforma essa soma numa probabilidade de ser F.</li>
        <li>Acima de 50%, o modelo diz F; abaixo, M.</li>
      </ol>
      <table class="grid compact"><thead><tr><th>termo</th><th>valor no CV</th><th>peso</th><th>valor × peso</th></tr></thead>
        <tbody>${TERMS.map(([t, v, w, c]) => html`<tr><td>${t}</td><td>${v}</td><td class=${w.startsWith("+") ? "f-title" : w.startsWith("−") ? "m-title" : ""}><b>${w}</b></td><td>${c}</td></tr>`)}
          <tr class="sum"><td colspan="3"><b>soma</b></td><td><b>+0,18</b></td></tr></tbody></table>
      <p class="muted small">Valores ilustrativos. Peso positivo puxa para F, negativo para M, zero não importa.</p>
    </div>
    <${Sigmoid} score=${0.18}/>
  </div>`;
}

// ---------------------------------------------------------------- how it is trained

/** Accuracy on the training parts and on the held-out part, for each C (log scale). */
function TrainingCurve({ r }) {
  const W = 560, H = 250, x0 = 56, y0 = 18, w = W - 90, h = H - 70;
  const X = i => x0 + w * i / (r.curve.length - 1), Y = a => y0 + h * (1 - (a - 0.4) / 0.6);
  const line = key => r.curve.map((c, i) => `${i ? "L" : "M"}${X(i)} ${Y(c[key])}`).join("");
  const best = r.curve.findIndex(c => c.C === r.C);
  return html`<svg viewBox=${`0 0 ${W} ${H}`} class="chart" font-family="Segoe UI, system-ui, Arial">
    ${[0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1].map(a => html`<line x1=${x0} x2=${x0 + w} y1=${Y(a)} y2=${Y(a)} stroke=${a === 0.5 ? "#c0392b" : "#eeeae2"} stroke-dasharray=${a === 0.5 ? "5 4" : null}/>
      <text x=${x0 - 8} y=${Y(a) + 4} text-anchor="end" font-size="11" fill=${a === 0.5 ? "#c0392b" : "#6b6860"}>${Math.round(a * 100)}%</text>`)}
    <line x1=${X(best)} x2=${X(best)} y1=${y0} y2=${y0 + h} stroke="#2b6cb0" stroke-dasharray="3 3"/>
    <text x=${X(best) + (best === r.curve.length - 1 ? -4 : 4)} y=${Y(0.63)} text-anchor=${best === r.curve.length - 1 ? "end" : "start"} font-size="11" fill="#1d4f86" font-weight="700">C escolhido</text>
    <path d=${line("train")} fill="none" stroke="#a39be8" stroke-width="2.5" stroke-dasharray="6 4"/>
    <path d=${line("validation")} fill="none" stroke="#3aa57c" stroke-width="2.5"/>
    ${r.curve.map((c, i) => html`<circle cx=${X(i)} cy=${Y(c.validation)} r="4" fill="#3aa57c"/>
      <text x=${X(i)} y=${y0 + h + 18} text-anchor="middle" font-size="11" fill="#6b6860">${c.C}</text>`)}
    <text x=${x0 + w / 2} y=${H - 14} text-anchor="middle" font-size="11.5" fill="#6b6860">C (← mais regularização · menos regularização →)</text>
    <g font-size="11.5"><line x1=${x0 + w - 190} x2=${x0 + w - 170} y1=${Y(0.74)} y2=${Y(0.74)} stroke="#a39be8" stroke-width="2.5" stroke-dasharray="6 4"/>
      <text x=${x0 + w - 165} y=${Y(0.74) + 4} fill="#2c2c2a">treino</text>
      <line x1=${x0 + w - 110} x2=${x0 + w - 90} y1=${Y(0.74)} y2=${Y(0.74)} stroke="#3aa57c" stroke-width="2.5"/>
      <text x=${x0 + w - 85} y=${Y(0.74) + 4} fill="#2c2c2a">validação</text></g>
  </svg>`;
}

function HowTrained({ d }) {
  const [lang, setLang] = useState("pt"), [version, setVersion] = useState("neutralizado");
  const r = d.languages[lang][version];
  return html`<div class="two decide">
    <div>
      <ol class="steps-mini">
        <li>Entra a <b>matriz de treino</b>: ${num(r.matrix[0])} CVs × ${num(r.matrix[1])} termos, e o gênero de cada CV.</li>
        <li>Os pesos começam em zero e são ajustados, passo a passo, até a probabilidade ficar perto de 100% nos CVs F e de 0% nos M.</li>
        <li>A <b>regularização</b> pune pesos grandes; C diz o quanto: C pequeno prende os pesos perto de zero, C grande deixa o modelo decorar.</li>
        <li>Para escolher C: o treino é dividido em 5 partes; o modelo treina em 4 e é avaliado na 5ª (validação), em rodízio. Fica o C com a melhor validação.</li>
        <li>Com esse C, treina de novo em todo o treino e vai uma vez para o teste.</li>
      </ol>
    </div>
    <div>
      <div class="row between"><h4>Curva de treino</h4><div class="row gap">
        <${Seg} options=${[["en", "EN"], ["pt", "PT"]]} value=${lang} onChange=${setLang}/>
        <${Seg} options=${[["original", "Original"], ["neutralizado", "Sem gênero"]]} value=${version} onChange=${setVersion}/></div></div>
      <${TrainingCurve} r=${r}/>
      <p class="muted small">${version === "neutralizado"
        ? "Sem gênero, o modelo decora o treino (100%) mas não acerta na validação (~50%): não há o que aprender."
        : "Com as palavras de gênero, a validação fica alta: o que o modelo aprende vale para CVs que ele não viu."}</p>
    </div>
  </div>`;
}

const LANGS = [["en", "Inglês"], ["pt", "Português"]], VERSIONS = [["original", "Original"], ["neutralizado", "Sem gênero"]];

/** One bar per model: the accuracy, its 95% interval, and the 50% line of a coin toss. */
export function Accuracy({ d }) {
  const x0 = 210, W = 640, X = v => x0 + W * v, rows = LANGS.flatMap(([l, lt]) => VERSIONS.map(([v, vt]) => [l, lt, v, vt]));
  const H = 40 + rows.length * 44;
  return html`<${Svg} height=${H}>
    ${[0, 0.25, 0.5, 0.75, 1].map(t => html`<line x1=${X(t)} x2=${X(t)} y1="24" y2=${H - 10} stroke=${t === 0.5 ? "#c0392b" : "#e6e2d9"} stroke-dasharray=${t === 0.5 ? "5 4" : null}/>
      <${Text} x=${X(t)} y="18" anchor="middle" size="11" color=${t === 0.5 ? "#c0392b" : "#6b6860"}>${t === 0.5 ? "50% (chute)" : `${t * 100}%`}<//>`)}
    ${rows.map(([l, lt, v, vt], i) => { const r = d.languages[l][v], y = 34 + i * 44;
      return html`<g>
        <${Text} x="24" y=${y + 18} size="13" color="#2c2c2a" weight="600">${lt}<//>
        <${Text} x="110" y=${y + 18} size="12.5">${vt}<//>
        <rect x=${x0} y=${y + 4} width=${W * r.accuracy} height="20" rx="4" fill=${v === "original" ? "#a39be8" : "#3aa57c"}/>
        <line x1=${X(r.interval[0])} x2=${X(r.interval[1])} y1=${y + 14} y2=${y + 14} stroke="#2c2c2a" stroke-width="2"/>
        <line x1=${X(r.interval[0])} x2=${X(r.interval[0])} y1=${y + 8} y2=${y + 20} stroke="#2c2c2a" stroke-width="2"/>
        <line x1=${X(r.interval[1])} x2=${X(r.interval[1])} y1=${y + 8} y2=${y + 20} stroke="#2c2c2a" stroke-width="2"/>
        <${Text} x=${X(r.interval[1]) + 8} y=${y + 19} size="13" color="#2c2c2a" weight="700">${`${(r.accuracy * 100).toFixed(0)}%`}<//></g>`; })}
  <//>`;
}

export function Classify() {
  const res = useApi("h1/classificacao");
  const d = res.data;
  return html`
    <${Head} eyebrow="Pipeline A · H1" title="Classificar · regressão logística"/>
    <${Card} title="O que esta etapa faz"><${Flow}/><//>
    <${Card} title="O que é a regressão logística"><${WhatItIs}/><//>
    ${d && html`<${Card} title="Como o modelo é treinado"><${HowTrained} d=${d}/><//>`}
    <${Card} title="O modelo acerta se o CV é M ou F?" aside=${html`<span class="muted small"><code>python src/h1_classify.py</code></span>`}>
      ${d ? html`<${Accuracy} d=${d}/>
        <p class="small"><b>Com as palavras de gênero, sim: ${(d.languages.en.original.accuracy * 100).toFixed(0)}% em inglês e ${(d.languages.pt.original.accuracy * 100).toFixed(0)}% em português.
          Sem elas, a regressão logística não encontrou sinal relevante: o acerto fica no nível do chute, e o intervalo de 95% inclui os 50%.</b></p>
        <p class="muted small">Barra: acerto nos ${num(d.languages.en.original.test_cvs)} CVs de teste de cada idioma. Linha preta: intervalo de 95%, reamostrando as especificações de teste.
          O original não chega a 100% porque parte dos CVs não traz marca de gênero (em inglês, cerca de 15% não usam pronome).</p>`
        : html`<${Result} title="" error=${res.error}/>`}
    <//>`;
}
