// The steps not built yet: what each one will do, with what data, and what it will show.
import { html, Card, Note } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";

const PLANS = {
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
