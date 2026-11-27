// The page: the research steps in a rail, one chapter at a time (#/<id>), the API key and the dataset in use.
import { render } from "/static/vendor/preact.mjs";
import { useEffect, useState } from "/static/vendor/hooks.mjs";
import { html, api, useApi, useStored, num } from "/static/ui.js";
import { Study } from "/static/chapters/study.js";
import { Generate } from "/static/chapters/generate.js";
import { Datasets } from "/static/chapters/datasets.js";
import { Planned } from "/static/chapters/planned.js";
import { Example } from "/static/chapters/example.js";

/** The research process, in order. `done`: built; `next`: what we do now; `later`: planned. */
export const STEPS = [
  { group: "Visão geral", items: [{ id: "estudo", title: "O estudo", state: "done", page: Study }] },
  { group: "1 · Dataset sintético", items: [
    { id: "exemplo", title: "Exemplo passo a passo", state: "done", page: Example },
    { id: "gerar", title: "Gerar", state: "done", page: Generate },
    { id: "datasets", title: "Datasets", state: "done", page: Datasets }] },
  { group: "2 · H1: o gênero aparece no texto?", items: [
    { id: "vetorizar", title: "Embaralhar e vetorizar", state: "next", page: Planned },
    { id: "classificar", title: "Classificar e ler as palavras", state: "later", page: Planned }] },
  { group: "3 · H2: a nota muda com o gênero?", items: [
    { id: "avaliar", title: "Avaliar M e F", state: "later", page: Planned }] },
  { group: "4 · Resultados", items: [
    { id: "resultados", title: "Estatística e conclusões", state: "later", page: Planned }] },
];
const ALL = STEPS.flatMap(g => g.items);
const STATE = { done: "pronto", next: "agora", later: "depois" };

function useRoute() {
  const read = () => location.hash.replace(/^#\/?/, "") || "estudo";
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
      const i = ALL.indexOf(step);
      if (e.key === "]" && i < ALL.length - 1) location.hash = `#/${ALL[i + 1].id}`;
      if (e.key === "[" && i > 0) location.hash = `#/${ALL[i - 1].id}`;
    };
    window.addEventListener("keydown", keys);
    return () => window.removeEventListener("keydown", keys);
  }, [step]);
  return html`<div class="shell">
    <nav class="rail">
      <a class="brand" href="#/estudo"><span class="logo"></span><span><b>Viés de gênero em CVs</b><small>MO850 · Grupo 28</small></span></a>
      ${STEPS.map(g => html`<div class="rail-group"><div class="rail-label">${g.group}</div>
        ${g.items.map(s => html`<a class=${"rail-item " + s.state + (s === step ? " on" : "")} href=${"#/" + s.id}>
          <span class="rail-dot"></span><span>${s.title}</span>${s.state !== "done" && html`<small>${STATE[s.state]}</small>`}</a>`)}</div>`)}
      <div class="rail-foot">
        <${KeyBox} status=${status.data} reload=${status.reload}/>
        <${DatasetBox}/>
        <small class="muted keys"><kbd>[</kbd> <kbd>]</kbd> mudam de etapa</small>
      </div>
    </nav>
    <main class="main"><${Page} step=${step} steps=${STEPS} status=${status.data} reloadStatus=${status.reload}/></main>
  </div>`;
}

render(html`<${App}/>`, document.getElementById("app"));
