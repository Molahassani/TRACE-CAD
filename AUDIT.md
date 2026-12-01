# TRACE-CAD 7.0 — engineering and clinical design audit

**Historical baseline only.** Current release: [8.0.4 patch](docs/PATCH_8.0.4.md), [inference specification](docs/INFERENCE_MODEL.md), [current tests](docs/TEST_RESULTS.txt). This file records the 7.0 baseline. See the [8.0.1 research release review](docs/V8_ACCEPTANCE.md) for the implemented changes and current validation status.

Scope: one fixed nocturnal panic-like vignette, research/competition prototype. Not validated for clinical use.

## Published history replay

The focused interview was replayed with findings documented before definitive testing. Unreported answers were entered as unknown. Each run retains the project's fixed vignette, so the rankings below describe the replay and cannot estimate diagnostic accuracy in individual patients.

| Published history | TRACE-CAD result |
| --- | --- |
| REM-related OSA mimicking a panic attack | Panic ranked first and sleep-disordered breathing fell outside the top three. The panic-attack criteria remained unestablished and sleep evaluation stayed conditional. [Zhang et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC10128295/) |
| Nocturnal frontal lobe seizures with coexisting OSA | Panic ranked first and sleep-disordered breathing second. The reported choking triggered sleep evaluation. The focused interview did not reach the seconds-long episode duration or establish the seizure cause. [Terzaghi et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC4173094/) |
| Suspected nocturnal panic with a history of unstable angina | Arrhythmia ranked first and the system stopped after the cardiac screen. Same-day emergency assessment is a conservative threshold for the project vignette. The article also found severe OSA on polysomnography. [Park et al.](https://www.mdpi.com/2076-3425/11/2/137) |
| Insular seizures with later witnessed jerking and post-event confusion | Seizure ranked first after the additional history and both neurological and sleep evaluations were recommended. [Davis et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC2603537/) |

The sleep recommendation now includes specialist consideration of video-polysomnography for atypical or persistent events. The cardiac and neurological pathways use ECG and expert assessment as appropriate. Guideline timings and the vignette's conservative triage thresholds are documented separately in the applicable recommendations and rationales. [AASM diagnostic testing](https://pubmed.ncbi.nlm.nih.gov/28162150/), [NICE CG109](https://www.nice.org.uk/guidance/cg109/chapter/Recommendations), [NICE NG217](https://www.nice.org.uk/guidance/ng217/chapter/1-Diagnosis-and-assessment-of-epilepsy)

The safety event and final report now use the same evaluation, including when the lab route leaves the cardiac screen incomplete. The tests compare the disposition, matched rule, conditions and citations. The report links claims to observations and curated statement locators. Each claim retains a pending human review for clinical applicability and evidentiary support.

The offline suite passed 124 tests. All 10 synthetic fixtures passed in each of the three planning modes. The local Streamlit run exercised the emergency stop, claim browser and report exports. The published replays and synthetic fixture results apply to the fixed vignette.

## Implemented
- Adaptive lookahead over remaining optional cards (horizon <=3, top 3 predictive branches + residual, beam width 2); severity-weighted entropy, ranking and binary triage surrogate loss, question cost. Mandatory screens and actual safety controller remain authoritative. Retain greedy baseline. This does not enumerate all exact patient answers; the likelihood tables and loss weights are uncalibrated. Targeted background card after choking awakening restores a failed synthetic sleep scenario found during development.
- Evidence verifier: model audits curated paraphrases only in bounded batches; exact reference/excerpt validation, no fabricated or duplicated identifiers accepted. All claims retain pending human clinical review. Critic receives an isolated copy; deterministic annotation revision never changes clinical content or urgency. Independent source text review and clinical correction loop remain outstanding.
- Traceable summary now cites evidence for the included differential list; panic disorder statement records symptom observation when asked. Dangerous hypotheses remain listed despite low internal weights. Report trace is a snapshot, not a shared mutable list.
- Severe hypernatremia (>155 mmol/L) triggers the same conservative immediate assessment policy as other critical electrolyte findings, linked to Yun et al. 2023, Table 2 (PMC10175862). Distinguish source classification from local safety policy. Normal ECG does not exclude intermittent arrhythmia; remove arbitrary 3 AM glucose scheduling. Current danger preflight in CLI and UI.
- Crawler interleaves hypotheses, counts completed jobs, excludes flagged records from support pointers, caps and deduplicates candidates, separates HTTP cache representations, does not treat a publisher web search result as a guideline automatically. Still lexical discovery, not risk-of-bias or entailment on original documents. No autonomous knowledge base updates.
- Synthetic benchmark compares greedy/adaptive modes using explicit expected disposition, required/forbidden active actions, diagnosis hit, budget and integrity; public fixtures are not independent medical gold standard. No official judge score claimed.
- Strict structured input type checking, separate semantic review UI and export annotations, versioned examples, tests, wheel build.

## Remaining gates
1. Judge approval for interpretation of the question limit and laboratory panel definition. The focused workflow counts each independently answered part against the question limit.
2. Independently reviewed and calibrated priors, likelihoods, action loss and clinical rules; prospective evaluation. No calibrated EVSI or diagnostic accuracy claim.
3. Original source passages, conflict and guideline currency review, risk-of-bias, semantic entailment validated against clinician labels. Model's same-provider audit of paraphrases is not independent clinical validation. Annotation revision does not fix medical content automatically.
4. Live Haiku and Gemma runs, a live crawler evaluation, repository-wide cleaning of lint and formatting findings, and type checks.
5. Full laboratory interpretation depends on patient demographics, reference ranges, units, sample validity and clinician evaluation; not all abnormal CBC/LFT/RFT values drive clinical rules. Additional lab rules require clinical review.
6. License not selected; do not publish identifiable clinical data, secrets or literature cache. Keep existing Git history by copying changes into checkout, not replacing repository metadata.
