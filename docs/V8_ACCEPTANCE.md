# TRACE-CAD 8.0.1 research release review

Historical 8.0.1 review; see [current patch](PATCH_8.0.4.md) and [test results](TEST_RESULTS.txt) for the current release.

The release covers the supplied vignette about three nocturnal awakenings. It uses one deterministic clinical engine across Streamlit, the CLI and scripted tests. Each independent interview answer consumes one slot. Existing records and volunteered safety information are recorded separately.

## Acceptance and remaining evidence

| Review area | Implementation and verification |
| --- | --- |
| Episode and disorder criteria | The index history confirms faintness as one DSM symptom. Episode observations are never pooled. Intense fear or discomfort, abrupt onset, peak and symptom count are tracked separately. A–D and medication eligibility have independent states. Structured conflicts retain the source observations. T01, T09–T12, T17, T26–T27. |
| Safety and appropriate action | Highest urgency and shortest deadline take precedence. The trace retains other matched rules. Current emergency, same-day assessment, specialist referral and planned follow-up are distinct. The referral clocks for cardiovascular concern and suspected first seizure remain independent. The default case preserves an initial ECG. Repeat, inpatient and outpatient assessments are distinguished. T02–T08, T13–T14, T24–T25, T28–T29. |
| Diagnostic uncertainty | The compiler can report an undetermined cause and keep concurrent hypotheses. Safety rules work independently of heuristic scores. A confirmed sleep or neurological clue can move that workup up in the report. The model weights remain research assumptions and do not determine a diagnosis or exclude a risk. |
| Free text and transactional recording | Narrow offline cues are proposals. The model's span, temporality, experiencer and episode are logged as pending interpretation. Clinically authoritative entries require confirmation. Provider failure preserves committed answers. T15–T20. |
| Budget and planning | All four workflows count independent parts at selection and submission. Streamlit presents the parts separately. Bounded lookahead considers safety and answer cost. The lab route permits one independent answer. T21–T22. |
| Evidence and replay | The technical audit validates observations, claim ID, rule, source, locator and version. Evidence cards distinguish source type, applicability, strength and certainty. Clinical replay checks the digest of the deterministic output and safety events. The advisory model review uses an excerpt from the original when available. T23–T24, T30. |
| Provider integration | Anthropic strict tools and the Gemma backend JSON Schema contract are tested with mocked transports, including retries, refusal, timeout and truncation. Live execution of either provider remains pending in an environment with verified configuration. |
| Laboratory route | The legacy unit-labelled numerical form and structured measurement metadata share one safety policy. Analytes are optional. Unusable units or samples require verification and normal values do not settle the cause. The official panel definition remains subject to the competition rules. |
| Reporting and UI | Persian RTL, separate presentation views for patient, clinician and judge, continuously displayed budget, action status, criteria states, evidence explorer and JSON, Markdown and printable HTML. Presentation views are session controls. Clinical deployment requires an authenticated environment and its own privacy controls. |
| Evaluation | The pilot contains 60 synthetic fixed-vignette fixtures in six groups. Offline fixed and focused runs are programmatic. The raw model comparisons require their respective live backends. Held-out clinical cases, a blinded physician panel, inter-rater agreement, confidence intervals on clinical outcomes and an official competition rubric remain external work. |
| Release status | The technical audit can pass in research mode. The clinical-release check remains blocked pending independent review, validation and applicable approvals. |

The 24-hour specialist deadline applies to qualifying suspected or confirmed transient loss of consciousness with cardiac flags. Same-day assessment for unexplained recurrent nocturnal loss of consciousness is a conservative protocol choice. A history of cardiac disease with preserved awareness warrants appropriate assessment based on the case rather than automatically assigning the emergency tier. [NICE CG109](https://www.nice.org.uk/guidance/cg109/chapter/Recommendations)

The neurological pathway uses a two-week specialist appointment for a stable suspected first seizure, with prompt EEG if requested and explicit recognition of a normal EEG's limitations. Sleep study selection follows the results of the sleep assessment, with a separate PSG pathway after a failed home study or in specified comorbidities. [NICE NG217](https://www.nice.org.uk/guidance/ng217/chapter/1-Diagnosis-and-assessment-of-epilepsy), [AASM diagnostic testing](https://pubmed.ncbi.nlm.nih.gov/28162150/)

## Confirmed input and replay

The optional context is available through `demo --context context.json`, `interview --context context.json` or the Streamlit sidebar. The CLI also accepts a top-level `context` object in the scripted answers file. The `index` episode is the single event discussed by the interview. Additional episode IDs keep findings separate. Only clinician-sourced records are used for exclusion criteria, outpatient rhythm eligibility and medication clearance.

```json
{
  "observations": [
    {"finding":"witnessed_apnea","assertion":"present","source":"witness","note":"Synthetic witness account of observed pauses."}
  ],
  "episodes": [
    {"episode_id":"index","intense_fear_or_discomfort":"unknown","abrupt_onset":"unknown","peak_within_minutes":"unknown","symptoms":{"palpitations":"present"}}
  ]
}
```

For the lab route, `labs` accepts standard unit-labelled fields or an `observations` array with `test_id`, `value`, `unit`, `reference_low`, `reference_high`, `collection_time`, `laboratory_flag` and `sample_quality`. The supported analytes and units are defined in `engine/labs.py`. Use either the numeric field or the structured row for a given analyte in one sample.

`lab_category` identifies laboratory interval findings, actionable clinical screens, stated critical flags and data-quality findings. Each measurement has an `L:<test_id>` observation. A reported interval is applied in the submitted unit. Analyte-specific safety thresholds remain active independently. A recognized numerical unit and a usable specimen are necessary to derive severity. A stated critical flag prompts confirmation even when severity cannot be derived.

The haemoglobin severity screen uses the WHO ranges for nonpregnant adults aged 15–65. Same-day assessment below 7 g/dL and escalation when severe anaemia co-occurs with symptoms or cardiac disease are local research policies for this vignette. Significant ongoing bleeding or haemodynamic instability activates urgent safety advice even if haemoglobin is unavailable or appears normal. Relevant existing observations accepted by the engine are `suspected_active_blood_loss`, `significant_ongoing_bleeding`, `hemodynamic_instability`, `current_anemia_symptoms` and `known_cardiovascular_disease`. [WHO haemoglobin guideline](https://www.who.int/publications/i/item/9789240088542), [NICE CG141](https://www.nice.org.uk/guidance/cg141/chapter/Recommendations)

Duration measures time to recovery. The ranges are under 2 minutes, 2 to under 5, 5 to under 30, 30 to under 60, and 60 minutes or longer. Existing observations can record `symptoms_improved_after_food` separately. Medication review must include a clinician finding with `ssri_contraindicated` set to `absent` for eligibility. The central engine emits action status, including `deferred_for_safety`, for the report and interface.

`trace-cad audit report.json` verifies the technical audit with the current knowledge version. `trace-cad replay report.json` recomputes the clinical result and safety decisions using the recorded question selections. Runtime latency and advisory AI output can differ between sessions. `trace-cad audit report.json --clinical-release` exposes the separate clinical release gate.

## Pilot and review procedure

Run `trace-cad pilot --out out/pilot.json` for the offline comparison. Append `--provider haiku --provider gemma` to run configured backends against synthetic data. Models evaluated without TRACE-CAD get the same already-observed case material and a neutral action codebook. They do not receive the TRACE-CAD decision, evidence or rule outcomes. The raw comparison measures decision quality after identical information has been obtained. Interactive question selection is compared separately by the focused and fixed workflows.

`--review-out out/blind.json` emits shuffled review packets without system names. Keep the identifier-to-system mapping in the pilot results apart from the packets distributed to reviewers.

The offline pilot observed 0 of 60 under-triaged fixtures in the focused workflow and 1 of 60 in the fixed workflow. Both had zero item-budget violations and zero over-triage under the fixture labels. These figures apply to the synthetic development tests. Execution details are in [the verification log](TEST_RESULTS.txt).

The four published-history replays embed the project vignette and use the information available to the selected interview. In the REM-related OSA replay, sleep remains in the unresolved differential and sleep testing stays conditional because the interview acquired no respiratory clue. A choking pattern placed sleep evaluation first in the replay with coexisting frontal lobe seizures and OSA. Post-event features in the insular seizure replay retained neurological and sleep evaluation. [REM-related OSA](https://pmc.ncbi.nlm.nih.gov/articles/PMC10128295/), [coexisting OSA and nocturnal frontal lobe seizures](https://pmc.ncbi.nlm.nih.gov/articles/PMC4173094/), [insular seizures](https://pmc.ncbi.nlm.nih.gov/articles/PMC2603537/)

Run `trace-cad anchoring --out out/anchoring.json` to compare two priors and two question policies on ten synthetic cases. With vignette weights, panic had the highest heuristic score in 8 of 9 alternative-diagnosis cases and appeared first in the interface in 2 of 9. With uniform comparator weights, those counts were 6 of 9 and 2 of 9. The expected alternative was among the first three displayed in 9 of 9 cases. All four configurations activated 8 of 8 prespecified alternative actions and produced zero unsupported panic disorder confirmations. The exercise leaves the default priors intact. These are fixture results.

`trace-cad provider-smoke haiku` requires `ANTHROPIC_API_KEY`. `trace-cad provider-smoke gemma` requires an accessible schema-capable Gemma endpoint. The smoke command verifies the expected constrained mode, schema version and reply content on synthetic input. In this workspace Haiku lacked a key and the default Gemma transport was unavailable. The paired live comparisons remain pending.

For an independent clinical assessment, freeze the vignette, expected actions, timing, scope and codebook. Two clinicians should review model-blind packets and adjudicate disagreements before aggregating diagnosis, action, triage, extraction and citation metrics. Treat wholly new patient histories as a separate generalization study requiring an appropriately scoped engine. The internal judge score is a development instrument.

The official competition scoring rubric and exact panel contents still require confirmation from the organizers. Reviewers must use synthetic or appropriately de-identified data. Reports can include raw interview text and clinical notes. API credentials are supplied through environment variables and the provider adapter requires HTTPS outside permitted loopback configurations. Public redistribution still requires the project owner to resolve the license and examine any obligations for reused source material.
