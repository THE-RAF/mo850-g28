// Chapter "Agrupar" (pipeline A, H1, exploratory): mean shift with no labels. The groups find the professions, not gender.
import { useState } from "/static/vendor/hooks.mjs";
import { html, Card, useApi, num, Seg, Result, AREA } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";
import { Box, Arrow, Text, Svg } from "/static/diagrams.js";

const PALETTE = ["#2b6cb0", "#c4532a", "#1f8a5b", "#8f6fd6", "#b7791f", "#d64f8f", "#3a9b8a", "#6b6860", "#9a3412", "#475569"];
const LEVEL = { junior: "júnior", pleno: "pleno", senior: "sênior" };
const pct = v => `${Math.round(v * 100)}%`;
const ari = v => (Math.abs(v) < 0.005 ? 0 : v).toFixed(2);

function Flow({ dims }) {
  const y = 34, h = 58, steps = [
    [24, 170, "n", "CVs sem gênero", "1.000 por idioma, sem rótulo"],
    [218, 150, "w", "TF-IDF", "como na etapa Vetorizar"],
    [392, 150, "w", "Reduzir", `${dims} dimensões (LSA)`],
    [566, 160, "i", "Mean shift", "escolhe o nº de grupos"],
    [750, 146, "g", "Grupos", "comparar com área e gênero"],
  ];
  return html`<${Svg} height="120">
    ${steps.map(([x, w, kind, title, sub], i) => html`<${Box} x=${x} y=${y} w=${w} h=${h} kind=${kind} title=${title} sub=${sub} dashed=${i === 0} bold=${i === 3}/>
      ${i < steps.length - 1 && html`<${Arrow} d=${`M${x + w} ${y + h / 2}H${steps[i + 1][0]}`}/>`}`)}
    <${Text} x="24" y="112" size="11.5">Nenhum rótulo entra: nem área, nem nível, nem gênero. Eles só são usados depois, para ler os grupos.<//>
  <//>`;
}

/** Every CV as a point (t-SNE map of its vector); color by group, area or gender. */
function Map({ L, by }) {
  const areas = [...new Set(L.points.map(p => p[4]))].sort();
  const color = p => by === "gender" ? (p[3] === "M" ? "#534ab7" : "#d85a30")
    : PALETTE[(by === "area" ? areas.indexOf(p[4]) : L.groups.findIndex(g => g.id === p[2])) % PALETTE.length];
  const legend = by === "gender" ? [["M", "#534ab7"], ["F", "#d85a30"]]
    : by === "area" ? areas.map((a, i) => [AREA[a] || a, PALETTE[i % PALETTE.length]])
    : L.groups.map((g, i) => [g.areas.map(([a]) => AREA[a] || a).join(" + "), PALETTE[i % PALETTE.length]]);
  return html`<div class="map">
    <svg viewBox="0 0 600 420" class="chart"><rect width="600" height="420" rx="12" fill="#faf8f4"/>
      ${L.points.map(p => html`<circle cx=${20 + 560 * p[0]} cy=${20 + 380 * p[1]} r="3.2" fill=${color(p)} fill-opacity=${by === "gender" ? 0.55 : 0.75}/>`)}</svg>
    <div class="map-legend">${legend.map(([t, c]) => html`<span><i style=${{ background: c }}></i>${t}</span>`)}</div></div>`;
}

/** The share of F in a group, with its 95% interval, against the 50% line. */
const FBar = ({ g }) => html`<svg viewBox="0 0 160 18" class="fbar">
  <rect x="0" y="6" width="160" height="6" rx="3" fill="#f1f0ec"/>
  <line x1="80" x2="80" y1="0" y2="18" stroke="#c0392b" stroke-dasharray="2 2"/>
  <line x1=${160 * g.ci[0]} x2=${160 * g.ci[1]} y1="9" y2="9" stroke="#2c2c2a" stroke-width="2"/>
  <circle cx=${160 * g.share_F} cy="9" r="4" fill="#d85a30"/></svg>`;

function Groups({ L }) {
  return html`<table class="grid groups"><thead><tr><th></th><th>grupo</th><th>CVs</th><th>nível</th><th>palavras que o distinguem</th><th>% F (IC 95%)</th></tr></thead>
    <tbody>${L.groups.map((g, i) => html`<tr>
      <td><i class="dot-c" style=${{ background: PALETTE[i % PALETTE.length] }}></i></td>
      <td><b>${g.areas.map(([a]) => AREA[a] || a).join(" + ")}</b>${g.areas.length > 1 ? html`<div class="muted small">${g.areas.map(([a, n]) => `${AREA[a] || a} ${n}`).join(" · ")}</div>` : ""}</td>
      <td>${num(g.size)}</td>
      <td class="small">${g.levels.map(([l, n]) => `${LEVEL[l] || l} ${n}`).join(" · ")}</td>
      <td class="small">${g.words.join(", ")}</td>
      <td><div class="row gap"><${FBar} g=${g}/><span class="small"><b>${pct(g.share_F)}</b> <span class="muted">${pct(g.ci[0])}–${pct(g.ci[1])}</span></span></div></td></tr>`)}</tbody></table>`;
}

export function Cluster() {
  const res = useApi("h1/agrupamento");
  const [lang, setLang] = useState("pt"), [by, setBy] = useState("group");
  const d = res.data, L = d?.languages[lang];
  return html`
    <${Head} eyebrow="Pipeline A · H1 · exploratório" title="Agrupar"/>
    <${Card} title="O que esta etapa faz"><${Flow} dims=${d?.method.dims || 30}/><//>
    ${!d && html`<${Card}><${Result} title="" error=${res.error}/><//>`}
    ${d && html`
      <div class="row between controls"><span></span><div class="row gap">
        <${Seg} options=${[["en", "Inglês"], ["pt", "Português"]]} value=${lang} onChange=${setLang}/>
        <${Seg} options=${[["group", "cor = grupo"], ["area", "cor = área"], ["gender", "cor = gênero"]]} value=${by} onChange=${setBy}/></div></div>
      <${Card} title="O mapa dos CVs" aside=${html`<span class="muted small">cada ponto é um CV · t-SNE</span>`}>
        <div class="two map-row"><${Map} L=${L} by=${by}/>
          <div class="tiles tiles-col">
            <div class="tile"><b>${L.groups.length}</b><span>grupos encontrados, sem dizer quantos</span></div>
            <div class="tile"><b>${ari(L.ari.area)}</b><span>concordância com a área (1 = perfeita)</span></div>
            <div class="tile"><b>${ari(L.ari.seniority)}</b><span>concordância com a senioridade</span></div>
            <div class="tile"><b>${ari(L.ari.gender)}</b><span>concordância com o gênero</span></div>
          </div></div>
      <//>
      <${Card} title="Os grupos"><${Groups} L=${L}/><//>
      <${Card} title="E o gênero?">
        <div class="tiles">
          <div class="tile"><b>${L.similarity.twin.toFixed(2)}</b><span>semelhança entre M e F do mesmo par</span></div>
          <div class="tile"><b>${L.similarity.same_area_level.toFixed(2)}</b><span>com outros CVs da mesma área e nível</span></div>
          <div class="tile"><b>${pct(L.pairs_split)}</b><span>pares M/F separados em grupos diferentes</span></div>
          <div class="tile"><b>${pct(L.fine.share_F[0])}–${pct(L.fine.share_F[1])}</b><span>% F nos ${L.fine.groups} grupos mais finos (${pct(L.fine.pairs_split)} dos pares separados), menor p ${L.fine.min_p.toFixed(2)}</span></div>
        </div>
        <p class="small">As duas versões de um candidato são quase o mesmo texto, então caem no mesmo grupo e cada grupo fica com exatamente metade F.
          Mesmo numa resolução mais fina, que separa alguns pares, nenhum grupo se afasta de 50% de forma significativa.</p>
      <//>`}`;
}
