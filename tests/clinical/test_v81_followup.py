import tomllib
from datetime import date
from pathlib import Path

import pytest

from trace_cad import __version__
from trace_cad.cli import main
from trace_cad.engine.answers import AnswerError, interpret, unknown_answer
from trace_cad.engine.clinical import MEDICATION_CHECKS, ClinicalContext, ClinicalObservation, panic_assessment
from trace_cad.engine.labs import LabResults
from trace_cad.engine.rules_eval import evaluate
from trace_cad.engine.session import Session
from trace_cad.pilot import context, run_anchoring_benchmark
from trace_cad.report.builder import build_report, replay_report, technical_audit
from trace_cad.report.verification import validate_assessments, validate_source_review


@pytest.mark.parametrize(
    ("worry", "existing", "state"),
    [
        ("recent", (), "absent"),
        ("recent", ("worry_or_behavior_month",), "conflicting"),
        ("conflicting", (), "conflicting"),
        ("no_worry", (), "unknown"),
        ("month_plus", (), "present"),
    ],
)
def test_reported_duration_of_worry(worry, existing, state):
    result = panic_assessment({"pattern_history": {"worry": (worry,)}}, context(*existing))
    assert result["disorder_criteria"]["B"] == state


def test_conflicting_cardiac_screen_keeps_same_day_contact():
    session = Session()
    session.submit(session.next_question(), {"state": "aware"})
    session.submit(session.next_question(), {"risk": "conflicting"})
    assert session.evaluate().disposition.id == "DISP-CARDIAC-UNKNOWN"


def test_integrity_block_cannot_grant_clinical_validation():
    from trace_cad.report.builder import ReportError

    session = Session(context=context("ongoing_confusion"))
    assert session.next_question() is None
    result = build_report(session)
    result["integrity"]["clinical_validation"] = True
    with pytest.raises(ReportError, match="integrity assertion"):
        technical_audit(result, session.kb)


def _lab_report(data: dict, *existing: str) -> dict:
    session = Session(strategy="lab", context=context(*existing))
    session.submit(session.next_question(), {"state": "aware"})
    session.submit_labs(LabResults(**data))
    report = build_report(session)
    assert replay_report(report, session.kb)["clinical_fingerprint"] == report["clinical_fingerprint"]
    return report


@pytest.mark.parametrize(
    ("hb", "severity", "urgency", "signals"),
    [
        (11.5, "mild", "prompt_in_person", ()),
        (8.0, "moderate", "prompt_in_person", ()),
        (7.5, "severe", "prompt_in_person", ()),
        (7.5, "severe", "emergency_same_day", ("current_anemia_symptoms",)),
        (7.5, "severe", "emergency_same_day", ("known_cardiovascular_disease",)),
        (5.0, "severe", "emergency_same_day", ()),
    ],
)
def test_hemoglobin_safety_uses_severity_and_context(hb, severity, urgency, signals):
    report = _lab_report({"hb": hb}, *signals)
    claims = {claim["id"]: claim for claim in report["claims"]}
    assert claims["LAB-anemia"]["severity"] == severity
    assert claims["P2-ANEMIA-REVIEW"]["action_status"] == "required_now"
    assert "L:hb" in claims["P2-ANEMIA-REVIEW"]["observations"]
    assert report["urgency"] == urgency
    assert report["diagnostic_resolution"] == "undetermined"


@pytest.mark.parametrize("finding", ["significant_ongoing_bleeding", "hemodynamic_instability"])
def test_emergency_bleeding_without_waiting_for_labs(finding):
    session = Session(strategy="lab", context=context(finding))
    assert session.next_question() is None
    report = build_report(session)
    assert report["urgency"] == "emergency_now"
    assert report["question_count"] == 0
    assert "C:1" in next(c for c in report["claims"] if c["id"] == "DISP-ACTIVE-BLEEDING")["observations"]
    normal_hb = evaluate(session.kb, {}, session.posterior, LabResults(hb=14).facts(), session.context)
    assert normal_hb.disposition.id == "DISP-ACTIVE-BLEEDING"


def test_reported_intervals_and_clinical_safety_are_separate():
    report = _lab_report(
        {
            "observations": [
                {"test_id": "alt", "value": 45, "unit": "U/L", "reference_high": 40},
                {"test_id": "ast", "value": 90, "unit": "U/L", "reference_high": 100},
                {"test_id": "wbc", "value": 3.5, "unit": "10^9/L", "reference_low": 4},
                {"test_id": "platelets", "value": 140, "unit": "10^9/L", "reference_low": 150},
                {"test_id": "bilirubin", "value": 1.4, "unit": "mg/dL", "reference_high": 1.1},
                {"test_id": "creatinine", "value": 120, "unit": "µmol/L", "reference_high": 110},
                {"test_id": "potassium", "value": 7, "unit": "mmol/L", "reference_high": 8},
                {"test_id": "hb", "value": 5, "unit": "g/dL", "sample_quality": "unsuitable"},
                {"test_id": "albumin", "value": 2, "unit": "g/dL", "reference_low": 3},
            ]
        }
    )
    claims = {claim["id"]: claim for claim in report["claims"]}
    assert claims["LAB-transaminases_raised"]["analytes"] == ["alt"]
    assert claims["P2-HEPATIC-REVIEW"]["action_status"] == "required_now"
    assert claims["LAB-reference_albumin"]["lab_category"] == "reference_range"
    assert {
        "LAB-wbc_abnormal",
        "LAB-platelets_abnormal",
        "LAB-bilirubin_raised",
        "LAB-renal_impairment",
    } <= claims.keys()
    assert "LAB-anemia" not in claims
    assert claims["LAB-review_hb"]["lab_category"] == "data_quality"
    assert report["observations"]["L:potassium"]["interpretation_status"] == "within_reported_interval"
    assert report["urgency"] == "emergency_now"
    assert "L:potassium" in claims["DISP-LAB-CRITICAL"]["observations"]


def test_unknown_units_cannot_interpret_a_value_but_critical_flag_is_acted_on():
    report = _lab_report({"observations": [{"test_id": "hb", "value": 5, "laboratory_flag": "critical"}]})
    claims = {claim["id"]: claim for claim in report["claims"]}
    assert claims["LAB-critical_flag_hb"]["lab_category"] == "reported_critical_flag"
    assert claims["DISP-LAB-FLAG"]["urgency"] == "emergency_same_day"
    assert "LAB-hb_very_low" not in claims
    with pytest.raises(ValueError, match="boolean"):
        LabResults(observations=({"test_id": "hb", "value": True, "unit": "g/dL"},))
    with pytest.raises(ValueError, match="TSAT"):
        LabResults(observations=({"test_id": "tsat", "value": 101, "unit": "%"},))


@pytest.mark.parametrize("mode", ["focused", "fixed", "greedy", "adaptive"])
def test_atomic_budget_enforced_in_all_modes_and_submit(mode):
    interview = Session(planning_mode=mode)
    while qid := interview.next_question():
        interview.submit(qid, unknown_answer(interview.kb.question(qid)))
    assert (
        interview.question_count
        == sum(len(interview.kb.question(record.question_id).parts) for record in interview.records)
        <= 5
    )
    lab = Session(strategy="lab", planning_mode=mode)
    lab.submit(lab.next_question(), {"state": "aware"})
    lab.pending = "background"
    with pytest.raises(AnswerError, match="Question budget exceeded"):
        lab.submit("background", {"age": "lt40", "conditions": "none"})
    assert lab.question_count == 1
    assert lab.next_question() is None and lab.awaiting_labs


@pytest.mark.parametrize(
    ("text", "band"),
    [
        ("119 seconds", "seconds"),
        ("120 seconds", "two_to_five"),
        ("۳ دقیقه", "two_to_five"),
        ("5 minutes", "minutes"),
        ("۳۰ دقیقه", "thirty_to_sixty"),
        ("59 minutes", "thirty_to_sixty"),
        ("۶۰ دقیقه", "long"),
        ("1 hour", "long"),
    ],
)
def test_duration_time_boundaries(kb, text, band):
    assert interpret(kb.question("duration"), text).answer == {"length": (band,)}


def test_food_response_is_not_duration_or_hypoglycemia(kb):
    reading = interpret(kb.question("duration"), "تا چیزی خوردم")
    assert reading.unresolved == ["length"]
    result = Session(context=context("symptoms_improved_after_food")).evaluate()
    assert "P1-GLUCOSE" not in result.active_plan


def test_medication_clearance_is_clinician_only_and_safety_deferment_is_shared():
    episode = {
        "episode_id": "index",
        "intense_fear_or_discomfort": "present",
        "abrupt_onset": "present",
        "peak_within_minutes": "present",
        "symptoms": dict.fromkeys(("palpitations", "sweating", "trembling"), "present"),
    }
    base = context(
        "recurrent_unexpected_panic",
        "worry_or_behavior_month",
        "medical_substance_excluded",
        "other_psychiatric_excluded",
        *MEDICATION_CHECKS,
    )
    patient_denial = ClinicalObservation(
        finding="ssri_contraindicated", assertion="absent", source="patient", note="Synthetic test"
    )
    session = Session(
        context=ClinicalContext.model_validate(
            {
                "observations": (*base.observations, patient_denial),
                "episodes": [episode],
            }
        )
    )
    assert session.evaluate().facts.clinical["pharmacotherapy_eligibility"] == "INDETERMINATE"
    assert "P2-PANIC-MEDICATION" not in session.evaluate().active_plan
    session.record_existing_observation(patient_denial.model_copy(update={"source": "clinician"}))
    assert "P2-PANIC-MEDICATION" in session.evaluate().active_plan
    disputed = Session(context=session.context)
    disputed.record_existing_observation(patient_denial.model_copy(update={"assertion": "present"}))
    decision = next(a for a in disputed.evaluate().actions if a.rule.id == "P2-PANIC-MEDICATION")
    assert decision.status == "pending_assessment"
    assert decision.support == ("safety.ssri_contraindicated",)
    emergency = context("ongoing_confusion").observations[0]
    session.record_existing_observation(emergency)
    outcome = session.evaluate()
    result = build_report(session)
    engine_actions = {a.rule.id: a.status for a in outcome.actions}
    report_actions = {c["id"]: c["action_status"] for c in result["claims"] if c["kind"] == "action"}
    assert engine_actions == report_actions
    assert engine_actions["P2-PANIC-MEDICATION"] == "deferred_for_safety"
    assert "P2-PANIC-MEDICATION" not in outcome.active_plan


def test_source_attestation_binds_original_excerpt_version_and_applicability():
    session = Session(context=context("ongoing_confusion"))
    assert session.next_question() is None
    report = build_report(session)
    technical_audit(report, session.kb)
    evidence = report["evidence"]["NICE-CG109"]
    statement = evidence["statements"]["s2"]
    assessment = {
        "claim_id": "P1-ECG",
        "evidence_ref": statement["ref"],
        "verdict": "partial",
        "excerpt": statement["original_excerpt"],
        "reason": "Population differs",
    }
    advisory = validate_assessments(report, [assessment])
    assert advisory["status"] == "advisory_source_audit"
    assert advisory["original_sources_verified"] is False
    review = {
        "report_sha256": report["integrity"]["sha256"],
        "reviewer_id": "synthetic_test",
        "reviewed_on": date.today().isoformat(),
        "assessments": [
            {
                **assessment,
                "source_version_year": evidence["version_year"],
                "source_locator": statement["locator"],
                "source_url": statement["original_url"],
                "applicability": "indirect",
            }
        ],
    }
    assert validate_source_review(report, review)["covered_claim_reference_pairs"] == 1
    for change in ({"source_version_year": 1999}, {"excerpt": "A quote absent from the saved original"}):
        bad = review | {"assessments": [review["assessments"][0] | change]}
        with pytest.raises(ValueError, match="Original-source metadata"):
            validate_source_review(report, bad)


def test_anti_anchoring_keeps_score_and_display_metrics_separate():
    benchmark = run_anchoring_benchmark()
    assert not benchmark["clinical_validation"]
    assert len(benchmark["summary"]) == 4
    assert all(row["question_count"] <= 5 for row in benchmark["results"])
    focused = benchmark["summary"]["vignette/focused"]
    assert focused["panic_first_in_display"] < focused["panic_first_by_heuristic_score"]
    assert focused["unsupported_panic_disorder_confirmations"] == 0


def test_package_cli_and_report_share_version(capsys):
    project = tomllib.loads((Path(__file__).resolve().parents[2] / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["dynamic"] == ["version"]
    assert project["tool"]["setuptools"]["dynamic"]["version"]["attr"] == "trace_cad.__version__"
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])
    assert exit_info.value.code == 0
    assert capsys.readouterr().out.strip() == f"TRACE-CAD {__version__}"
    assert _lab_report({})["software_version"] == __version__
