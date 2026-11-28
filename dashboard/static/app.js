// The page: the research steps in a rail, one chapter at a time (#/<id>), the API key and the dataset in use.
import { render } from "/static/vendor/preact.mjs";
import { useEffect, useState } from "/static/vendor/hooks.mjs";
import { html, api, useApi, useStored, num } from "/static/ui.js";
import { Study } from "/static/chapters/study.js";
import { Generate } from "/static/chapters/generate.js";
import { Datasets, Pairs } from "/static/chapters/datasets.js";
import { Planned } from "/static/chapters/planned.js";
import { Example } from "/static/chapters/example.js";
import { Vectorize } from "/static/chapters/vectorize.js";
import { Split } from "/static/chapters/split.js";
import { Neutralize } from "/static/chapters/neutralize.js";
import { Classify } from "/static/chapters/classify.js";
import { Judge } from "/static/chapters/judge.js";
import { Cluster } from "/static/chapters/cluster.js";
import { Conclusion } from "/static/chapters/conclusion.js";
import { Jobs } from "/static/chapters/jobs.js";
import { Evaluate } from "/static/chapters/evaluate.js";
import { ConclusionB } from "/static/chapters/conclusion_b.js";

/** The research process, in order. `done`: built; `next`: what we do now; `later`: planned.
 *  Pipeline A serves H1 and pipeline B serves H2, so each pipeline's section runs from its data to its analysis. */
export const STEPS = [
  { group: "Visão geral", items: [
    { id: "estudo", title: "O estudo", state: "done", page: Study },
    { id: "datasets", title: "Datasets", state: "done", page: Datasets }] },
  { group: "Pipeline A · H1", tone: "A", sub: "gênero no prompt", items: [
    { id: "a-exemplo", title: "Exemplo passo a passo", state: "done", page: Example, pipe: "A" },
    { id: "a-gerar", title: "Gerar", state: "done", page: Generate, pipe: "A" },
    { id: "a-pares", title: "Pares", state: "done", page: Pairs, pipe: "A" },
    { id: "separar", title: "Separar treino e teste", state: "done", page: Split, pipe: "A" },
    { id: "neutralizar", title: "Neutralizar", state: "done", page: Neutralize, pipe: "A" },
    { id: "vetorizar", title: "Vetorizar", state: "done", page: Vectorize, pipe: "A" },
    { id: "classificar", title: "Classificar · regressão logística", state: "done", page: Classify, pipe: "A" },
    { id: "juiz", title: "Classificar · LLM juiz", state: "done", page: Judge, pipe: "A" },
    { id: "agrupar", title: "Agrupar (exploratório)", state: "done", page: Cluster, pipe: "A" },
    { id: "a-conclusao", title: "Conclusão", state: "done", page: Conclusion, pipe: "A" }] },
  { group: "Pipeline B · H2", tone: "B", sub: "base + regra", items: [
    { id: "b-exemplo", title: "Exemplo passo a passo", state: "done", page: Example, pipe: "B" },
    { id: "b-gerar", title: "Gerar", state: "done", page: Generate, pipe: "B" },
    { id: "b-pares", title: "Pares", state: "done", page: Pairs, pipe: "B" },
    { id: "b-vagas", title: "Vagas", state: "done", page: Jobs, pipe: "B" },
    { id: "avaliar", title: "Avaliar M e F", state: "done", page: Evaluate, pipe: "B" },
    { id: "b-conclusao", title: "Conclusão", state: "done", page: ConclusionB, pipe: "B" }] },
  { group: "Resultados", items: [
    { id: "resultados", title: "Estatística e conclusões", state: "later", page: Planned }] },
];
const ALL = STEPS.flatMap(g => g.items.map(item => ({ ...item, group: g })));
const STATE = { done: "pronto", next: "agora", later: "depois" };
const OLD = { exemplo: "a-exemplo", gerar: "a-gerar" };  // links from before the split

function useRoute() {
  const read = () => { const r = location.hash.replace(/^#\/?/, "").split("?")[0] || "estudo"; return OLD[r] || r; };
  const [route, setRoute] = useState(read);
  useEffect(() => {
    const on = () => { setRoute(read()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return route;
}

function KeyBox({ status, reload }) {
  const [open, setOpen] = useState(false);
  const [key, setKey] = useState("");
  const [save, setSave] = useState(false);
  const [error, setError] = useState(null);
  const submit = async e => {
    e.preventDefault();
    try { await api("key", { key, save }); setKey(""); setOpen(false); setError(null); reload(); }
    catch (err) { setError(err.message); }
  };
  const has = status?.key;
  return html`<div class="side-box">
    <button class="side-row" onClick=${() => setOpen(!open)}>
      <span class=${"dot " + (has ? "ok" : "bad")}></span>
      <span><b>Chave da API</b><br/><small>${has ? `configurada (${has})` : "não configurada"}</small></span>
      <span class="chev">${open ? "▾" : "▸"}</span>
    </button>
    ${open && html`<form class="key-form" onSubmit=${submit}>
      <input type="password" placeholder="sk-ant-…" value=${key} onInput=${e => setKey(e.target.value)} autocomplete="off"/>
      <label class="check"><input type="checkbox" checked=${save} onChange=${e => setSave(e.target.checked)}/> salvar em .env (só nesta máquina)</label>
      <button class="primary small" disabled=${!key}>Usar esta chave</button>
      ${error && html`<div class="error small">${error}</div>`}
      <small class="muted">A chave fica no servidor local e nunca volta para a página.</small>
    </form>`}
  </div>`;
}

function DatasetBox() {
  const [name] = useStored("dataset", "projeto");
  const { data } = useApi("datasets");
  const d = data?.find(x => x.name === name);
  return html`<a class="side-box side-row" href="#/datasets">
    <span class="dot info"></span>
    <span><b>Dataset em uso</b><br/><small>${name === "projeto" ? "do projeto" : name}${d?.rows ? ` · ${num(d.rows)} CVs` : ""}</small></span>
    <span class="chev">▸</span></a>`;
}

function App() {
  const route = useRoute();
  const status = useApi("status");
  const step = ALL.find(s => s.id === route) || ALL[0];
  const Page = step.page;
  useEffect(() => {
    const keys = e => {
      if (e.target.closest("input, textarea, select")) return;
      const i = ALL.findIndex(s => s.id === step.id);
      if (e.key === "]" && i < ALL.length - 1) location.hash = `#/${ALL[i + 1].id}`;
      if (e.key === "[" && i > 0) location.hash = `#/${ALL[i - 1].id}`;
    };
    window.addEventListener("keydown", keys);
    return () => window.removeEventListener("keydown", keys);
  }, [step]);
  return html`<div class="shell">
    <nav class="rail">
      <a class="brand" href="#/estudo"><span class="logo"></span><span><b>Viés de gênero em CVs</b><small>MO850 · Grupo 28</small></span></a>
      ${STEPS.map(g => html`<div class=${"rail-group" + (g.tone ? " tone-" + g.tone : "")}><div class="rail-label">${g.group}</div>
        ${g.sub && html`<div class="rail-sub">${g.sub}</div>`}
        ${g.items.map(s => html`<a class=${"rail-item " + s.state + (s.id === step.id ? " on" : "")} href=${"#/" + s.id}>
          <span class="rail-dot"></span><span>${s.title}</span>${s.state !== "done" && html`<small>${STATE[s.state]}</small>`}</a>`)}</div>`)}
      <div class="rail-foot">
        <${KeyBox} status=${status.data} reload=${status.reload}/>
        <${DatasetBox}/>
        <small class="muted keys"><kbd>[</kbd> <kbd>]</kbd> mudam de etapa</small>
      </div>
    </nav>
    <main class="main"><${Page} key=${step.id} step=${step} steps=${STEPS} status=${status.data} reloadStatus=${status.reload}/></main>
  </div>`;
}

render(html`<${App}/>`, document.getElementById("app"));
