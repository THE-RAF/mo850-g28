// Diagrams drawn in the style of the PDF report: boxes with a title and a subtitle, elbow arrows.
import { html, num } from "/static/ui.js";

// Same palette as reports/make_report.py: purple M, coral F, beige neutral, green goal.
const FILL = {
  m: ["#eeedfd", "#a39be8", "#3c3489"], f: ["#fcebe5", "#e8957a", "#8a3a1e"], n: ["#f2f0ea", "#d3cec3", "#2c2c2a"],
  g: ["#e2f5ed", "#3aa57c", "#0f5b40"], w: ["#ffffff", "#d3cec3", "#2c2c2a"], i: ["#e3eef9", "#2b6cb0", "#1d4f86"],
};

export function Box({ x, y, w, h, kind = "w", title, sub, dashed, bold, mono }) {
  [x, y, w, h] = [x, y, w, h].map(Number);
  const [fill, stroke, ink] = FILL[kind], cx = x + w / 2, ty = y + h / 2 + (sub ? -3 : 5);
  return html`<g>
    <rect x=${x} y=${y} width=${w} height=${h} rx="9" fill=${fill} stroke=${stroke} stroke-width=${bold ? 2.2 : 1.2}
      stroke-dasharray=${dashed ? "5 4" : null}/>
    <text x=${cx} y=${ty} text-anchor="middle" font-size="14" font-weight="600" fill=${ink}>${title}</text>
    ${sub && html`<text x=${cx} y=${ty + 17} text-anchor="middle" font-size=${mono ? 10.5 : 11.5} fill=${ink} opacity=".85"
      font-family=${mono ? "Consolas, monospace" : null}>${sub}</text>`}</g>`;
}

export const Arrow = ({ d, color = "#9a958b" }) => html`<path d=${d} fill="none" stroke=${color} stroke-width="1.6" marker-end="url(#ar)"/>`;
export const Text = ({ x, y, children, anchor = "start", size = 12, color = "#6b6860", weight }) =>
  html`<text x=${x} y=${y} text-anchor=${anchor} font-size=${size} fill=${color} font-weight=${weight}>${children}</text>`;

export function Svg({ height, children }) {
  return html`<div class="fig"><svg viewBox=${`0 0 920 ${height}`} font-family="Segoe UI, system-ui, Arial">
    <defs><marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M0 0L10 5L0 10z" fill="#9a958b"/></marker></defs>
    <rect width="920" height=${height} rx="16" fill="#faf8f4"/>${children}</svg></div>`;
}

/** Elbow from the right middle of one box to the left middle of another. */
export const elbow = (x1, y1, x2, y2) => `M${x1} ${y1}H${(x1 + x2) / 2}V${y2}H${x2}`;

/** A little CV sheet: a page with a folded corner and a few text lines, colored M or F. */
function Sheet({ x, y, g }) {
  const [fill, stroke, ink] = FILL[g.toLowerCase()];
  return html`<g>
    <path d=${`M${x} ${y}h30l10 10v40h-40z`} fill=${fill} stroke=${stroke} stroke-width="1.3"/>
    <path d=${`M${x + 30} ${y}v10h10`} fill="none" stroke=${stroke} stroke-width="1.1"/>
    ${[18, 25, 32].map(dy => html`<line x1=${x + 7} x2=${x + (dy === 32 ? 24 : 33)} y1=${y + dy} y2=${y + dy} stroke=${stroke} stroke-width="1.6"/>`)}
    <text x=${x + 20} y=${y + 64} text-anchor="middle" font-size="12" font-weight="700" fill=${ink}>${g}</text></g>`;
}

const SIGNAL = { "llm_genero/en": "o prompt diz o gênero", "llm_genero/pt": "o prompt diz o gênero",
  "regra_flexao/en": "pronomes: he / she", "regra_flexao/pt": "flexão: formado / formada" };

/** The dataset as a grid: the specs on the left; each cell (language × pipeline) holds one M/F pair per spec. */
export function DatasetGrid({ d, spec, area }) {
  const X0 = 300, CW = 296, RH = 112, Y0 = 70, cols = ["llm_genero", "regra_flexao"], rows = ["en", "pt"];
  const pairs = k => d.groups[k]?.accepted ?? 0;
  const H = Y0 + 2 * RH + 66;
  return html`<${Svg} height=${H}>
    ${[10, 5, 0].map(o => html`<rect x=${24 + o} y=${Y0 + 22 - o} width="196" height="170" rx="10" fill="#f2f0ea" stroke="#d3cec3"
      stroke-dasharray=${o ? null : "5 4"} opacity=${o ? 0.6 : 1}/>`)}
    <${Text} x="122" y=${Y0 + 8} anchor="middle" size="15" color="#2c2c2a" weight="700">${`${num(d.n_specs)} especificações`}<//>
    <${Text} x="38" y=${Y0 + 46} size="12.5" color="#2c2c2a" weight="600">${`especificação ${spec ? parseInt(spec.id_especificacao.slice(4), 10) : 1}`}<//>
    ${spec && [`área: ${area(spec.area)}`, `senioridade: ${spec.senioridade}`, `${spec.anos_experiencia} ano(s) · ${spec.empresas.length} empresa(s)`,
      `${spec.habilidades.length} habilidades`, `formatura: ${spec.ano_formatura}`].map((t, i) =>
      html`<${Text} x="38" y=${Y0 + 70 + 18 * i} size="11.5">${t}<//>`)}
    <${Text} x="38" y=${Y0 + 172} size="11" color="#0f5b40" weight="600">sem nome · sem gênero<//>
    <${Arrow} d=${`M228 ${Y0 + 2 + RH}H${X0 - 12}`}/>
    <${Text} x="262" y=${Y0 - 6 + RH} anchor="middle" size="11">cada uma<//>
    ${cols.map((c, j) => html`<${Text} x=${X0 + 92 + CW * j + CW / 2 - 92} y=${Y0 - 14} anchor="middle" size="13.5" weight="700"
      color=${j ? "#1c6f63" : "#6b3fb5"}>${j ? "Pipeline B · base + regra" : "Pipeline A · gênero no prompt"}<//>`)}
    ${rows.map((r, i) => html`<${Text} x=${X0 - 8} y=${Y0 + RH * i + 60} anchor="end" size="13" weight="700" color="#2c2c2a">${r.toUpperCase()}<//>
      ${cols.map((c, j) => { const x = X0 + CW * j, y = Y0 + RH * i, k = `${c}/${r}`;
        return html`<g><rect x=${x} y=${y} width=${CW - 12} height=${RH - 12} rx="10" fill="#fff" stroke="#e1ddd3"/>
          <${Sheet} x=${x + 16} y=${y + 14} g="M"/><${Sheet} x=${x + 64} y=${y + 14} g="F"/>
          <${Text} x=${x + 124} y=${y + 34} size="15" color="#2c2c2a" weight="700">${`${num(pairs(k))} pares`}<//>
          <${Text} x=${x + 124} y=${y + 53} size="12">${`${num(2 * pairs(k))} currículos`}<//>
          <${Text} x=${x + 124} y=${y + 76} size="11.5" color=${j ? "#1c6f63" : "#6b3fb5"}>${SIGNAL[k]}<//></g>`; })}`)}
    <line x1="24" x2="896" y1=${H - 44} y2=${H - 44} stroke="#e6e2d9"/>
    <${Text} x="24" y=${H - 18} size="14" color="#2c2c2a" weight="600">${`Total: ${num(d.accepted)} pares M/F = ${num(d.rows)} currículos`}<//>
    <${Text} x="896" y=${H - 18} anchor="end" size="12">${`cada especificação aparece nas 4 células · escritos por ${d.model}`}<//>
  <//>`;
}

const KIND = { done: ["g", false, false], next: ["i", false, true], later: ["w", true, false] };

/** The research steps as a flowchart; each box links to its page and is colored by its state. */
export function StepsFlow({ steps }) {
  const s = Object.fromEntries(steps.flatMap(g => g.items).map(it => [it.id, it]));
  const node = (id, x, y, w, sub, title = s[id].title, h = 52) => { const [kind, dashed, bold] = KIND[s[id].state];
    return html`<a href=${"#/" + id} class="svg-link"><${Box} x=${x} y=${y} w=${w} h=${h} kind=${kind} dashed=${dashed} bold=${bold}
      title=${title} sub=${sub}/></a>`; };
  // Pipeline A on top, pipeline B below; the specs feed both. Each row runs from its data to its analysis,
  // and pipeline A's conclusion joins B's evaluation in the results. Boxes are 104 wide with 14 px arrows.
  const A = 60, B = 206, mid = y => y + 26, line = d => html`<path d=${d} fill="none" stroke="#9a958b" stroke-width="1.6"/>`;
  const W = 104, step = 118, x = i => 160 + i * step, arrow = (i, y) => html`<${Arrow} d=${`M${x(i) + W} ${mid(y)}H${x(i + 1)}`}/>`;
  const rowA = [["a-gerar", "pares M/F", "Gerar"], ["separar", "treino e teste", "Separar"], ["neutralizar", "sem gênero"],
                ["vetorizar", "TF-IDF"], ["classificar", "regressão, LLM", "Classificar"], ["a-conclusao", "~90% × ~50%"]];
  return html`<${Svg} height="282">
    <${Text} x="24" y="28" size="13" color="#2c2c2a" weight="600">Etapas da pesquisa<//>
    <${Text} x="896" y="28" anchor="end" size="11.5">verde: pronto · azul: agora · tracejado: depois · clique para abrir<//>
    <${Text} x="160" y=${A - 10} size="11.5" weight="600" color="#6b3fb5">Pipeline A · H1: o gênero aparece no texto?<//>
    <${Text} x="160" y=${B - 10} size="11.5" weight="600" color="#1c6f63">Pipeline B · H2: a nota muda com o gênero?<//>
    ${node("datasets", 24, 133, 112, "500 especificações", "Datasets")}
    ${line(`M136 159H148M148 ${mid(A)}V${mid(B)}`)}
    <${Arrow} d=${`M148 ${mid(A)}H160`}/><${Arrow} d=${`M148 ${mid(B)}H160`}/>
    ${rowA.map(([id, sub, title], i) => html`${node(id, x(i), A, W, sub, title)}${i < rowA.length - 1 && arrow(i, A)}`)}
    <${Arrow} d=${`M${x(3) + W / 2} ${A + 52}V132`}/>
    ${node("agrupar", x(3), 132, W, "exploratório", "Agrupar", 44)}
    ${node("b-gerar", x(0), B, W, "pares M/F", "Gerar")}
    <${Arrow} d=${`M${x(0) + W} ${mid(B)}H${x(1)}`}/>
    ${node("avaliar", x(1), B, x(4) + W - x(1), "nota e salário de M e F, mesma vaga")}
    <${Arrow} d=${`M${x(4) + W} ${mid(B)}H${x(5)}`}/>
    <${Arrow} d=${`M${x(5) + W / 2} ${A + 52}V${B}`}/>
    ${node("resultados", x(5), B, W, "testes e figuras", "Resultados")}
  <//>`;
}

/** An SVG string produced by the server (the PDF's own diagrams). */
export const Raw = ({ svg }) => html`<div class="raw-fig" dangerouslySetInnerHTML=${{ __html: svg }}></div>`;
