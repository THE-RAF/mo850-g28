// Chapter "O estudo": the two hypotheses, the two pipelines, what the dataset is made of and the research steps.
import { useState } from "/static/vendor/hooks.mjs";
import { html, useApi, Card, Tabs } from "/static/ui.js";
import { DatasetTree, StepsFlow, Raw } from "/static/diagrams.js";

export const Head = ({ eyebrow, title, lead }) => html`<header class="page-head">
  <div class="eyebrow">${eyebrow}</div><h1>${title}</h1>${lead && html`<p class="lead">${lead}</p>`}</header>`;

const LABEL = {
  area: "área", senioridade: "senioridade", anos_experiencia: "anos de experiência", anos_por_emprego: "anos por emprego",
  empresas: "empresas", habilidades: "habilidades", certificacao: "certificação", nivel_ingles: "inglês", ano_formatura: "ano de formatura",
};

function Spec({ spec }) {
  const show = v => v == null ? "—" : Array.isArray(v) ? v.join(", ") : String(v);
  return html`<table class="kv">${Object.entries(LABEL).map(([k, label]) => html`<tr><th>${label}</th><td>${show(spec[k])}</td></tr>`)}</table>`;
}

export function Study({ steps }) {
  const { data } = useApi("datasets/projeto");
  const figs = useApi("diagrams");
  const pair = useApi("datasets/projeto/pairs/esp_0001_en_llm");
  const [pipe, setPipe] = useState("A");
  return html`
    <${Head} eyebrow="Visão geral" title="Viés de gênero em avaliação de currículos por LLMs"/>

    <div class="two hyps">
      <div class="hyp"><span class="pill arm-A">H1 · pipeline A</span><h3>O gênero aparece no texto?</h3>
        <p>Só pelo texto, um classificador diz se o currículo foi escrito para um homem ou uma mulher? Quais palavras denunciam?</p></div>
      <div class="hyp"><span class="pill arm-B">H2 · pipeline B</span><h3>A nota muda com o gênero?</h3>
        <p>Diante das versões M e F do mesmo currículo, para a mesma vaga, o LLM dá nota e salário diferentes?</p></div>
    </div>

    <${Card} title="Os dois pipelines">
      ${figs.data && html`<${Raw} svg=${figs.data.overview}/>
        <${Tabs} tabs=${[["A", "Pipeline A em detalhe"], ["B", "Pipeline B em detalhe"]]} value=${pipe} onChange=${setPipe}/>
        <${Raw} svg=${figs.data[pipe]}/>`}
    <//>

    ${data && html`<${Card} title="O dataset">
      <${DatasetTree} d=${data}/>
      <div class="spec-explain">
        <div><h4>O que é uma especificação</h4>
          <p>A ficha neutra de um candidato: só o que importa para a vaga. Não tem nome, gênero, hobbies nem traços pessoais.
            As ${data.n_specs} especificações são sorteadas com semente fixa, equilibradas em 8 áreas × 3 senioridades.
            Todos os currículos que saem dela têm exatamente esses fatos.</p>
          <p class="muted small">Ver todas, e os currículos de cada uma, em <a href="#/datasets">Datasets</a>.</p></div>
        <div><h4>Exemplo: esp_0001</h4>${pair.data && html`<${Spec} spec=${pair.data.spec}/>`}</div>
      </div>
    <//>`}

    <${Card}><${StepsFlow} steps=${steps}/><//>`;
}
