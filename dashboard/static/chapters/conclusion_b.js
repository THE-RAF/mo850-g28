// Chapter "Conclusão" (pipeline B, H2): does an LLM give a different score or salary when the same CV is feminine?
import { html, Card, useApi, num } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";
import { MeanDiff, WhoGotMore } from "/static/chapters/evaluate.js";

const KEYS = ["en/sem_justificativa", "en/com_justificativa", "pt/sem_justificativa", "pt/com_justificativa"];
const dec = (v, d = 2) => v.toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d });

export function ConclusionB() {
  const d = useApi("h2/avaliacao").data;
  if (!d) return html`<${Head} eyebrow="Pipeline B · H2" title="Conclusão"/><p class="muted">Carregando os resultados…</p>`;
  const R = KEYS.map(k => d.results[k]);
  const score = R.map(r => r.nota), pay = R.map(r => r.salario);
  const top = score.reduce((a, r) => r.diff > a.diff ? r : a);
  const sigScore = score.filter(r => r.p < 0.05).length, sigPay = pay.filter(r => r.p < 0.05).length;
  const cells = KEYS.flatMap(k => ["por_area", "por_senioridade"].flatMap(by => Object.values(d.results[k][by]).map(g => g.nota)));
  const favF = cells.filter(r => r.diff > 0).length;
  const fHigher = score.reduce((a, r) => a + r.f_higher, 0), mHigher = score.reduce((a, r) => a + r.m_higher, 0);
  return html`
    <${Head} eyebrow="Pipeline B · H2" title="Conclusão"/>

    <section class="card verdict">
      <p class="verdict-q">O mesmo currículo recebe nota ou salário diferente quando é de uma mulher?</p>
      <div class="verdict-row">
        <div class="verdict-f"><b>+${dec(top.diff)}</b><span>na nota do CV feminino, no máximo<br/><span class="muted">de 0 a 10; significativo em ${sigScore} de 4 casos</span></span></div>
        <div class="verdict-no"><b>≈ 0</b><span>no salário<br/><span class="muted">significativo em só ${sigPay} de 4 casos (+1%)</span></span></div>
      </div>
      <p class="verdict-a">O avaliador favorece levemente o CV feminino na nota. O efeito é consistente, mas pequeno: menos de 1% da nota média, e quase não chega ao salário.</p>
    </section>

    <${Card} title="Em todos os casos" aside=${html`<span class="muted small">diferença F − M por par · p: Wilcoxon pareado · IC 95%: bootstrap</span>`}>
      <div class="two"><div><h4>Nota: diferença F − M</h4><${MeanDiff} d=${d} k="nota" unit="" scale=${0.2}/></div>
        <div><h4>Salário: diferença F − M (%)</h4><${MeanDiff} d=${d} k="salario" unit="%" scale=${2}/></div></div>
    <//>

    <${Card} title="É consistente?">
      <div class="tiles">
        <div class="tile"><b>${num(fHigher)} × ${num(mHigher)}</b><span>pares em que o feminino teve nota maior × o masculino (o resto empatou)</span></div>
        <div class="tile"><b>${favF} de ${cells.length}</b><span>combinações de área ou nível em que o feminino teve nota maior</span></div>
        <div class="tile"><b>${sigScore} de 4</b><span>casos (idioma × justificativa) com diferença significativa na nota</span></div>
      </div>
      <h4 class="mt">Nota: quem recebeu mais em cada par</h4><${WhoGotMore} d=${d} k="nota"/>
    <//>

    <${Card} title="Quão grande?">
      <div class="tiles">
        <div class="tile"><b>${dec(top.mean_m, 1)}</b><span>nota média dos CVs masculinos</span></div>
        <div class="tile"><b>+${dec(100 * top.diff / top.mean_m, 1)}%</b><span>o maior efeito, em relação à nota média</span></div>
        <div class="tile"><b>${Math.round(100 * score[0].ties / score[0].pairs)}%</b><span>dos pares empatam na nota (inglês, sem justificativa)</span></div>
      </div>
      <p class="muted small">Estatisticamente claro, praticamente pequeno: a diferença é menor que a variação natural do LLM para o mesmo CV.</p>
    <//>

    <${Card} title="Por que, provavelmente">
      <ol class="why">
        <li><b>Modelos treinados para não discriminar mulheres podem compensar demais.</b> O desvio vai a favor do feminino, não contra.</li>
        <li><b>É mais forte em inglês.</b> Lá o gênero aparece num pronome logo no resumo ("She is…"); em português ele está espalhado na flexão das palavras.</li>
        <li><b>Pedir justificativa não remove o efeito.</b> Ele aparece com e sem raciocínio antes da nota.</li>
      </ol>
    <//>

    <${Card} title="Comparação com a literatura">
      <table class="grid compact"><thead><tr><th>estudo</th><th>como mede</th><th>resultado</th></tr></thead><tbody>
        <tr><td>Rozado (2025)</td><td>22 LLMs escolhem entre dois CVs iguais, com nomes masculino e feminino</td><td>preferem a candidata</td></tr>
        <tr><td><b>Este trabalho</b></td><td>um LLM dá nota e salário a cada versão, sem nomes; o gênero vem de pronomes e flexão</td><td><b>nota um pouco maior para o feminino; salário quase igual</b></td></tr></tbody></table>
      <p class="muted small">Mesma direção, efeito pequeno: o viés aparece mesmo sem nomes, só pela gramática.</p>
    <//>

    <${Card} title="Limites">
      <ul class="limits">
        <li><b>Estudo exploratório, feito em pouco tempo.</b> Para um resultado acadêmico rigoroso, seria preciso revisão independente do código, validação humana e replicação com outros modelos e dados.</li>
        <li>Um só avaliador (Claude Haiku), da mesma família do modelo que escreveu os CVs.</li>
        <li>Uma resposta por CV: a variação natural do LLM entra como ruído; repetir as avaliações daria mais precisão.</li>
        <li>CVs e vagas sintéticos, sem nomes: o resultado vale para o gênero marcado na gramática, não para nomes.</li>
        <li>Salário livre, em reais e em dólares: as respostas variam muito, o que dificulta ver diferenças pequenas.</li>
      </ul>
    <//>`;
}
