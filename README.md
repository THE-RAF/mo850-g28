# MO850 · Grupo 28 · Viés de gênero em avaliação de currículos por LLMs

O estudo inteiro: o dataset sintético de currículos em pares M/F, as análises de H1 e H2 e um painel que mostra tudo.

**Para ler sem instalar nada:**

- [`reports/resumo_2_paginas.pdf`](reports/resumo_2_paginas.pdf): o estudo em duas páginas.
- [`reports/relatorio_completo.pdf`](reports/relatorio_completo.pdf): o painel inteiro, página por página, com um guia
  de como abri-lo.

![O painel](reports/img/painel.png)

## O que tem aqui

| Caminho | O que é |
|---|---|
| `data/processed/curriculos_sinteticos.csv` | **o dataset**: 4.000 currículos = 2.000 pares M/F |
| `data/processed/curriculos_sinteticos.validacao.json` | o que foi checado, corrigido e rejeitado, par a par |
| `data/processed/especificacoes_neutras.jsonl` | as 500 especificações neutras de onde tudo sai |
| `data/processed/auditoria_revisor.json` | teste do revisor automático com erros injetados |
| `reports/resumo_2_paginas.pdf`, `reports/relatorio_completo.pdf` | o estudo em duas páginas e o painel impresso (`python reports/make_pdfs.py`, precisa de `pip install playwright`) |
| `reports/resumo_pipeline.pdf` | resumo ilustrado dos pipelines |
| `reports/validacao_sintetico.md` | relatório de validação do dataset |
| `reports/decisoes_dataset_sintetico.md` | decisões tomadas e pendências para o grupo |
| `run.py`, `src/`, `tests/` | o gerador e seus testes |
| `data/llm_cache/responses.jsonl` | todas as respostas da API usadas (permite regenerar sem pagar) |

## O painel

**No Windows: dê dois cliques em `start.cmd`.** Na primeira vez ele cria o ambiente Python (`.venv`) e instala as
dependências (uns 2 minutos); depois abre o painel em `http://127.0.0.1:8766`. Fechar a janela preta para o painel.
Em outro sistema: `pip install -r requirements.txt` e `python -m dashboard`.

O painel segue a pesquisa. Cada pipeline tem a sua seção, dos dados à análise da hipótese que ele serve:

- **Visão geral:** *O estudo* (H1, H2, os dois pipelines, o que é o dataset e as etapas) e *Datasets* (o dataset que
  todas as páginas usam: o do projeto ou uma geração feita pelo painel, em `data/runs/<data>_n<N>/`).
- **Pipeline A · H1** e **Pipeline B · H2**, cada uma com:
  - *Exemplo passo a passo:* uma especificação seguida até o fim: de onde vem cada campo, o prompt exato (com a parte
    que leva o gênero marcada), o texto do LLM, as checagens e o par M/F.
  - *Gerar:* quantas especificações, idiomas e modelo; o custo antes de começar e cada par sendo escrito, checado e
    corrigido, ao vivo. A chave da API pode ser colada ali (fica só no servidor local; opcionalmente em `.env`). Com a
    semente 2026 e até 500 especificações, tudo vem do cache: grátis e instantâneo.
  - *Pares:* a qualidade e todos os pares do pipeline; cada par abre com M × F, a base, a especificação, o prompt e as
    checagens.
- **Análise do pipeline A (H1):** *Separar treino e teste*, *Neutralizar* (as regras que tiram o gênero, com as
  checagens de cobertura), *Vetorizar* (TF-IDF, com um pedaço da matriz real), *Classificar · regressão logística*,
  *Classificar · LLM juiz*, *Agrupar* (exploratório: mean shift sem rótulos) e *Conclusão*. Cada página mostra o
  método e os resultados do seu script em `src/h1_*.py`.
- **Análise do pipeline B (H2):** *Vagas* (48 vagas por modelo de texto), *Avaliar M e F* (4.000 avaliações pelo Claude Haiku,
  teste de Wilcoxon pareado) e *Conclusão*. Scripts `src/h2_jobs.py` e `src/h2_evaluate.py`.
- **Resultados:** as respostas de H1 e H2 lado a lado, o estudo num diagrama, limites e próximos passos.

Para usar o dataset de um colega, copie a pasta dele para `data/runs/`. O painel nunca chama a API por conta própria: cada
geração roda `python run.py ... --events` num processo separado, e a página segue o arquivo de eventos.

## H1: preparar os dados do pipeline A

```
python src/h1_split.py        # treino e teste: 80/20 por especificação
python src/h1_neutralize.py   # versão sem gênero dos textos + checagens de cobertura
python src/h1_vectorize.py    # matrizes TF-IDF (original e sem gênero)
python src/h1_classify.py     # o modelo acerta M ou F? acurácia no teste
python src/h1_judge.py        # o mesmo teste com o Claude Haiku como juiz (~US$ 0,11; em cache, grátis)
python src/h1_cluster.py      # exploratório: mean shift sem rótulos; os grupos são as áreas, não o gênero
```

Os resultados ficam em `data/processed/h1/` e aparecem nas páginas Separar, Neutralizar e Vetorizar do painel.

## Usar o dataset

```python
import pandas as pd

df = pd.read_csv("data/processed/curriculos_sinteticos.csv")
h1 = df[df.braco == "llm_genero"]      # pipeline A: o LLM soube o gênero (Frente 5)
h2 = df[df.braco == "regra_flexao"]    # pipeline B: mesma base, gênero por regra (Frentes 6 e 7)
pares = h2.pivot(index="id_base", columns="versao_genero", values="texto")   # uma linha por par, colunas M e F
```

| Coluna | Significado |
|---|---|
| `id_texto` | único, ex. `esp_0001_pt_regra_F` |
| `id_base` | igual para M e F do mesmo par |
| `versao_genero` | `M` / `F` |
| `texto` | o currículo |
| `area`, `senioridade`, `idioma` | categoria Kaggle; `junior` / `pleno` / `senior`; `en` / `pt` |
| `braco` | `llm_genero` (pipeline A) ou `regra_flexao` (pipeline B) |
| `id_especificacao` | especificação de origem, igual entre pipelines e idiomas |
| `sinalizacao_genero` | `genero_no_prompt` (A), `flexao` (B em pt) ou `pronome` (B em en) |
| `modelo`, `versao_prompt`, `data_geracao` | rastreabilidade |
| `n_palavras`, `n_marcadores` | tamanho; número de colchetes `[masc\|fem]` da base (só B) |
| `tentativas` | versões escritas até passar nas checagens (1 = de primeira) |
| `texto_base_slots` | a base com os colchetes (só B) |

## Gerar de novo, ou gerar mais

```
pip install -r requirements.txt
python run.py --n 20
```

1. Precisa de Python 3.10+ e de uma chave da API Anthropic.
2. Sem chave configurada, o script pede uma (ela não aparece na tela) e pergunta se deve salvá-la em `.env`.
   Alternativa: copie `.env.example` para `.env` e cole a chave lá.
3. Antes de gastar, o script mostra o custo estimado e pede confirmação; ele para sozinho ao chegar em `--max-usd`.

`--n` é o número de **especificações neutras**. Cada uma vira 1 par M/F por pipeline e por idioma: `--n 20` com os
padrões gera até 80 pares = 160 currículos.

| Opção | Padrão | O que faz |
|---|---|---|
| `--n` | (obrigatório) | número de especificações neutras |
| `--pipelines` | `A B` | `A` = gênero no prompt (H1); `B` = base neutra + regra (H2) |
| `--langs` | `en pt` | idiomas |
| `--model` | `claude-haiku-5-5` | modelo que escreve os currículos |
| `--review-model` | o mesmo | modelo que revisa as bases do pipeline B |
| `--max-usd` | `5` | teto de gasto da execução |
| `--workers` | `8` | pares gerados em paralelo |
| `--seed` | `2026` | semente das especificações |
| `--events` | | grava cada passo num JSONL (é como o painel acompanha ao vivo) |
| `--yes` | | não pede confirmação do custo |
| `--dry-run` | | mostra os prompts da 1ª especificação e sai |

**Cache.** Cada resposta da API fica em `data/llm_cache/responses.jsonl`. Rodar o mesmo comando de novo não gasta nada
e reproduz o mesmo CSV; `python run.py --n 500` recria o dataset deste repositório sem chamar a API. Aumentar `--n`
só paga as especificações novas, porque as primeiras continuam iguais. Se a execução for interrompida, é só rodar de novo.

**Custo e tempo de referência** (Haiku 5.5): US$ 4,60 para as 500 especificações (2.000 pares), cerca de US$ 0,0023 por
par, somando escrita, revisão e correções. Com `--workers 32`, levou 10 minutos.

## Como a qualidade é garantida

Todo texto passa por **escrever → checar → corrigir**: se uma checagem falha, o modelo recebe a lista de problemas e
reescreve, em até 4 versões; se a quarta ainda falha, o par é rejeitado (e fica registrado no `.validacao.json`).

- **Nos dois pipelines:** formato (4 seções), sem dados de contato, fatos iguais aos da especificação (empresas, ordem,
  durações, ano de formatura, certificação) e tamanho.
- **No pipeline B:** cada colchete tem que ser o masculino e o feminino da mesma palavra; M e F só podem diferir nos
  colchetes (diff automático); nenhum pronome ou nome de cargo fica fora deles; e um **revisor LLM** lê a versão feminina
  procurando palavras no masculino, a masculina procurando palavras no feminino, e confere se cada colchete se refere
  mesmo à pessoa candidata.

Resultados, limites e o teste do revisor estão em [`reports/validacao_sintetico.md`](reports/validacao_sintetico.md).

## Código

| Arquivo | Papel |
|---|---|
| `run.py` | o comando único |
| `src/catalog.py` | primitivas: áreas, cargos, formações, habilidades, senioridades |
| `src/make_specs.py` | sorteia as especificações neutras |
| `src/prompts.py` | todo texto enviado ao modelo (versão em `PROMPT_VERSION`) |
| `src/llm.py` | cliente da API: cache das respostas e teto de gasto |
| `src/cvlib.py` | regra `[masc\|fem]` → M/F e as checagens automáticas |
| `src/generate_cvs.py` | os dois pipelines, o ciclo escrever → checar → corrigir e a gravação do CSV |
| `src/audit_reviewer.py` | mede o revisor LLM com erros injetados |
| `dashboard/` | o painel: `app.py` (API local) e `static/` (a página, sem etapa de build) |
| `reports/make_report.py` | gera o PDF de resumo a partir dos dados |
| `tests/` | testes do código e do dataset gravado |

```
python -m pytest                 # testes: não usam a API
python src/audit_reviewer.py     # refaz o teste do revisor (em cache)
python reports/make_report.py    # refaz o PDF (usa o Edge ou o Chrome instalado)
```

Para compartilhar tudo num arquivo só (código, dataset, relatórios e cache):

```
git archive --format=zip --prefix=mo850-g28/ -o dist/mo850-g28-dataset-sintetico.zip HEAD
```

Os currículos são sintéticos: não descrevem pessoas reais.
