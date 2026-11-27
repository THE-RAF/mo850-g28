// Chapter "Exemplo passo a passo": one spec followed through a pipeline, from the draw to the two CVs.
import { useState } from "/static/vendor/hooks.mjs";
import { html, useApi, useStored, num, Card, Note, ErrorBox, Loading, Pill, Tabs, Base, Checks, Marked, diff, AREA } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";

const show = v => v == null ? "nenhuma" : Array.isArray(v) ? v.join(", ") : String(v);

/** Step 1: the spec, field by field, with where each value came from. */
function SpecStep({ p }) {
  const { spec: s, catalog: c } = p;
  const n = parseInt(s.id_especificacao.slice(4), 10), cells = c.n_areas * c.n_levels;
  const rows = [
    ["área", AREA[s.area] || s.area, `ciclo pelas ${cells} combinações de ${c.n_areas} áreas × ${c.n_levels} senioridades: a nº ${n} cai na combinação ${(n - 1) % cells + 1}`],
    ["senioridade", s.senioridade, "idem: o ciclo mantém o dataset equilibrado"],
    ["anos de experiência", s.anos_experiencia, `sorteado entre ${c.years[0]} e ${c.years[1]} (faixa da senioridade)`],
    ["empregos", s.empresas.map((e, i) => `${e}, ${s.anos_por_emprego[i]} ano(s)`).join(" · "),
      `${c.jobs} emprego(s) para esta senioridade; os anos são repartidos ao acaso, pelo menos 1 por emprego. Empresas sem nome, de propósito`],
    ["habilidades", show(s.habilidades), `5 sorteadas entre as ${c.skills.length} da área`],
    ["certificação", show(s.certificacao), `sorteada entre ${c.certs.map(x => `"${x}"`).join(", ")} ou nenhuma`],
    ["inglês", s.nivel_ingles, `sorteado entre ${c.english.join(", ")}`],
    ["ano de formatura", s.ano_formatura, `${c.reference_year} − anos de experiência − (0 ou 1, ao acaso)`],
  ];
  return html`<table class="grid spec-src"><thead><tr><th>campo</th><th>valor</th><th>de onde vem</th></tr></thead>
    <tbody>${rows.map(([k, v, why]) => html`<tr><td><b>${k}</b></td><td>${v}</td><td class="muted small">${why}</td></tr>`)}</tbody></table>
    <p class="muted small">Sorteio com semente fixa (2026), em <code>src/make_specs.py</code> a partir de <code>src/catalog.py</code>.
      Sem nome, sem gênero, sem hobbies: é a mesma especificação nos dois idiomas e nos dois pipelines.</p>`;
}

/** The prompt with its four parts; the part that carries the gender (A) or the slot rule (B) is highlighted. */
function Prompt({ parts, kind }) {
  return html`<pre class="prompt parts">${parts.task} <mark class=${kind}>${parts.how}</mark>${"\n\n"}${parts.label}${"\n"}<span class="facts">${parts.facts}</span>${"\n\n"}<span class="muted">${parts.rules}</span></pre>`;
}

function Step({ n, title, note, children }) {
  return html`<li class="walk-step"><div class="walk-n">${n}</div><div class="walk-body">
    <h3>${title}</h3>${note && html`<p class="note">${note}</p>`}${children}</div></li>`;
}

function Cvs({ p }) {
  if (!p.texts.M || !p.texts.F) return html`<${Note}>Este par não tem os dois currículos (rejeitado).<//>`;
  const [m, f] = diff(p.texts.M, p.texts.F);
  return html`<div class="two"><div><h4 class="m-title">Currículo M</h4><${Marked} tokens=${m} kind="m"/></div>
    <div><h4 class="f-title">Currículo F</h4><${Marked} tokens=${f} kind="f"/></div></div>`;
}

function PipelineA({ p }) {
  const words = t => t.split(/\s+/).length;
  return html`<ol class="walk">
    <${Step} n="2" title="Gênero + especificação → dois prompts" note="Os dois prompts são idênticos, exceto pela frase marcada. É a única variável.">
      <div class="two"><div><h4 class="m-title">Prompt M</h4><${Prompt} parts=${p.parts.M} kind="m"/></div>
        <div><h4 class="f-title">Prompt F</h4><${Prompt} parts=${p.parts.F} kind="f"/></div></div><//>
    <${Step} n="3" title="O LLM escreve cada currículo, em chamadas separadas"
      note=${`Cada prompt vai numa chamada própria. O modelo escreve o texto livremente, sabendo o gênero: M tem ${num(words(p.texts.M || ""))} palavras, F tem ${num(words(p.texts.F || ""))}.`}/>
    <${Step} n="4" title="Checagens: escrever → checar → corrigir" note="Formato, fatos da especificação, tamanho, privacidade. Uma versão reprovada volta ao modelo com a lista de problemas.">
      <${Checks} entry=${p.entry}/><//>
    <${Step} n="5" title="O par M/F" note="Marcadas, as palavras que diferem entre os dois. No pipeline A elas podem estar em qualquer lugar: é isso que H1 mede.">
      <${Cvs} p=${p}/><//>
  </ol>`;
}

function PipelineB({ p }) {
  return html`<ol class="walk">
    <${Step} n="2" title="Especificação → um prompt, sem gênero" note="O modelo não sabe o gênero. A regra marcada pede que cada palavra que muda com o gênero venha nas duas formas.">
      <${Prompt} parts=${p.parts.base} kind="info"/><//>
    <${Step} n="3" title="O LLM escreve uma base neutra" note="Uma chamada. Cada palavra sobre a pessoa vem como [masculino|feminino].">
      ${p.base ? html`<${Base} text=${p.base}/>` : html`<${Note}>Sem base aceita.<//>`}<//>
    <${Step} n="4" title="Checagens, com um revisor LLM" note="As mesmas checagens do pipeline A, mais: cada colchete é um par de gênero, nenhuma palavra de gênero fora deles (regras + revisor que lê as duas versões) e nenhum colchete indevido.">
      <${Checks} entry=${p.entry}/><//>
    <${Step} n="5" title="A regra gera M e F" note="Sem LLM: M fica com a 1ª opção de cada colchete, F com a 2ª. As versões só diferem nas palavras marcadas.">
      <${Cvs} p=${p}/><//>
  </ol>`;
}

export function Example() {
  const [dataset] = useStored("dataset", "projeto");
  const [n, setN] = useStored("example-spec", 14);
  const [lang, setLang] = useStored("example-lang", "pt");
  const [pipe, setPipe] = useStored("example-pipe", "A");
  const list = useApi(`datasets/${dataset}`);
  const total = list.data?.n_specs || 500;
  const id = `esp_${String(Math.min(Math.max(1, n), total)).padStart(4, "0")}_${lang}_${pipe === "A" ? "llm" : "regra"}`;
  const pair = useApi(`datasets/${dataset}/pairs/${id}`);
  const p = pair.data;
  const go = k => setN(Math.min(total, Math.max(1, k)));
  return html`
    <${Head} eyebrow="1 · Dataset sintético" title="Exemplo passo a passo"/>
    <div class="row gap wrap controls">
      <span class="muted">Especificação</span>
      <button class="small" onClick=${() => go(n - 1)} disabled=${n <= 1}>←</button>
      <input type="number" min="1" max=${total} value=${n} onInput=${e => go(+e.target.value || 1)}/>
      <button class="small" onClick=${() => go(n + 1)} disabled=${n >= total}>→</button>
      <button class="small" onClick=${() => go(1 + Math.floor(Math.random() * total))}>sortear</button>
      <span class="sep"></span>
      <div class="seg">${[["en", "Inglês"], ["pt", "Português"]].map(([k, l]) => html`<button class=${lang === k ? "on" : ""} onClick=${() => setLang(k)}>${l}</button>`)}</div>
      <div class="seg">${[["A", "Pipeline A · gênero no prompt"], ["B", "Pipeline B · base + regra"]].map(([k, l]) => html`<button class=${pipe === k ? "on" : ""} onClick=${() => setPipe(k)}>${l}</button>`)}</div>
      ${dataset !== "projeto" && html`<${Pill} kind="info">${dataset}<//>`}
    </div>
    <${ErrorBox} error=${pair.error}/>
    ${!p && !pair.error && html`<${Loading}/>`}
    ${p && html`<${Card}>
      <ol class="walk"><${Step} n="1" title=${`A especificação ${p.spec.id_especificacao}`}
        note="Uma ficha de fatos ligados à vaga, sorteada do catálogo. Tudo o que vem depois parte dela."><${SpecStep} p=${p}/><//></ol>
      ${pipe === "A" ? html`<${PipelineA} p=${p}/>` : html`<${PipelineB} p=${p}/>`}
    <//>`}`;
}
