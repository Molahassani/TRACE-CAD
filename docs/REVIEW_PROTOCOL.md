# Independent clinical and competition review

This protocol is a proposed review process, **not** the official rubric.

1. Fix the official question-count semantics and allowed model IDs. Freeze the case, question bank, evidence snapshot and scoring rules.
2. Have two clinicians independently label scripted responses for each relevant finding as present/absent/unknown and specify justified differential, urgency, essential next steps, conditional actions and unnecessary actions. Record disagreement; adjudicate before model runs.
3. Review each report claim against its observations, exact source locator, applicability and potential contradiction. Mark support (yes/no/unclear), clinical appropriateness (yes/no/unclear), action timing and omissions. Use `evidence_review_queue` from JSON as a starting point. Do not treat model critic output as a clinical label.
4. Run identical scripts with Haiku and Gemma using pinned configurations and record model/version, latency, actual question count, answer parsing errors, safety misses, and extra actions. Separate offline runs from model runs.
5. Score using the official rubric only when available. Report diagnosis and action scores separately, all safety failures, and inter-rater agreement. Do not tune weights on the held-out assessment cases.
6. Revise YAML only after human adjudication; add regression test; re-run all tests and regenerate clinical logic documentation and examples. Audit provenance and repeat the independent review.

Release gates: no critical safety regression, documented scoring assumptions, live backend/Streamlit smoke tests, no secrets or patient identifiers in artifacts, clinician signoff. A software test pass is not a clinical validation result.

## Record original-source review

Use `trace-cad audit report.json --source-review attestation.json` to validate a reviewer’s recorded assessments against the report hash and evidence snapshot. Each assessment binds one claim-reference pair to the original version and locator. Copy the source URL from `original_url` when provided and use `source_url` otherwise. The tool checks excerpts against any excerpt saved in that snapshot. Reviewers must open the original guidance and assess the full recommendation in context.

```json
{
  "report_sha256": "<report integrity.sha256>",
  "reviewer_id": "<reviewer identifier>",
  "reviewed_on": "2026-11-30",
  "assessments": [
    {
      "claim_id": "<claim ID>",
      "evidence_ref": "<statement reference>",
      "source_version_year": 2023,
      "source_locator": "<locator from the report>",
      "source_url": "<source URL or original URL>",
      "excerpt": "<short exact excerpt>",
      "applicability": "indirect",
      "verdict": "partial",
      "reason": "<reason and material omissions>"
    }
  ]
}
```

Store two reviewers’ files separately. Compare their verdicts and applicability on shared claim-reference pairs and obtain third-reviewer adjudication for disagreements. Preserve report hashes and source versions for each decision. Identity verification, adjudication and clinical release approval require the research team.
