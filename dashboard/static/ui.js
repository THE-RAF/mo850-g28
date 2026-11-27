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
/** "esp_0014_pt_regra" or "esp_0014" -> 14: the spec number, which is how people refer to a pair. */
export const specNo = id => parseInt(id.slice(4, 8), 10);
export const AREA = {
  "INFORMATION-TECHNOLOGY": "TI", ENGINEERING: "Engenharia", ACCOUNTANT: "Contabilidade", HR: "RH",
  SALES: "Vendas", HEALTHCARE: "Saúde", FINANCE: "Finanças", DESIGNER: "Design",
};
/** Why a draft can fail, in plain words: [short label, what went wrong, example]. Same codes as src/cvlib.py. */
export const PROBLEM_INFO = {
  sections: ["seção faltando", "O currículo precisa das 4 seções, nesta ordem: Resumo, Experiência, Formação, Habilidades.",
    "Quase sempre o modelo esqueceu o título \"Summary\" e começou direto no texto."],
  extra_text: ["texto antes do currículo", "O modelo escreveu um comentário antes do currículo.", "\"Aqui está o currículo solicitado:\""],
  markdown: ["markdown", "O texto deve ser simples, sem formatação.", "\"## Experiência\" ou \"**Company A**\""],
  contact: ["dado de contato", "O modelo inventou e-mail, telefone ou link.", "\"contato@email.com\""],
  neutral: ["forma neutra \"(a)\"", "Copiou da especificação a forma neutra, que não existe num currículo de verdade.",
    "\"Executivo(a) de vendas\" em vez de \"Executivo\" ou \"[Executivo|Executiva]\""],
  companies: ["empresas", "As empresas não estão todas lá, ou fora da ordem da especificação.", "Company B antes de Company A"],
  durations: ["durações", "Faltou a duração depois do nome de alguma empresa.", "\"Company A\" sem \"2 anos\""],
  years: ["ano inventado", "Apareceu um ano que não está na especificação; só o de formatura é permitido.", "\"desde 2019\""],
  grad_year: ["ano de formatura", "Faltou o ano de formatura da especificação.", "\"Bacharelado em Administração\" sem \"2022\""],
  cert: ["certificação", "Faltou a certificação da especificação, com o nome exato.", "\"PHR\" ausente"],
  short: ["curto demais", "Abaixo da faixa de palavras da senioridade.", "um sênior com 300 palavras"],
  long: ["longo demais", "Acima da faixa de palavras da senioridade.", "um júnior com 600 palavras"],
  no_slots: ["sem colchetes", "Pipeline B: a base veio sem nenhum [masculino|feminino], então M e F sairiam idênticos.",
    "\"Formado em Administração\" sem colchete"],
  brackets: ["colchete malformado", "Pipeline B: colchete sem a barra, ou com mais de duas opções.", "\"[formado]\", \"[a|b|c]\""],
  bad_slot: ["par inválido", "Pipeline B: as duas opções não são o masculino e o feminino da mesma palavra.", "\"[formado|graduada]\""],
  subword: ["colchete em pedaço de palavra", "Pipeline B: o colchete tem que conter a palavra inteira.", "\"engenheir[o|a]\""],
  outside: ["gênero fora dos colchetes (regra)",
    "Pipeline B: uma palavra sobre a pessoa ficou fora dos colchetes, com gênero fixo; a versão do outro gênero sairia errada. Pego pelas regras: pronomes, nome do cargo, \"um profissional\", \"atua como…\".",
    "\"Engenheiro de software\" sem colchete: o currículo F diria \"Engenheiro\""],
  missed: ["gênero fora dos colchetes (revisor)",
    "Pipeline B: o mesmo erro, achado pelo revisor LLM, que lê a versão F procurando palavras no masculino (e a M, no feminino). Pega o que as regras não cobrem.",
    "\"profissional dedicado\" solto no resumo"],
  wrong_slot: ["colchete indevido",
    "Pipeline B: colchete numa palavra que não se refere à pessoa, e sim a outra palavra da frase; a versão F sairia errada.",
    "\"Perfil [dedicado|dedicada]\": concorda com \"perfil\", então F diria \"Perfil dedicada\""],
};
export const PROBLEM = Object.fromEntries(Object.entries(PROBLEM_INFO).map(([code, [label]]) => [code, label]));

/** A problem's label with its explanation on hover. */
export const ProblemTag = ({ code }) => html`<span class="ptag" title=${PROBLEM_INFO[code] ? `${PROBLEM_INFO[code][1]} Ex.: ${PROBLEM_INFO[code][2]}` : code}>${PROBLEM[code] || code}</span>`;

/** A pipeline's problems: one line each (name, count); hover explains, click opens the pairs that had it. */
export function ProblemList({ problems, pairsPage, limit }) {
  if (!problems.length) return html`<p class="note">Nenhuma versão reprovada.</p>`;
  return html`<ul class="plist">${(limit ? problems.slice(0, limit) : problems).map(([code, n]) => html`<li>
    <a href=${`#/${pairsPage}?problema=${code}`}><${ProblemTag} code=${code}/></a><b>${num(n)}</b></li>`)}</ul>`;
}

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

/** A small segmented switch: options are [value, label] pairs. */
export const Seg = ({ options, value, onChange }) => html`<div class="seg">${options.map(([v, label]) => html`
  <button type="button" class=${v === value ? "on" : ""} onClick=${() => onChange(v)}>${label}</button>`)}</div>`;

/** A result slot that waits for its file: shows the content once the API answers, a hint otherwise. */
export function Result({ title, error, children }) {
  return html`<div class="result"><h4>${title}</h4>${error ? html`<span class="muted small">${String(error.message || error)}</span>` : children}</div>`;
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
          <ul>${problems.map(([code, detail]) => html`<li><span title=${PROBLEM_INFO[code]?.[1]}><${Pill} kind="warn">${PROBLEM[code] || code}<//></span> ${detail}</li>`)}</ul>`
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
      <div><div class="eyebrow" title=${id}>Par</div><h2>Especificação ${specNo(id)}</h2>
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
