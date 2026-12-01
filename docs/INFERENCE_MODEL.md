# Inference model 8.0.4 — reported-answer-v2

**Research-only. No empirical clinical calibration.** This release preserves the existing clinical rules, source registry, providers, interview budget and clinical stop conditions. It repairs an internal forecast/update mismatch and reduces anchoring by removing the topic-specific starting advantage. It does not estimate disease prevalence or the probability of a patient's diagnosis.

## Three different outputs

1. `planning_weight`: normalized categorical weights for **competing leading explanations** used in the question planner. The default profile `neutral` assigns 1/11 to each weighted hypothesis. `vignette` retains historical YAML weights (including 0.36 for nocturnal panic) only for comparison; `uniform_comparator` remains an alias of neutral. Equality of weights is not evidence that diseases have equal incidence. The raw ranking is retained, including ties (`planning_top_candidates`).
2. `DX-COMPATIBILITY-V1`: independent findings, risk factors and opposing criteria, with roles and exact observation IDs; these may support several hypotheses simultaneously. A panic phenotype, abnormal ECG, witnessed apnea, insulin use or anemia is not by itself proof of the cause of the event. Anemia is a possible contributor. No context/lab-specific numerical likelihood ratio is invented. Missing or conflicting findings do not establish absence. The sleep-paralysis/parasomnia branches from 8.0.3 remain rule-based and outside the 11 weighted classes.
3. `RANK-CLINICAL-REVIEW-V1`: visible workup order (safety and rule indications), not a ranking of disease probabilities. The physician/judge view distinguishes the weight rank and workup rank. Patient summary uses clinical findings and criteria, not numerical likelihood thresholds.

The categorical planning weights still cannot represent independent disease marginals. The compatibility layer is multi-label; it does not pretend to be a probabilistic multi-label model. Clinical actions remain governed by the existing deterministic rules, not by the weight rank. `top:` is emitted only for an unambiguous weight maximum.

## Shared response model

The YAML values are original, uncalibrated design inputs, not measured clinical likelihoods. Let q_h(a) be a nonnegative compatibility potential for a **reported** answer class a under hypothesis h. The implementation normalizes these over the modeled informative classes:

```
L_h(a) = q_h(a) / sum_b q_h(b)
P(a | w) = sum_h w_h * L_h(a)
w'_h = w_h * L_h(a) / P(a | w)
```

- Single choice: q is the existing table entry. The table is conditioned on its modeled informative categories. `unknown`, `unsure`, `conflicting`, and explicitly unsupported options are neutral in actual updates and outside the conditional forecast. `lost_delayed_recovery` uses the existing `lost` numeric class; its separate clinical semantics remain intact.
- Multi checklist: for a nonempty selected set S, q is `product(p_i for i in S) / choose(n, |S|)`. The combinatorial factor gives an equal base measure to each possible positive-report cardinality before applying potentials. Explicit none uses `product(1-p_i for all i)`. Omitted items are never written into clinical facts as absent. Normalization can change relative weights because it defines a reporting model; it is not proof of any unreported symptom's absence. This base measure and the conditional independence assumptions are methodological design choices without empirical elicitation.
- Count checklist: canonical report classes use the existing lower-bound tails of the latent count bands (explicit none uses the zero band). Overlapping tails are normalized to a distribution over **reported count classes**, not misinterpreted as disjoint latent exact counts. No canonical symptom identity is used for clinical decision simulation. Real symptom identity remains available to the DSM/safety engine.
- Multiple independently answered parts use the product of their report-class likelihoods. This still assumes conditional independence and can double-count correlated features; no clinical calibration is claimed. Explicit unknown and conflict never update weights. Conditional forecast excludes missingness and out-of-model clinical responses rather than assigning unsupported response probabilities. Safety rules continue to process their actual answers.

`bayes.predictive_rows` and `part_factor` use the same normalized tables. `outcomes` is an exact enumeration of modeled report classes (background: 768; other questions smaller). Tests assert normalization per hypothesis, predictive/update equality for every class, and the law of total expectation for both prior profiles. Caches are keyed by serialized question content and hypothesis order; rows are immutable. There is no trained or fitted parameter in this runtime.

## Lookahead

- Exact expected terminal loss at every enumerated node; no top-three-plus-invented-residual posterior.
- Existing surrogate: severity-weighted entropy + weighted ranking error + binary risk surrogate; per-part cost retained (0.015). This is not a proper clinical utility or judge score. Maximum horizon 3 independent question units, beam width 2. At deeper continuation nodes, explore the three most likely informative branches plus the branch maximizing each must-not-miss hypothesis's weight. Other branches contribute their exact terminal loss and stop. This is a feasible bounded policy approximation, not exhaustive optimal planning or a guarantee of safe triage.
- Exact single-part single/multi answer rule changes can contribute to the existing focused policy's safety/action-change heuristic. Count-band or multipart simulations do not use fabricated symptom identities. The actual deterministic safety engine always takes precedence, including unmodeled clinical responses; no probability mass for those responses is claimed. No change to the management rules or to the five-part/one-part budget.

## Reproducibility and validation

JSON records inference version, prior, likelihood factors, planning weights, compatibility trace, evidence and workup rank. A report produced by a different inference/KB version must be replayed using its historical release; do not silently substitute the new model. `docs/ANCHORING_RESULTS_8.0.4.json`, `docs/PILOT_RESULTS_8.0.4.json` and `docs/BENCHMARK_RESULTS.json` are **synthetic development** results. See [calibration protocol](CALIBRATION_PROTOCOL.md). There is no independent clinical outcome cohort in the archive and no calibrated runtime model.
