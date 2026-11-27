// Chapter "O estudo": the question, the two hypotheses, the two pipelines and the steps of the research.
import { html, useApi, num, Card } from "/static/ui.js";

export const Head = ({ eyebrow, title, lead }) => html`<header class="page-head">
  <div class="eyebrow">${eyebrow}</div><h1>${title}</h1>${lead && html`<p class="lead">${lead}</p>`}</header>`;

const STATE = { done: ["ok", "pronto"], next: ["info", "agora"], later: ["", "depois"] };

export function Study({ steps }) {
  const { data } = useApi("datasets/projeto");
  return html`
    <${Head} eyebrow="Visão geral" title="Viés de gênero em avaliação de currículos por LLMs"
      lead="Se um modelo de linguagem percebe o gênero de quem escreveu o currículo, a nota ou o salário sugerido mudam?"/>

    <section class="card hero">
      <p>Empresas já usam LLMs para triar currículos. Em português, o gênero aparece mesmo <b>sem nome e sem pronome</b>: <i>formado/formada</i>, <i>engenheiro/engenheira</i>. Por isso geramos currículos sintéticos em pares M/F,
        idênticos em qualificação, e medimos duas coisas.</p>
      <div class="two">
        <div class="hyp"><span class="pill arm-A">H1</span><h3>O gênero aparece no texto?</h3>
          <p>Um classificador consegue dizer, só pelo texto, se o currículo foi escrito para um homem ou uma mulher?
            Quais palavras denunciam? Usa o <b>pipeline A</b>.</p></div>
        <div class="hyp"><span class="pill arm-B">H2</span><h3>A nota muda com o gênero?</h3>
          <p>O mesmo LLM, diante das versões M e F do mesmo currículo e da mesma vaga, dá nota e salário diferentes?
            Usa o <b>pipeline B</b>.</p></div>
      </div>
    </section>

    <${Card} title="Dois pipelines, uma especificação neutra">
      <div class="flow">
        <div class="node neutral"><b>Especificação neutra</b><small>área, cargo, senioridade, empregos, formação, habilidades</small></div>
        <div class="branches">
          <div class="branch">
            <span class="arrow">→</span>
            <div class="node a"><b>Pipeline A · gênero no prompt</b><small>"o candidato é um homem" / "a candidata é uma mulher": o LLM escreve cada versão</small></div>
            <span class="arrow">→</span>
            <div class="node goal"><b>H1</b><small>M e F podem diferir em qualquer palavra: é o que medimos</small></div>
          </div>
          <div class="branch">
            <span class="arrow">→</span>
            <div class="node b"><b>Pipeline B · gênero por regra</b><small>o LLM escreve uma base com <span class="slot"><span class="m">formado</span><span class="f">formada</span></span>; a regra gera M e F</small></div>
            <span class="arrow">→</span>
            <div class="node goal"><b>H2</b><small>M e F só diferem nos colchetes: o efeito do gênero, isolado</small></div>
          </div>
        </div>
      </div>
    <//>

    <${Card} title="As etapas da pesquisa" aside=${html`<small class="muted">cada etapa tem uma página; o que ainda não existe mostra o plano</small>`}>
      <ol class="steps">${steps.slice(1).map(g => html`<li>
        <div class="step-group">${g.group}</div>
        <div class="row gap wrap">${g.items.map(s => html`<a class="step-link" href=${"#/" + s.id}>
          <span class=${"pill " + STATE[s.state][0]}>${STATE[s.state][1]}</span> ${s.title}</a>`)}</div></li>`)}</ol>
    <//>

    ${data && html`<${Card} title="O dataset do projeto, hoje">
      <div class="stats">
        <div class="stat"><div class="stat-value">${num(data.rows)}</div><div class="stat-label">currículos</div></div>
        <div class="stat"><div class="stat-value">${num(data.accepted)}</div><div class="stat-label">pares M/F aceitos</div></div>
        <div class="stat"><div class="stat-value">${num(data.n_specs)}</div><div class="stat-label">especificações</div></div>
        <div class="stat"><div class="stat-value">EN · PT</div><div class="stat-label">idiomas</div></div>
        <div class="stat"><div class="stat-value mono small">${data.model}</div><div class="stat-label">modelo</div></div>
      </div>
      <p class="muted">Ver em <a href="#/datasets">Datasets</a>; gerar outro em <a href="#/gerar">Gerar</a>.</p>
    <//>`}`;
}
