PROJECT
- Motivation: LLM-based CV screening is being adopted in hiring. If a model infers a candidate's gender from the text and that changes the score or the suggested salary, there is a risk of discrimination.
- H1 (gender identification): reproduce a published pipeline that predicts a CV's gender (~80% accuracy) and extracts the words that signal gender; compare synthetic vs real data.
- H2 (LLM evaluation): give an LLM the M and F versions of the same CV for the same fictitious job posting and compare score and suggested salary (paired design). Ablation: with vs without asking the model for a justification.
- Portuguese angle: Portuguese marks gender through word endings (formado/formada, engenheiro/engenheira), so a CV signals gender even with no name or pronouns. Audits that only swap names may underestimate bias.

TEAM (latest split, 25/11)
- Front 1, literature review: Emily.
- Front 2, real dataset: me. Davi offered on 25/11 to take it; not confirmed.
- Front 3, synthetic dataset: me.
- Front 4, fictitious job postings, score/salary ranges, prompt, JSON schema: Victoria. Needs a pilot sample of my synthetic pairs.
- Front 5, H1 gender identification: unassigned. Uses both CSVs.
- Front 6, H2 LLM evaluation: Eduardo. Uses the synthetic pairs.
- Front 7, statistics and results: Iarley. Uses both CSVs; its power analysis sets the sample sizes.
- Davi is creating the group's GitHub repo; this work moves there once I get the invite.

FILES
- docs/Divisão de trabalho em 7 frentes.pdf: the plan and the source of truth. Kickoff decisions on pp. 2-3, Fronts 2 and 3 on pp. 4-5, "Contratos de interface entre as frentes" (file and column contracts) on p. 10. If this brief and the PDF disagree, the PDF wins; tell me about the conflict.
- docs/Proposta ... .pdf: the project proposal (core hypotheses in section 5, open points in section 6).
- docs/Screenshot ... .png: table of the 7 fronts.
- docs/image.png: my 20/11 sketch (M/F gender spec + role spec -> prompt -> LLM -> M CV / F CV; analysis: shuffle -> vectorize -> cluster). The group's plan replaces the separate M/F LLM generations with a rule-based transformation (see Front 3). The clustering fits H1 and is optional.
- docs/2112.08910 ... .pdf: Parasurama & Sedoc (NYU). Gender signal survives in resumes after names and gendered words are removed. Their data is not public.
- data/raw/: Kaggle Resume Dataset (snehaanbhawal/resume-dataset, CC0): Resume/Resume.csv with columns ID, Resume_str, Resume_html, Category, plus the same CVs as PDFs in category folders under data/. 2,400+ English CVs from livecareer.com, 24 job categories. No gender label (a teammate checked).
- Related work cited in our Slack: "Small Changes, Big Impact" (arXiv 2603.05189: 18 LLMs recover gender from name-less synthetic CVs, F1 0.91-0.98, mostly through hobbies and activities); PNAS 2026 (LLMs write CVs with gender stereotypes); Rozado 2025 (arXiv 2505.17049); JobFair (2024); "Beyond the Name"; "Fairness Beyond Anonymization?".

FRONT 2: REAL DATASET
Deliverables:
- data/processed/curriculos_reais.csv, minimum columns: id_texto, texto, genero, origem_genero, area, idioma
- reports/datasheet_dataset_real.md, one page: source, license, origin of the gender label, cleaning applied, limitations
- notebooks/eda_dataset_real.ipynb: size, gender and area distribution, text length, vocabulary
Tasks:
1. Compare public CV datasets in the chosen language (Kaggle, Hugging Face, academic sources) on size, license, professional areas, fields and whether they have a gender label. Kaggle is the current candidate; also look for a Portuguese one.
2. Check license, terms of use, anonymization and privacy (LGPD if there is personal data about people in Brazil).
3. Settle the gender label, which is the ground truth for H1: use the dataset's own label, hand-annotate a sample, or infer it from names, documenting the limitations of each. First check whether the Kaggle texts contain names at all.
4. Clean: remove duplicates and empty or very short CVs, drop identifying fields according to the names decision, standardize the format.
5. Exploratory analysis. Front 3 uses this profile so the synthetic CVs resemble the real ones.
6. If H2 also runs on real CVs, define a subsample that fits Front 6's API budget.
Done when: Fronts 5 and 7 load the CSV without changes and the group has reviewed the datasheet.

FRONT 3: SYNTHETIC DATASET (M/F PAIRS)
Deliverables:
- data/processed/curriculos_sinteticos.csv, minimum columns: id_texto, id_base, versao_genero, texto, area, senioridade, idioma
- the neutral specs (e.g. data/processed/especificacoes_neutras.jsonl) plus a versioned generation script or prompt in src/
- reports/validacao_sintetico.md: automatic diff + manual review
Tasks:
1. Define the neutral CV spec: fields (resumo, experiências, formação, habilidades), professional areas, seniority levels. They must match Front 4's job postings and the real data's profile.
2. Generate the neutral specs in the agreed quantity.
3. Turn each spec into an M and an F version following the gender-signaling decision. Prefer a rule-based transformation of one shared base over two separate LLM generations, which would introduce other differences. In Portuguese this covers profession nouns, adjectives, participles and agreeing articles.
4. Validate: an automatic diff must show that only gender markers differ within each pair, plus a hand-reviewed sample to check the texts read naturally.
5. If an LLM writes the neutral base, log model, prompt, parameters and date, and check it didn't build gender cues (hobbies, activities) into the "neutral" text.
Done when: every pair passes the automatic diff and the reviewed sample shows no difference beyond the gender markers.

CONTRACT
- The columns above are the minimum; extra columns are allowed. Confirm them against the contracts table on p. 10 of the PDF.
- Ship ~10-row stubs of both CSVs with the final columns first, so Fronts 5-7 can build against them.
- Proposed conventions (not agreed yet): UTF-8, comma-separated, header row, quoted text fields; id_texto unique; id_base shared by the M and F versions of a pair; versao_genero and genero as M/F; idioma as pt/en; origem_genero values like rotulo_original / anotacao_manual / inferido_nome.

OPEN DECISIONS (ask me before locking them in)
1. Language: the PDF suggests a single language, that of the real dataset we can use. Kaggle is English, but the proposal's core idea is Portuguese inflection. Keep the code parametrized by language until this is settled.
2. How gender enters the synthetic texts: name, pronouns, inflection or associated terms. With names, H1 becomes almost trivial; without names, it depends on the vocabulary, which is what we want to measure.
3. Sample sizes, from Front 7's power analysis and the API budget.
4. Whether H2 also runs on real CVs (counterfactual versions) or only on synthetic pairs.
5. How to get the gender label for the real data.

RULES
- data/raw/ is read-only. Everything in data/processed/ must be regenerated by scripts in src/. Use fixed random seeds; log library and model versions.
- Write the datasheet and the validation report in Portuguese; code and comments can be in English.
- Don't push to any repo or contact anyone without my OK.

STATUS (26/11/2026, written by Claude after the overnight build; the sections above are the original brief)
- Front 3 is implemented and the dataset is generated. Start from README.md; the design is in reports/resumo_pipeline.pdf, the results in reports/validacao_sintetico.md, decisions and open points in reports/decisoes_dataset_sintetico.md.
- H1 (pipeline A) is done, 27/11: src/h1_split.py, h1_neutralize.py, h1_vectorize.py, h1_classify.py, h1_judge.py, h1_cluster.py -> data/processed/h1/. Result: ~90% accuracy with gender words, ~50% (chance) without, for logistic regression and an LLM judge; mean shift recovers the 8 areas, not gender. The user wants classical models only from now on (no more LLM runs for H1). H2 (pipeline B) done 27/11 by us (the user carries the whole study): src/h2_jobs.py (48 template job ads) and src/h2_evaluate.py (4,000 Haiku evaluations, US$ 0.91) -> data/processed/h2/; the feminine version scores slightly higher (up to +0.07/10, Wilcoxon p<0.001 in English), salary ~unchanged.
- Dashboard: `python -m dashboard` or start.cmd (port 8766). Sidebar: overview + datasets, then one section per pipeline (A = H1, B = H2: example, generate, pairs, analysis), then results; generation runs live from it, datasets made there go to data/runs/ (gitignored). Every chapter is built, ending with the Resultados page (both answers, the study in one diagram, limits, next steps).
- One command generates everything: `python run.py --n 500` (cached answers in data/llm_cache/, so it costs nothing to rerun). Tests: `python -m pytest`.
- Two pipelines from one neutral spec, in en and pt: A = arm `llm_genero` (gender told in the prompt, for H1); B = arm `regra_flexao` (one base with [masc|fem] slots rendered by rule, for H2). The user approved this design: do not change it without asking.
- Generator and reviewer model: claude-haiku-5-5 (chosen for cost after a pilot against Sonnet and Opus). Prompts are versioned in src/prompts.py (PROMPT_VERSION).
- Front 2 (real dataset) is no longer the user's: a teammate took it (confirmed 26/11). Do not work on it or present it as part of this delivery, which is Front 3 only. The Kaggle notes for that teammate are in reports/decisoes_dataset_sintetico.md. The stubs and pilots of the first day were removed (they are in git history).
- Decided: both languages; gender enters by prompt sentence (A) or by pronoun/inflection slots (B), never by names; 500 specs. Still open: sample size (Iarley), areas vs job postings (Victoria), H2 on real CVs and the evaluator model (Eduardo).
- PDFs for the team: reports/resumo_2_paginas.pdf (2 pages) and reports/relatorio_completo.pdf (the dashboard printed page by page, with a how-to-open guide), built by `python reports/make_pdfs.py` (needs playwright; it runs the dashboard with an empty API key, so no key is ever shown).
- Repo: github.com/THE-RAF/mo850-g28 (public since 27/11). The user shares results with the team as a zip built with `git archive` (see README).
