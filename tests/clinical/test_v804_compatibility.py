from trace_cad.benchmark import BASE
from trace_cad.engine.answers import unknown_answer
from trace_cad.engine.clinical import ClinicalContext, ClinicalObservation
from trace_cad.engine.labs import LabResults
from trace_cad.engine.session import Session
from trace_cad.pilot import run_anchoring_benchmark
from trace_cad.report.builder import build_report, replay_report, technical_audit


def test_context_and_panic_phenotype_coexist_without_numeric_lr():
    observation = ClinicalObservation(
        finding="witnessed_apnea", assertion="present", source="witness", note="Observed pauses"
    )
    session = Session(context=ClinicalContext(observations=(observation,)))
    while q := session.next_question():
        session.submit(q, BASE.get(q, unknown_answer(session.kb.question(q))))
    report = build_report(session)
    candidates = report["inference_assessment"]["supported_candidates"]
    assert {"npa", "sleep_breathing"} <= set(candidates)
    dx = next(c for c in report["claims"] if c["id"] == "DX-sleep_breathing")
    assert "C:1" in dx["compatibility_observations"]
    assert dx["compatibility_trace"] and not dx["score_calibrated"]
    technical_audit(report, session.kb)
    replay_report(report, session.kb)


def test_lab_contributor_does_not_become_confirmed_cause():
    s = Session(strategy="lab")
    s.submit(s.next_question(), {"state": "aware"})
    s.submit_labs(LabResults(hb=8))
    r = build_report(s)
    dx = next(c for c in r["claims"] if c["id"] == "DX-anemia")
    assert dx["evidence_supported"] and dx["clinical_role"] == "possible_contributor"
    assert not r["inference_assessment"]["etiology_confirmed_by_ranking"]
    assert "L:hb" in dx["compatibility_observations"]
    replay_report(r, s.kb)


def test_unknown_does_not_create_panic_support():
    s = Session()
    while q := s.next_question():
        s.submit(q, unknown_answer(s.kb.question(q)))
    r = build_report(s)
    assert not r["inference_assessment"]["supported_candidates"]


def test_development_contrast_reports_raw_and_compatibility_separately():
    result = run_anchoring_benchmark()
    row = result["summary"]["neutral/focused"]
    assert row["panic_first_by_heuristic_score"] < 8
    assert row["panic_only_evidence_supported"] == 0
    assert row["alternative_evidence_supported"] == 9
    assert row["panic_control_evidence_supported"]
    assert row["unsupported_panic_disorder_confirmations"] == 0
    assert not result["clinical_validation"]
