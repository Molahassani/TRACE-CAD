import pytest

from trace_cad.benchmark import BASE, SCENARIOS
from trace_cad.engine.answers import unknown_answer
from trace_cad.engine.case import FINDINGS, VIGNETTE
from trace_cad.engine.labs import LabResults
from trace_cad.engine.session import Session
from trace_cad.report.brief import BRIEF, patient_handout
from trace_cad.report.builder import build_report
from trace_cad.report.render import to_html


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda scenario: scenario.name)
def test_public_session_budget_and_actions(scenario):
    session = Session(strategy="interview" if scenario.labs is None else "lab")
    while qid := session.next_question():
        q = session.kb.question(qid)
        assert session.question_count + len(q.parts) <= session.limit
        session.submit(qid, scenario.answers.get(qid, unknown_answer(q)))
    if session.awaiting_labs:
        session.submit_labs(LabResults(**scenario.labs))
    report = build_report(session)
    disposition = next(c for c in report["claims"] if c["kind"] == "disposition")
    last_safety = next(event for event in reversed(report["trace"]) if event["event"] == "safety_check")
    assert (last_safety["level"], last_safety["rule"]) == (report["disposition"], disposition["rule_id"])
    assert last_safety["conditions_met"] == disposition["conditions_met"]
    assert last_safety["evidence"] == disposition["evidence"]
    assert report["question_count"] == sum(len(r.answer) for r in session.records)
    assert report["disposition"] == scenario.expected_level
    actions = {c["id"] for c in report["claims"] if c["status"] == "recommended"}
    assert set(scenario.required_actions) <= actions
    assert not set(scenario.forbidden_actions) & actions


@pytest.mark.parametrize("route", ["interview", "lab"])
@pytest.mark.parametrize("budget_unit", ["part", "card"])
def test_persistent_confusion_needs_no_more_answers(route, budget_unit):
    session = Session(strategy=route, budget_unit=budget_unit)
    session.submit(session.next_question(), {"state": "ongoing_confusion"})
    report = build_report(session)
    assert report["question_count"] == 1 and not report["lab_panel_requested"]
    assert report["disposition"] == "emergency"
    claim = next(c for c in report["claims"] if c["kind"] == "disposition")
    assert claim["observations"] == ["A:awareness"]
    assert "NHS-CONFUSION.s1" in claim["evidence"]
    assert claim["text"] in to_html(report)


def test_card_budget_includes_medication_and_substance_history():
    session = Session(budget_unit="card")
    while qid := session.next_question():
        answer = {"age": "lt40", "conditions": ["new_medication"]} if qid == "background" else BASE[qid]
        session.submit(qid, answer)
    report = build_report(session)
    assert report["questions"][-2:] == ["panic_features", "background"]
    assert report["question_count"] == report["question_limit"] == 5
    assert report["question_budget_note_fa"] is None
    action = next(c for c in report["claims"] if c["id"] == "P2-SUBSTANCE")
    assert action["status"] == "recommended" and "A:background" in action["observations"]


def test_uncertain_and_delayed_recovery_are_distinct(kb):
    assert unknown_answer(kb.question("awareness")) == {"state": ("unsure",)}
    session = Session()
    while qid := session.next_question():
        answer = {"state": "delayed_recovery"} if qid == "awareness" else BASE[qid]
        session.submit(qid, answer)
    report = build_report(session)
    assert report["disposition"] == "prompt"
    neuro = next(c for c in report["claims"] if c["id"] == "P2-NEURO")
    assert neuro["status"] == "recommended" and "A:awareness" in neuro["observations"]


def test_handout_uses_supplied_history_and_resolvable_sources(kb):
    page = patient_handout(kb)
    assert VIGNETTE in page and "I was confused" in VIGNETTE
    assert all(VIGNETTE[slice(*f.span)] == f.quote for f in FINDINGS)
    assert all(kb.statement(ref)[0].url in page for _, _, refs in BRIEF for ref in refs)


def test_noncritical_labs_leave_cardiac_risk_unscreened():
    session = Session(strategy="lab")
    session.submit(session.next_question(), {"state": "aware"})
    session.submit_labs(LabResults(potassium=4.2))
    report = build_report(session)
    safety = [event for event in report["trace"] if event["event"] == "safety_check"][-1]
    assert (safety["level"], safety["rule"]) == ("prompt", "DISP-LAB-UNSCREENED")
    assert report["disposition"] == "prompt"


def test_preserved_awareness_with_unknown_cardiac_risk_is_prompt():
    session = Session()
    while qid := session.next_question():
        answer = {"risk": "unknown"} if qid == "cardiac_risk" else BASE[qid]
        session.submit(qid, answer)
    report = build_report(session)
    disposition = next(c for c in report["claims"] if c["kind"] == "disposition")
    assert report["disposition"] == "prompt"
    assert disposition["id"] == "DISP-CARDIAC-UNKNOWN"
    assert disposition["observations"] == ["A:cardiac_risk"]
