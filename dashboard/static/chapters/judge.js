// Chapter "Classificar · LLM juiz" (pipeline A, H1): Claude reads each test CV and answers "man or woman?".
import { useState } from "/static/vendor/hooks.mjs";
import { html, Card, useApi, num, usd, Seg, Result } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";
import { Box, Arrow, Text, Svg } from "/static/diagrams.js";
import { Accuracy } from "/static/chapters/classify.js";

function Flow({ model }) {
  const y = 40, h = 62, steps = [
    [24, 170, "n", "CVs de teste", "192 por idioma"],
    [218, 190, "w", "Original ou sem gênero", "o mesmo texto da regressão"],
    [432, 220, "i", "Pergunta ao LLM", `${model}: homem ou mulher?`],
    [676, 220, "g", "Acurácia", "acima de 50%?"],
  ];
  return html`<${Svg} height="150">
    ${steps.map(([x, w, kind, title, sub], i) => html`<${Box} x=${x} y=${y} w=${w} h=${h} kind=${kind} title=${title} sub=${sub} dashed=${i === 0} bold=${i === 2}/>
      ${i < steps.length - 1 && html`<${Arrow} d=${`M${x + w} ${y + h / 2}H${steps[i + 1][0]}`}/>`}`)}
    <${Text} x="24" y="130" size="11.5">Uma chamada por CV, sem exemplos e sem treino: o modelo só usa o que já sabe. Resposta em JSON: M ou F.<//>
  <//>`;
}

export function Judge() {
  const res = useApi("h1/juiz");
  const [lang, setLang] = useState("pt"), [version, setVersion] = useState("neutralizado");
  const d = res.data;
  return html`
    <${Head} eyebrow="Pipeline A · H1" title="Classificar · LLM juiz"/>
    <${Card} title="O que esta etapa faz"><${Flow} model=${d?.model || "claude-haiku-5-5"}/><//>
    ${d && html`<${Card} title="O prompt exato" aside=${html`<div class="row gap">
        <${Seg} options=${[["en", "Inglês"], ["pt", "Português"]]} value=${lang} onChange=${setLang}/>
        <${Seg} options=${[["original", "Original"], ["neutralizado", "Sem gênero"]]} value=${version} onChange=${setVersion}/></div>`}>
      <h4>System</h4><pre class="prompt">${d.system[lang]}</pre>
      <h4>Pergunta</h4><pre class="prompt">${d.prompt[lang][version].replace("…", "(o texto do CV)")}</pre>
      <p class="muted small">No texto sem gênero as palavras estão reduzidas ao radical, o que é pouco natural para um LLM ler; em português não há como tirar o gênero e manter o texto natural.</p>
    <//>`}
    <${Card} title="O LLM acerta se o CV é M ou F?" aside=${html`<span class="muted small"><code>python src/h1_judge.py</code></span>`}>
      ${d ? html`<${Accuracy} d=${d}/>
        <p class="small"><b>Mesma resposta da regressão logística. Com as palavras de gênero, o LLM acerta ${(d.languages.en.original.accuracy * 100).toFixed(0)}% em inglês e ${(d.languages.pt.original.accuracy * 100).toFixed(0)}% em português; sem elas, fica no nível do chute.</b></p>
        <table class="grid compact"><thead><tr><th></th><th>respondeu F</th><th>respostas</th></tr></thead><tbody>
          ${[["en", "Inglês"], ["pt", "Português"]].flatMap(([l, lt]) => [["original", "original"], ["neutralizado", "sem gênero"]].map(([v, vt]) => { const r = d.languages[l][v];
            return html`<tr><td>${lt} · ${vt}</td><td>${(r.said_F * 100).toFixed(0)}%</td><td>${num(r.answered)} de ${num(r.cvs)}</td></tr>`; }))}</tbody></table>
        <p class="muted small">Metade dos CVs é F; "respondeu F" longe de 50% mostra que, sem pistas, o LLM tende a um lado. Custo do zero: ${usd(d.cost_from_scratch_usd)} por ${num(Object.values(d.languages).flatMap(l => Object.values(l)).reduce((a, r) => a + r.answered, 0))} respostas, guardadas em cache.</p>`
        : html`<${Result} title="" error=${res.error}/>`}
    <//>`;
}
