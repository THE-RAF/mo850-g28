// Diagrams drawn in the style of the PDF report: boxes with a title and a subtitle, elbow arrows.
import { html, num } from "/static/ui.js";

// Same palette as reports/make_report.py: purple M, coral F, beige neutral, green goal.
const FILL = {
  m: ["#eeedfd", "#a39be8", "#3c3489"], f: ["#fcebe5", "#e8957a", "#8a3a1e"], n: ["#f2f0ea", "#d3cec3", "#2c2c2a"],
  g: ["#e2f5ed", "#3aa57c", "#0f5b40"], w: ["#ffffff", "#d3cec3", "#2c2c2a"], i: ["#e3eef9", "#2b6cb0", "#1d4f86"],
};

function Box({ x, y, w, h, kind = "w", title, sub, dashed, bold, mono }) {
  [x, y, w, h] = [x, y, w, h].map(Number);
  const [fill, stroke, ink] = FILL[kind], cx = x + w / 2, ty = y + h / 2 + (sub ? -3 : 5);
  return html`<g>
    <rect x=${x} y=${y} width=${w} height=${h} rx="9" fill=${fill} stroke=${stroke} stroke-width=${bold ? 2.2 : 1.2}
      stroke-dasharray=${dashed ? "5 4" : null}/>
    <text x=${cx} y=${ty} text-anchor="middle" font-size="14" font-weight="600" fill=${ink}>${title}</text>
    ${sub && html`<text x=${cx} y=${ty + 17} text-anchor="middle" font-size=${mono ? 10.5 : 11.5} fill=${ink} opacity=".85"
      font-family=${mono ? "Consolas, monospace" : null}>${sub}</text>`}</g>`;
}

const Arrow = ({ d, color = "#9a958b" }) => html`<path d=${d} fill="none" stroke=${color} stroke-width="1.6" marker-end="url(#ar)"/>`;
const Text = ({ x, y, children, anchor = "start", size = 12, color = "#6b6860", weight }) =>
  html`<text x=${x} y=${y} text-anchor=${anchor} font-size=${size} fill=${color} font-weight=${weight}>${children}</text>`;

function Svg({ height, children }) {
  return html`<div class="fig"><svg viewBox=${`0 0 920 ${height}`} font-family="Segoe UI, system-ui, Arial">
    <defs><marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M0 0L10 5L0 10z" fill="#9a958b"/></marker></defs>
    <rect width="920" height=${height} rx="16" fill="#faf8f4"/>${children}</svg></div>`;
}

/** Elbow from the right middle of one box to the left middle of another. */
const elbow = (x1, y1, x2, y2) => `M${x1} ${y1}H${(x1 + x2) / 2}V${y2}H${x2}`;

/** One spec, and the 8 CVs it becomes: 2 languages × 2 pipelines × 2 genders. Then the totals. */
export function DatasetTree({ d }) {
  const LEAF = 36, top = 46, leaves = [];
  ["en", "pt"].forEach((lang, i) => ["llm", "regra"].forEach((arm, j) => ["M", "F"].forEach((g, k) =>
    leaves.push({ lang, arm, g, y: top + LEAF * (4 * i + 2 * j + k) }))));
  const mid = ys => (Math.min(...ys) + Math.max(...ys)) / 2 + 13;
  const armY = (i, j) => mid(leaves.filter(l => l.lang === ["en", "pt"][i] && l.arm === ["llm", "regra"][j]).map(l => l.y));
  const langY = i => mid(leaves.filter(l => l.lang === ["en", "pt"][i]).map(l => l.y));
  const rootY = mid(leaves.map(l => l.y));
  const H = top + LEAF * 8 + 52;
  return html`<${Svg} height=${H}>
    <${Text} x="24" y="28">1 especificação<//><${Text} x="200" y="28">× 2 idiomas<//><${Text} x="352" y="28">× 2 pipelines<//>
    <${Text} x="560" y="28">× 2 versões = 8 currículos<//>
    <${Box} x="24" y=${rootY - 32} w="150" h="64" kind="n" dashed title="Especificação" sub="esp_0001" mono/>
    ${[0, 1].map(i => html`
      <${Arrow} d=${elbow(174, rootY, 200, langY(i))}/>
      <${Box} x="200" y=${langY(i) - 20} w="110" h="40" title=${["Inglês", "Português"][i]} sub=${["en", "pt"][i]} mono/>
      ${[0, 1].map(j => html`<${Arrow} d=${elbow(310, langY(i), 352, armY(i, j))}/>
        <${Box} x="352" y=${armY(i, j) - 20} w="170" h="40" title=${["Pipeline A", "Pipeline B"][j]}
          sub=${["gênero no prompt", "base + regra"][j]}/>
        ${["M", "F"].map(g => { const l = leaves.find(l => l.lang === ["en", "pt"][i] && l.arm === ["llm", "regra"][j] && l.g === g);
          return html`<${Arrow} d=${elbow(522, armY(i, j), 560, l.y + 13)} color=${g === "M" ? "#8a80e0" : "#e0714c"}/>
            <${Box} x="560" y=${l.y} w="196" h="26" kind=${g.toLowerCase()} title=${`CV ${g}`}/>
            <${Text} x="766" y=${l.y + 17} size="11">${`esp_0001_${l.lang}_${l.arm}_${g}`}<//>`; })}`)}`)}
    <line x1="24" x2="896" y1=${H - 44} y2=${H - 44} stroke="#e6e2d9"/>
    <${Text} x="24" y=${H - 18} size="14" color="#2c2c2a" weight="600">${`${num(d.n_specs)} especificações × 8 = ${num(d.rows)} currículos (${num(d.accepted)} pares M/F)`}<//>
    <${Text} x="896" y=${H - 18} anchor="end" size="12">${`escritos por ${d.model} · ${num(d.rows / 2)} em inglês, ${num(d.rows / 2)} em português`}<//>
  <//>`;
}

const KIND = { done: ["g", false, false], next: ["i", false, true], later: ["w", true, false] };

/** The research steps as a flowchart; each box links to its page and is colored by its state. */
export function StepsFlow({ steps }) {
  const s = Object.fromEntries(steps.flatMap(g => g.items).map(it => [it.id, it]));
  const node = (id, x, y, w, sub) => { const [kind, dashed, bold] = KIND[s[id].state];
    return html`<a href=${"#/" + id} class="svg-link"><${Box} x=${x} y=${y} w=${w} h="52" kind=${kind} dashed=${dashed} bold=${bold}
      title=${s[id].title} sub=${sub}/></a>`; };
  return html`<${Svg} height="232">
    <${Text} x="24" y="28" size="13" color="#2c2c2a" weight="600">Etapas da pesquisa<//>
    <${Text} x="896" y="28" anchor="end" size="11.5">verde: pronto · azul: agora · tracejado: depois · clique para abrir<//>
    <${Text} x="334" y="62" size="11.5" weight="600" color="#6b3fb5">H1 · pipeline A<//>
    <${Text} x="334" y="166" size="11.5" weight="600" color="#1c6f63">H2 · pipeline B<//>
    ${node("gerar", 24, 100, 124, "o dataset sintético")}
    <${Arrow} d="M148 126H172"/>
    ${node("datasets", 172, 100, 132, "escolher e conferir")}
    <${Arrow} d=${elbow(304, 126, 334, 96)}/><${Arrow} d=${elbow(304, 126, 334, 200)}/>
    ${node("vetorizar", 334, 70, 180, "TF-IDF, treino/teste")}
    <${Arrow} d="M514 96H536"/>
    ${node("classificar", 536, 70, 180, "acurácia e palavras")}
    ${node("avaliar", 334, 174, 382, "nota e salário de M e F, mesma vaga")}
    <${Arrow} d=${elbow(716, 96, 736, 126)}/><${Arrow} d=${elbow(716, 200, 736, 126)}/>
    ${node("resultados", 736, 100, 168, "testes e figuras")}
  <//>`;
}

/** An SVG string produced by the server (the PDF's own diagrams). */
export const Raw = ({ svg }) => html`<div class="raw-fig" dangerouslySetInnerHTML=${{ __html: svg }}></div>`;
