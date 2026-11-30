# TRACE-CAD 6.0 audit

## Implemented changes

| Area | Change | Verification |
|---|---|---|
| Safety | Evaluate rules after every response and after labs. Emergency terminates session; no lab submission after finish. Cardiac/current danger screen mandatory after awareness in interview route. | Regression tests |
| LOC | No assumption that awakening means supine syncope. Conservative urgent disposition for true LOC in fixed vignette. | Tests + NICE CG109 review |
| Laboratory | Critical K ≤2.5 / ≥6.5 and Na <125 trigger emergency evaluation in this symptomatic vignette; reject nonfinite/negative values and invalid TSAT. Partial panel does not update diagnostic weights. Add fields for CBC differential, iron and renal/liver tests. | Boundary tests; AAFP and NHS sources |
| Persian | NFKC normalization, scoped post-keyword negation, avoid generic diabetes→insulin and coffee→excess caffeine. Model quotes must occur verbatim and cannot overwrite unambiguous offline proposals. User confirms. | Reproduced regressions |
| Unknowns | No update for unknown awareness; selected positive checklist items do not deny omitted items; report distinguishes present/absent/unknown/not_asked. Incomplete symptom count does not by itself disprove panic. | Tests |
| Question policy | Replace decision-distance reward with expected reduction in an explicit severity-weighted ranking loss. Count bands no longer used for symptom-specific simulated decision changes. | Software tests only; surrogate EVSI, no validated clinical loss |
| Sensitivity | 36 scenarios: double each prior separately or none, likelihood powers 0.5/1/1.5. Report rank ranges, not confidence intervals. | Regression |
| Management | TSH no longer recommended merely for suspected panic; panic management after medical assessment and supported symptom pattern; SSRI only with established indication and shared decision. | Synthetic scenarios |
| Evidence | New sources for electrolyte urgency, Hb and iron; claim-level manual review queue; report explicitly marks semantic and clinical verification false. Critic failure does not erase safety claims. | Structural tests |
| Crawler | Round-robin source scheduling in bounded batches, dedup/cap, optional fixed-endpoint Europe PMC open-access JATS pointers with locator/hash/license. | Mock tests; no live crawl |
| Packaging | Clean source archive; examples regenerated and docs synchronized. | ZIP integrity and compile checks |

## Outstanding before a real competition or clinical use

- Obtain judge definition of a question; current budget counts cards, which can contain several subquestions. No official judge score is available. Lab route only asks awareness; a current-danger warning is always displayed in UI, not a validated safety screen for real use.
- No measured priors/likelihoods, expert elicitation, or calibration. Surrogate ranking loss is not an actual treatment utility or validated clinical EVSI. Full diagnostic model assumes competing causes and simplified conditional independence.
- The Persian parser is deliberately conservative, not complete NLP. User review is required. Offline keyword spans refer to normalized text, not raw offsets. Multi-item omissions are unknown; explicit item-level negative answers other than none are not fully represented.
- Lab ranges depend on local lab, age, pregnancy, units, symptoms and sample quality. Nonfinite/negative rejection is not full physiological validation. Some extra differential/liver/renal values are stored for review rather than acted on automatically. No CKD diagnosis from isolated eGFR. No full critical-value catalogue. Severe Na threshold is a conservative case rule, not universal disposition.
- Independent physician review of every rule, statement and action; semantic support is not verified. Critic only flags existing claims; no automated medical revision. Crawler keyword matches are unverified pointers and no live run verified. Respect source-specific licences. No comprehensive internet coverage.
- Live Haiku/Gemma runs, actual Streamlit UI, lint/format and build wheel are pending in an environment with required dependencies. No claim of clinical deployment readiness. No license selected, no Git history modified, no remote push performed.

## Evidence checked for changes

- NICE CG109: https://www.nice.org.uk/guidance/cg109/chapter/Recommendations
- NICE CG113: https://www.nice.org.uk/guidance/cg113/chapter/Recommendations
- AAFP K 2023: https://pubmed.ncbi.nlm.nih.gov/36689973/ ; AAFP 2026: https://pubmed.ncbi.nlm.nih.gov/42606516/
- NHS sodium: https://aaamedicines.org.uk/guidelines/electrolyte-disturbances/management-of-hyponatraemia/
- WHO Hb table: https://www.ncbi.nlm.nih.gov/books/NBK602183/table/fm-ch1.tab1/
- BSG iron: https://pmc.ncbi.nlm.nih.gov/articles/PMC8515119/
- Europe PMC REST: https://dev.europepmc.org/RestfulWebService

See `docs/TEST_RESULTS.txt` for actual execution results.
