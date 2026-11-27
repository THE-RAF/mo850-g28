# Validação do dataset sintético

*26/11/2026. Dataset: `data/processed/curriculos_sinteticos.csv`. Os números vêm de
`curriculos_sinteticos.validacao.json` e `auditoria_revisor.json`, na mesma pasta.*

## 1. Resumo

- **4.000 currículos = 2.000 pares M/F**, de 500 especificações neutras, em inglês e português, nos dois pipelines.
  Todos os 2.000 pares pedidos foram aceitos.
- **Todo par aceito passou em todas as checagens automáticas.** `python -m pytest` reconfere o arquivo gravado
  (IDs, pareamento, fatos, tamanho e, no pipeline B, que M e F só diferem nos colchetes).
- **O revisor automático foi testado com erros injetados:** somando revisor e regras, 100% dos erros foram apontados,
  sem nenhum alarme falso (seção 4).
- **A revisão "manual" foi feita pelo Claude (assistente de IA), não por uma pessoa.** Ela achou 3 erros nas bases
  em português; os três viraram regras e os pares foram regenerados (seção 5). Vale uma conferência humana por amostra
  (seção 7).
- **Custo:** US$ 4,60 para gerar o dataset do zero e US$ 0,77 para o teste do revisor.

## 2. O que é checado em cada texto

Cada texto passa por **escrever → checar → corrigir**: se uma checagem falha, o modelo recebe a lista de problemas e
reescreve, em até 4 versões. Se a quarta ainda falha, o par é rejeitado.

| Checagem | O que exige | Pipelines |
|---|---|---|
| Formato | 4 seções na ordem (Resumo, Experiência, Formação, Habilidades), texto simples, sem comentários do modelo | A e B |
| Privacidade | nenhum e-mail, telefone ou link | A e B |
| Fatos | empresas na ordem da especificação, duração de cada emprego, nenhum ano além do de formatura, certificação presente | A e B |
| Tamanho | faixa de palavras da senioridade, aceita de 0,8× o mínimo a 1,25× o máximo | A e B |
| Forma neutra | em português, nada de "(a)" ou "/a" copiado da especificação | A e B |
| Marcadores bem formados | cada colchete é o masculino e o feminino da mesma palavra; M e F só diferem nos colchetes (diff automático) | B |
| Gênero fora dos colchetes: regras | pronomes, o nome do cargo, "pleno" sem "nível", "um/uma profissional", "atua como + substantivo" | B |
| Gênero fora dos colchetes: revisor LLM | lê a versão F procurando masculino e a versão M procurando feminino | B |
| Colchete indevido | regra: adjetivo de "perfil" não leva colchete; revisor LLM: audita se cada colchete se refere à pessoa | B |

O revisor é o mesmo modelo que escreve (`claude-haiku-5-5`), em chamadas separadas e com esforço de raciocínio maior.
Uma resposta do revisor só conta se a palavra existe no texto e se a correção proposta é mesmo a outra forma de gênero
da palavra, o que descarta respostas sem sentido.

## 3. Resultado da geração

| Pipeline · idioma | Pares pedidos | Aceitos de primeira | Aceitos após correção | Rejeitados |
|---|---:|---:|---:|---:|
| A · en | 500 | 489 | 11 | 0 |
| A · pt | 500 | 495 | 5 | 0 |
| B · en | 500 | 487 | 13 | 0 |
| B · pt | 500 | 379 | 121 | 0 |

O português do pipeline B é onde as checagens mais trabalham: 1 em cada 4 bases precisou de correção.

**Problemas encontrados**, somando todas as tentativas:

| Problema | Vezes | Onde |
|---|---:|---|
| Palavra de gênero fora dos colchetes, pega por regra | 52 | B · pt |
| Colchete indevido (ex.: "Perfil [dedicado\|dedicada]") | 49 | B · pt (47), B · en (2) |
| Palavra de gênero fora dos colchetes, pega pelo revisor LLM | 25 | B · pt |
| Seção faltando (quase sempre o título "Summary") | 26 | A · en (13), B · en (11), B · pt (2) |
| Forma neutra "(a)" copiada | 10 | A · pt (5), B · pt (5) |
| Base sem nenhum colchete | 10 | B · pt |
| Colchete em pedaço de palavra, colchete malformado, par inválido | 5 | B · pt |
| Ano de formatura faltando | 2 | A · en |

Nenhuma checagem de empresa, duração ou certificação falhou.

**Nenhum par rejeitado.** Com o limite antigo de 3 versões, `esp_0472_pt_regra` era rejeitado: o modelo alternava entre
"Perfil [dedicado|dedicada]" e uma palavra sem colchete. O limite passou para 4 versões, com o aviso de "última tentativa"
na quarta; esse par passou na terceira versão, e 4 currículos de 2 outros pares mudaram (também passaram).

**Tentativas por currículo:** 3.716 passaram de primeira, 264 na segunda versão, 18 na terceira e 2 na quarta (coluna `tentativas`).

## 4. Teste do revisor com erros injetados

`python src/audit_reviewer.py` pega 150 bases aceitas por idioma e estraga cada uma de um jeito conhecido:

- **vazamento:** troca um colchete por uma de suas opções (`[formado|formada]` → `formado`), nas duas direções;
- **colchete indevido:** põe colchete num adjetivo que não é sobre a pessoa (`relatório [detalhado|detalhada]`).

| | Português | Inglês |
|---|---:|---:|
| Vazamento na versão F, apontado pelo revisor | 372 de 381 | 445 de 445 |
| Vazamento na versão M, apontado pelo revisor | 381 de 381 | 445 de 445 |
| Vazamentos que só o revisor pode pegar (as regras não cobrem) | 356 de 356 | (as regras cobrem todos) |
| **Vazamento apontado pelo revisor ou por uma regra** | **762 de 762** | **890 de 890** |
| Colchete indevido apontado pelo revisor | 105 de 105 | (não testado) |
| Alarme falso em bases aceitas | 0 de 150 | 0 de 150 |

Os 9 vazamentos que o revisor sozinho não apontou são todos nomes de cargo ("Designer gráfico", "Desenvolvedor",
"Analista financeiro" no currículo de uma mulher), que o revisor lê como nome genérico da função. É para isso que existe
a regra do nome do cargo. Em inglês não há teste de colchete indevido porque não há como injetar esse erro de forma
automática; na geração, o revisor apontou 2 casos reais (ex.: "helping [him|her] and colleagues").

## 5. Revisão dos textos (feita pelo Claude)

1. **Todos os 1.603 colchetes das bases em português** (antes do resgate do último par), listados com a palavra anterior. São 37 formas diferentes; as
   mais comuns são `dedicado|dedicada` (264), `formado|formada` (216) e os nomes de cargo. Achado: 1 colchete indevido
   ("Perfil analítico e [orientado|orientada]").
2. **Todas as palavras com cara de adjetivo de pessoa fora dos colchetes**, nos resumos das 499 bases em português de então
   (143 ocorrências lidas em contexto), mais as aberturas de frase e os "como + substantivo" das experiências. Quase
   todas concordam com outro substantivo ("perfil analítico", "atuação focada", "administração segura"). Achados:
   2 vazamentos ("Atua como interlocutor técnico" e "um profissional dedicado" no currículo de uma mulher).
3. **Leitura de uma amostra:** 9 bases em português, 6 em inglês e 4 pares do pipeline A, lidos por inteiro ou no
   resumo e nos primeiros tópicos de cada emprego. Textos naturais, fiéis aos fatos, sem hobbies nem traços pessoais.
4. **Busca por pistas pessoais** (hobbies, família, voluntariado, esportes) nos 3.998 textos de então: nenhuma. As 21
   ocorrências dessas palavras são de negócio ("interest rate", "desligamento voluntário").

Os 3 erros achados viraram regras fixas (seção 2) e os pares foram regenerados. Repetidas depois disso, as buscas dos
itens 1 e 2 não acham mais nada.

## 6. Perfil dos textos

**Tamanho (palavras), por idioma e senioridade:**

| | Alvo | Inglês: mediana (mín–máx) | Português: mediana (mín–máx) |
|---|---|---|---|
| Júnior (1 emprego) | 250–350 | 248 (203–317) | 283 (222–347) |
| Pleno (2 empregos) | 400–500 | 403 (327–493) | 456 (345–556) |
| Sênior (3 empregos) | 500–700 | 557 (428–711) | 631 (492–759) |

Para comparação, os currículos do Kaggle têm mediana de 757 palavras.

**Marcadores por base no pipeline B:** em inglês, mediana de 3 (de 2 a 6), sempre pronomes (`he|she` 1.185 vezes,
`his|her` 562, `him|her` 19). Em português, 1.606 colchetes de 38 formas, mediana de 3 por base (de 1 a 7); 61 bases têm um único marcador, quase sempre em
cargos sem flexão, como "Analista de recursos humanos". A coluna `n_marcadores` permite analisar isso.

**Pipeline A, só descrição (testar hipóteses é com as Frentes 5 e 7):**

- Em inglês, 433 dos 500 currículos "de homem" têm pronome masculino e 419 dos 500 "de mulher" têm pronome feminino;
  nenhum tem pronome do outro gênero. Os demais foram escritos sem pronome ("This junior sales executive brings…").
- Diferença de tamanho F − M: −1,2 palavra em média em inglês (desvio 39,6) e +6,1 em português (desvio 49,4).
- Em português, alguns currículos "de mulher" usam o nome do cargo no masculino genérico ("no cargo de Executivo de
  Vendas"). Isso é o que o modelo escreveu, e é dado para H1.

## 7. Limites e o que conferir

- **Revisão humana:** ainda não houve. Sugestão: ler 20 pares do pipeline B em português, procurando palavra no
  masculino na versão F.
  ```python
  import pandas as pd
  df = pd.read_csv("data/processed/curriculos_sinteticos.csv")
  amostra = df[(df.braco == "regra_flexao") & (df.idioma == "pt") & (df.versao_genero == "F")].sample(20, random_state=1)
  ```
- **Habilidades** não são conferidas automaticamente: em português o modelo as traduz ("wound care" → "cuidados com
  feridas"). Na amostra lida, todas estavam presentes.
- **O revisor é um LLM.** As regras cobrem os padrões de erro que apareceram, mas não todas as construções possíveis.
- **Masculino genérico para terceiros** ("candidatos", "colaboradores", "fornecedores") aparece, igual nas versões M e F.
- **Erros de redação do modelo** existem (ex.: "com concluído em 2024"). No pipeline B eles são iguais em M e F.
- **Empresas** são sempre "Company A, B, C", de propósito (ver `decisoes_dataset_sintetico.md`).

## 8. Registro da geração

| | |
|---|---|
| Modelo que escreve | `claude-haiku-5-5`, effort `low` |
| Modelo que revisa | `claude-haiku-5-5`, effort `medium` |
| Versão dos prompts | `v3` (`src/prompts.py`) |
| Tentativas por texto | até 4 |
| Data | 26/11/2026; último par em 27/11/2026 (UTC) |
| Semente das especificações | 2026 |
| Python · SDK | 3.12.14 · anthropic 2.14.0 |
| Chamadas usadas | 3.163 de escrita e 3.210 de revisão (sem contar o teste do revisor) |
| Custo | US$ 4,60 (dataset) + US$ 0,77 (teste do revisor) |

Todas as respostas usadas estão em `data/llm_cache/responses.jsonl`, com prompt, modelo, data e tokens. Por isso
`python run.py --n 500` recria o mesmo CSV, byte a byte, sem chamar a API.
