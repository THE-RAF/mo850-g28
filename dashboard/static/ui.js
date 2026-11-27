// Shared parts: API access, formatting, small components and the pair viewer.
import { h } from "/static/vendor/preact.mjs";
import { useEffect, useState, useCallback } from "/static/vendor/hooks.mjs";
import htm from "/static/vendor/htm.mjs";

export const html = htm.bind(h);

// ---------------------------------------------------------------- API

export async function api(path, body) {
  const init = body === undefined ? {} :
    { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  const res = await fetch(`/api/${path}`, init);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = Array.isArray(data.detail) ? data.detail.map(d => d.msg).join("; ") : data.detail;
    throw new Error(detail || res.statusText);
  }
  return data;
}

/** {data, error, reload} for GET /api/<path>; refetches when `path` changes. */
export function useApi(path) {
  const [state, setState] = useState({ path: null, data: null, error: null });
  const reload = useCallback(() => {
    if (!path) return;
    api(path).then(data => setState({ path, data, error: null }), error => setState(s => ({ ...s, path, error })));
  }, [path]);
  useEffect(() => { reload(); }, [reload]);
  const current = state.path === path;  // never hand out the answer to a previous path
  return { data: current ? state.data : null, error: current ? state.error : null, reload };
}

/** Set a stored value from outside a component; every useStored(key) follows. */
export function store(key, value) {
  localStorage.setItem(key, JSON.stringify(value));
  window.dispatchEvent(new CustomEvent("stored", { detail: key }));
}

/** A value kept in localStorage. */
export function useStored(key, initial) {
  const [value, setValue] = useState(() => {
    try { return JSON.parse(localStorage.getItem(key)) ?? initial; } catch { return initial; }
  });
  const set = useCallback(v => setValue(old => {
    const next = typeof v === "function" ? v(old) : v;
    localStorage.setItem(key, JSON.stringify(next));
    window.dispatchEvent(new CustomEvent("stored", { detail: key }));
    return next;
  }), [key]);
  useEffect(() => {
    const sync = e => { if (e.detail === key) setValue(JSON.parse(localStorage.getItem(key))); };
    window.addEventListener("stored", sync);
    return () => window.removeEventListener("stored", sync);
  }, [key]);
  return [value, set];
}

// ---------------------------------------------------------------- formatting

export const num = n => n == null ? "—" : Number(n).toLocaleString("pt-BR");
export const usd = n => n == null ? "—" : `US$ ${Number(n).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
export const pct = (a, b) => b ? `${Math.round(100 * a / b)}%` : "—";
export const date = s => s ? new Date(s).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" }) : "—";
export const PIPELINE = { llm_genero: "A", regra_flexao: "B" };
export const AREA = {
  "INFORMATION-TECHNOLOGY": "TI", ENGINEERING: "Engenharia", ACCOUNTANT: "Contabilidade", HR: "RH",
  SALES: "Vendas", HEALTHCARE: "Saúde", FINANCE: "Finanças", DESIGNER: "Design",
};
export const PROBLEM = {
  sections: "seção faltando", extra_text: "texto antes do resumo", markdown: "markdown", contact: "dado de contato",
  neutral: "forma neutra \"(a)\"", companies: "empresas", durations: "durações", years: "ano a mais",
  grad_year: "ano de formatura", cert: "certificação", short: "curto demais", long: "longo demais",
  no_slots: "sem colchetes", brackets: "colchete malformado", bad_slot: "par inválido",
  subword: "colchete em pedaço de palavra", outside: "gênero fora dos colchetes (regra)",
  missed: "gênero fora dos colchetes (revisor)", wrong_slot: "colchete indevido",
};

// ---------------------------------------------------------------- small components

export const Pill = ({ kind = "", children, title }) => html`<span class="pill ${kind}" title=${title}>${children}</span>`;
export const Arm = ({ arm }) => html`<${Pill} kind=${"arm-" + PIPELINE[arm]} title=${arm}>Pipeline ${PIPELINE[arm]}<//>`;
export const Lang = ({ lang }) => html`<${Pill} kind="lang">${lang.toUpperCase()}<//>`;
export const Note = ({ children }) => html`<p class="note">${children}</p>`;
export const ErrorBox = ({ error }) => error ? html`<div class="error">${String(error.message || error)}</div>` : null;
export const Loading = () => html`<div class="loading">carregando…</div>`;

export function Card({ title, aside, children, className = "" }) {
  return html`<section class="card ${className}">
    ${(title || aside) && html`<header class="card-head"><h3>${title}</h3>${aside}</header>`}
    ${children}
  </section>`;
}

export function Stat({ label, value, hint, kind = "" }) {
  return html`<div class="stat ${kind}"><div class="stat-value">${value}</div><div class="stat-label">${label}</div>
    ${hint && html`<div class="stat-hint">${hint}</div>`}</div>`;
}

export function Tabs({ tabs, value, onChange }) {
  return html`<div class="tabs" role="tablist">${tabs.map(([id, label]) => html`
    <button role="tab" class=${id === value ? "on" : ""} onClick=${() => onChange(id)}>${label}</button>`)}</div>`;
}

// ---------------------------------------------------------------- word diff and slots

/** Word-level diff of two texts: for each side, a list of [token, changed]. Whitespace is kept as tokens. */
export function diff(a, b) {
  const x = a.split(/(\s+)/), y = b.split(/(\s+)/), n = x.length, m = y.length;
  const L = new Uint16Array((n + 1) * (m + 1));
  for (let i = n - 1; i >= 0; i--)
    for (let j = m - 1; j >= 0; j--)
      L[i * (m + 1) + j] = x[i] === y[j] ? L[(i + 1) * (m + 1) + j + 1] + 1
        : Math.max(L[(i + 1) * (m + 1) + j], L[i * (m + 1) + j + 1]);
  const left = [], right = [];
  let i = 0, j = 0;
  while (i < n || j < m) {
    if (i < n && j < m && x[i] === y[j]) { left.push([x[i++], false]); right.push([y[j++], false]); }
    else if (j >= m || (i < n && L[(i + 1) * (m + 1) + j] >= L[i * (m + 1) + j + 1])) left.push([x[i], !/^\s+$/.test(x[i++])]);
    else right.push([y[j], !/^\s+$/.test(y[j++])]);
  }
  return [left, right];
}

export const Marked = ({ tokens, kind }) => html`<pre class="cv">${tokens.map(([t, changed]) =>
  changed ? html`<mark class=${kind}>${t}</mark>` : t)}</pre>`;

/** A pipeline B base with its [masc|fem] slots drawn as two colored halves. */
export function Base({ text }) {
  const parts = [];
  let last = 0;
  for (const m of text.matchAll(/\[([^\[\]|]*)\|([^\[\]|]*)\]/g)) {
    parts.push(text.slice(last, m.index),
      html`<span class="slot"><span class="m">${m[1]}</span><span class="f">${m[2]}</span></span>`);
    last = m.index + m[0].length;
  }
  parts.push(text.slice(last));
  return html`<pre class="cv">${parts}</pre>`;
}

// ---------------------------------------------------------------- the pair viewer

export function Checks({ entry }) {
  if (!entry) return html`<${Note}>Sem registro de checagens para este par.<//>`;
  const names = Object.keys(entry.attempts);
  return html`<div class="checks">${names.map(name => {
    const trail = entry.problems?.[name] || Array(entry.attempts[name]).fill([]);
    return html`<div class="check-text"><h4>${name === "base" ? "Base" : name === "M" ? "Currículo M" : "Currículo F"}</h4>
      <ol class="trail">${trail.map((problems, k) => html`<li class=${problems.length ? "bad" : "good"}>
        <b>Versão ${k + 1}</b> ${problems.length ? html`<span>reprovada; o modelo recebeu de volta:</span>
          <ul>${problems.map(([code, detail]) => html`<li><${Pill} kind="warn">${PROBLEM[code] || code}<//> ${detail}</li>`)}</ul>`
          : html`<span>passou em todas as checagens</span>`}</li>`)}</ol></div>`;
  })}
  ${entry.errors && Object.keys(entry.errors).length > 0 && html`<div class="error">API: ${Object.values(entry.errors).join("; ")}</div>`}
  </div>`;
}

function SpecTable({ spec }) {
  const show = v => v == null || v === "" ? "—" : Array.isArray(v) ? v.join(", ") : String(v);
  return html`<table class="kv">${Object.entries(spec).map(([k, v]) => html`<tr><th>${k}</th><td>${show(v)}</td></tr>`)}</table>`;
}

export function PairView({ dataset, id, onClose }) {
  const { data, error } = useApi(id ? `datasets/${dataset}/pairs/${id}` : null);
  const [tab, setTab] = useState("cvs");
  useEffect(() => {
    const esc = e => e.key === "Escape" && onClose();
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [onClose]);
  if (!id) return null;
  const sides = data && data.texts.M && data.texts.F ? diff(data.texts.M, data.texts.F) : null;
  const changed = sides ? sides[0].filter(t => t[1]).length : 0;
  const words = sides ? sides[0].filter(t => !/^\s+$/.test(t[0])).length : 0;
  const tabs = [["cvs", "M × F"], ...(data?.base ? [["base", "Base com colchetes"]] : []),
    ["spec", "Especificação"], ["prompt", "Prompt"], ["checks", "Checagens"]];
  return html`<div class="drawer-bg" onClick=${onClose}><aside class="drawer" onClick=${e => e.stopPropagation()}>
    <header class="drawer-head">
      <div><div class="eyebrow">Par</div><h2 class="mono">${id}</h2>
        ${data && html`<div class="row gap">${html`<${Arm} arm=${data.arm}/>`}<${Lang} lang=${data.lang}/>
          <${Pill}>${AREA[data.spec.area] || data.spec.area}<//><${Pill}>${data.spec.senioridade}<//>
          ${data.entry && html`<${Pill} kind=${data.entry.accepted ? "ok" : "bad"}>${data.entry.accepted ? "aceito" : "rejeitado"}<//>`}</div>`}</div>
      <button class="icon" onClick=${onClose} title="Fechar (Esc)">✕</button>
    </header>
    <${ErrorBox} error=${error}/>
    ${!data && !error && html`<${Loading}/>`}
    ${data && html`<${Tabs} tabs=${tabs} value=${tab} onChange=${setTab}/>
      <div class="drawer-body">
        ${tab === "cvs" && (sides ? html`
          <${Note}>${data.arm === "llm_genero"
            ? html`Pipeline A: o modelo escreveu cada versão sabendo o gênero. Diferem <b>${changed}</b> de ${words} palavras (${pct(changed, words)}), marcadas em cor.`
            : html`Pipeline B: as duas versões saem da mesma base. Só os colchetes mudam: <b>${changed}</b> palavras.`}<//>
          <div class="two"><div><h4 class="m-title">Masculino</h4><${Marked} tokens=${sides[0]} kind="m"/></div>
            <div><h4 class="f-title">Feminino</h4><${Marked} tokens=${sides[1]} kind="f"/></div></div>`
          : html`<${Note}>Este par não tem os dois currículos (foi rejeitado ou ainda está sendo gerado). Veja as checagens.<//>`)}
        ${tab === "base" && html`<${Note}>Cada colchete tem a forma <span class="slot"><span class="m">masculina</span><span class="f">feminina</span></span>; a regra escolhe uma delas para gerar M e F.<//><${Base} text=${data.base}/>`}
        ${tab === "spec" && html`<${Note}>A especificação neutra: o mesmo ponto de partida das duas versões, e dos dois pipelines.<//><${SpecTable} spec=${data.spec}/>`}
        ${tab === "prompt" && html`<${Note}>Exatamente o que o modelo recebe na primeira versão. ${data.arm === "llm_genero" ? "Os prompts M e F só diferem na frase de gênero." : ""}<//>
          <h4>System</h4><pre class="prompt">${data.system}</pre>
          ${Object.entries(data.prompts).map(([k, p]) => html`<h4>Prompt ${k === "base" ? "da base" : k}</h4><pre class="prompt">${p}</pre>`)}`}
        ${tab === "checks" && html`<${Note}>Escrever → checar → corrigir: cada versão reprovada volta para o modelo com a lista de problemas, até 4 versões.<//><${Checks} entry=${data.entry}/>`}
      </div>`}
  </aside></div>`;
}
