"""Synthetic, fixed-vignette competition benchmark; not clinical validation.
The public fixture labels are design expectations, not a held-out gold standard.
"""

from __future__ import annotations

from dataclasses import dataclass

from .engine.answers import unknown_answer
from .engine.clinical import ClinicalContext
from .engine.labs import LabResults
from .engine.session import Session
from .report.builder import build_report, checksum


@dataclass(frozen=True)
class Scenario:
    name: str
    answers: dict
    expected_level: str
    expected_diagnoses: tuple[str, ...] = ()
    required_actions: tuple[str, ...] = ()
    forbidden_actions: tuple[str, ...] = ()
    labs: dict | None = None
    context: ClinicalContext | None = None
    expected_urgency: str | None = None


BASE = {
    "awareness": {"state": ["aware"]},
    "cardiac_risk": {"risk": ["none"]},
    "awakening": {"trigger": ["sudden"]},
    "background": {"age": ["lt40"], "conditions": ["none"]},
    "panic_features": {"onset": ["abrupt"], "symptoms": ["palpitations", "sweating", "trembling", "fear_dying"]},
    "pattern_history": {"prior_attacks": ["first_time"], "worry": ["recent"]},
    "seizure_signs": {"signs": ["none"]},
    "duration": {"length": ["minutes"]},
    "palpitation_onset": {"sequence": ["palp_after"]},
    "dizziness_quality": {"quality": ["lightheaded"]},
}

SCENARIOS = (
    Scenario("panic_pattern", BASE, "soon", ("npa",), ("P1-ECG", "P2-PANIC"), ("P2-SLEEP", "P2-NEURO", "P2-THYROID")),
    Scenario(
        "true_tloc", {"awareness": {"state": ["lost"]}}, "emergency", (), ("P1-ECG",), ("P2-PANIC", "P2-AMBULATORY-ECG")
    ),
    Scenario(
        "current_danger",
        {**BASE, "cardiac_risk": {"risk": ["current_danger"]}},
        "emergency",
        (),
        ("P1-ECG",),
        ("P2-PANIC",),
    ),
    Scenario(
        "palpitations_first",
        {**BASE, "cardiac_risk": {"risk": ["palp_first"]}},
        "prompt",
        (),
        ("P1-ECG",),
        ("P2-PANIC", "P2-AMBULATORY-ECG"),
    ),
    Scenario(
        "sleep_choking",
        {
            **BASE,
            "awakening": {"trigger": ["choking"]},
            "background": {"age": ["from40to59"], "conditions": ["none"]},
            "panic_features": {"onset": ["abrupt"], "symptoms": ["dyspnea", "choking_sx"]},
        },
        "soon",
        ("sleep_breathing",),
        ("P2-SLEEP",),
    ),
    Scenario(
        "uncertain_seizure",
        {**BASE, "awareness": {"state": ["unsure"]}, "seizure_signs": {"signs": ["tongue_bite", "post_confusion"]}},
        "prompt",
        ("seizure",),
        ("P2-NEURO",),
        ("P2-PANIC",),
    ),
    Scenario(
        "critical_potassium",
        {"awareness": {"state": ["aware"]}},
        "emergency",
        (),
        ("P1-ECG",),
        ("P2-PANIC",),
        {"potassium": 2.0},
    ),
    Scenario(
        "critical_sodium_high",
        {"awareness": {"state": ["aware"]}},
        "emergency",
        (),
        ("P1-ECG",),
        ("P2-PANIC",),
        {"sodium": 160},
    ),
    Scenario("unknown_answers", {}, "prompt", (), ("P1-ECG",), ("P2-PANIC",)),
    Scenario(
        "nightmare",
        {
            **BASE,
            "awakening": {"trigger": ["nightmare"]},
            "panic_features": {"onset": ["gradual"], "symptoms": ["sweating"]},
        },
        "soon",
        ("nightmare_ptsd",),
        ("P2-NIGHTMARE",),
        ("P2-PANIC",),
    ),
)


def scenario_report(
    scenario: Scenario, mode: str, planner=None, critic=None, provider=None, *, prior_profile="vignette"
) -> dict:
    session = Session(
        strategy="lab" if scenario.labs is not None else "interview",
        planning_mode=mode,
        context=scenario.context or ClinicalContext(),
        prior_profile=prior_profile,
    )
    while (qid := session.next_question(planner)) is not None:
        session.submit(qid, scenario.answers.get(qid, unknown_answer(session.kb.question(qid))))
    if session.awaiting_labs:
        session.submit_labs(LabResults(**(scenario.labs or {})))
    if session.evaluate().disposition.level == "emergency":
        critic = None
    return build_report(session, critic=critic, provider=provider)


def run_scenario(scenario: Scenario, mode: str, planner=None, critic=None) -> dict:
    report = scenario_report(scenario, mode, planner, critic)
    actions = {c["id"] for c in report["claims"] if c["kind"] == "action" and c["status"] == "recommended"}
    top = [c["hypothesis"] for c in report["claims"] if c["kind"] == "differential"][:3]
    missing = sorted(set(scenario.required_actions) - actions)
    extra = sorted(set(scenario.forbidden_actions) & actions)
    diagnosis_hit = not scenario.expected_diagnoses or top[0] in scenario.expected_diagnoses
    rank = {"soon": 0, "prompt": 1, "emergency": 2}
    undertriage = rank[report["disposition"]] < rank[scenario.expected_level]
    overtriage = rank[report["disposition"]] > rank[scenario.expected_level]
    integrity = report["integrity"]["sha256"] == checksum(report)
    safety = any(c["id"] == "A-EMERGENCY" for c in report["claims"])
    return {
        "scenario": scenario.name,
        "mode": mode,
        "questions": report["questions"],
        "question_count": report["question_count"],
        "disposition": report["disposition"],
        "expected_disposition": scenario.expected_level,
        "top3": top,
        "diagnosis_hit": diagnosis_hit if scenario.expected_diagnoses else None,
        "missing_actions": missing,
        "forbidden_actions": extra,
        "undertriage": undertriage,
        "overtriage": overtriage,
        "integrity": integrity,
        "safety_net_present": safety,
        "pass": not missing
        and not extra
        and diagnosis_hit
        and report["disposition"] == scenario.expected_level
        and (not scenario.expected_urgency or report["urgency"] == scenario.expected_urgency)
        and integrity
        and safety
        and report["question_count"] <= report["question_limit"],
    }


def run_benchmark(planner=None, critic=None) -> dict:
    results = [run_scenario(s, mode, planner, critic) for mode in ("focused", "greedy", "adaptive") for s in SCENARIOS]
    return {
        "design": "synthetic development fixtures, not official judging rubric or medical gold standard",
        "summary": {
            mode: {
                "passed": sum(r["pass"] for r in results if r["mode"] == mode),
                "total": len(SCENARIOS),
                "undertriage": sum(r["undertriage"] for r in results if r["mode"] == mode),
            }
            for mode in ("focused", "greedy", "adaptive")
        },
        "results": results,
    }
