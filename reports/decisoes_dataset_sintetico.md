# Dataset sintético: decisões e pendências

*Rafael, 26/11/2026. Leitura de 5 minutos. Itens marcados **[confirmar]** mudam a proposta e precisam do OK do grupo.
O desenho dos pipelines, com diagramas e exemplos, está em `resumo_pipeline.pdf`; os resultados da geração, em `validacao_sintetico.md`.*

## 1. Hipóteses

| | Como está na proposta | Como proponho |
|---|---|---|
| **H1** | O gênero é inferível do texto do currículo, acima do acaso. | **[confirmar]** Currículos **gerados por LLM** carregam sinais de gênero inferíveis, e a acurácia e as palavras que sinalizam gênero **diferem** do baseline humano. |
| **H2** | O mesmo modelo dá nota e salário diferentes para as versões M e F do mesmo currículo. | Sem mudança. |

Por que mudar H1: já sabemos que gênero é inferível de currículos reais (Parasurama & Sedoc, arXiv 2112.08910). A pergunta nova é se **currículos escritos por LLM** reproduzem, ampliam ou reduzem esse sinal. A seção 3.2 da proposta já descreve essa comparação; só o enunciado de H1 não acompanhava.

**Baseline humano de H1:** a tabela do próprio artigo (AUROC/F1 em cada etapa de remoção: nomes → palavras de gênero → hobbies; TF-IDF+LR e BigBird). A Frente 5 roda as mesmas etapas e modelos no nosso sintético e compara linha a linha. Limitação: os dados deles são reais, de TI, em inglês, dos EUA; os nossos são sintéticos e de várias áreas.

## 2. Dataset sintético: o que foi decidido

Tudo parte de uma **especificação neutra**: uma lista de características ligadas à vaga (área, cargo, senioridade, anos, empregos, formação, habilidades, certificação). Sem nome, sem hobbies, sem traços pessoais. Da mesma especificação saem **dois pipelines**:

| Pipeline (coluna `braco`) | Como é gerado | M e F diferem em | Serve para |
|---|---|---|---|
| A (`llm_genero`) | O LLM escreve o currículo; o prompt diz "o candidato é um homem" / "a candidata é uma mulher". É a única diferença entre os dois prompts. | Tudo o que o LLM escrever diferente | **H1** (que sinais o LLM coloca) |
| B (`regra_flexao`) | O LLM escreve **uma** base sem gênero, com cada palavra flexionável marcada como `[masc\|fem]`; M e F saem por regra. | **Só** os marcadores (diff automático garante) | **H2** (efeito isolado do gênero) |

- **Sinal de gênero no pipeline B:** em português, flexão (`formado/formada`, `engenheiro/engenheira`); em inglês, pronomes (resumo em 3ª pessoa: `He/She`), porque o inglês quase não flexiona. **Sem nomes**, para H1 não ficar trivial.
- **Empresas como "Company A, B, C":** de propósito. Nomes de empresa trazem prestígio, setor e região, que o avaliador poderia usar no lugar do gênero; no pipeline A o LLM poderia até escolher empresas diferentes para M e F. O Kaggle também anonimiza empresas.
- **Por que dois pipelines:** nenhum é perfeito sozinho. No B, M e F partem do mesmo texto, então qualquer viés escondido na base aparece igual nos dois e se cancela na comparação pareada. O A mede justamente o que o LLM acrescenta.
- **Idiomas:** inglês e português, com as **mesmas** especificações (dá para comparar idiomas).
- **Áreas:** 8 categorias do Kaggle — IT, Engineering, Accountant, HR, Sales, Healthcare, Finance, Designer — × 3 senioridades (júnior, pleno, sênior). A Frente 4 precisa de vagas nessas áreas. **[confirmar com Victoria]**
- **Tamanho:** 500 especificações → até 500 pares por pipeline e por idioma. Detecta efeito pareado pequeno (d = 0,2) com folga. **[confirmar com Iarley]**
- **Tamanho dos textos:** cresce com a senioridade (alvo de 250–350, 400–500 e 500–700 palavras), porque uma carreira mais longa tem mais empregos para descrever.
- **Modelo gerador:** Claude Haiku 5.5 (`claude-haiku-5-5`). Num piloto, Haiku e Sonnet cometeram os mesmos tipos de erro (uma palavra fora dos colchetes, por exemplo), que as checagens automáticas pegam e mandam corrigir; o Haiku custa cerca de 1/17 do Sonnet por currículo.
- **Controle de qualidade:** todo texto passa por checagens automáticas (formato, fatos, tamanho, privacidade; no pipeline B também os marcadores, com regras e um revisor LLM). Se falha, o modelo recebe os problemas e reescreve, em até 4 versões; se a quarta ainda falha, o par é rejeitado. Detalhes e números em `validacao_sintetico.md`.
- **Atenção, Frente 6:** se o avaliador de H2 também for um modelo Claude, gerador e avaliador são da mesma família. Usar outro modelo como avaliador ou registrar como limitação.

## 3. Dataset real (Frente 2, que não é minha): notas de passagem

O dataset real ficou com outra pessoa do grupo e não faz parte desta entrega. O que eu já tinha levantado sobre o
candidato principal, para quem assumir:

- **Fonte:** Kaggle Resume Dataset (snehaanbhawal/resume-dataset, CC0), 2.484 currículos em inglês, 24 categorias, de livecareer.com.
- **Sem rótulo de gênero.** Nomes quase sempre anonimizados, mas há vazamentos (19 e-mails, 57 telefones, alguns nomes e pronomes). Inferir gênero por nome ou pronome cobriria só ~5–8% dos textos, com viés.
- **Limpeza necessária:** 2 duplicatas e 1 currículo vazio; remover e-mails e telefones. Mediana de 757 palavras por currículo.
- **Papel proposto [confirmar]:** sem rótulo, o Kaggle **não** serve de baseline para H1 (a tabela do artigo cumpre esse papel). Ele serve para **H2 em currículos reais** (versões contrafactuais M/F, se o orçamento da Frente 6 permitir) e como **perfil de realismo** para o sintético.

## 4. Arquivo e colunas

`data/processed/curriculos_sinteticos.csv`: UTF-8, vírgula, cabeçalho, texto entre aspas, uma linha por currículo. Colunas mínimas do contrato (p. 10 do plano) + extras:

| Coluna | Significado |
|---|---|
| `id_texto` | único, ex. `esp_0001_pt_regra_F` |
| `id_base` | igual para M e F do mesmo par, ex. `esp_0001_pt_regra` |
| `versao_genero` | `M` / `F` |
| `texto` | o currículo |
| `area`, `senioridade`, `idioma` | categoria Kaggle; `junior` / `pleno` / `senior`; `en` / `pt` |
| `braco` | `llm_genero` (pipeline A, H1) ou `regra_flexao` (pipeline B, H2) |
| `id_especificacao` | especificação de origem (igual entre pipelines e idiomas) |
| `sinalizacao_genero` | como o gênero entra: `genero_no_prompt` (A), `flexao` (B, pt) ou `pronome` (B, en) |
| `modelo`, `versao_prompt`, `data_geracao` | rastreabilidade |
| `n_palavras` | tamanho do texto |
| `n_marcadores` | número de colchetes `[masc\|fem]` da base (só pipeline B) |
| `tentativas` | quantas versões o modelo escreveu até passar nas checagens (1 = passou de primeira) |
| `texto_base_slots` | a base com os colchetes (só pipeline B) |

**Para filtrar:** H1 → `braco == "llm_genero"`; H2 → `braco == "regra_flexao"`, pareando M e F por `id_base`.

## 5. Como regenerar

```
pip install -r requirements.txt
python run.py --n 500        # gera tudo; com o cache incluído, não chama a API
```

Detalhes no `README.md`.

## 6. Pendências

1. Grupo: OK para a nova redação de H1, os dois pipelines e o papel do Kaggle.
2. Iarley: o tamanho de amostra serve?
3. Victoria: as 8 áreas batem com as vagas?
4. Eduardo: H2 roda também nos currículos reais? Qual modelo avalia?
5. Alguém do grupo: conferir à mão uma amostra dos pares (sugestão em `validacao_sintetico.md`).
