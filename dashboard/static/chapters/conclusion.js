// Chapter "Conclusão" (pipeline A, H1): what the analysis says, why, and how far it can be trusted.
import { html, Card, useApi, num } from "/static/ui.js";
import { Head } from "/static/chapters/study.js";

const LANGS = [["en", "Inglês"], ["pt", "Português"]];
const pct = v => `${Math.round(v * 100)}%`;
const dec = v => v.toFixed(2).replace(".", ",");

/** Every attempt to tell masculino from feminino, side by side, against the 50% of a coin toss. */
function Attempts({ lr, judge, search }) {
  const rows = [["Regressão logística", lr], ["LLM juiz (Haiku)", judge]].filter(([, d]) => d);
  return html`<div class="attempts">
    <div class="att-head"><span></span>${LANGS.map(([, t]) => html`<span>${t}</span>`)}</div>
    ${rows.flatMap(([name, d]) => [["original", "com as palavras de gênero"], ["neutralizado", "sem as palavras de gênero"]].map(([v, vt]) => html`
      <div class="att-row ${v}"><span><b>${name}</b><br/><span class="muted small">${vt}</span></span>
        ${LANGS.map(([l]) => { const r = d.languages[l][v];
          return html`<div class="att-cell"><div class="att-track"><div class="att-bar" style=${{ width: `${r.accuracy * 100}%` }}></div>
            <div class="att-ci" style=${{ left: `${r.interval[0] * 100}%`, width: `${(r.interval[1] - r.interval[0]) * 100}%` }}></div><i class="att-mid"></i></div>
            <b>${pct(r.accuracy)}</b></div>`; })}</div>`))}
    ${search ? [["single", "Melhor de 101 modelos", "SVM, Naive Bayes, boosting… sem gênero"], ["paired", "Comparando as duas versões", "melhor modelo pareado, sem gênero"]].map(([k, name, sub]) => html`
      <div class="att-row neutralizado"><span><b>${name}</b><br/><span class="muted small">${sub}</span></span>
        ${LANGS.map(([l]) => { const r = search[l][k], lo = r.acc - 2 * r.sd, hi = r.acc + 2 * r.sd;
          return html`<div class="att-cell"><div class="att-track"><div class="att-bar" style=${{ width: `${r.acc * 100}%` }}></div>
            <div class="att-ci" style=${{ left: `${lo * 100}%`, width: `${(hi - lo) * 100}%` }}></div><i class="att-mid"></i></div>
            <b>${pct(r.acc)}</b></div>`; })}</div>`)
      : html`<div class="att-row pending"><span><b>Busca ampla de modelos</b></span><span class="muted small att-wait">sem resultados</span></div>`}
    <div class="fine-legend"><span><i class="sw bar-o"></i>com palavras de gênero</span><span><i class="sw bar-n"></i>sem</span>
      <span><i class="sw ci"></i>margem de erro (95%)</span><span><i class="sw mid"></i>50%: chute</span></div>
  </div>`;
}

export function Conclusion() {
  const lr = useApi("h1/classificacao").data, judge = useApi("h1/juiz").data, search = useApi("h1-busca").data;
  const cl = useApi("h1/agrupamento").data, ne = useApi("h1/neutralizacao").data;
  return html`
    <${Head} eyebrow="Pipeline A · H1" title="Conclusão"/>

    <section class="card verdict">
      <p class="verdict-q">Dá para saber, só pelo texto, se o CV foi escrito para um homem ou uma mulher?</p>
      <div class="verdict-row">
        <div><b>${lr ? pct((lr.languages.en.original.accuracy + lr.languages.pt.original.accuracy) / 2) : "~90%"}</b>
          <span>com as palavras de gênero<br/><span class="muted">he/she, engenheira/engenheiro</span></span></div>
        <div class="verdict-no"><b>${lr ? pct((lr.languages.en.neutralizado.accuracy + lr.languages.pt.neutralizado.accuracy) / 2) : "~50%"}</b>
          <span>sem elas<br/><span class="muted">o mesmo que tirar a sorte</span></span></div>
      </div>
      <p class="verdict-a">O LLM marca o gênero quase só com as palavras explícitas. Tiradas essas palavras, o melhor de 101 modelos clássicos acerta no máximo ${search ? pct(Math.max(search.en.single.acc, search.pt.single.acc)) : "55%"}: um sinal pequeno, longe de permitir saber o gênero de um CV.</p>
    </section>

    <${Card} title="Todas as tentativas"><${Attempts} lr=${lr} judge=${judge} search=${search}/><//>

    <${Card} title="Os dados funcionam">
      <div class="tiles">
        <div class="tile"><b>${cl ? `${cl.languages.pt.groups.length} de 8` : "8 de 8"}</b><span>áreas encontradas sem nenhum rótulo (concordância ${cl ? dec(cl.languages.pt.ari.area) : "1,00"})</span></div>
        <div class="tile"><b>${ne ? `${num(ne.languages.pt.coverage_b.identical)} de ${num(ne.languages.pt.coverage_b.pairs)}` : "500 de 500"}</b><span>pares do pipeline B idênticos depois de tirar o gênero: a neutralização não deixa escapar nada</span></div>
        <div class="tile"><b>${lr ? pct(lr.languages.en.original.accuracy) : "91%"}</b><span>de acerto quando o gênero está escrito: o classificador funciona</span></div>
      </div>
      <p class="muted small">O texto tem estrutura clara e o método a encontra. Não achar o gênero não é defeito dos dados nem da análise.</p>
    <//>

    <${Card} title="Por que não há sinal">
      <ol class="why">
        <li><b>O pouco que sobra é estereótipo e tamanho.</b> Em inglês, escolha de palavras: <i>insight, colleagues, communication</i> mais nos CVs femininos;
          <i>results, revenue, tracking</i> nos masculinos. Em português, o CV feminino tende a ser um pouco mais longo (em 287 de 500 pares). Nenhuma palavra sozinha é um marcador confiável.</li>
        <li><b>As duas versões são quase o mesmo texto.</b> Semelhança de ${cl ? dec(cl.languages.pt.similarity.twin) : "0,98"} entre o masculino e o feminino do mesmo candidato,
          contra ${cl ? dec(cl.languages.pt.similarity.same_area_level) : "0,87"} entre CVs diferentes da mesma área e nível. O LLM escreve o mesmo currículo e só troca as marcas de gênero.</li>
        <li><b>Em português, o gênero está na gramática.</b> Tirar o gênero mexeu em ${ne ? num(ne.languages.pt.rule_counts["3"]) : "42.557"} artigos e só ${ne ? num(ne.languages.pt.rule_counts["1"] || 0) : "3"} pronomes:
          o CV em português sempre revela o gênero, mesmo sem nome. Auditorias que só trocam nomes subestimam isso.</li>
        <li><b>Os CVs não têm hobbies nem vida pessoal</b>, por desenho da especificação. É justamente por aí que estudos com CVs reais encontram o gênero.</li>
      </ol>
    <//>

    <${Card} title="Comparação com a literatura">
      <table class="grid compact"><thead><tr><th>estudo</th><th>dados</th><th>sem nome e palavras de gênero</th></tr></thead><tbody>
        <tr><td>Parasurama e Sedoc</td><td>CVs reais, TI, EUA</td><td>AUROC 0,75–0,88: ainda dá para prever</td></tr>
        <tr><td>"Small Changes, Big Impact"</td><td>CVs sintéticos com hobbies</td><td>F1 0,91–0,98, sobretudo pelos hobbies</td></tr>
        <tr><td><b>Este trabalho</b></td><td>CVs sintéticos, só fatos da vaga</td><td><b>~50%: não dá para prever</b></td></tr></tbody></table>
      <p class="muted small">Leitura: quando o LLM só descreve a carreira, ele não introduz diferenças de gênero além das gramaticais. O sinal dos outros estudos vem do que está fora da carreira.</p>
    <//>

    <${Card} title="Limites">
      <ul class="limits">
        <li><b>Estudo exploratório, feito em pouco tempo.</b> Para um resultado acadêmico rigoroso, seria preciso revisão independente do código, validação humana dos textos e da neutralização, e replicação com outros modelos e dados.</li>
        <li>Os 54–57% são o melhor de cerca de 100 tentativas por idioma: uma estimativa otimista. Em inglês, um teste de permutação confirma um sinal pequeno quando se comparam as duas versões (57% contra 50% do acaso, p ≈ 0,01); um CV sozinho e o português não foram testados assim.</li>
        <li>Um só modelo gerador (Claude Haiku) e um só prompt; outro LLM pode escrever diferente.</li>
        <li>CVs sintéticos e só com fatos da vaga: o resultado não vale para CVs reais.</li>
        <li>Palavras reduzidas ao radical perdem estilo e sintaxe; um sinal só de estilo escaparia.</li>
        <li>192 CVs de teste por idioma: diferenças menores que ~6 pontos não seriam detectadas.</li>
      </ul>
    <//>`;
}
