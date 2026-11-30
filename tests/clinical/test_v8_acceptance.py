"""Release checks for the fixed-vignette research workflow."""

from copy import deepcopy
from datetime import UTC, datetime

import pytest

from trace_cad.agents.agents import interpret_with_model
from trace_cad.benchmark import BASE, Scenario, scenario_report
from trace_cad.engine.answers import AnswerError, interpret, unknown_answer
from trace_cad.engine.clinical import MEDICATION_CHECKS, ClinicalObservation, PanicEpisode
from trace_cad.engine.labs import LabResults
from trace_cad.engine.session import Session
from trace_cad.llm.base import ModelTimeout
from trace_cad.pilot import PILOT_CASES, context
from trace_cad.report.builder import ReportError, build_report, checksum, replay_report, technical_audit
from trace_cad.report.verification import validate_assessments


def report(*findings, answers=BASE, labs=None, episodes=(), absent=()):
    return scenario_report(
        Scenario(
            "acceptance", answers, "soon", labs=labs, context=context(*findings, episodes=episodes, absent=absent)
        ),
        "focused",
    )


def claim(result, cid):
    return next(c for c in result["claims"] if c["id"] == cid)


PANIC_HISTORY = (
    "recurrent_unexpected_panic",
    "worry_or_behavior_month",
    "medical_substance_excluded",
    "other_psychiatric_excluded",
)


def test_t01_initial_dsm_baseline():
    outcome = Session().evaluate()
    episode = outcome.facts.clinical["episodes"][0]
    assert episode["criteria"] == "INDETERMINATE" and episode["symptoms_present"] == 1
    assert outcome.facts.findings["true_tloc"]["state"] == "unknown"
    assert outcome.disposition.id == "DISP-UNSCREENED"


@pytest.mark.parametrize(
    ("finding", "urgency"), [("ongoing_confusion", "emergency_now"), ("tloc_supine", "emergency_same_day")]
)
def test_t02_t03_existing_safety_information_stops_before_a_question(finding, urgency):
    result = report(finding)
    assert result["question_count"] == 0 and result["urgency"] == urgency
    assert claim(result, next(c["id"] for c in result["claims"] if c["kind"] == "disposition"))["observations"] == [
        "C:1"
    ]


def test_t04_t05_palpitations_do_not_order_monitor_before_risk_assessment():
    answers = BASE | {"cardiac_risk": {"risk": "palp_first"}}
    first = report("ecg_normal", answers=answers)
    assert claim(first, "P1-ECG")["action_status"] == "completed"
    assert claim(first, "P2-AMBULATORY-ECG")["action_status"] == "pending_assessment"
    assert claim(first, "DX-arrhythmia")["status"] == "listed"
    second = report(
        "ecg_normal",
        "initial_cardiac_assessment_complete",
        "rhythm_monitor_indicated",
        "outpatient_monitor_safe",
        answers=answers,
    )
    assert claim(second, "P2-AMBULATORY-ECG")["action_status"] == "required_now"


@pytest.mark.parametrize("signal", ["delayed_recovery", "stereotyped_short_spells", "unusual_posturing"])
def test_t06_t07_suspicion_persists_with_normal_eeg(signal):
    result = report("eeg_normal", signal)
    assert claim(result, "P2-NEURO")["deadline_hours"] == 336
    assert "NICE-NG217.s4" in claim(result, "P2-NEURO")["evidence"]


def test_t08_sleep_workup_and_hsat_limitation():
    result = report("habitual_loud_snoring", "witnessed_apnea", "hsat_negative_or_inconclusive")
    assert claim(result, "P2-SLEEP")["observations"] == ["C:2", "C:1"]
    assert claim(result, "P2-SLEEP-PSG")["action_status"] == "required_now"


def test_t09_t10_same_episode_and_separate_episodes():
    assert report()["clinical_assessment"]["episodes"][0]["criteria"] == "MET"
    result = report(
        episodes=(
            PanicEpisode(episode_id="first", symptoms={"palpitations": "present", "sweating": "present"}),
            PanicEpisode(episode_id="second", symptoms={"trembling": "present", "nausea": "present"}),
        ),
        answers=BASE | {"panic_features": {"onset": "abrupt", "symptoms": "unknown"}},
    )
    assert [e["symptoms_present"] for e in result["clinical_assessment"]["episodes"]] == [1, 2, 2]
    assert all(e["criteria"] == "INDETERMINATE" for e in result["clinical_assessment"]["episodes"])


@pytest.mark.parametrize("supplied", [PANIC_HISTORY[:1], PANIC_HISTORY[:2], PANIC_HISTORY[:3]])
def test_t11_t12_panic_disorder_requires_all_criteria(supplied):
    result = report(*supplied)
    assert claim(result, "DXS-PANIC-ATTACK")["criteria_state"] == "MET"
    assert claim(result, "DXS-PANIC-DISORDER")["criteria_state"] == "INDETERMINATE"


@pytest.mark.parametrize(
    ("labs", "urgency"),
    [
        ({"potassium": 6.5}, "emergency_now"),
        ({"sodium": 120}, "emergency_now"),
        ({"potassium": 4.0}, "prompt_in_person"),
        ({"observations": [{"test_id": "potassium", "value": 6.5}]}, "prompt_in_person"),
    ],
)
def test_t13_t14_labs_and_units(labs, urgency):
    result = report(labs=labs)
    assert result["urgency"] == urgency
    assert result["diagnostic_resolution"] == "undetermined"
    assert result["clinical_assessment"]["episodes"][0]["criteria"] == "INDETERMINATE"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (
            "No chest pain, but palpitations.",
            {("chest_pain", "absent", "unspecified"), ("palpitations", "present", "unspecified")},
        ),
        (
            "تپش قلب داشتم ولی درد قفسه سینه نداشتم",
            {("chest_pain", "absent", "unspecified"), ("palpitations", "present", "unspecified")},
        ),
        ("I don't have palpitations.", {("palpitations", "absent", "unspecified")}),
        ("I had palpitations yesterday, not today.", {("palpitations", "present", "historical")}),
    ],
)
def test_t15_t16_negation_temporality_are_local_proposals(kb, raw, expected):
    reading = interpret(kb.question("panic_features"), raw)
    assert {(m.option, m.assertion, m.temporality) for m in reading.matches["symptoms"]} == expected


def test_t17_conflicts_preserve_sources_and_safety():
    contradictory = context("true_tloc", absent=("true_tloc",))
    result = scenario_report(Scenario("conflict", BASE, "emergency", context=contradictory), "focused")
    assert result["clinical_findings"]["true_tloc"] == {"state": "conflicting", "observations": ["C:1", "C:2"]}
    assert result["urgency"] == "emergency_same_day"


def test_t18_timeout_does_not_modify_confirmed_state():
    class TimeoutProvider:
        def structured(self, *_args):
            raise ModelTimeout("mock timeout")

    session = Session()
    session.submit(session.next_question(), {"state": "aware"})
    question = session.kb.question(session.next_question())
    before = deepcopy(session.answers)
    proposed = interpret_with_model(TimeoutProvider(), question, "نمیدونم")
    assert "ModelTimeout" in proposed.method
    assert session.answers == before and session.pending == question.id


def test_t21_t22_budget_and_replay_lab_route():
    interview = report()
    assert interview["question_count"] == 5 and len(interview["questions"]) == 4
    session = Session(strategy="lab")
    session.submit(session.next_question(), {"state": "aware"})
    assert session.next_question() is None and session.awaiting_labs
    with pytest.raises(AnswerError):
        session.submit("cardiac_risk", {"risk": "none"})
    session.submit_labs(LabResults(potassium=4.2))
    assert replay_report(build_report(session), session.kb)["question_count"] == 1


def test_t23_semantic_audit_cannot_substitute_an_unrelated_source():
    result = report()
    source = result["evidence"]["DSM5TR-PANIC"]["statements"]["s2"]
    review = validate_assessments(
        result,
        [
            {
                "claim_id": "P1-ECG",
                "verdict": "supported",
                "evidence_ref": source["ref"],
                "excerpt": source["text"][:40],
                "reason": "unrelated source",
            }
        ],
    )
    assert any(a == {"claim_id": "P1-ECG", "verdict": "unverified"} for a in review["assessments"])


def test_t24_t25_critic_and_rank_cannot_remove_emergency_action():
    session = Session(context=context("tloc_exertion"))
    session.posterior = dict.fromkeys(session.kb.hypothesis_ids, 0.001) | {"npa": 0.99}
    assert session.next_question() is None

    def mutate(result):
        result["claims"].clear()
        return {"status": "completed", "flags": []}

    result = build_report(session, critic=mutate)
    assert result["urgency"] == "emergency_same_day"
    assert claim(result, "P2-CARDIO-URGENT")["deadline_hours"] == 24
    assert claim(result, "P1-ECG")["action_status"] == "required_now"


def test_t26_t27_coexisting_diagnoses_and_medication_prerequisites():
    result = report(*PANIC_HISTORY, "witnessed_apnea")
    assert claim(result, "P2-SLEEP")["action_status"] == "required_now"
    assert claim(result, "DXS-PANIC-DISORDER")["criteria_state"] == "MET"
    assert claim(result, "P2-PANIC-MEDICATION")["action_status"] == "pending_assessment"
    unknown = report(*PANIC_HISTORY, *MEDICATION_CHECKS)
    assert claim(unknown, "P2-PANIC-MEDICATION")["action_status"] == "pending_assessment"
    cleared = report(*PANIC_HISTORY, *MEDICATION_CHECKS, absent=("ssri_contraindicated",))
    assert claim(cleared, "P2-PANIC-MEDICATION")["action_status"] == "required_now"
    blocked = report(*PANIC_HISTORY, *MEDICATION_CHECKS, "ssri_contraindicated")
    assert claim(blocked, "P2-PANIC-MEDICATION")["action_status"] == "contraindicated"


def test_t28_acute_withdrawal_has_own_rule():
    result = report("unstable_alcohol_withdrawal")
    assert result["urgency"] == "emergency_now"
    assert "NICE-CG100.s2" in claim(result, "P2-ALCOHOL-WITHDRAWAL")["evidence"]
    assert "پانیک" in claim(result, "X-BENZO")["text"]


def test_t29_preserves_reasons_and_selects_highest_priority(kb):
    result = report("delayed_recovery", labs={"potassium": 3.4})
    decision = claim(result, "DISP-RECOVERY-UNCERTAIN")
    assert {r["rule_id"] for r in decision["matched_reasons"]} >= {"DISP-RECOVERY-UNCERTAIN", "DISP-LAB-ABNORMAL"}
    reversed_rules = kb.rules.model_copy(update={"disposition": tuple(reversed(kb.rules.disposition))})
    reordered = kb.model_copy(update={"rules": reversed_rules})
    episode = Session(kb=reordered, context=context("tloc_supine", "ongoing_confusion"))
    assert episode.evaluate().disposition.urgency == "emergency_now"


def test_t30_reproduce_and_reject_tampered_evidence(kb):
    session = Session()
    while qid := session.next_question():
        session.submit(qid, BASE.get(qid, unknown_answer(kb.question(qid))))
    result = build_report(session, now=datetime(2026, 11, 30, tzinfo=UTC))
    assert replay_report(result, kb)["clinical_fingerprint"] == result["clinical_fingerprint"]
    changed = deepcopy(result)
    claim(changed, "P1-ECG")["observations"] = ["C:missing"]
    changed["integrity"]["sha256"] = checksum(changed)
    with pytest.raises(ReportError, match="unknown observations"):
        technical_audit(changed, kb)


def test_volunteered_safety_report_does_not_spend_a_question(kb):
    session = Session(kb=kb)
    session.submit(session.next_question(), {"state": "aware"})
    session.next_question()
    session.record_existing_observation(
        ClinicalObservation(
            finding="immediate_self_harm_risk", assertion="present", source="patient", note="Synthetic safety fixture"
        )
    )
    result = build_report(session)
    assert result["question_count"] == 1 and result["urgency"] == "emergency_now"
    assert replay_report(result, kb)["clinical_fingerprint"] == result["clinical_fingerprint"]


def test_pilot_category_counts_and_unique_scenarios():
    assert sorted(len(group) for group in PILOT_CASES.values()) == [5, 10, 10, 10, 10, 15]
    assert len({case.name for group in PILOT_CASES.values() for case in group}) == 60
