# Changelog

## 8.0.1

- Enforced independent-answer budgets across all planners and when submitting. Added contiguous episode duration ranges.
- Added haemoglobin severity, active bleeding escalation, laboratory interval and quality assessments, and analyte-level report trace.
- Required clinician-confirmed absence of an SSRI contraindication. Centralized action status and safety deferment.
- Added an anti-anchoring benchmark, source excerpts for selected safety recommendations, report-bound review attestations, and a constrained live provider smoke command.
- Sourced package, CLI and report versions from one definition.

## 8.0.0

- Episode-scoped panic criteria, separate A–D disorder assessment, and a clinician-confirmed medication eligibility gate.
- Prioritized safety rules retain competing reasons and referral deadlines. The report distinguishes current, conditional, pending, completed and contraindicated actions.
- Confirmed existing observations, clinical conflicts, laboratory measurement metadata, exact model quotation spans, and independent technical and clinical release checks.
- Atomic-budget adaptive planning and a 60-scenario synthetic pilot with fixed and optional matched-input raw model comparisons.
- Strict model contracts, visible refusal and truncation outcomes, reproducible clinical report replay, and separate Streamlit report views.

## 5.0.0 — 2026-11-25
Complete rewrite focused on the single nocturnal panic-like vignette.
- Value-of-information question policy (severity-weighted entropy + decision value), mandatory awareness question first, computed 5-question vs lab-panel strategy gate.
- Clinical knowledge base in reviewable YAML: 17 sources / 46 located statements, 11 hypotheses, 10 questions, disposition/plan/advice/avoid rules; integrity checks on load.
- Free-text Persian answers: offline keyword interpreter with negation handling; LLM interpreter that must quote the patient; user confirmation.
- Constrained agents (planner, interpreter, critic) for Claude Haiku 4.5 (strict tool use) and Gemma 4 31B IT (OpenAI-compatible, three structured-output modes, repair turn, retries).
- Traceable report: claim → rule → observations (exact vignette spans, answers) → evidence statements with locators; refuted branches pruned; SHA-256; JSON/Markdown/HTML exports.
- Evidence crawler: six sources, MeSH query plan per hypothesis, identifier + title de-duplication, retraction/notice flags, evidence level, BM25 relevance, citation impact, snowballing, SQLite cache, review queue with candidate support sentences.
- New RTL Streamlit workbench; 64 tests incl. Streamlit AppTest; ruff lint/format; CI on Python 3.11–3.13.
- Legacy v3.3/4.0 general engine, synthetic datasets and benchmarks removed (available in git history, first commit).

## 4.0.0
As received (baseline commit).

## 6.0.0

Safety checks and early stop; conservative unknown handling; critical electrolyte rules; question ranking loss and sensitivity; targeted TSH and panic pathways; bounded crawler and OA text pointers; explicit review states and improved docs. See AUDIT.md for outstanding clinical and runtime validation.

## 7.0.0
Bounded adaptive lookahead with explicit surrogate loss and greedy comparison; advisory paraphrase verification and isolated review/annotation pass; clinical trace and electrolyte improvements; crawler fairness, integrity exclusions, and cache representation separation; fixed-vignette synthetic benchmark; UI and exports updated. See AUDIT.md and docs/TEST_RESULTS.txt.
