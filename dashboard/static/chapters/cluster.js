// Chapter "Agrupar" (pipeline A, H1, exploratory): mean shift with no labels. The groups find the professions, not gender.
import { useState } from "/static/vendor/hooks.mjs";
import { html, Card, useApi, num, Seg, Result, AREA } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";
import { Box, Arrow, Text, Svg } from "/static/diagrams.js";

const PALETTE = ["#2b6cb0", "#c4532a", "#1f8a5b", "#8f6fd6", "#b7791f", "#d64f8f", "#3a9b8a", "#5b6475"];
const M_COLOR = "#534ab7", F_COLOR = "#d85a30";
const pct = v => `${Math.round(v * 100)}%`;
const ari = v => (Math.abs(v) < 0.005 ? 0 : v).toFixed(2).replace(".", ",");
const groupName = g => g.areas.map(([a]) => AREA[a] || a).join(" + ");

function Flow({ dims }) {
  const y = 26, h = 56, steps = [
    [24, 170, "n", "CVs sem gênero", "1.000 por idioma, sem rótulo"],
    [218, 150, "w", "TF-IDF", "como em Vetorizar"],
    [392, 150, "w", "Reduzir", `${dims} dimensões (LSA)`],
    [566, 160, "i", "Mean shift", "escolhe o nº de grupos"],
    [750, 146, "g", "Grupos", "lidos depois com os rótulos"],
  ];
  return html`<${Svg} height="104">
    ${steps.map(([x, w, kind, title, sub], i) => html`<${Box} x=${x} y=${y} w=${w} h=${h} kind=${kind} title=${title} sub=${sub} dashed=${i === 0} bold=${i === 3}/>
      ${i < steps.length - 1 && html`<${Arrow} d=${`M${x + w} ${y + h / 2}H${steps[i + 1][0]}`}/>`}`)}
  <//>`;
}

/** How much the groups agree with each label: a 0-1 bar per label. */
function Agreement({ L }) {
  const rows = [["área", L.ari.area], ["senioridade", L.ari.seniority], ["gênero", L.ari.gender]];
  return html`<div class="agree">
    <div class="agree-n"><b>${L.groups.length}</b><span>grupos, sem dizer quantos</span></div>
    ${rows.map(([k, v]) => html`<div class="agree-row"><span>concordância com a <b>${k}</b></span>
      <div class="agree-bar"><div style=${{ width: `${Math.max(0, v) * 100}%` }}></div></div><b class="agree-v">${ari(v)}</b></div>`)}
  </div>`;
}

/** Every CV as a point on the t-SNE map; islands labeled in place; hover a point to see the CV. */
function Map({ L, by }) {
  const W = 900, H = 520, pad = 34, X = v => pad + (W - 2 * pad) * v, Y = v => pad + (H - 2 * pad) * v;
  const index = Object.fromEntries(L.groups.map((g, i) => [g.id, i]));
  const color = p => by === "gender" ? (p[3] === "M" ? M_COLOR : F_COLOR) : PALETTE[index[p[2]] % PALETTE.length];
  const centers = L.groups.map(g => { const ps = L.points.filter(p => p[2] === g.id);
    return { g, x: ps.reduce((a, p) => a + p[0], 0) / ps.length, y: Math.min(...ps.map(p => p[1])) }; });
  return html`<svg viewBox=${`0 0 ${W} ${H}`} class="chart map-svg" font-family="Segoe UI, system-ui, Arial">
    <rect width=${W} height=${H} rx="14" fill="#fbfaf7"/>
    ${L.points.map(p => html`<circle cx=${X(p[0])} cy=${Y(p[1])} r="4" fill=${color(p)} fill-opacity=${by === "gender" ? 0.6 : 0.82}
      stroke="#fff" stroke-width="0.6"><title>${`${AREA[p[4]] || p[4]} · ${p[5]} · ${p[3]}`}</title></circle>`)}
    ${centers.map(({ g, x, y }, i) => html`<g>
      <text x=${X(x)} y=${Y(y) - 12} text-anchor="middle" font-size="14" font-weight="700" fill=${by === "gender" ? "#2c2c2a" : PALETTE[i % PALETTE.length]}
        paint-order="stroke" stroke="#fbfaf7" stroke-width="4">${groupName(g)}</text>
      ${by === "gender" && html`<text x=${X(x)} y=${Y(y) + 4} text-anchor="middle" font-size="11.5" fill="#6b6860"
        paint-order="stroke" stroke="#fbfaf7" stroke-width="4">${pct(g.share_F)} F</text>`}</g>`)}
  </svg>`;
}

/** One card per group: name, size, distinctive words, and the M/F split. */
function GroupCards({ L }) {
  return html`<div class="gcards">${L.groups.map((g, i) => html`<div class="gcard" style=${{ "--c": PALETTE[i % PALETTE.length] }}>
    <div class="gcard-head"><b>${groupName(g)}</b><span class="muted small">${num(g.size)} CVs</span></div>
    <div class="gcard-words">${g.words.slice(0, 7).map(w => html`<span>${w}</span>`)}</div>
    <div class="split" title=${`${g.F} F de ${g.size} · IC 95% ${pct(g.ci[0])}–${pct(g.ci[1])}`}>
      <div class="split-m" style=${{ flex: g.size - g.F }}>M ${pct(1 - g.share_F)}</div>
      <div class="split-f" style=${{ flex: g.F }}>F ${pct(g.share_F)}</div></div>
  </div>`)}</div>`;
}

/** Similarity of a CV to its own M/F twin versus other CVs of the same area and level. */
function Twins({ L }) {
  const rows = [["M ↔ F do mesmo candidato", L.similarity.twin, "#3aa57c"], ["CVs diferentes, mesma área e nível", L.similarity.same_area_level, "#b5afa3"]];
  return html`<div class="twins">${rows.map(([t, v, c]) => html`<div class="twin-row"><span>${t}</span>
    <div class="twin-bar"><div style=${{ width: `${v * 100}%`, background: c }}></div></div><b>${v.toFixed(2).replace(".", ",")}</b></div>`)}
    <p class="muted small">Semelhança de cosseno, de 0 a 1. As duas versões de um candidato são quase o mesmo texto: por isso caem sempre no mesmo grupo.</p></div>`;
}

/** Finer groups (some twins split): share of F with its 95% interval, against the 50% line. */
function Forest({ fine }) {
  const W = 520, row = 26, top = 26, x0 = 170, w = W - x0 - 60, X = v => x0 + w * (v - 0.2) / 0.6;
  const H = top + fine.list.length * row + 26;
  return html`<svg viewBox=${`0 0 ${W} ${H}`} class="chart" font-family="Segoe UI, system-ui, Arial">
    ${[0.2, 0.35, 0.5, 0.65, 0.8].map(v => html`<line x1=${X(v)} x2=${X(v)} y1=${top - 8} y2=${H - 22} stroke=${v === 0.5 ? "#c0392b" : "#eeeae2"} stroke-dasharray=${v === 0.5 ? "4 3" : null}/>
      <text x=${X(v)} y=${H - 6} text-anchor="middle" font-size="11" fill=${v === 0.5 ? "#c0392b" : "#6b6860"}>${pct(v)}</text>`)}
    <text x=${X(0.5)} y=${top - 12} text-anchor="middle" font-size="11" fill="#c0392b">metade F</text>
    ${fine.list.map((g, i) => { const y = top + i * row + row / 2;
      return html`<g><text x=${x0 - 10} y=${y + 4} text-anchor="end" font-size="11.5" fill="#2c2c2a">${g.areas.slice(0, 2).map(([a]) => AREA[a] || a).join(" + ")}${g.areas.length > 2 ? " +" : ""}</text>
        <line x1=${X(g.ci[0])} x2=${X(g.ci[1])} y1=${y} y2=${y} stroke="#2c2c2a" stroke-width="1.6"/>
        <circle cx=${X(g.share_F)} cy=${y} r=${3 + Math.sqrt(g.size) / 4} fill=${F_COLOR} fill-opacity="0.85"/>
        <text x=${W - 4} y=${y + 4} text-anchor="end" font-size="11" fill="#6b6860">${num(g.size)} CVs</text></g>`; })}
  </svg>`;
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
      <${Card} title="O mapa dos CVs" aside=${html`<div class="row gap">
          <${Seg} options=${[["en", "EN"], ["pt", "PT"]]} value=${lang} onChange=${setLang}/>
          <${Seg} options=${[["group", "grupos"], ["gender", "gênero"]]} value=${by} onChange=${setBy}/></div>`}>
        <${Agreement} L=${L}/>
        <${Map} L=${L} by=${by}/>
        <p class="muted small">Cada ponto é um CV (projeção t-SNE); passe o mouse para ver qual. ${by === "gender"
          ? "Em todos os grupos M e F se misturam por igual." : "Os grupos são as 8 áreas; o algoritmo não sabia nem quantas eram."}</p>
      <//>
      <${Card} title="Os grupos"><${GroupCards} L=${L}/><//>
      <${Card} title="E o gênero?">
        <div class="two gender-row">
          <div><h4>Por que cada grupo tem metade F</h4><${Twins} L=${L}/></div>
          <div><h4>Grupos mais finos: % F</h4><${Forest} fine=${L.fine}/>
            <p class="muted small">${L.fine.groups} grupos, separando ${pct(L.fine.pairs_split)} dos pares. Nenhum se afasta de 50% (menor p = ${L.fine.min_p.toFixed(2).replace(".", ",")}).</p></div>
        </div>
      <//>`}`;
}
