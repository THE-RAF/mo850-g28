// Chapter "Vetorizar" (pipeline A, H1): how TF-IDF turns each CV into numbers, its settings, and the result slots.
import { html, useApi, num, Card } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";
import { Box, Arrow, Text, Svg } from "/static/diagrams.js";

/** Two rows, training and test: only training teaches TF-IDF its vocabulary. */
function Flow({ train, test }) {
  const T = 34, S = 128, h = 58, row = (y, kind, title, sub, last) => html`
    <${Box} x="24" y=${y} w="190" h=${h} kind=${kind} dashed title=${title} sub=${sub}/>
    <${Arrow} d=${`M214 ${y + h / 2}H246`}/>
    ${last}`;
  return html`<${Svg} height="216">
    ${row(T, "w", "Treino", `${num(train)} CVs · original e neutralizado`, html`
      <${Box} x="246" y=${T} w="300" h=${h} kind="w" bold title="TF-IDF aprende o vocabulário e os pesos" sub="e transforma os CVs de treino"/>
      <${Arrow} d=${`M546 ${T + h / 2}H578`}/>
      <${Box} x="578" y=${T} w="318" h=${h} kind="g" title="Matriz de treino" sub=${`${num(train)} CVs × termos`}/>`)}
    ${row(S, "i", "Teste", `${num(test)} CVs · original e neutralizado`, html`
      <${Box} x="246" y=${S} w="300" h=${h} kind="w" title="TF-IDF usa o mesmo vocabulário e pesos" sub="não aprende nada do teste"/>
      <${Arrow} d=${`M546 ${S + h / 2}H578`}/>
      <${Box} x="578" y=${S} w="318" h=${h} kind="g" title="Matriz de teste" sub=${`${num(test)} CVs × os mesmos termos`}/>`)}
    <path d=${`M396 ${T + h}V${S}`} fill="none" stroke="#9a958b" stroke-width="1.6" stroke-dasharray="4 4" marker-end="url(#ar)"/>
    <${Text} x="404" y=${(T + h + S) / 2 + 4} size="11">vocabulário e pesos<//>
    <${Text} x="24" y="208" size="11.5">Feito 4 vezes: 2 idiomas × 2 versões do texto. As matrizes vão para a próxima etapa: classificar.<//>
  <//>`;
}

// The toy example: three tiny CVs, the weight of each word, and the matrix they become.
const DOCS = [["CV 1", "she led the sales team"], ["CV 2", "he led the sales team"], ["CV 3", "he managed the budget"]];
const WORDS = [["she", 1, "1,10"], ["he", 2, "0,41"], ["led", 2, "0,41"], ["sales", 2, "0,41"], ["team", 2, "0,41"],
               ["managed", 1, "1,10"], ["budget", 1, "1,10"], ["the", 3, "0"]];
const IDF = Object.fromEntries(WORDS.map(([w, , idf]) => [w, idf]));

function Toy() {
  return html`<div class="toy">
    <div><h4>1 · Exemplo com três CVs de uma frase</h4>
      <table class="grid compact">${DOCS.map(([n, t]) => html`<tr><td><b>${n}</b></td><td><i>${t}</i></td></tr>`)}</table></div>
    <div><h4>2 · O peso de cada palavra (IDF)</h4>
      <table class="grid compact"><thead><tr><th>palavra</th><th>em quantos CVs</th><th>peso</th></tr></thead>
        <tbody>${WORDS.map(([w, n, idf]) => html`<tr><td>${w}</td><td>${n} de 3</td><td><b>${idf}</b></td></tr>`)}</tbody></table>
      <p class="muted small">peso = log(3 ÷ em quantos CVs). Palavra em todo CV (the) pesa 0; palavra rara pesa mais.</p></div>
    <div><h4>3 · Cada CV vira uma linha de números</h4>
      <table class="grid compact heat"><thead><tr><th></th>${WORDS.map(([w]) => html`<th>${w}</th>`)}</tr></thead>
        <tbody>${DOCS.map(([n, t]) => html`<tr><td><b>${n}</b></td>${WORDS.map(([w]) => {
          const v = t.split(" ").includes(w) ? IDF[w] : ""; const strong = v && v !== "0" && v !== "0,41";
          return html`<td class=${v ? (strong ? "hot" : v === "0" ? "" : "warm") : "empty"}>${v}</td>`; })}</tr>`)}</tbody></table>
      <p class="muted small">Cada coluna é um termo do vocabulário. O classificador aprende com essas linhas; o texto em si ele nunca vê.</p></div>
  </div>`;
}

/** The settings of the real TF-IDF, each with its reason. */
const SETTINGS = [
  ["Termos", "palavras e pares de palavras", "\"sales team\" diz mais que \"sales\" e \"team\" separados"],
  ["Termos raros", "só entram termos que aparecem em pelo menos 2 CVs de treino", "termo de um CV só não ajuda a generalizar; corta ruído"],
  ["Repetição", "contagem amortecida: 1 + log(vezes no CV)", "repetir uma palavra 10 vezes não pode pesar 10 vezes"],
  ["Tamanho do CV", "cada linha é normalizada (vetor de comprimento 1)", "CV longo e CV curto ficam comparáveis; sênior não vira \"outro gênero\""],
  ["Maiúsculas", "tudo em minúsculas", "\"Sales\" e \"sales\" são o mesmo termo"],
  ["Onde aprende", "só no treino; um vocabulário por idioma e por versão", "o teste tem que ser novo para o modelo"],
];

const Slot = ({ title }) => html`<div class="slot-box"><b>${title}</b><span class="muted small">aguardando a análise</span></div>`;

export function Vectorize() {
  const { data } = useApi("datasets/projeto");
  const perLang = data?.groups["llm_genero/en"]?.accepted * 2 || 1000, test = Math.round(perLang * 0.2);
  return html`
    <${Head} eyebrow="Pipeline A · H1" title="Vetorizar"/>
    <${Card} title="O que esta etapa faz"><${Flow} train=${perLang - test} test=${test}/><//>
    <${Card} title="Como o TF-IDF transforma um CV em números"><${Toy}/><//>
    <${Card} title="Configuração" aside=${html`<span class="muted small">scikit-learn, <code>TfidfVectorizer</code></span>`}>
      <table class="grid settings"><thead><tr><th></th><th>valor</th><th>por quê</th></tr></thead>
        <tbody>${SETTINGS.map(([k, v, why]) => html`<tr><td><b>${k}</b></td><td>${v}</td><td class="muted small">${why}</td></tr>`)}</tbody></table>
    <//>
    <${Card} title="Resultados" aside=${html`<span class="muted small"><code>src/h1_vectorize.py</code></span>`}>
      <div class="slots"><${Slot} title="Tamanho de cada matriz (CVs × termos)"/><${Slot} title="Termos mais ligados a F e a M, no treino"/><${Slot} title="Um CV de teste como linha de números"/></div>
    <//>`;
}
