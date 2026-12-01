# Inference model 8.0.4 — reported-answer-v2

**Research-only. No empirical clinical calibration.** The reported-answer model matches forecast and update likelihoods. The neutral default prior removes the topic-specific starting advantage. The weights do not estimate disease prevalence or the probability of a patient's diagnosis.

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

For `panic_features.symptoms`, a report of one or two selected symptoms establishes at least one symptom because additional symptoms may have gone unreported. Its potential is the sum of the two positive latent bands. The table shows how the overlap affects the strongest report.

| Hypothesis | Explicit zero | One or two reported | Three or more reported | Sum of potentials |
|---|---:|---:|---:|---:|
| `npa` | 0.05 | 0.25 + 0.70 = 0.95 | 0.70 | 1.70 |
| `arrhythmia` | 0.20 | 0.45 + 0.35 = 0.80 | 0.35 | 1.35 |

For three or more reported symptoms, the raw potential ratio is 0.70 / 0.35 = 2.00. The normalized report likelihood ratio is (0.70 / 1.70) / (0.35 / 1.35) ≈ 1.59. This attenuation follows from the larger overlap in the `npa` row. The design prioritizes one coherent forecast and update over preserving the raw potential ratio. A fitted reporting model would require data on both reported and elicited symptoms.

## Lookahead

- Exact expected terminal loss at every enumerated node; no top-three-plus-invented-residual posterior.
- The surrogate combines severity-weighted entropy, weighted ranking error, and binary decision loss. Let `risk` be the total planning weight of must-not-miss explanations. Leaving danger unflagged has expected loss `4 * risk`. Flagging danger has expected loss `1 - risk`. The smaller of the two is the loss of the cheaper decision. They cross at `risk = 0.20`, where the two decisions tie and another answer can have high value. Above 0.20, the expected false-alarm loss falls as the surrogate becomes more certain about flagging danger. The 4:1 cost ratio expresses a design preference for avoiding misses. The 0.20 crossing is derived from that preference and has no clinical threshold interpretation.
- Each budget unit costs 0.015 in the surrogate. The horizon is at most three units and the beam width is two. At deeper nodes the planner explores the three most likely informative branches plus the branch maximizing each must-not-miss hypothesis's weight. Other branches contribute their exact terminal loss.
- Exact single-part single/multi answer rule changes can contribute to the focused policy's safety/action-change heuristic. Count-band and multipart simulations omit rule-change scoring. Actual answers always go through the deterministic safety rules. The default budget charges each independent part. Opt-in card counting charges each card one unit. The interview limit is five units and the lab route limit is one.

## Reproducibility and validation

JSON records inference version, prior, likelihood factors, planning weights, compatibility trace, evidence and workup rank. A report produced by a different inference/KB version must be replayed using its historical release; do not silently substitute the new model. `docs/ANCHORING_RESULTS_8.0.4.json`, `docs/PILOT_RESULTS_8.0.4.json` and `docs/BENCHMARK_RESULTS.json` are **synthetic development** results. See [calibration protocol](CALIBRATION_PROTOCOL.md). There is no independent clinical outcome cohort in the archive and no calibrated runtime model.
