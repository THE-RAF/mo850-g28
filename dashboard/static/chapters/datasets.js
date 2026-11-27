// Chapter "Datasets": every dataset on disk, the one in use, its quality numbers and a browser of its pairs.
import { useMemo, useState } from "/static/vendor/hooks.mjs";
import { html, useApi, useStored, num, usd, pct, date, Card, Note, ErrorBox, Loading, Pill, Arm, Lang, PairView, AREA, PIPELINE, PROBLEM } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";

const STATUS = { gerando: "info", pronto: "ok", parado: "warn", falhou: "bad", interrompido: "warn" };
const PAGE = 100;

function List({ datasets, active, onUse }) {
  return html`<div class="ds-list">${datasets.map(d => html`<button class=${"ds " + (d.name === active ? "on" : "")}
      disabled=${d.status !== "pronto"} onClick=${() => onUse(d.name)}>
    <div class="row between"><b>${d.project ? "Dataset do projeto" : html`<span class="mono">${d.name}</span>`}</b>
      ${d.name === active ? html`<${Pill} kind="info">em uso<//>` : html`<${Pill} kind=${STATUS[d.status]}>${d.status}<//>`}</div>
    <div class="muted small">${d.rows != null ? `${num(d.rows)} CVs · ${num(d.accepted)} de ${num(d.pairs)} pares` : "sem dataset gravado"}</div>
    <div class="muted small">${d.n_specs ?? "?"} especificações · ${(d.pipelines || []).join("+") || "?"} · ${(d.langs || []).join("+")} · ${date(d.created)}</div>
  </button>`)}</div>`;
}

function Quality({ d }) {
  const groups = Object.entries(d.groups);
  const problems = Object.entries(d.problems);
  const max = Math.max(1, ...problems.map(([, n]) => n));
  return html`<div class="two">
    <div><h4>Pares por pipeline e idioma</h4>
      <table class="grid"><thead><tr><th></th><th>pedidos</th><th>de primeira</th><th>após correção</th><th>rejeitados</th></tr></thead>
      <tbody>${groups.map(([k, g]) => { const [arm, lang] = k.split("/"); return html`<tr>
        <td><${Arm} arm=${arm}/> <${Lang} lang=${lang}/></td><td>${num(g.pairs)}</td><td>${num(g.first_try)}</td>
        <td>${num(g.fixed)}</td><td class=${g.rejected ? "bad-text" : ""}>${num(g.rejected)}</td></tr>`; })}</tbody></table>
      <p class="muted small">Custo de gerar do zero: ${usd(d.cost_from_scratch_usd)}${d.spent_usd > 0 ? ` · pago nesta geração: ${usd(d.spent_usd)}` : " · gerado do cache, sem custo"}</p></div>
    <div><h4>Problemas encontrados, somando todas as versões</h4>
      ${problems.length ? html`<div class="bars">${problems.map(([code, n]) => html`<div class="bar-row">
        <span>${PROBLEM[code] || code}</span><div class="bar"><div style=${{ width: `${100 * n / max}%` }}></div></div><b>${num(n)}</b></div>`)}</div>`
        : html`<${Note}>Nenhuma versão foi reprovada.<//>`}</div>
  </div>`;
}

function Browser({ d, onOpen }) {
  const [f, setF] = useState({ arm: "", lang: "", area: "", sen: "", only: "", q: "" });
  const [limit, setLimit] = useState(PAGE);
  const set = patch => { setF({ ...f, ...patch }); setLimit(PAGE); };
  const rows = useMemo(() => d.list.filter(p => (!f.arm || p.arm === f.arm) && (!f.lang || p.lang === f.lang)
    && (!f.area || p.area === f.area) && (!f.sen || p.senioridade === f.sen) && (!f.q || p.id.includes(f.q.trim()))
    && (!f.only || (f.only === "fixed" ? p.accepted && p.attempts > 1 : !p.accepted))), [d, f]);
  const Select = ({ k, label, options }) => html`<select value=${f[k]} onChange=${e => set({ [k]: e.target.value })}>
    <option value="">${label}</option>${options.map(([v, t]) => html`<option value=${v}>${t}</option>`)}</select>`;
  return html`<div class="filters row gap wrap">
      <input placeholder="buscar id (ex. esp_0014)" value=${f.q} onInput=${e => set({ q: e.target.value })}/>
      <${Select} k="arm" label="os dois pipelines" options=${[["llm_genero", "pipeline A"], ["regra_flexao", "pipeline B"]]}/>
      <${Select} k="lang" label="os dois idiomas" options=${[["en", "inglês"], ["pt", "português"]]}/>
      <${Select} k="area" label="todas as áreas" options=${Object.entries(AREA)}/>
      <${Select} k="sen" label="toda senioridade" options=${[["junior", "júnior"], ["pleno", "pleno"], ["senior", "sênior"]]}/>
      <${Select} k="only" label="todos os pares" options=${[["fixed", "só corrigidos"], ["rejected", "só rejeitados"]]}/>
      <span class="muted">${num(rows.length)} pares</span></div>
    <table class="grid pairs"><thead><tr><th>par</th><th></th><th>área</th><th>senioridade</th><th>palavras</th><th>versões</th><th>problemas</th></tr></thead>
    <tbody>${rows.slice(0, limit).map(p => html`<tr onClick=${() => onOpen(p.id)}>
      <td class="mono">${p.id}</td><td><${Arm} arm=${p.arm}/> <${Lang} lang=${p.lang}/></td><td>${AREA[p.area] || p.area}</td>
      <td>${p.senioridade}</td><td>${num(p.words)}</td>
      <td>${p.accepted ? (p.attempts > 1 ? html`<${Pill} kind="warn">${p.attempts}<//>` : p.attempts) : html`<${Pill} kind="bad">rejeitado<//>`}</td>
      <td class="small">${p.problems.map(c => PROBLEM[c] || c).join(", ")}</td></tr>`)}</tbody></table>
    ${rows.length > limit && html`<button class="more" onClick=${() => setLimit(limit + PAGE * 5)}>mostrar mais (${num(rows.length - limit)} restantes)</button>`}`;
}

export function Datasets() {
  const all = useApi("datasets");
  const [stored, setActive] = useStored("dataset", "projeto");
  const active = all.data?.some(x => x.name === stored) ? stored : "projeto";  // a deleted run falls back
  const d = useApi(all.data ? `datasets/${active}` : null);
  const [open, setOpen] = useState(null);
  return html`
    <${Head} eyebrow="1 · Dataset sintético" title="Datasets"
      lead="Escolha o dataset que as próximas etapas vão usar. O do projeto já vem pronto; cada geração do painel aparece aqui também."/>
    <${ErrorBox} error=${all.error}/>
    ${all.data ? html`<${List} datasets=${all.data} active=${active} onUse=${setActive}/>` : html`<${Loading}/>`}
    <${Note}>Para usar o dataset de um colega, copie a pasta dele para <code>data/runs/</code> e recarregue a página.<//>
    <${ErrorBox} error=${d.error}/>
    ${d.data && html`
      <${Card} title="Qualidade" aside=${html`<span class="muted small">${num(d.data.rows)} currículos · ${d.data.model} · ${date(d.data.created)}</span>`}>
        <${Quality} d=${d.data}/><//>
      <${Card} title="Pares" aside=${html`<span class="muted small">clique numa linha para ver M × F, a especificação, o prompt e as checagens</span>`}>
        <${Browser} d=${d.data} onOpen=${setOpen}/><//>`}
    ${open && html`<${PairView} dataset=${active} id=${open} onClose=${() => setOpen(null)}/>`}`;
}
