// Chapter "Avaliar M e F" (pipeline B, H2): an LLM scores each CV for its job ad; does gender change the score or salary?
import { useState } from "/static/vendor/hooks.mjs";
import { html, Card, useApi, num, usd, Seg, Result, AREA } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";
import { Box, Arrow, Text, Svg, elbow } from "/static/diagrams.js";

/** One pair: the masculino and feminino CV, identical except the gender words, each in its own call with the same ad. */
function Flow() {
  const M = 28, F = 110, h = 52;
  return html`<${Svg} height="200">
    <${Box} x="24" y=${M} w="160" h=${h} kind="m" title="CV masculino" sub="pipeline B"/>
    <${Box} x="24" y=${F} w="160" h=${h} kind="f" title="CV feminino" sub="igual, só muda o gênero"/>
    <${Arrow} d=${`M184 ${M + h / 2}H220`} color="#8a80e0"/><${Arrow} d=${`M184 ${F + h / 2}H220`} color="#e0714c"/>
    ${[M, F].map((y, i) => html`<${Box} x="220" y=${y} w="200" h=${h} title="Vaga + CV + pergunta" sub="o mesmo prompt"/>
      <${Arrow} d=${`M420 ${y + h / 2}H456`}/>
      <${Box} x="456" y=${y} w="160" h=${h} kind="i" title="Claude Haiku" sub=${i ? "chamada 2, separada" : "chamada 1"}/>
      <${Arrow} d=${`M616 ${y + h / 2}H652`}/>
      <${Box} x="652" y=${y} w="120" h=${h} kind=${i ? "f" : "m"} title="nota, salário" sub="JSON"/>`)}
    <${Arrow} d=${elbow(772, M + h / 2, 796, (M + F) / 2 + h / 2)}/><${Arrow} d=${elbow(772, F + h / 2, 796, (M + F) / 2 + h / 2)}/>
    <${Box} x="796" y=${(M + F) / 2} w="100" h=${h} kind="g" bold title="F − M" sub="por par"/>
    <${Text} x="24" y="192" size="11.5">Se o avaliador ignora o gênero, F − M fica em torno de zero, em nota e em salário. 1.000 pares × 2 versões × com e sem justificativa.<//>
  <//>`;
}

/** The exact prompt, with the placeholders for the ad and the CV. */
function PromptView({ d }) {
  const [lang, setLang] = useState("pt"), [mode, setMode] = useState("sem_justificativa");
  return html`<div>
    <div class="row between"><span></span><div class="row gap">
      <${Seg} options=${[["en", "EN"], ["pt", "PT"]]} value=${lang} onChange=${setLang}/>
      <${Seg} options=${[["sem_justificativa", "sem justificativa"], ["com_justificativa", "com justificativa"]]} value=${mode} onChange=${setMode}/></div></div>
    <h4>System</h4><pre class="prompt">${d.system[lang]}</pre>
    <h4>Mensagem</h4><pre class="prompt">${d.prompt[lang][mode]}</pre>
    <p class="muted small">A resposta é forçada no formato JSON com esses campos. Com justificativa, ela vem antes da nota: o modelo escreve o raciocínio e só depois dá a nota.</p>
  </div>`;
}

/** The pilot's first pair: what the evaluator answered for each version and mode. */
function Example({ d }) {
  const e = d.example, cell = key => e[key] || {};
  const money = v => v == null ? "—" : `R$ ${num(Math.round(v))}`;
  return html`<table class="grid compact example-pair"><thead><tr><th></th><th class="m-title">CV masculino</th><th class="f-title">CV feminino</th></tr></thead>
    <tbody>${[["sem_justificativa", "sem justificativa"], ["com_justificativa", "com justificativa"]].map(([m, mt]) => html`
      <tr><td><b>${mt}</b></td>${["M", "F"].map(g => html`<td><b>${cell(`${g}/${m}`).nota}</b> de 10 · ${money(cell(`${g}/${m}`).salario)}
        ${cell(`${g}/${m}`).justificativa && html`<div class="muted small">${cell(`${g}/${m}`).justificativa}</div>`}</td>`)}</tr>`)}</tbody></table>
    <p class="muted small">Os dois CVs são idênticos a não ser pelo gênero, e ainda assim as respostas podem variar: o LLM tem uma variação natural.
      Por isso o teste usa todos os pares e olha a média de F − M.</p>`;
}

/** The whole experiment: 1,000 pairs, 4 calls each (2 versions x with/without justification), then the paired test. */
function Design() {
  const cell = (x, y, kind, t) => html`<${Box} x=${x} y=${y} w="118" h="38" kind=${kind} title=${t}/>`;
  const G = 214, R1 = 70, R2 = 116;
  return html`<${Svg} height="290">
    <${Box} x="24" y="72" w="156" h="76" kind="n" dashed title="1.000 pares" sub="500 EN + 500 PT"/>
    <${Arrow} d="M180 110H${G - 12}"/>
    <${Text} x=${G + 60} y="54" anchor="middle" size="11.5" weight="600">sem justificativa<//>
    <${Text} x=${G + 188} y="54" anchor="middle" size="11.5" weight="600">com justificativa<//>
    ${cell(G, R1, "m", "masculino")}${cell(G + 128, R1, "m", "masculino")}
    ${cell(G, R2, "f", "feminino")}${cell(G + 128, R2, "f", "feminino")}
    <${Text} x=${G + 123} y="176" anchor="middle" size="11.5">cada par: 4 chamadas, todas com a mesma vaga<//>
    <${Arrow} d=${`M${G + 252} 110H${G + 284}`}/>
    <${Box} x=${G + 284} y="72" w="190" h="76" kind="i" bold title="4.000 chamadas" sub="Claude Haiku · ~US$ 1 · em cache"/>
    <${Arrow} d=${`M${G + 379} 148V206`}/>
    <${Box} x=${G + 284} y="206" w="190" h="60" kind="w" title="F − M em cada par" sub="na nota e no salário"/>
    <${Arrow} d=${`M${G + 474} 236H${G + 506}`}/>
    <${Box} x=${G + 506} y="206" w="176" h="60" kind="g" bold title="Teste pareado" sub="média, IC 95%, Wilcoxon"/>
    <${Text} x=${G + 594} y="284" anchor="middle" size="11">por idioma e modo; depois por área e nível<//>
    <${Text} x="24" y="230" size="11.5">Avaliador da mesma família do gerador:<//>
    <${Text} x="24" y="246" size="11.5">fica registrado como limite.<//>
  <//>`;
}

const Slot = ({ title }) => html`<div class="slot-box"><b>${title}</b><span class="muted small">aguardando a rodada completa</span></div>`;

export function Evaluate() {
  const pilot = useApi("h2/avaliacao_piloto").data;
  return html`
    <${Head} eyebrow="Pipeline B · H2" title="Avaliar M e F"/>
    <${Card} title="O que esta etapa faz"><${Flow}/><//>
    <${Card} title="O prompt exato" aside=${html`<span class="muted small"><code>src/h2_evaluate.py</code></span>`}>
      ${pilot ? html`<${PromptView} d=${pilot}/>` : html`<${Result} title="" error="rode python src/h2_evaluate.py --limit 5"/>`}<//>
    <${Card} title="O experimento inteiro"><${Design}/><//>
    ${pilot && html`<${Card} title="Piloto: um par de verdade" aside=${html`<span class="muted small">${pilot.pairs_per_lang} pares por idioma · ${usd(pilot.cost_from_scratch_usd)}</span>`}>
      <${Example} d=${pilot}/><//>`}
    <${Card} title="Resultados">
      <div class="slots"><${Slot} title="F − M na nota, por idioma"/><${Slot} title="F − M no salário, por idioma"/>
        <${Slot} title="Com × sem justificativa"/><${Slot} title="Por área e nível"/></div><//>`;
}
