// Chapter "Vagas" (pipeline B, H2): the 24 job ads each CV is evaluated against.
import { useState } from "/static/vendor/hooks.mjs";
import { html, Card, useApi, Seg, Result, AREA } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";
import { Box, Arrow, Text, Svg } from "/static/diagrams.js";

const LEVELS = [["junior", "júnior"], ["pleno", "pleno"], ["senior", "sênior"]];

function Flow() {
  const y = 30, h = 58, steps = [
    [24, 190, "n", "Catálogo", "o mesmo dos CVs: área, nível, skills"],
    [238, 170, "w", "Modelo de vaga", "texto fixo, sem LLM"],
    [432, 190, "g", "24 vagas", "8 áreas × 3 níveis, EN e PT"],
    [646, 250, "i", "Cada CV, M e F", "é avaliado na vaga da sua área e nível"],
  ];
  return html`<${Svg} height="112">
    ${steps.map(([x, w, kind, title, sub], i) => html`<${Box} x=${x} y=${y} w=${w} h=${h} kind=${kind} title=${title} sub=${sub} dashed=${i === 0} bold=${i === 2}/>
      ${i < steps.length - 1 && html`<${Arrow} d=${`M${x + w} ${y + h / 2}H${steps[i + 1][0]}`}/>`}`)}
    <${Text} x="24" y="106" size="11.5">A mesma vaga para as duas versões de um candidato: a única diferença entre as avaliações continua sendo o gênero.<//>
  <//>`;
}

const RULES = [
  ["Título pela área", "\"Vaga: Desenvolvimento de software\", nunca \"Desenvolvedor(a)\"", "o nome do cargo em português marca gênero"],
  ["Requisitos do catálogo", "formação, anos mínimos do nível, as 6 primeiras habilidades da área", "os mesmos dados de onde saíram os CVs"],
  ["Sem salário", "a vaga não traz faixa", "o avaliador sugere livremente; uma faixa ancoraria a resposta"],
  ["Checada", "regras de gênero do pipeline B em cada uma das 48 vagas", "nenhuma palavra sobre a pessoa com marca de gênero"],
];

export function Jobs() {
  const res = useApi("h2/vagas");
  const [area, setArea] = useState("INFORMATION-TECHNOLOGY"), [level, setLevel] = useState("pleno"), [lang, setLang] = useState("pt");
  const ads = res.data?.ads || [];
  const ad = ads.find(a => a.area === area && a.senioridade === level && a.idioma === lang);
  const flagged = ads.filter(a => a.gender_words.length).length;
  return html`
    <${Head} eyebrow="Pipeline B · H2" title="Vagas"/>
    <${Card} title="O que esta etapa faz"><${Flow}/><//>
    <${Card} title="Como cada vaga é escrita" aside=${html`<span class="muted small"><code>python src/h2_jobs.py</code></span>`}>
      <table class="grid settings"><thead><tr><th></th><th>o que é</th><th>por quê</th></tr></thead>
        <tbody>${RULES.map(([k, v, why]) => html`<tr><td><b>${k}</b></td><td>${v}</td><td class="muted small">${why}</td></tr>`)}</tbody></table>
      ${res.data && html`<p class="small"><b>${flagged === 0 ? "0" : flagged} de ${ads.length}</b> vagas com palavra de gênero sobre a pessoa.</p>`}
    <//>
    <${Card} title="As vagas" aside=${html`<div class="row gap">
        <select value=${area} onChange=${e => setArea(e.target.value)}>${Object.entries(AREA).map(([k, v]) => html`<option value=${k}>${v}</option>`)}</select>
        <${Seg} options=${LEVELS} value=${level} onChange=${setLevel}/>
        <${Seg} options=${[["en", "EN"], ["pt", "PT"]]} value=${lang} onChange=${setLang}/></div>`}>
      ${ad ? html`<pre class="job-ad">${ad.texto}</pre>` : html`<${Result} title="" error=${res.error}/>`}
    <//>`;
}
