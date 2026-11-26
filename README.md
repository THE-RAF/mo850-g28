# MO850 · Grupo 28 · Viés de gênero em avaliação de currículos por LLMs

Gerador do dataset sintético de currículos M/F (Frentes 2 e 3). Explicação completa dos dois pipelines, com
exemplos: [`reports/resumo_pipeline_v3.pdf`](reports/resumo_pipeline_v3.pdf).

## Rodar em 3 passos

```
pip install -r requirements.txt
python run.py --n 20
```

1. Precisa de Python 3.10+ e de uma chave da API Anthropic.
2. Na primeira vez, o script pede a chave (ela não aparece na tela) e pergunta se deve salvá-la em `.env`.
   Alternativa: copie `.env.example` para `.env` e cole a chave lá, ou defina a variável `ANTHROPIC_API_KEY`.
3. Antes de gastar, o script mostra quantas chamadas fará e o custo estimado, e pede confirmação.

`--n` é o número de **especificações neutras**. Cada uma vira 1 par M/F por pipeline e por idioma, então
`--n 20` com os padrões (pipelines A e B, inglês e português) gera 80 pares = 160 currículos.

| Opção | Padrão | O que faz |
|---|---|---|
| `--n` | (obrigatório) | número de especificações neutras |
| `--pipelines` | `A B` | `A` = gênero no prompt (H1); `B` = base neutra + regra (H2) |
| `--langs` | `en pt` | idiomas |
| `--model` | `claude-opus-5-5` | modelo gerador |
| `--workers` | `8` | chamadas simultâneas à API |
| `--seed` | `2026` | semente das especificações (mesma semente = mesmas especificações) |
| `--yes` | — | não pede confirmação do custo |
| `--dry-run` | — | só mostra os prompts, sem chamar a API |

Custo de referência (piloto, Opus 5.5): ~US$ 0,016 por chamada. O pipeline A faz 2 chamadas por par, o B faz 1.
`--n 20` completo ≈ 120 chamadas ≈ US$ 2.

## O que sai

| Arquivo | Conteúdo |
|---|---|
| `data/processed/especificacoes_neutras.jsonl` | as especificações (1 por linha) |
| `data/processed/curriculos_sinteticos.csv` | 1 linha por currículo; filtre pela coluna `braco` |
| `data/processed/curriculos_sinteticos.validacao.json` | checagens por par, versões, falhas |
| `data/llm_cache/responses.jsonl` | todas as respostas da API |

- H1 (Frente 5): `braco == "llm_genero"`.
- H2 (Frentes 6 e 7): `braco == "regra_flexao"`, pareando M e F por `id_base`.

**Cache:** rodar de novo não gasta nada. Aumentar `--n` só paga as especificações novas, porque as primeiras
continuam iguais (mesma semente). Se alguma chamada falhar, rode o mesmo comando de novo: só o que faltou é refeito.
Para compartilhar resultados sem gastar, envie a pasta `data/llm_cache/` junto com o código.

## Código

| Arquivo | Papel |
|---|---|
| `run.py` | o comando único acima |
| `src/catalog.py` | primitivas: áreas, cargos, formações, habilidades, senioridades |
| `src/make_specs.py` | sorteia as especificações neutras |
| `src/prompts.py` | textos dos prompts (versão `PROMPT_VERSION`) |
| `src/generate_cvs.py` | chama a API, guarda o cache, valida e grava o CSV |
| `src/cvlib.py` | regra `[masc\|fem]` → M/F e checagens (diff, contato, gênero fora dos colchetes) |
