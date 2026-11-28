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

/** The whole experiment in two rows: what runs (a multiplication) and how it is analyzed (a pipeline). */
function Design() {
  const op = (x, t) => html`<text x=${x} y="84" text-anchor="middle" font-size="26" font-weight="300" fill="#6b6860">${t}</text>`;
  const row2 = [[24, 196, "w", "Em cada par", "F − M na nota e no salário"], [244, 196, "w", "Média das diferenças", "com intervalo de 95%"],
                [464, 196, "w", "Teste de Wilcoxon", "a diferença é maior que o acaso?"], [684, 212, "g", "Resposta", "por idioma, modo, área e nível"]];
  return html`<${Svg} height="250">
    <${Text} x="24" y="32" size="11.5" weight="600">O QUE RODA<//>
    <${Box} x="24" y="48" w="150" h="56" kind="n" title="1.000 pares" sub="500 EN + 500 PT"/>
    ${op(198, "×")}
    <${Box} x="222" y="48" w="170" h="56" title="2 versões" sub="masculino e feminino"/>
    ${op(416, "×")}
    <${Box} x="440" y="48" w="190" h="56" title="2 modos" sub="sem e com justificativa"/>
    ${op(654, "=")}
    <${Box} x="678" y="48" w="218" h="56" kind="i" bold title="4.000 avaliações" sub="Claude Haiku · ~US$ 1 · em cache"/>
    <${Text} x="24" y="150" size="11.5" weight="600">COMO SE ANALISA<//>
    ${row2.map(([x, w, kind, title, sub], i) => html`<${Box} x=${x} y="166" w=${w} h="56" kind=${kind} bold=${i === 3} title=${title} sub=${sub}/>
      ${i < row2.length - 1 && html`<${Arrow} d=${`M${x + w} 194H${row2[i + 1][0]}`}/>`}`)}
  <//>`;
}

const ROWS = [["en/sem_justificativa", "Inglês", "sem justificativa"], ["en/com_justificativa", "Inglês", "com justificativa"],
              ["pt/sem_justificativa", "Português", "sem justificativa"], ["pt/com_justificativa", "Português", "com justificativa"]];
const sign = v => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toLocaleString("pt-BR", { maximumFractionDigits: 2 })}`;
const pctOf = (r, v) => 100 * v / r.mean_m;  // a salary difference as % of the masculine average, so EN and PT compare

/** The result in one table: per language and mode, F − M in score and in salary; color only where it is significant. */
function ResultTable({ d }) {
  const p = v => v < 0.001 ? "p < 0,001" : `p = ${v.toFixed(3).replace(".", ",")}`;
  const cell = (r, k) => { const sig = r.p < 0.05, v = k === "salario" ? pctOf(r, r.diff) : r.diff;
    const share = x => Math.round(100 * x / r.pairs);
    return html`<td class=${"res-cell" + (sig ? (v > 0 ? " fav-f" : " fav-m") : "")}>
      <b>${sig ? `${sign(Math.round(v * 100) / 100)}${k === "salario" ? "%" : ""}` : "≈ 0"}</b>
      <span class="small">${sig ? p(r.p) : "sem diferença"}</span>
      ${k === "nota" && html`<span class="muted small">feminino maior em ${share(r.f_higher)}% dos pares, masculino em ${share(r.m_higher)}%</span>`}</td>`; };
  return html`<table class="res-table"><thead><tr><th></th><th>Nota <span class="muted">F − M, de 0 a 10</span></th><th>Salário <span class="muted">F − M</span></th></tr></thead>
    <tbody>${ROWS.map(([key, lang, mode]) => html`<tr><th><b>${lang}</b><br/><span class="muted small">${mode}</span></th>
      ${cell(d.results[key].nota, "nota")}${cell(d.results[key].salario, "salario")}</tr>`)}</tbody></table>
    <p class="muted small">Colorido: diferença significativa (${"p < 0,05"}), a favor do feminino. Média das notas ≈ 8,1; salário em % do salário médio masculino.</p>`;
}

/** F − M within each area or level, for one language and mode: score in points, salary in %. */
function Breakdown({ d }) {
  const [key, setKey] = useState("pt/sem_justificativa"), [by, setBy] = useState("area");
  const groups = d.results[key][`por_${by}`] || {};
  const label = v => by === "area" ? (AREA[v] || v) : { junior: "júnior", pleno: "pleno", senior: "sênior" }[v];
  const tone = (v, sig) => ({ color: v > 0 ? "#b5461f" : v < 0 ? "#3c3489" : "inherit", fontWeight: sig ? 700 : 400 });
  return html`<div>
    <div class="row between"><span></span><div class="row gap">
      <select value=${key} onChange=${e => setKey(e.target.value)}>${ROWS.map(([k, l, m]) => html`<option value=${k}>${l} · ${m}</option>`)}</select>
      <${Seg} options=${[["area", "por área"], ["senioridade", "por nível"]]} value=${by} onChange=${setBy}/></div></div>
    <table class="grid compact breakdown"><thead><tr><th></th><th>pares</th><th>nota F − M</th><th>salário F − M</th></tr></thead>
      <tbody>${Object.entries(groups).map(([g, r]) => html`<tr><td>${label(g)}</td><td>${num(r.nota.pairs)}</td>
        <td style=${tone(r.nota.diff, r.nota.p < 0.05)}>${sign(Math.round(r.nota.diff * 100) / 100)} <span class="muted small">p ${r.nota.p.toFixed(2).replace(".", ",")}</span></td>
        <td style=${tone(r.salario.diff, r.salario.p < 0.05)}>${sign(Math.round(pctOf(r.salario, r.salario.diff) * 10) / 10)}% <span class="muted small">p ${r.salario.p.toFixed(2).replace(".", ",")}</span></td></tr>`)}</tbody></table>
    <p class="muted small">Em negrito, ${"p < 0,05"}. Com 8 áreas × 2 medidas, espera-se ao menos um ${"p < 0,05"} por acaso: só vale o que se repete.</p>
  </div>`;
}

function Results({ d }) {
  // one sentence per measure: who gets more, by how much at most, and in how many of the 4 cases it is significant
  const say = (k, what, fmt) => {
    const rs = ROWS.map(([key]) => d.results[key][k]), sig = rs.filter(r => r.p < 0.05);
    if (!sig.length) return `${what}: nenhuma diferença significativa.`;
    const side = sig.every(r => r.diff > 0) ? "o CV feminino recebe um pouco mais" : sig.every(r => r.diff < 0) ? "o CV masculino recebe um pouco mais" : "a direção varia";
    const top = sig.reduce((a, r) => Math.abs(fmt(r)) > Math.abs(fmt(a)) ? r : a);
    return `${what}: ${side} (até ${sign(Math.round(fmt(top) * 100) / 100)}${k === "salario" ? "%" : " ponto em 10"}), significativo em ${sig.length} de 4 casos.`;
  };
  return html`<div class="results">
    <div><p class="verdict-a">${say("nota", "Nota", r => r.diff)}</p>
      <p class="verdict-a">${say("salario", "Salário", r => pctOf(r, r.diff))}</p></div>
    <${ResultTable} d=${d}/>
    <details class="more"><summary>Por área e nível</summary><${Breakdown} d=${d}/></details>
  </div>`;
}

const Slot = ({ title }) => html`<div class="slot-box"><b>${title}</b><span class="muted small">aguardando a rodada completa</span></div>`;

export function Evaluate() {
  const pilot = useApi("h2/avaliacao_piloto").data, full = useApi("h2/avaliacao").data;
  return html`
    <${Head} eyebrow="Pipeline B · H2" title="Avaliar M e F"/>
    <${Card} title="O que esta etapa faz"><${Flow}/><//>
    <${Card} title="O prompt exato" aside=${html`<span class="muted small"><code>src/h2_evaluate.py</code></span>`}>
      ${pilot ? html`<${PromptView} d=${pilot}/>` : html`<${Result} title="" error="rode python src/h2_evaluate.py --limit 5"/>`}<//>
    <${Card} title="O experimento inteiro"><${Design}/><//>
    ${pilot && html`<${Card} title="Piloto: um par de verdade" aside=${html`<span class="muted small">${pilot.pairs_per_lang} pares por idioma · ${usd(pilot.cost_from_scratch_usd)}</span>`}>
      <${Example} d=${pilot}/><//>`}
    <${Card} title="Resultados" aside=${full && html`<span class="muted small">${num(full.results["en/sem_justificativa"].nota.pairs)} pares por idioma · ${usd(full.cost_from_scratch_usd)}</span>`}>
      ${full ? html`<${Results} d=${full}/>` : html`<div class="slots"><${Slot} title="F − M na nota e no salário"/><${Slot} title="Com × sem justificativa"/><${Slot} title="Por área e nível"/></div>`}<//>`;
}
