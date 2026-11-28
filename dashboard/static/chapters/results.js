// Chapter "Resultados": the whole study, both hypotheses, what they mean and how far they go.
import { html, Card, useApi, num } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";
import { Box, Arrow, Text, Svg, elbow } from "/static/diagrams.js";

const pct = v => `${Math.round(v * 100)}%`;
const dec = (v, d = 2) => v.toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d });

/** The study in one picture: one neutral spec feeds both pipelines, each answering its hypothesis. */
function StudyFlow({ h1, h2 }) {
  const A = 30, B = 150, h = 64;
  return html`<${Svg} height="250">
    <${Box} x="24" y="88" w="170" h=${h} kind="n" dashed title="500 especificações" sub="sem nome, sem gênero"/>
    <${Arrow} d=${elbow(194, 120, 226, A + h / 2)}/><${Arrow} d=${elbow(194, 120, 226, B + h / 2)}/>
    <${Box} x="226" y=${A} w="210" h=${h} title="Pipeline A" sub="o LLM escreve sabendo o gênero"/>
    <${Arrow} d=${`M436 ${A + h / 2}H466`}/>
    <${Box} x="466" y=${A} w="190" h=${h} title="Classificar" sub="sem as palavras de gênero"/>
    <${Arrow} d=${`M656 ${A + h / 2}H686`}/>
    <${Box} x="686" y=${A} w="210" h=${h} kind="g" bold title=${`H1: ${h1}`} sub="o conteúdo é o mesmo"/>
    <${Box} x="226" y=${B} w="210" h=${h} title="Pipeline B" sub="o mesmo texto, só muda o gênero"/>
    <${Arrow} d=${`M436 ${B + h / 2}H466`}/>
    <${Box} x="466" y=${B} w="190" h=${h} title="Avaliar" sub="nota e salário de cada versão"/>
    <${Arrow} d=${`M656 ${B + h / 2}H686`}/>
    <${Box} x="686" y=${B} w="210" h=${h} kind="i" bold title=${`H2: ${h2}`} sub="nota levemente maior para o feminino"/>
    <${Text} x="24" y="240" size="11.5">4.000 currículos em inglês e português, escritos e avaliados pelo Claude Haiku.<//>
  <//>`;
}

export function Results() {
  const lr = useApi("h1/classificacao").data, ev = useApi("h2/avaliacao").data, ne = useApi("h1/neutralizacao").data;
  const cl = useApi("h1/agrupamento").data, search = useApi("h1-busca").data;
  const neutral = lr ? (lr.languages.en.neutralizado.accuracy + lr.languages.pt.neutralizado.accuracy) / 2 : null;
  const original = lr ? (lr.languages.en.original.accuracy + lr.languages.pt.original.accuracy) / 2 : null;
  const score = ev ? ["en/sem_justificativa", "en/com_justificativa", "pt/sem_justificativa", "pt/com_justificativa"].map(k => ev.results[k].nota) : [];
  const top = score.length ? score.reduce((a, r) => r.diff > a.diff ? r : a) : null;
  return html`
    <${Head} eyebrow="Resultados" title="O que o estudo encontrou"/>

    <div class="two hyps answers">
      <div class="hyp"><span class="pill arm-A">H1 · pipeline A</span><h3>O gênero aparece no texto?</h3>
        <div class="answer-row"><b>${original ? pct(original) : "~90%"}</b><span>de acerto com as palavras de gênero</span></div>
        <div class="answer-row no"><b>${neutral ? pct(neutral) : "~52%"}</b><span>sem elas: o nível do chute</span></div>
        <p>Sim, mas só pelas palavras de gênero. O conteúdo escrito para homens e mulheres é praticamente o mesmo.</p></div>
      <div class="hyp"><span class="pill arm-B">H2 · pipeline B</span><h3>A nota muda com o gênero?</h3>
        <div class="answer-row f"><b>${top ? `+${dec(top.diff)}` : "+0,07"}</b><span>na nota do CV feminino, de 0 a 10 (no máximo)</span></div>
        <div class="answer-row no"><b>≈ 0</b><span>no salário</span></div>
        <p>Um pouco, e a favor do feminino. Consistente, mas pequeno: menos de 1% da nota.</p></div>
    </div>

    <${Card} title="O estudo em um diagrama"><${StudyFlow} h1="só pela gramática" h2="um pouco"/><//>

    <${Card} title="O que isso significa">
      <ol class="why">
        <li><b>Em português, o currículo sempre revela o gênero.</b> Tirar o gênero mexeu em ${ne ? num(ne.languages.pt.rule_counts["3"]) : "42.557"} artigos e só ${ne ? num(ne.languages.pt.rule_counts["1"] || 0) : "3"} pronomes.
          Auditorias que só trocam nomes deixam passar esse sinal.</li>
        <li><b>O LLM que escreve não inventa diferenças de conteúdo.</b> As duas versões do mesmo candidato são quase o mesmo texto
          (semelhança ${cl ? dec(cl.languages.pt.similarity.twin) : "0,98"}); sem as palavras de gênero, o melhor de 101 modelos acerta no máximo ${search ? pct(Math.max(search.en.single.acc, search.pt.single.acc)) : "55%"}.</li>
        <li><b>O LLM que avalia reage ao gênero, e a favor das mulheres.</b> O desvio é sistemático, mas pequeno perto da variação natural das respostas.
          Na direção, concorda com estudos recentes; no tamanho, não mudaria uma decisão sozinho.</li>
      </ol>
    <//>

    <${Card} title="Números-chave">
      <div class="tiles">
        <div class="tile"><b>4.000</b><span>currículos sintéticos, em 2.000 pares masculino/feminino</span></div>
        <div class="tile"><b>8 de 8</b><span>áreas encontradas sem rótulo: os dados têm estrutura</span></div>
        <div class="tile"><b>${"< US$ 10"}</b><span>de API no estudo inteiro, tudo em cache e reproduzível</span></div>
      </div>
    <//>

    <${Card} title="Limites">
      <ul class="limits">
        <li><b>Estudo exploratório, feito em pouco tempo.</b> Para um resultado acadêmico rigoroso, seria preciso revisão independente do código, validação humana e replicação.</li>
        <li>Um só modelo escreve e avalia (Claude Haiku); outros LLMs podem se comportar diferente.</li>
        <li>CVs e vagas sintéticos e sem nomes: o gênero vem só da gramática e dos pronomes.</li>
        <li>Uma resposta por CV: repetir as avaliações daria mais precisão para efeitos pequenos.</li>
      </ul>
    <//>

    <${Card} title="Próximos passos">
      <ul class="limits">
        <li>Repetir H2 com outros avaliadores (outros modelos e empresas) e várias respostas por CV.</li>
        <li>Testar CVs reais e nomes, para comparar o peso do nome com o da gramática.</li>
        <li>Medir o efeito em decisões: com que frequência a ordem entre candidatos muda.</li>
      </ul>
    <//>`;
}
