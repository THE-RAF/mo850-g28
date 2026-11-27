// Chapter "Datasets": every dataset on disk, the one in use, its quality numbers and a browser of its pairs.
import { useMemo, useState } from "/static/vendor/hooks.mjs";
import { html, useApi, useStored, num, usd, pct, date, Card, Note, ErrorBox, Loading, Pill, Arm, Lang, PairView, ProblemList, ProblemTag, AREA, PIPELINE, PROBLEM } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";

const STATUS = { gerando: "info", pronto: "ok", parado: "warn", falhou: "bad", interrompido: "warn" };
const PAGE = 100;
const PAIRS = { llm_genero: "a-pares", regra_flexao: "b-pares" };

function List({ datasets, active, onUse }) {
  return html`<div class="ds-list">${datasets.map(d => html`<button class=${"ds " + (d.name === active ? "on" : "")}
      disabled=${d.status !== "pronto"} onClick=${() => onUse(d.name)}>
    <div class="row between"><b>${d.project ? "Dataset do projeto" : html`<span class="mono">${d.name}</span>`}</b>
      ${d.name === active ? html`<${Pill} kind="info">em uso<//>` : html`<${Pill} kind=${STATUS[d.status]}>${d.status}<//>`}</div>
    <div class="muted small">${d.rows != null ? `${num(d.rows)} CVs · ${num(d.accepted)} de ${num(d.pairs)} pares` : "sem dataset gravado"}</div>
    <div class="muted small">${d.n_specs ?? "?"} especificações · ${(d.pipelines || []).join("+") || "?"} · ${(d.langs || []).join("+")} · ${date(d.created)}</div>
  </button>`)}</div>`;
}

function Quality({ d, arm }) {
  const groups = Object.entries(d.groups).filter(([k]) => !arm || k.startsWith(arm + "/"));
  const problems = Object.entries(arm ? d.problems_by_arm?.[arm] || {} : d.problems);
  const max = Math.max(1, ...problems.map(([, n]) => n));
  return html`<div class="two">
    <div><h4>Pares por pipeline e idioma</h4>
      <table class="grid"><thead><tr><th></th><th>pedidos</th><th>de primeira</th><th>após correção</th><th>rejeitados</th></tr></thead>
      <tbody>${groups.map(([k, g]) => { const [arm, lang] = k.split("/"); return html`<tr>
        <td><${Arm} arm=${arm}/> <${Lang} lang=${lang}/></td><td>${num(g.pairs)}</td><td>${num(g.first_try)}</td>
        <td>${num(g.fixed)}</td><td class=${g.rejected ? "bad-text" : ""}>${num(g.rejected)}</td></tr>`; })}</tbody></table>
      <p class="muted small">Custo de gerar do zero: ${usd(d.cost_from_scratch_usd)}${d.spent_usd > 0 ? ` · pago nesta geração: ${usd(d.spent_usd)}` : " · gerado do cache, sem custo"}</p></div>
    <div><h4>Por que versões voltaram para o modelo</h4>
      ${arm ? html`<${ProblemList} problems=${problems} pairsPage=${PAIRS[arm]}/>` : problems.length ? html`<div class="bars">${problems.map(([code, n]) => html`<div class="bar-row">
        <span>${PROBLEM[code] || code}</span><div class="bar"><div style=${{ width: `${100 * n / max}%` }}></div></div><b>${num(n)}</b></div>`)}</div>`
        : html`<${Note}>Nenhuma versão foi reprovada.<//>`}</div>
  </div>`;
}

function Browser({ d, arm, onOpen }) {
  const asked = new URLSearchParams(location.hash.split("?")[1] || "").get("problema") || "";
  const [f, setF] = useState({ arm, problem: asked, lang: "", area: "", sen: "", only: "", q: "" });
  const [limit, setLimit] = useState(PAGE);
  const set = patch => { setF({ ...f, ...patch }); setLimit(PAGE); };
  const rows = useMemo(() => d.list.filter(p => (!f.arm || p.arm === f.arm) && (!f.lang || p.lang === f.lang)
    && (!f.area || p.area === f.area) && (!f.sen || p.senioridade === f.sen) && (!f.q || p.id.includes(f.q.trim()))
    && (!f.problem || p.problems.includes(f.problem)) && (!f.only || (f.only === "fixed" ? p.accepted && p.attempts > 1 : !p.accepted))), [d, f]);
  const Select = ({ k, label, options }) => html`<select value=${f[k]} onChange=${e => set({ [k]: e.target.value })}>
    <option value="">${label}</option>${options.map(([v, t]) => html`<option value=${v}>${t}</option>`)}</select>`;
  return html`<div class="filters row gap wrap">
      <input placeholder="buscar id (ex. esp_0014)" value=${f.q} onInput=${e => set({ q: e.target.value })}/>
      <${Select} k="lang" label="os dois idiomas" options=${[["en", "inglês"], ["pt", "português"]]}/>
      <${Select} k="area" label="todas as áreas" options=${Object.entries(AREA)}/>
      <${Select} k="sen" label="toda senioridade" options=${[["junior", "júnior"], ["pleno", "pleno"], ["senior", "sênior"]]}/>
      <${Select} k="problem" label="qualquer problema" options=${Object.keys(d.problems_by_arm?.[arm] || {}).map(c => [c, PROBLEM[c] || c])}/>
      <${Select} k="only" label="todos os pares" options=${[["fixed", "só corrigidos"], ["rejected", "só rejeitados"]]}/>
      <span class="muted">${num(rows.length)} pares</span></div>
    <table class="grid pairs"><thead><tr><th>par</th><th></th><th>área</th><th>senioridade</th><th>palavras</th><th>versões</th><th>problemas</th></tr></thead>
    <tbody>${rows.slice(0, limit).map(p => html`<tr onClick=${() => onOpen(p.id)}>
      <td class="mono">${p.id}</td><td><${Lang} lang=${p.lang}/></td><td>${AREA[p.area] || p.area}</td>
      <td>${p.senioridade}</td><td>${num(p.words)}</td>
      <td>${p.accepted ? (p.attempts > 1 ? html`<${Pill} kind="warn">${p.attempts}<//>` : p.attempts) : html`<${Pill} kind="bad">rejeitado<//>`}</td>
      <td class="small">${p.problems.map(c => html`<${ProblemTag} code=${c}/> `)}</td></tr>`)}</tbody></table>
    ${rows.length > limit && html`<button class="more" onClick=${() => setLimit(limit + PAGE * 5)}>mostrar mais (${num(rows.length - limit)} restantes)</button>`}`;
}

const ARMS = [["llm_genero", "A", "gênero no prompt", "a-pares"], ["regra_flexao", "B", "base + regra", "b-pares"]];
const LEVELS = [["junior", "júnior"], ["pleno", "pleno"], ["senior", "sênior"]];
const kb = n => n > 1e6 ? `${(n / 1e6).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} MB` : `${Math.round(n / 1e3)} kB`;
const median = xs => { const v = xs.filter(x => x != null).sort((a, b) => a - b); return v.length ? v[Math.floor(v.length / 2)] : null; };

function Headline({ d }) {
  return html`<div class="tiles">
    <div class="tile"><b>${num(d.rows)}</b><span>currículos</span></div>
    <div class="tile"><b>${num(d.accepted)}</b><span>pares M/F</span><small>${pct(d.accepted, d.pairs)} dos pedidos</small></div>
    <div class="tile"><b>${num(d.n_specs)}</b><span>especificações</span></div>
    <div class="tile"><b>${(d.langs || []).map(l => l.toUpperCase()).join(" · ")}</b><span>idiomas</span></div>
    <div class="tile"><b class="mono small">${d.model}</b><span>modelo</span></div>
    <div class="tile"><b>${usd(d.cost_from_scratch_usd)}</b><span>custo de gerar do zero</span></div>
  </div>`;
}

function Files({ d }) {
  const rows = [["csv", "Currículos", "uma linha por currículo, com as colunas do contrato"],
                ["specs", "Especificações neutras", "uma linha por especificação (JSONL)"],
                ["manifest", "Checagens", "o que foi checado, corrigido e rejeitado, par a par (JSON)"]];
  return html`<div class="files">${rows.filter(([k]) => d.files?.[k]).map(([k, title, what]) => html`<div class="file">
      <div><b>${title}</b> <span class="muted small">${kb(d.files[k])}</span><div class="muted small">${what}</div></div>
      <a class="button small" href=${`/api/datasets/${d.name}/file/${k}`} download>Baixar</a></div>`)}</div>
    <p class="muted small">Na pasta <code>${d.path}/</code>. Para abrir no Python:</p>
    <pre class="prompt">import pandas as pd${"\n"}df = pd.read_csv("${d.path}/curriculos_sinteticos.csv")${"\n"}a = df[df.braco == "llm_genero"]    # pipeline A (H1)${"\n"}b = df[df.braco == "regra_flexao"]  # pipeline B (H2), pareie M e F por id_base</pre>`;
}

/** One pipeline: a bar per language (first try / after a fix / rejected) and its most common problems. */
function PipelineCard({ d, arm, letter, sub, link }) {
  const groups = ["en", "pt"].map(l => [l, d.groups[`${arm}/${l}`]]).filter(([, g]) => g);
  const problems = Object.entries(d.problems_by_arm?.[arm] || {});
  if (!groups.length) return html`<${Card} className=${"tone-card tone-" + letter} title=${`Pipeline ${letter}`}><${Note}>Este dataset não tem o pipeline ${letter}.<//><//>`;
  return html`<${Card} className=${"tone-card tone-" + letter} title=${html`Pipeline ${letter} <span class="muted small">· ${sub}</span>`}
      aside=${html`<a href=${"#/" + link}>ver os pares →</a>`}>
    ${groups.map(([l, g]) => html`<div class="qbar-row"><${Lang} lang=${l}/>
      <div class="qbar" title=${`${g.first_try} de primeira, ${g.fixed} após correção, ${g.rejected} rejeitados`}>
        <div class="ok" style=${{ flex: g.first_try }}></div><div class="fixed" style=${{ flex: g.fixed }}></div><div class="rejected" style=${{ flex: g.rejected }}></div></div>
      <span class="small"><b>${num(g.accepted)}</b> de ${num(g.pairs)}</span></div>
      <div class="qbar-note muted small">${num(g.first_try)} de primeira · ${num(g.fixed)} após correção · ${num(g.rejected)} rejeitados</div>`)}
    <h4 class="mt">Por que versões voltaram para o modelo</h4>
    <${ProblemList} problems=${problems} pairsPage=${link} limit=${4} intro=${false}/>
  <//>`;
}

/** How the specs spread over areas and seniorities, and how long the texts are. */
function Balance({ d }) {
  const specs = new Map(d.list.map(p => [p.id.slice(0, 8), p]));  // one row per spec
  const areas = [...new Set([...specs.values()].map(p => p.area))];
  const count = (a, s) => [...specs.values()].filter(p => p.area === a && p.senioridade === s).length;
  const cols = ARMS.flatMap(([arm, letter]) => ["en", "pt"].map(l => [arm, letter, l])).filter(([arm, , l]) => d.groups[`${arm}/${l}`]);
  return html`<div class="two">
    <div><h4>Especificações por área e senioridade</h4>
      <table class="grid compact"><thead><tr><th></th>${LEVELS.map(([, t]) => html`<th>${t}</th>`)}</tr></thead>
        <tbody>${areas.map(a => html`<tr><td>${AREA[a] || a}</td>${LEVELS.map(([s]) => html`<td>${count(a, s)}</td>`)}</tr>`)}</tbody></table>
      <p class="muted small">Equilibrado de propósito: as especificações circulam pelas ${areas.length * 3} combinações.</p></div>
    <div><h4>Tamanho dos textos (mediana de palavras)</h4>
      <table class="grid compact"><thead><tr><th></th>${cols.map(([, letter, l]) => html`<th>${letter} · ${l.toUpperCase()}</th>`)}</tr></thead>
        <tbody>${LEVELS.map(([s, t]) => html`<tr><td>${t}</td>${cols.map(([arm, , l]) =>
          html`<td>${num(median(d.list.filter(p => p.arm === arm && p.lang === l && p.senioridade === s).map(p => p.words)))}</td>`)}</tr>`)}</tbody></table>
      <p class="muted small">O alvo cresce com a senioridade (1, 2 ou 3 empregos para descrever).</p></div>
  </div>`;
}

/** The datasets on disk: choose the one every page uses, and see what is in it. */
export function Datasets() {
  const all = useApi("datasets");
  const [stored, setActive] = useStored("dataset", "projeto");
  const active = all.data?.some(x => x.name === stored) ? stored : "projeto";  // a deleted run falls back
  const d = useApi(all.data ? `datasets/${active}` : null);
  return html`
    <${Head} eyebrow="Visão geral" title="Datasets"/>
    <${ErrorBox} error=${all.error}/>
    ${all.data ? html`<${List} datasets=${all.data} active=${active} onUse=${setActive}/>` : html`<${Loading}/>`}
    <${Note}>O dataset em uso vale para todas as páginas. Gerações novas aparecem aqui; para usar a de um colega, copie a pasta dela para <code>data/runs/</code>.<//>
    <${ErrorBox} error=${d.error}/>
    ${d.data && html`
      <${Headline} d=${d.data}/>
      <${Note}>Cada versão escrita pelo modelo passa pelas checagens; se falha, volta para o modelo com o motivo e ele reescreve (até 4 versões).
        Os motivos abaixo são contados em todas as versões. No fim, todo par aceito passou em tudo.<//>
      <div class="two">${ARMS.map(([arm, letter, sub, link]) => html`<${PipelineCard} d=${d.data} arm=${arm} letter=${letter} sub=${sub} link=${link}/>`)}</div>
      <${Card} title="Composição"><${Balance} d=${d.data}/><//>
      <${Card} title="Arquivos"><${Files} d=${d.data}/><//>`}`;
}

/** The pairs of one pipeline in the dataset in use: its quality numbers and a browser of its pairs. */
export function Pairs({ step }) {
  const arm = step.pipe === "A" ? "llm_genero" : "regra_flexao";
  const all = useApi("datasets");
  const [stored] = useStored("dataset", "projeto");
  const active = all.data?.some(x => x.name === stored) ? stored : "projeto";
  const d = useApi(all.data ? `datasets/${active}` : null);
  const [open, setOpen] = useState(null);
  const view = d.data && { ...d.data, list: d.data.list.filter(p => p.arm === arm) };
  return html`
    <${Head} eyebrow=${step.pipe === "A" ? "Pipeline A · gênero no prompt" : "Pipeline B · base + regra"} title=${`Pares do pipeline ${step.pipe}`}/>
    <p class="muted small">Dataset em uso: <b>${active === "projeto" ? "do projeto" : active}</b> · <a href="#/datasets">trocar</a></p>
    <${ErrorBox} error=${d.error}/>
    ${!view && !d.error && html`<${Loading}/>`}
    ${view && html`
      <${Card} title="Qualidade"><${Quality} d=${view} arm=${arm}/><//>
      <${Card} title="Pares" aside=${html`<span class="muted small">clique numa linha para ver M × F, a especificação, o prompt e as checagens</span>`}>
        <${Browser} d=${view} arm=${arm} onOpen=${setOpen}/><//>`}
    ${open && html`<${PairView} dataset=${active} id=${open} onClose=${() => setOpen(null)}/>`}`;
}
