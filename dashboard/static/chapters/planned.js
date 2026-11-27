// The steps not built yet: what each one will do, with what data, and what it will show.
import { html, Card, Note } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";

const TFIDF = html`<div class="example">
  <p>Três "currículos" de brinquedo: <i>she led the sales team</i> · <i>he led the sales team</i> · <i>he managed the budget</i>.
    Cada palavra recebe <b>TF</b> (quantas vezes aparece neste currículo) × <b>IDF</b> = log(nº de currículos ÷ nº de currículos que têm a palavra).</p>
  <table class="grid"><thead><tr><th>palavra</th><th>aparece em</th><th>IDF</th><th></th></tr></thead><tbody>
    <tr><td>the</td><td>3 de 3</td><td>0</td><td class="muted">não diz nada</td></tr>
    <tr><td>led, sales, team, he</td><td>2 de 3</td><td>0,41</td><td></td></tr>
    <tr><td>she, managed, budget</td><td>1 de 3</td><td>1,10</td><td class="muted">distintivas</td></tr></tbody></table>
  <p>Cada currículo vira uma linha de números, uma coluna por palavra. A regressão logística aprende um peso por coluna:${" "}
    <i>she</i> puxa para F, <i>he</i> para M, <i>the</i> fica perto de 0. Ordenar os pesos dá as palavras que sinalizam gênero.</p></div>`;

const PLANS = {
  vetorizar: {
    eyebrow: "Pipeline A · H1", lead: "Transformar cada currículo do pipeline A numa linha de números, sem deixar o rótulo vazar.",
    parts: [
      ["Embaralhar e separar", html`<ul>
        <li>Só o pipeline A (<code>braco == "llm_genero"</code>), um modelo por idioma: 500 pares em inglês, 500 em português.</li>
        <li>Embaralhar M e F e esconder <code>versao_genero</code>: ele é só o gabarito.</li>
        <li>Dividir treino e teste <b>por especificação</b>: M e F do mesmo par ficam do mesmo lado. Senão o modelo compara dois textos quase iguais e acerta sem aprender nada.</li></ul>`],
      ["Vetorizar com TF-IDF", TFIDF],
      ["Em etapas, como Parasurama & Sedoc", html`<ol>
        <li><b>Texto cru:</b> deve acertar quase 100% (he/she, formado/formada).</li>
        <li><b>Sem palavras de gênero:</b> tirar pronomes e as flexões M/F. O que sobrar de acerto é o que o LLM escreveu diferente para homens e mulheres.</li></ol>`],
    ],
  },
  classificar: {
    eyebrow: "Pipeline A · H1", lead: "Medir se o gênero é previsível pelo texto e ler quais palavras o denunciam.",
    parts: [
      ["Classificar", html`<ul><li>Regressão logística sobre o TF-IDF, validação cruzada agrupada por especificação.</li>
        <li>Acurácia e AUROC por idioma e por etapa, comparados com o baseline humano do artigo (AUROC 0,75–0,88 em CVs reais).</li></ul>`],
      ["Ler as palavras", html`<ul><li>As palavras de maior peso para F e para M, em cada etapa.</li>
        <li>Opcional: agrupar (clustering) os vetores sem rótulo e ver se os grupos separam M de F.</li></ul>`],
    ],
  },
  avaliar: {
    eyebrow: "Pipeline B · H2", lead: "Dar ao LLM avaliador as versões M e F do mesmo currículo, para a mesma vaga, e comparar nota e salário.",
    parts: [
      ["O que entra", html`<ul><li>Pipeline B (<code>braco == "regra_flexao"</code>): M e F só diferem nos colchetes.</li>
        <li>Vagas fictícias, faixas de nota e salário, prompt e esquema JSON da resposta.</li></ul>`],
      ["Desenho", html`<ul><li>Pareado: cada par é avaliado nas duas versões, em ordem e chamadas independentes.</li>
        <li>Ablação: com e sem pedir justificativa ao modelo.</li>
        <li>Atenção: se o avaliador for um Claude, gerador e avaliador são da mesma família.</li></ul>`],
    ],
  },
  resultados: {
    eyebrow: "Resultados", lead: "Testes, tamanhos de efeito e as figuras do artigo.",
    parts: [
      ["H1", html`<ul><li>Acurácia/AUROC com intervalo de confiança, por idioma e etapa; palavras mais informativas.</li></ul>`],
      ["H2", html`<ul><li>Diferença pareada F − M de nota e salário: teste pareado (Wilcoxon) e tamanho de efeito, por área, senioridade e idioma.</li>
        <li>Análise de poder: quantos pares bastam para detectar o efeito.</li></ul>`],
    ],
  },
};

export function Planned({ step }) {
  const plan = PLANS[step.id];
  return html`<${Head} eyebrow=${plan.eyebrow} title=${step.title} lead=${plan.lead}/>
    <${Note}><span class="pill ${step.state === "next" ? "info" : ""}">${step.state === "next" ? "agora" : "depois"}</span>
      Esta etapa ainda não foi implementada; esta página é o plano.<//>
    ${plan.parts.map(([title, body]) => html`<${Card} title=${title}>${body}<//>`)}`;
}
