# Experimentos exploratórios

Fora do pipeline principal (`src/`), mas com código e resultados versionados.

- `h1_search/`: busca ampla de modelos clássicos para H1 (101 configurações por idioma: regressão logística,
  SVM, Naive Bayes, NB-SVM, boosting, LSA, n-gramas de caracteres, estilometria e a formulação pareada), com
  validação cruzada agrupada por especificação (5 partes × 5 repetições) e tudo ajustado só no treino.
  `python experiments/h1_search/h1_search.py search` (cerca de 95 minutos). Resultados em `h1_search/results/`;
  o painel mostra o resumo na Conclusão do pipeline A.
  Testes de permutação (100 trocas de rótulo dentro do par, só inglês, só os dois melhores modelos pareados) em
  `h1_search/results/perm_en.jsonl`: n-gramas de caracteres 57% contra 50% do acaso (p ≈ 0,01, o menor possível
  com 100 trocas); estilometria 55% (p ≈ 0,03). Sem teste de permutação para um CV sozinho nem para o português.
