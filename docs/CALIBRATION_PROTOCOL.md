# Calibration and independent validation protocol

**Status: pending data, not performed.** The 8.0.4 release has no independent clinical cohort. Equal starting weights, normalized answer likelihoods, mathematical coherence, and synthetic regression performance are not empirical calibration. Do not tune likelihoods to the public 10-case anchoring challenge or 60-case pilot and then describe the same cases as independent validation.

## Data and reference standard

- Define a target population and consecutive inclusion/exclusion criteria before collection (this prototype concerns one fixed adult nocturnal panic-like vignette). Record the sampling frame, setting, ascertainment and follow-up. Obtain appropriate privacy and ethics approval. Do not put patient records or identifiers in the repository.
- Use independent clinicians and appropriate diagnostic workup to adjudicate the actual cause(s), coexisting conditions, uncertainty and required actions. Record insufficient evidence and unresolved cases; avoid a forced single label. Determine eligible single-leading-explanation cases for the limited categorical analysis and report how many and why cases were excluded. For coexisting etiologies, design a separate multilabel target and collect enough positive and negative outcomes for each condition. This release's numeric planning scores cannot be reinterpreted as disease-specific marginal probabilities.
- Freeze software version, KB, response encoding, prior, question policy and target. Keep a patient-disjoint development split and a genuinely independent held-out split; ideally use different sites/time periods. A supplied dataset provenance string is not proof of independence. Avoid reusing the held-out results to tune the model.
- For each eligible episode obtain the final report's `planning_weight` for **every** weighted hypothesis and the adjudicated leading explanation. Use pseudonymous patient-group IDs to prevent leakage. Record clinical disposition separately, including undertriage and unnecessary actions. Fit clinical likelihoods/priors only on sufficiently large representative development data; account for feature dependence and response missingness. The current report-model normalization is not a substitute for this.

## Executable research tool

`python scripts/evaluate_calibration.py <private_dataset.json> --out out/calibration.json`

The script fits a single temperature parameter on the development split using a fixed search grid, then reports held-out multiclass log loss, multiclass Brier score, tie-aware top-one accuracy, classwise observed fractions/mean weights and descriptive reliability bins. It rejects duplicate case IDs, overlapping patient groups, incorrect model/target, malformed distributions, and absent provenance metadata. It cannot verify reference standards, cohort representativeness or sample size. No parameter is imported into the clinical engine. A single temperature cannot repair class-specific bias, missing clinical features or causal misattribution; further fitting requires independent data and a prespecified model revision. Compare discrimination, calibration curves with uncertainty, clinical utility and safety; obtain clinician/statistician review before considering deployment.

Input contract (`classes` must contain all planning classes for an actual evaluation; example below is abbreviated and intentionally contains no patient records):

```json
{
  "dataset_id": "deidentified-cohort-identifier",
  "dataset_kind": "independent_clinical",
  "model_id": "reported-answer-v2",
  "kb_version": "exact-kb-version-from-report",
  "prior_profile": "neutral",
  "target": "single_adjudicated_leading_explanation",
  "reference_standard": "documented diagnostic workup and independent adjudication",
  "sampling_description": "predefined consecutive sampling and eligibility",
  "classes": ["npa", "arrhythmia", "reflex_orthostatic", "sleep_breathing", "seizure", "nightmare_ptsd", "substance", "hypoglycemia", "thyrotoxicosis", "vestibular", "anemia"],
  "development": [],
  "held_out": []
}
```

Each nonempty split contains objects with `case_id`, `patient_group_id`, `label` (one member of `classes`) and `weights` (all classes, finite nonnegative numbers summing to one). Empty splits intentionally fail validation. `synthetic_development` is accepted for software testing only. The output always sets `clinical_validation` and `approved_for_runtime` to false; no fitted artifact is a clinical release authorization.

## Methodological references

- Van Calster B et al. Calibration: the Achilles heel of predictive analytics. BMC Medicine 2019;17:230. https://pubmed.ncbi.nlm.nih.gov/31842878/
- Collins GS et al. Evaluation of clinical prediction models (part 1): from development to external validation. BMJ 2024;384:e074819. https://www.bmj.com/content/384/bmj-2023-074819
- Riley RD et al. Evaluation of clinical prediction models (part 2): how to undertake an external validation study. BMJ 2024;384:e074820. https://www.bmj.com/content/384/bmj-2023-074820

These references justify evaluating calibration and external validity, not the numerical YAML values or the chosen report-space base measure. Clinical evidence stays in the existing curated KB.
