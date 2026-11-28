# Experimentos exploratórios

Fora do pipeline principal (`src/`), mas com código e resultados versionados.

- `h1_search/`: busca ampla de modelos clássicos para H1 (101 configurações por idioma: regressão logística,
  SVM, Naive Bayes, NB-SVM, boosting, LSA, n-gramas de caracteres, estilometria e a formulação pareada), com
  validação cruzada agrupada por especificação (5 partes × 5 repetições) e tudo ajustado só no treino.
  `python experiments/h1_search/h1_search.py search` (cerca de 95 minutos). Resultados em `h1_search/results/`;
  o painel mostra o resumo na Conclusão do pipeline A.
