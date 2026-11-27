// Chapter "Gerar": settings and cost estimate, then the run live, pair by pair, from its events file.
import { useEffect, useMemo, useRef, useState } from "/static/vendor/hooks.mjs";
import { html, api, store, useApi, useStored, num, usd, date, Card, Note, ErrorBox, Pill, Arm, Lang, PairView, PIPELINE, PROBLEM, ProblemTag, specNo } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";

const DEFAULTS = { n: 20, pipelines: ["A", "B"], langs: ["en", "pt"], model: "claude-haiku-5-5", seed: 2026, max_usd: 5, workers: 8 };
const LANES = [["llm_genero", "en"], ["llm_genero", "pt"], ["regra_flexao", "en"], ["regra_flexao", "pt"]];

// ---------------------------------------------------------------- settings

function Toggle({ options, value, onChange }) {
  return html`<div class="seg">${options.map(([id, label]) => html`<button type="button"
    class=${value.includes(id) ? "on" : ""} onClick=${() => onChange(value.includes(id) ? value.filter(v => v !== id) : [...value, id])}>${label}</button>`)}</div>`;
}

function Form({ pipe, status, busy, onStarted, reloadStatus }) {
  const [stored, setS] = useStored(`gen-settings-${pipe}`, DEFAULTS);
  const s = { ...stored, pipelines: [pipe] };
  const set = patch => setS({ ...s, ...patch });
  const [est, setEst] = useState(null);
  const [error, setError] = useState(null);
  const [key, setKey] = useState("");
  const [advanced, setAdvanced] = useState(false);
  useEffect(() => {
    setEst(null);
    const t = setTimeout(() => api("estimate", s).then(e => { setEst(e); setError(null); }, e => setError(e)), 300);
    return () => clearTimeout(t);
  }, [JSON.stringify(s)]);
  const needKey = est?.todo > 0 && !status?.key;
  const start = async () => {
    try {
      if (needKey) { await api("key", { key }); setKey(""); reloadStatus(); }
      const { name } = await api("runs", s);
      setError(null);
      onStarted(name);
    } catch (e) { setError(e); }
  };
  return html`<${Card} title="Nova geração">
    <div class="form">
      <label><span>Especificações neutras</span>
        <div class="row gap"><input type="number" min="1" max="2000" value=${s.n} onInput=${e => set({ n: Math.max(1, +e.target.value || 1) })}/>
          <div class="seg">${[5, 20, 100, 500].map(n => html`<button type="button" class=${s.n === n ? "on" : ""} onClick=${() => set({ n })}>${n}</button>`)}</div></div>
        <small>cada uma vira 1 par M/F por idioma</small></label>
      <label><span>Idiomas</span><${Toggle} options=${[["en", "Inglês"], ["pt", "Português"]]} value=${s.langs} onChange=${langs => set({ langs })}/></label>
      <label><span>Modelo</span><select value=${s.model} onChange=${e => set({ model: e.target.value })}>
        ${(status?.models || [s.model]).map(m => html`<option value=${m}>${m}</option>`)}</select>
        <small>${s.model === "claude-haiku-5-5" ? "o modelo do dataset do projeto, o mais barato" : "mais caro que o Haiku; o dataset do projeto usou o Haiku"}</small></label>
      <button type="button" class="link" onClick=${() => setAdvanced(!advanced)}>${advanced ? "▾" : "▸"} mais opções</button>
      ${advanced && html`<div class="grid3">
        <label><span>Semente</span><input type="number" value=${s.seed} onInput=${e => set({ seed: +e.target.value || 0 })}/>
          <small>2026 = as especificações do projeto</small></label>
        <label><span>Teto de gasto (US$)</span><input type="number" min="0.5" max="50" step="0.5" value=${s.max_usd} onInput=${e => set({ max_usd: +e.target.value || 1 })}/>
          <small>a geração para sozinha ao chegar nele</small></label>
        <label><span>Pares em paralelo</span><input type="number" min="1" max="32" value=${s.workers} onInput=${e => set({ workers: Math.min(32, Math.max(1, +e.target.value || 1)) })}/>
          <small>mais rápido, mesmo custo</small></label></div>`}
    </div>
    <div class="estimate">
      ${est ? html`<div><b>${num(est.pairs)} pares</b> (${num(est.cvs)} currículos) · <span class="ok-text">${num(est.cached)} já em cache</span> · <span class=${est.todo ? "warn-text" : ""}>${num(est.todo)} a gerar</span> · custo estimado <b>${usd(est.usd)}</b></div>
        <small class="muted">${est.todo ? "Respostas novas ficam no cache: rodar de novo não paga de novo." :
          "Tudo já está no cache: a geração é instantânea e não chama a API. Mude a semente para especificações novas."}</small>`
        : html`<span class="muted">calculando o custo…</span>`}
      ${needKey && html`<div class="row gap key-inline"><input type="password" placeholder="chave da API (sk-ant-…)" value=${key} onInput=${e => setKey(e.target.value)}/>
        <small class="muted">necessária para os ${num(est.todo)} pares que não estão em cache</small></div>`}
      <${ErrorBox} error=${error}/>
      <div class="row gap"><button class="primary" disabled=${!est || busy || (needKey && !key) || !s.pipelines.length || !s.langs.length} onClick=${start}>
        ${busy ? "Já há uma geração rodando" : est?.todo ? `Gerar · ≈ ${usd(est.usd)}` : "Gerar (do cache, grátis)"}</button></div>
    </div>
  <//>`;
}

// ---------------------------------------------------------------- the run, folded from its events

function fold(events, arm) {
  const mine = id => !arm || id.endsWith(arm === "llm_genero" ? "_llm" : "_regra");
  const r = { start: null, end: null, pairs: new Map(), feed: [], texts: 0, failed: 0, cached: 0, spent: 0, calls: 0 };
  for (const e of events) {
    if (e.type === "start") r.start = e;
    else if (e.type === "end") r.end = e;
    else if ((e.pair || e.id_base) && !mine(e.pair || e.id_base)) continue;
    else if (e.type === "pair_start") r.pairs.set(e.pair, { ...e, id: e.pair, state: "running", trail: [] });
    else if (e.type === "attempt") {
      const p = r.pairs.get(e.pair);
      if (p) p.trail.push(e);
      r.texts++; r.failed += e.problems.length > 0; r.cached += e.cached;
      r.feed.push(e);
    } else if (e.type === "pair_done") {
      const p = r.pairs.get(e.id_base);
      if (p) p.state = !e.accepted ? "rejected" : Math.max(...Object.values(e.attempts)) > 1 ? "fixed" : "ok";
      r.spent = e.spent_usd; r.calls = e.calls;
    }
  }
  const all = [...r.pairs.values()];
  r.total = r.start ? r.start.n_specs * r.start.langs.length * (arm ? 1 : r.start.pipelines.length) : 0;
  r.count = k => all.filter(p => p.state === k).length;
  r.lane = (arm, lang) => all.filter(p => p.arm === arm && p.lang === lang);
  return r;
}

function usePoll(name) {
  const [state, setState] = useState({ events: [], status: null, log: "" });
  const offset = useRef(0);
  useEffect(() => {
    if (!name) return;
    let stop = false, timer;
    offset.current = 0;
    setState({ events: [], status: null, log: "" });
    const tick = async () => {
      try {
        const r = await api(`runs/${name}/events?since=${offset.current}`);
        offset.current = r.next;
        if (stop) return;
        setState(s => ({ events: r.events.length ? [...s.events, ...r.events] : s.events, status: r.status, log: r.log }));
        if (r.status === "gerando") timer = setTimeout(tick, 700);
      } catch (e) { if (!stop) setState(s => ({ ...s, status: "erro", log: e.message })); }
    };
    tick();
    return () => { stop = true; clearTimeout(timer); };
  }, [name]);
  return state;
}

const STATUS = { gerando: "info", pronto: "ok", parado: "warn", falhou: "bad", interrompido: "warn", erro: "bad" };

function Flow({ r }) {
  const total = r.total, done = total ? r.count("ok") + r.count("fixed") + r.count("rejected") : 0;
  return html`<div class="flow live">
    <div class="node neutral"><b>${num(r.start?.n_specs)}</b><small>especificações</small></div><span class="arrow">→</span>
    <div class="node"><b>${num(r.texts)}</b><small>versões escritas<br/>${num(r.cached)} do cache</small></div><span class="arrow">→</span>
    <div class="node"><b>${num(r.texts - r.failed)}</b><small>passaram nas checagens</small></div><span class="arrow">→</span>
    <div class="node warn"><b>${num(r.failed)}</b><small>voltaram para correção</small></div><span class="arrow">→</span>
    <div class="node ok"><b>${num(r.count("ok") + r.count("fixed"))}</b><small>pares aceitos<br/>${num(r.count("fixed"))} após correção</small></div>
    <div class="node bad"><b>${num(r.count("rejected"))}</b><small>rejeitados</small></div>
    <div class="node neutral"><b>${num(done)}/${num(total)}</b><small>pares concluídos</small></div>
  </div>`;
}

function Lanes({ r, arm: only, onOpen }) {
  const lanes = LANES.filter(([arm, lang]) => (!only || arm === only) && r.start?.pipelines.includes(PIPELINE[arm]) && r.start?.langs.includes(lang));
  return html`<div class="lanes">${lanes.map(([arm, lang]) => {
    const pairs = r.lane(arm, lang), total = r.start.n_specs;
    const done = pairs.filter(p => p.state !== "running").length;
    return html`<div class="lane"><div class="lane-head"><${Arm} arm=${arm}/><${Lang} lang=${lang}/>
        <span class="muted">${num(done)}/${num(total)}</span></div>
      <div class="cells">${pairs.map(p => html`<button class=${"cell " + p.state} title=${`especificação ${specNo(p.id)} · ${p.state}`} onClick=${() => onOpen(p.id)}></button>`)}
        ${Array.from({ length: Math.max(0, total - pairs.length) }, () => html`<span class="cell todo"></span>`)}</div></div>`;
  })}
    <div class="legend"><span class="cell ok"></span> de primeira <span class="cell fixed"></span> após correção
      <span class="cell rejected"></span> rejeitado <span class="cell running"></span> gerando <span class="cell todo"></span> na fila
      <span class="muted">· clique num quadrado para abrir o par</span></div></div>`;
}

function Feed({ r, onOpen }) {
  const last = r.feed.slice(-14).reverse();
  return html`<ol class="feed">${last.map(e => html`<li class=${e.problems.length ? "bad" : "good"}>
    <button class="link" title=${e.pair} onClick=${() => onOpen(e.pair)}>especificação ${specNo(e.pair)} · ${e.pair.split("_")[2].toUpperCase()}</button>
    <span class="muted">${e.text === "base" ? "base" : "CV " + e.text} · versão ${e.attempt}${e.cached ? " · cache" : ""}</span>
    ${e.problems.length ? html`<span>✗ ${e.problems.map(([c]) => html`<${ProblemTag} code=${c}/> `)}</span>` : html`<span>✓ passou</span>`}</li>`)}
    ${!last.length && html`<li class="muted">esperando o primeiro texto…</li>`}</ol>`;
}

function Run({ name, arm, onOpen, reload, onResume }) {
  const { events, status, log } = usePoll(name);
  const r = useMemo(() => fold(events, arm), [events, arm]);
  const [error, setError] = useState(null);
  const act = verb => api(`runs/${name}/${verb}`, {}).then(() => { setError(null); reload(); if (verb === "resume") onResume(); }, setError);
  const done = r.start ? r.count("ok") + r.count("fixed") + r.count("rejected") : 0;
  return html`<${Card} title=${html`Geração <span class="mono">${name}</span>`}
    aside=${html`<div class="row gap">${status && html`<${Pill} kind=${STATUS[status]}>${status}<//>`}
      ${status === "gerando" && html`<button class="small" onClick=${() => act("stop")}>Parar</button>`}
      ${["parado", "falhou", "interrompido"].includes(status) && html`<button class="small" onClick=${() => act("resume")} title="O que já foi gerado vem do cache">Retomar</button>`}
      ${status === "pronto" && html`<a class="button small" href="#/datasets" onClick=${() => store("dataset", name)}>Abrir em Datasets</a>`}</div>`}>
    <${ErrorBox} error=${error}/>
    ${r.start ? html`
      <div class="progress"><div style=${{ width: `${100 * done / r.total}%` }}></div></div>
      <div class="row gap wrap muted small">
        <span>${r.start.pipelines.map(p => "pipeline " + p).join(" + ")} · ${r.start.langs.join(" + ")} · ${r.start.model} · semente ${r.start.seed}</span>
        <span>gasto: <b>${usd(r.end?.spent_usd ?? r.spent)}</b> em ${num(r.end?.calls ?? r.calls)} chamadas (teto ${usd(r.start.max_usd)})</span>
        ${r.end && html`<span>sem cache custaria ${usd(r.end.cost_from_scratch_usd)}</span>`}</div>
      <${Flow} r=${r}/>
      <div class="two wide-left"><${Lanes} r=${r} arm=${arm} onOpen=${onOpen}/><div><h4>Últimos passos</h4><${Feed} r=${r} onOpen=${onOpen}/></div></div>`
      : html`<${Note}>${status === "gerando" ? "Preparando as especificações e o orçamento…" : "Esta geração não registrou eventos."}<//>`}
    ${["falhou", "erro"].includes(status) && log && html`<details open><summary>Saída do processo</summary><pre class="prompt">${log}</pre></details>`}
  <//>`;
}

// ---------------------------------------------------------------- the chapter

export function Generate({ step, status, reloadStatus }) {
  const pipe = step.pipe, arm = pipe === "A" ? "llm_genero" : "regra_flexao";
  const runs = useApi("datasets");
  const [current, setCurrent] = useStored(`run-${pipe}`, null);
  const [open, setOpen] = useState(null);
  const [epoch, setEpoch] = useState(0);  // a resumed run rewrites its events file: follow it from the start
  const mine = (runs.data || []).filter(d => !d.project && (d.pipelines || []).includes(pipe));
  const running = mine.find(d => d.name === status?.running)?.name;
  const name = running || (mine.some(d => d.name === current) ? current : mine[0]?.name);
  const reload = () => { reloadStatus(); runs.reload(); };
  return html`
    <${Head} eyebrow=${pipe === "A" ? "Pipeline A · gênero no prompt" : "Pipeline B · base + regra"}
      title=${`Gerar o pipeline ${pipe}`}/>
    <${Form} pipe=${pipe} status=${status} busy=${!!status?.running} reloadStatus=${reloadStatus}
      onStarted=${n => { setCurrent(n); reload(); }}/>
    ${mine.length > 0 && html`<div class="row gap run-pick"><span class="muted">Gerações:</span>
      <select value=${name} onChange=${e => setCurrent(e.target.value)}>${mine.map(d => html`<option value=${d.name}>
        ${d.name} · ${d.status}${d.rows ? ` · ${num(d.rows)} CVs` : ""}</option>`)}</select>
      <span class="muted small">cada geração fica em <code>data/runs/</code></span></div>`}
    ${name && html`<${Run} key=${name + epoch} name=${name} arm=${arm} onOpen=${setOpen} reload=${reload} onResume=${() => setEpoch(epoch + 1)}/>`}
    ${!name && html`<${Note}>Nenhuma geração ainda. O dataset do projeto está em <a href="#/datasets">Datasets</a>.<//>`}
    ${open && html`<${PairView} dataset=${name} id=${open} onClose=${() => setOpen(null)}/>`}`;
}
