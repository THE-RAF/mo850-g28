// The steps not built yet: what each one will do, with what data, and what it will show.
import { html, Card, Note } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";

const PLANS = {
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
