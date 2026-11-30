"""Clinical regression scenarios (synthetic answer cards, not real patients).

Each scenario encodes what an experienced clinician would expect for one
plausible way the patient could answer. Unasked questions get 'unknown'.
"""

import pytest

from trace_cad.pilot import context

CLASSIC_PANIC = {
    "awareness": {"state": ["aware"]},
    "awakening": {"trigger": ["sudden"]},
    "background": {"age": ["lt40"], "conditions": ["none"]},
    "panic_features": {"onset": ["abrupt"], "symptoms": ["palpitations", "sweating", "trembling", "fear_dying"]},
    "cardiac_risk": {"risk": ["none"]},
    "pattern_history": {"prior_attacks": ["first_time"], "worry": ["recent"]},
    "palpitation_onset": {"sequence": ["palp_after"]},
    "seizure_signs": {"signs": ["none"]},
    "duration": {"length": ["minutes"]},
    "dizziness_quality": {"quality": ["lightheaded"]},
}


def ids(report, kind=None, status=None):
    return {
        c["id"]
        for c in report["claims"]
        if (kind is None or c["kind"] == kind) and (status is None or c["status"] == status)
    }


def top(report):
    return next(c for c in report["claims"] if c["kind"] == "differential" and c["rank"] == 1)["hypothesis"]


def test_classic_nocturnal_panic(case):
    _, r = case(CLASSIC_PANIC)
    assert top(r) == "npa"
    assert r["disposition"] == "soon"
    recommended = ids(r, "action", "recommended")
    assert {"P1-ASSESS", "P1-ECG", "P2-PANIC", "P3-FOLLOWUP"} <= recommended
    assert "P2-THYROID" not in recommended
    # no unnecessary work-up
    assert not recommended & {"P2-AMBULATORY-ECG", "P2-SLEEP", "P2-NEURO", "P2-CARDIO-URGENT", "P1-GLUCOSE"}
    assert "X-BROAD-LABS" in ids(r, "not_recommended")
    # branches already ruled out by the patient's answers are not shown
    assert "P2-NIGHTMARE" not in ids(r, "action")
    assert not {"P2-SLEEP", "P1-GLUCOSE", "P2-ORTHOSTATIC"} & ids(r, "action", "recommended")
    # branches still open stay as explicit if-then steps
    assert {"P2-CARDIO-URGENT", "P2-AMBULATORY-ECG"} <= ids(r, "action", "conditional_branch")
    attack = next(c for c in r["claims"] if c["id"] == "DXS-PANIC-ATTACK")
    disorder = next(c for c in r["claims"] if c["id"] == "DXS-PANIC-DISORDER")
    assert attack["status"] == "criteria_pattern_met"
    assert disorder["status"] == "not_established"
    assert "DX-arrhythmia" in ids(r, "differential", "listed")  # stays until ECG
    assert not r["lab_panel_requested"]


def test_true_loss_of_consciousness_is_emergency(case):
    _, r = case({"awareness": {"state": ["lost"]}})
    assert r["disposition"] == "emergency"
    assert "P2-CARDIO-URGENT" in ids(r, "action", "conditional_branch")
    assert next(c for c in r["claims"] if c["id"] == "P2-AMBULATORY-ECG")["action_status"] == "deferred_for_safety"
    assert "P2-PANIC" not in ids(r, "action", "recommended")
    assert "A-DRIVING" in ids(r, "patient_advice")
    assert "X-ADMIT" not in ids(r, "not_recommended")
    assert top(r) != "npa"


def test_palpitations_first_triggers_rhythm_monitoring(case):
    answers = {**CLASSIC_PANIC, "cardiac_risk": {"risk": ["palp_first"]}}
    session, r = case(answers)
    assert "cardiac_risk" in session.answers
    assert r["disposition"] == "prompt"
    assert next(c for c in r["claims"] if c["id"] == "P2-AMBULATORY-ECG")["action_status"] == "pending_assessment"
    assert "palpitation_first" in r["derived_facts"]


def test_family_sudden_death_escalates(case):
    answers = {**CLASSIC_PANIC, "cardiac_risk": {"risk": ["family_scd"]}}
    session, r = case(answers)
    assert "cardiac_risk" in session.answers
    assert r["disposition"] == "prompt"
    assert next(c for c in r["claims"] if c["id"] == "P2-AMBULATORY-ECG")["action_status"] == "pending_assessment"


def test_sleep_apnoea_pattern(case):
    answers = {
        "awareness": {"state": ["aware"]},
        "awakening": {"trigger": ["choking"]},
        "background": {"age": ["from40to59"], "conditions": ["none"]},
        "panic_features": {"onset": ["abrupt"], "symptoms": ["dyspnea", "choking_sx"]},
        "cardiac_risk": {"risk": ["none"]},
    }
    _, r = case(answers)
    assert top(r) == "sleep_breathing"
    assert "P2-SLEEP" in ids(r, "action", "recommended")
    assert "X-SLEEP-STUDY" not in ids(r, "not_recommended")


def test_seizure_features(case):
    answers = {
        "awareness": {"state": ["unsure"]},
        "seizure_signs": {"signs": ["tongue_bite", "post_confusion"]},
        "background": {"age": ["lt40"], "conditions": ["none"]},
        "awakening": {"trigger": ["unknown"]},
    }
    session, r = case(answers)
    assert "seizure_signs" in session.answers
    assert top(r) == "seizure"
    assert "P2-NEURO" in ids(r, "action", "recommended")
    assert "X-EEG" not in ids(r, "not_recommended")  # EEG left to the specialist


def test_nightmares_route(case):
    answers = {
        **CLASSIC_PANIC,
        "awakening": {"trigger": ["nightmare"]},
        "panic_features": {"onset": ["gradual"], "symptoms": ["sweating"]},
    }
    _, r = case(answers)
    assert top(r) == "nightmare_ptsd"
    assert "P2-NIGHTMARE" in ids(r, "action", "recommended")


def test_insulin_user_gets_glucose_pathway(case):
    answers = {
        **CLASSIC_PANIC,
        "background": {"age": ["ge60"], "conditions": ["insulin_su"]},
        "panic_features": {"onset": ["gradual"], "symptoms": ["sweating", "trembling", "palpitations"]},
        "duration": {"length": ["long"]},
    }
    _, r = case(answers, context=context("uses_insulin_or_sulfonylurea"))
    assert "P1-GLUCOSE" in ids(r, "action", "recommended")
    assert r["disposition"] in ("prompt", "emergency")
    assert top(r) in ("hypoglycemia", "arrhythmia")


def test_substance_route(case):
    answers = {**CLASSIC_PANIC, "background": {"age": ["lt40"], "conditions": ["alcohol_sedative", "caffeine"]}}
    _, r = case(answers, context=context("substance_timing_clue"))
    assert "P2-SUBSTANCE" in ids(r, "action", "recommended")


def test_positional_spinning_is_bppv(case):
    answers = {
        "awareness": {"state": ["aware"]},
        "awakening": {"trigger": ["rolling"]},
        "dizziness_quality": {"quality": ["spinning"]},
        "background": {"age": ["ge60"], "conditions": ["none"]},
    }
    session, r = case(answers)
    if "dizziness_quality" in session.answers:
        assert "P2-BPPV" in ids(r, "action", "recommended")
        assert "P2-ORTHOSTATIC" not in ids(r, "action", "recommended")


def test_lab_route_override_is_recorded(case):
    from trace_cad.engine.labs import LabResults

    _, r = case({"awareness": {"state": ["aware"]}}, strategy="lab", labs=LabResults(sex="female", hb=10.1, ferritin=8))
    assert r["question_count"] == 1 and r["lab_panel_requested"]
    assert r["strategy"]["override"] and r["strategy"]["chosen"] == "interview"
    assert {"LAB-anemia", "LAB-iron_deficiency"} <= ids(r, "lab_finding")
    assert "X-BROAD-LABS" not in ids(r, "not_recommended")


@pytest.mark.parametrize("state", ["aware", "lost", "unsure"])
def test_safety_net_always_present(case, state):
    _, r = case({"awareness": {"state": [state]}})
    assert "A-EMERGENCY" in ids(r, "patient_advice")
    assert "P1-ECG" in ids(r, "action", "recommended")
