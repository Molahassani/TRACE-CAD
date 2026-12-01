"""Targeted regression checks for the 8.0.3 maintenance patch."""

import pytest

from trace_cad.benchmark import BASE
from trace_cad.engine import bayes
from trace_cad.engine.clinical import ClinicalContext, ClinicalObservation
from trace_cad.engine.labs import LabResults
from trace_cad.engine.session import Session
from trace_cad.report.builder import build_report, replay_report, technical_audit


def run(answers, **kwargs):
    session = Session(**kwargs)
    while qid := session.next_question():
        session.submit(qid, answers[qid])
    return session


def observation(finding, assertion="present", source="clinician"):
    return ClinicalObservation(finding=finding, assertion=assertion, source=source, note="Synthetic test observation")


def claim(report, claim_id):
    return next(row for row in report["claims"] if row["id"] == claim_id)


@pytest.mark.parametrize("trigger", ["unknown", "conflicting"])
def test_unknown_awakening_preserves_panic_assessment(trigger):
    session = run(BASE | {"awakening": {"trigger": trigger}})
    assert session.question_count == 5
    assert list(session.answers) == ["awareness", "cardiac_risk", "awakening", "panic_features"]
    report = build_report(session)
    assert claim(report, "DXS-PANIC-ATTACK")["criteria_state"] == "MET"
    assert claim(report, "DXS-PANIC-DISORDER")["criteria_state"] != "MET"
    assert "P2-MENTAL-HEALTH-ASSESSMENT" in session.evaluate().active_plan
    technical_audit(report, session.kb)
    replay_report(report, session.kb)


@pytest.mark.parametrize("trigger", ["sleep_paralysis", "confused_arousal"])
def test_unweighted_sleep_clues_are_traceable(trigger, kb):
    session = run(BASE | {"awakening": {"trigger": trigger}})
    assert session.question_count <= 5
    assert "P2-PARASOMNIA" in session.evaluate().active_plan
    assert bayes.answer_factors(kb.question("awakening"), {"trigger": (trigger,)}, kb.hypothesis_ids) is None
    report = build_report(session)
    assert "A:awakening" in claim(report, "P2-PARASOMNIA")["observations"]
    technical_audit(report, kb)
    replay_report(report, kb)


@pytest.mark.parametrize("posture", ["tloc_supine", "tloc_exertion"])
def test_historical_high_risk_recovery_requires_confirmed_context(posture):
    context = ClinicalContext(observations=(observation(posture), observation("high_risk_tloc_recent_fully_recovered")))
    session = Session(context=context)
    assert session.next_question() is None
    report = build_report(session)
    assert report["urgency"] == "emergency_same_day"
    disp = claim(report, "DISP-HIGH-RISK-FAINT-RESOLVED")
    assert set(disp["observations"]) == {"C:1", "C:2"}
    assert "ESC-2018-SYNCOPE.s5" in disp["evidence"]
    replay_report(report, session.kb)
    for unsafe in (
        observation("ongoing_confusion"),
        observation("current_danger"),
        observation("high_risk_tloc_recent_fully_recovered", "absent"),
    ):
        current = Session(context=ClinicalContext(observations=(*context.observations, unsafe)))
        assert current.next_question() is None
        assert current.evaluate().disposition.urgency == "emergency_now"


def test_patient_recovery_report_does_not_downgrade_unverified_high_risk():
    session = Session(
        context=ClinicalContext(
            observations=(
                observation("tloc_supine"),
                observation("high_risk_tloc_recent_fully_recovered", source="patient"),
            )
        )
    )
    assert session.next_question() is None
    assert session.evaluate().disposition.urgency == "emergency_now"


def test_unscreened_cardiac_history_has_missing_information_provenance():
    session = Session(strategy="lab")
    session.submit(session.next_question(), {"state": "aware"})
    session.submit_labs(LabResults(potassium=4.2))
    report = build_report(session)
    assert "M:cardiac_screen" in claim(report, "DISP-LAB-UNSCREENED")["observations"]
    assert report["observations"]["M:cardiac_screen"]["type"] == "missing_information"
    assert "lab_route_selected" not in claim(report, "DISP-LAB-UNSCREENED")["conditions_met"]
    assert "LAB-PANEL-LIMITATIONS" in {row["id"] for row in report["claims"]}
    replay_report(report, session.kb)
    other = Session(strategy="interview")
    other.submit(other.next_question(), {"state": "aware"})
    assert other.evaluate().disposition.id == "DISP-LAB-UNSCREENED"


def test_thyroid_consideration_not_routine_and_rank_policy_explicit():
    base = run(BASE)
    assert "P2-THYROID" not in base.evaluate().active_plan
    context = ClinicalContext(observations=(observation("unexplained_anxiety_after_initial_assessment"),))
    session = run(BASE, context=context)
    report = build_report(session)
    assert claim(report, "P2-THYROID")["action_status"] == "pending_assessment"
    assert "NICE-NG145.s1" in claim(report, "P2-THYROID")["evidence"]
    assert claim(report, "DX-npa")["ranking_policy_id"] == "RANK-CLINICAL-REVIEW-V1"
    assert report["strategy"]["utility_calibrated"] is False
    assert report["strategy"]["decision_method"] == "clinical_policy"
    replay_report(report, session.kb)


def test_hb_ambiguous_reference_does_not_hide_critical_threshold():
    ambiguous = LabResults(hb=12.5)
    assert "hb_reference_uncertain" in {f.id for f in ambiguous.findings()}
    assert "lab.anemia" not in ambiguous.facts()
    assert "lab.anemia" in LabResults(hb=12.5, sex="male").facts()
    assert "lab.hb_very_low" in LabResults(hb=5).facts()


def test_sensitivity_respects_selected_prior_profile():
    session = Session(prior_profile="uniform_comparator")
    assert bayes.sensitivity(session)["prior_profile"] == "uniform_comparator"
