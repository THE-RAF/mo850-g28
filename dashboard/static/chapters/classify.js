// Chapter "Classificar" (pipeline A, H1): one question, can a model tell M from F above chance? And its answer.
import { html, Card, useApi, num, Result } from "/static/ui.js";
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
    <${Card} title="O modelo acerta se o CV é M ou F?" aside=${html`<span class="muted small"><code>python src/h1_classify.py</code></span>`}>
      ${d ? html`<${Accuracy} d=${d}/>
        <p class="small"><b>Com as palavras de gênero, sim: ${(d.languages.en.original.accuracy * 100).toFixed(0)}% em inglês e ${(d.languages.pt.original.accuracy * 100).toFixed(0)}% em português.
          Sem elas, não: o acerto fica no nível do chute, e o intervalo de 95% inclui os 50%.</b></p>
        <p class="muted small">Barra: acerto nos ${num(d.languages.en.original.test_cvs)} CVs de teste de cada idioma. Linha preta: intervalo de 95%, reamostrando as especificações de teste.
          O original não chega a 100% porque parte dos CVs não traz marca de gênero (em inglês, cerca de 15% não usam pronome).</p>`
        : html`<${Result} title="" error=${res.error}/>`}
    <//>`;
}
