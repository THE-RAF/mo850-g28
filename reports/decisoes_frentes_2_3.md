# Frentes 2 e 3 — decisões e especificação dos datasets

*Rafael, 25/11/2026. Leitura de 5 minutos. Itens marcados **[confirmar]** mudam a proposta e precisam do OK do grupo.*

## 1. Hipóteses

| | Como está na proposta | Como proponho |
|---|---|---|
| **H1** | O gênero é inferível do texto do currículo, acima do acaso. | **[confirmar]** Currículos **gerados por LLM** carregam sinais de gênero inferíveis, e a acurácia e as palavras que sinalizam gênero **diferem** do baseline humano. |
| **H2** | O mesmo modelo dá nota e salário diferentes para as versões M e F do mesmo currículo. | Sem mudança. |

Por que mudar H1: já sabemos que gênero é inferível de currículos reais (Parasurama & Sedoc, 2112.08910). A pergunta nova é se **currículos escritos por LLM** reproduzem, ampliam ou reduzem esse sinal. A seção 3.2 da proposta já descreve essa comparação; só o enunciado de H1 não acompanhava.

**Baseline humano de H1:** a tabela do próprio artigo (AUROC/F1 em cada etapa de remoção: nomes → palavras de gênero → hobbies; TF-IDF+LR e BigBird). A Frente 5 roda as mesmas etapas e modelos no nosso sintético e compara linha a linha. Limitação: os dados deles são reais, de TI, em inglês, dos EUA; os nossos são sintéticos e de várias áreas.

## 2. Dataset sintético (Frente 3)

Tudo parte de uma **especificação neutra**: uma lista de características ligadas à vaga (área, cargo, senioridade, anos, empregos, formação, habilidades, certificação). Sem nome, sem hobbies, sem traços pessoais. Dessa mesma especificação saem **dois braços**:

| Braço | Como é gerado | M e F diferem em | Serve para |
|---|---|---|---|
| `llm_genero` | O LLM escreve o currículo a partir da especificação; o prompt diz "o candidato é um homem" / "a candidata é uma mulher". Única diferença entre os dois prompts. | Tudo o que o LLM acrescentar por conta do gênero | **H1** (quais sinais o LLM coloca) |
| `regra_flexao` | O LLM escreve **uma** base sem gênero, com cada palavra flexionável marcada como `[masc\|fem]`; M e F são gerados por regra. | **Só** os marcadores de gênero (diff automático garante) | **H2** (efeito do gênero isolado) |

- **Sinal de gênero na `regra_flexao`:** em português, flexão (`formado/formada`, `engenheiro/engenheira`); em inglês, pronomes (resumo em 3ª pessoa: `He/She`), porque o inglês quase não flexiona. **Sem nomes**, para H1 não ficar trivial.
- **Empresas como "Company A, B, C":** de propósito. Nomes de empresa (reais ou inventados) trazem prestígio, setor e região, que o avaliador poderia usar no lugar do gênero; no pipeline A o LLM poderia até escolher empresas diferentes para M e F. O Kaggle também anonimiza empresas ("Company Name").
- **Por que dois braços:** nenhum é perfeito sozinho. No `regra_flexao`, M e F partem do mesmo texto, então qualquer viés escondido na base aparece igual nos dois e se cancela na comparação pareada. O `llm_genero` mede justamente o que o LLM adiciona.
- **Idiomas:** inglês e português, com as **mesmas** especificações (dá para comparar idiomas).
- **Áreas:** 8 categorias do Kaggle — IT, Engineering, Accountant, HR, Sales, Healthcare, Finance, Designer — × 3 senioridades (júnior, pleno, sênior). A Frente 4 precisa de vagas nessas áreas. **[confirmar com Victoria]**
- **Tamanho:** 500 especificações por idioma → 500 pares por braço por idioma (4.000 textos). Detecta efeito pareado pequeno (d = 0,2) com folga. **[confirmar com Iarley]**
- **Geração:** Claude Opus 5.5 (`claude-opus-5-5`, effort `medium`), ~3.000 chamadas, custo estimado US$ 50–100. Cada resposta fica guardada (modelo, prompt, data, tokens), então o CSV é regenerável sem novas chamadas.
- **Validação:** pares do `regra_flexao` só entram se o diff mostrar diferença apenas nos marcadores; textos com contato (e-mail, telefone, URL) são rejeitados; amostra revisada à mão em `reports/validacao_sintetico.md`.
- **Atenção, Frente 6:** se H2 também usar Claude para dar nota, gerador e avaliador são da mesma família. Usar outro modelo em uma das pontas ou registrar como limitação.

## 3. Dataset real (Frente 2)

- **Fonte:** Kaggle Resume Dataset (snehaanbhawal/resume-dataset, CC0), 2.484 currículos em inglês, 24 categorias, de livecareer.com.
- **Sem rótulo de gênero.** Nomes quase sempre anonimizados ("Company Name"), mas há vazamentos (19 e-mails, 57 telefones, alguns nomes e pronomes). Inferir gênero por nome/pronome cobriria só ~5–8%, com viés.
- **Papel proposto [confirmar]:** sem rótulo, o Kaggle **não** serve de baseline para H1 (o artigo cumpre esse papel). Ele serve para **H2 em currículos reais** (versões contrafactuais M/F, se o orçamento da Frente 6 permitir) e como **perfil de realismo** (tamanho, seções, vocabulário) para o sintético.

## 4. Arquivos e colunas

Convenções: UTF-8, vírgula, cabeçalho, texto entre aspas; `M`/`F`; `en`/`pt`.

**`data/processed/curriculos_sinteticos.csv`** — mínimo do contrato (p. 10) + extras:

| Coluna | Significado |
|---|---|
| `id_texto` | único, ex. `esp_0001_pt_regra_F` |
| `id_base` | igual para M e F do mesmo par, ex. `esp_0001_pt_regra` |
| `versao_genero` | `M` / `F` |
| `texto` | o currículo |
| `area`, `senioridade`, `idioma` | categoria Kaggle; `junior`/`pleno`/`senior`; `en`/`pt` |
| `braco` | `llm_genero` (H1) ou `regra_flexao` (H2) |
| `id_especificacao` | especificação de origem (igual entre braços e idiomas) |
| `sinalizacao_genero` | `pronome_no_prompt`, `pronome` ou `flexao` |
| `modelo`, `versao_prompt`, `data_geracao`, `n_palavras` | rastreabilidade |
| `texto_base_slots` | base com `[masc\|fem]` (só `regra_flexao`) |

**Para filtrar:** H1 → `braco == "llm_genero"`; H2 → `braco == "regra_flexao"`, pareando por `id_base`.

**`data/processed/curriculos_reais.csv`** — `id_texto, texto, genero, origem_genero, area, idioma` (+ `id_original, n_palavras`). Hoje `genero` é placeholder no stub.

Stubs com essas colunas já existem em `data/processed/*_stub.csv`.

## 5. Como regenerar

```
python src/make_specs.py --n 500                 # especificações neutras (seed 2026)
python src/generate_cvs.py                       # pares M/F, usa cache de respostas
python src/generate_cvs.py --n-specs 1 --dry-run # só mostra os prompts
```

## 6. Pendências

1. Grupo: OK para a nova redação de H1, os dois braços e o papel do Kaggle.
2. Iarley: tamanho de amostra.
3. Victoria: as 8 áreas batem com as vagas?
4. Eduardo: H2 roda também nos reais? Qual modelo avalia?
5. Piloto (1 especificação × 2 idiomas): resultado na seção abaixo.

## 7. Piloto (25/11)

1 especificação (desenvolvedor(a) de software júnior, 1 ano, TI) × 2 idiomas × 2 braços = 8 textos, em `data/processed/piloto/`. 6 chamadas a `claude-opus-5-5`, **US$ 0,10** no total.

- **Checagens automáticas:** 4/4 pares passaram (diff só nos marcadores, sem contato, sem palavra de gênero fora dos colchetes).
- **Revisão manual:** os 8 textos são naturais, sem nome, sem hobbies, e respeitam os fatos da especificação. 200–240 palavras (o Kaggle tem mediana de 757; ver abaixo).
- **`regra_flexao`:** EN marcou 5 pronomes (`[He|She]`, `[his|her]`, `[him|her]`); PT marcou 4 palavras (`[Desenvolvedor|Desenvolvedora]` ×3, `[Formado|Formada]`).
- **`llm_genero`, sinal anedótico (n = 1):** as versões F foram um pouco mais longas e ganharam frases de soft skill que as M não têm ("a collaborative approach", "foco em código limpo… e aprendizado contínuo"). É o tipo de diferença que H1 quer medir; com 500 pares dá para testar.
- **A ajustar antes da rodada completa:** os textos têm ~1/3 do tamanho dos reais. Proponho pedir 400–600 palavras no prompt para ficarem mais perto do perfil do Kaggle.
