# Independent clinical and competition review

This protocol is a proposed review process, **not** the official rubric.

1. Fix the official question-count semantics and allowed model IDs. Freeze the case, question bank, evidence snapshot and scoring rules.
2. Have two clinicians independently label scripted responses for each relevant finding as present/absent/unknown and specify justified differential, urgency, essential next steps, conditional actions and unnecessary actions. Record disagreement; adjudicate before model runs.
3. Review each report claim against its observations, exact source locator, applicability and potential contradiction. Mark support (yes/no/unclear), clinical appropriateness (yes/no/unclear), action timing and omissions. Use `evidence_review_queue` from JSON as a starting point. Do not treat model critic output as a clinical label.
4. Run identical scripts with Haiku and Gemma using pinned configurations and record model/version, latency, actual question count, answer parsing errors, safety misses, and extra actions. Separate offline runs from model runs.
5. Score using the official rubric only when available. Report diagnosis and action scores separately, all safety failures, and inter-rater agreement. Do not tune weights on the held-out assessment cases.
6. Revise YAML only after human adjudication; add regression test; re-run all tests and regenerate clinical logic documentation and examples. Audit provenance and repeat the independent review.

Release gates: no critical safety regression, documented scoring assumptions, live backend/Streamlit smoke tests, no secrets or patient identifiers in artifacts, clinician signoff. A software test pass is not a clinical validation result.
