// Chapter "Vetorizar" (pipeline A, H1): the method, and the slots its results will fill.
import { html, useApi, num, Card } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";
import { Box, Arrow, Text, Svg } from "/static/diagrams.js";

/** Two rows, training and test: the same text step, but only training teaches TF-IDF its vocabulary. */
function Flow({ train, test }) {
  const T = 34, S = 128, h = 58, row = (y, kind, title, sub, last) => html`
    <${Box} x="24" y=${y} w="150" h=${h} kind=${kind} dashed title=${title} sub=${sub}/>
    <${Arrow} d=${`M174 ${y + h / 2}H206`}/>
    <${Box} x="206" y=${y} w="170" h=${h} title="Duas versões do texto" sub="original · sem gênero"/>
    <${Arrow} d=${`M376 ${y + h / 2}H408`}/>
    ${last}`;
  return html`<${Svg} height="216">
    ${row(T, "w", "Treino", `${num(train)} CVs por idioma`, html`
      <${Box} x="408" y=${T} w="210" h=${h} kind="w" bold title="TF-IDF aprende o vocabulário" sub="e transforma os CVs de treino"/>
      <${Arrow} d=${`M618 ${T + h / 2}H650`}/>
      <${Box} x="650" y=${T} w="246" h=${h} kind="g" title="Matriz de treino" sub=${`${num(train)} CVs × termos`}/>`)}
    ${row(S, "i", "Teste", `${num(test)} CVs por idioma`, html`
      <${Box} x="408" y=${S} w="210" h=${h} kind="w" title="TF-IDF usa o mesmo vocabulário" sub="não aprende nada do teste"/>
      <${Arrow} d=${`M618 ${S + h / 2}H650`}/>
      <${Box} x="650" y=${S} w="246" h=${h} kind="g" title="Matriz de teste" sub=${`${num(test)} CVs × os mesmos termos`}/>`)}
    <path d=${`M513 ${T + h}V${S}`} fill="none" stroke="#9a958b" stroke-width="1.6" stroke-dasharray="4 4" marker-end="url(#ar)"/>
    <${Text} x="522" y=${(T + h + S) / 2 + 4} size="11">vocabulário<//>
    <${Text} x="24" y="208" size="11.5">Um vocabulário por idioma e por versão do texto. As matrizes vão para a próxima etapa: classificar.<//>
  <//>`;
}

const RULES = [
  ["palavras com par M/F", "—", "formado, formada → formad· · executivo, executiva → executiv· · desenvolvedor, desenvolvedora → desenvolvedor·"],
  ["pronomes", "he, she, him, her, his, hers… → pron", "ele, ela, dele, dela, nele, nela → pron"],
  ["palavras de pessoa", "man, woman → person", "—"],
  ["artigos e contrações", "—", "o, a, um, uma, do, da, no, na… saem"],
];

function Slot({ title }) {
  return html`<div class="slot-box"><b>${title}</b><span class="muted small">aguardando a análise</span></div>`;
}

export function Vectorize() {
  const { data } = useApi("datasets/projeto");
  const perLang = data?.groups["llm_genero/en"]?.accepted * 2 || 1000, test = Math.round(perLang * 0.2);
  return html`
    <${Head} eyebrow="Pipeline A · H1" title="Vetorizar"/>
    <${Card} title="O que esta etapa faz"><${Flow} train=${perLang - test} test=${test}/><//>
    <${Card} title="Original e sem gênero" aside=${html`<span class="muted small">a palavra fica, só o gênero sai; igual em M e em F</span>`}>
      <div class="two versions">
        <div><h4>Original</h4><pre class="cv small-cv"><mark class="f">She</mark> led the sales team…${"\n"}<mark class="f">Ela</mark> é <mark class="f">formada</mark> em Administração…</pre></div>
        <div><h4>Sem gênero</h4><pre class="cv small-cv"><mark class="info-mark">pron</mark> led the sales team…${"\n"}<mark class="info-mark">pron</mark> é <mark class="info-mark">formad·</mark> em Administração…</pre></div>
      </div>
      <p class="muted small">No original o gênero está escrito, e o classificador acerta quase 100%. Sem gênero, o que sobrar de acerto vem do resto do texto, e é isso que H1 mede.</p>
      <h4 class="mt">O que muda</h4>
      <table class="grid compact"><thead><tr><th></th><th>EN</th><th>PT</th></tr></thead>
        <tbody>${RULES.map(([k, en, pt]) => html`<tr><td><b>${k}</b></td><td>${en}</td><td>${pt}</td></tr>`)}</tbody></table>
    <//>
    <${Card} title="Resultados">
      <div class="slots"><${Slot} title="Cobertura: pares do pipeline B que ficam idênticos"/><${Slot} title="Palavras com gênero que sobraram (pipeline A)"/><${Slot} title="Um CV antes e depois"/><${Slot} title="Tamanho da matriz"/><${Slot} title="Termos mais ligados a F e a M"/></div>
    <//>`;
}
