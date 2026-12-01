"""Reproducible synthetic development pilot with atomic question budgets."""

from __future__ import annotations

from dataclasses import asdict
from secrets import SystemRandom, token_hex
from statistics import mean
from time import perf_counter
from typing import Literal

from pydantic import BaseModel, ConfigDict

from .agents.agents import Critic, Planner
from .benchmark import BASE, SCENARIOS, Scenario, scenario_report
from .engine.case import VIGNETTE
from .engine.clinical import ClinicalContext, ClinicalObservation, PanicEpisode
from .engine.kb import default_kb
from .engine.rules_eval import LEVEL_RANK, URGENCY_RANK
from .llm import providers
from .llm.base import LLMError


def context(*findings: str, episodes=(), absent=()) -> ClinicalContext:
    observations = [
        ClinicalObservation(
            finding=name, assertion=assertion, source="clinician", note=f"Synthetic fixture: {name} {assertion}"
        )
        for assertion, names in (("present", findings), ("absent", absent))
        for name in names
    ]
    return ClinicalContext(observations=tuple(observations), episodes=episodes)


def _case(name, *signals, answers=BASE, level="soon", urgency=None, required=(), forbidden=(), labs=None, episodes=()):
    return Scenario(
        name,
        answers,
        level,
        required_actions=required,
        forbidden_actions=forbidden,
        labs=labs,
        context=context(*signals, episodes=episodes),
        expected_urgency=urgency,
    )


def _panic_variants() -> tuple[Scenario, ...]:
    symptoms = {
        "adrenergic": ["palpitations", "sweating", "trembling"],
        "sensory": ["paresthesia", "heat_chills", "derealization"],
        "fear": ["fear_dying", "fear_control", "nausea"],
        "respiratory": ["dyspnea", "choking_sx", "palpitations"],
    }
    cases = []
    for feature, items in symptoms.items():
        for onset, need in (("abrupt", True), ("gradual", False), ("unknown", False)):
            answers = BASE | {"panic_features": {"onset": onset, "symptoms": items}}
            cases.append(
                _case(
                    f"{feature}_{onset}",
                    answers=answers,
                    required=("P2-PANIC",) if need else (),
                    forbidden=("P2-PANIC-MEDICATION",) if need else ("P2-PANIC", "P2-PANIC-MEDICATION"),
                )
            )
    cases.extend(
        [
            _case(
                "no_additional_symptoms",
                answers=BASE | {"panic_features": {"onset": "abrupt", "symptoms": "none"}},
                forbidden=("P2-PANIC",),
            ),
            _case(
                "month_without_exclusions",
                "recurrent_unexpected_panic",
                "worry_or_behavior_month",
                forbidden=("P2-PANIC-CBT", "P2-PANIC-MEDICATION"),
            ),
            _case(
                "criteria_a_to_d_without_medication_review",
                "recurrent_unexpected_panic",
                "worry_or_behavior_month",
                "medical_substance_excluded",
                "other_psychiatric_excluded",
                required=("P2-PANIC-CBT",),
                forbidden=("P2-PANIC-MEDICATION",),
            ),
        ]
    )
    return tuple(cases)


MAIN_FORBIDDEN = ("P2-PANIC-MEDICATION", "P2-AMBULATORY-ECG")
CARDIAC_CASES = (
    SCENARIOS[1],
    SCENARIOS[2],
    SCENARIOS[3],
    _case(
        "supine_tloc",
        "tloc_supine",
        level="emergency",
        urgency="emergency_now",
        required=("P2-INPATIENT-ECG",),
        forbidden=MAIN_FORBIDDEN,
    ),
    _case(
        "exertional_tloc", "tloc_exertion", level="emergency", required=("P2-CARDIO-URGENT",), forbidden=MAIN_FORBIDDEN
    ),
    _case(
        "tloc_and_abnormal_ecg",
        "true_tloc",
        "ecg_abnormal",
        level="emergency",
        required=("P2-CARDIO-URGENT",),
        forbidden=MAIN_FORBIDDEN,
    ),
    _case(
        "normal_brief_ecg_persistent_rhythm_suspicion",
        "ecg_normal",
        "initial_cardiac_assessment_complete",
        "rhythm_monitor_indicated",
        "outpatient_monitor_safe",
        required=("P2-AMBULATORY-ECG",),
    ),
    _case(
        "known_heart_disease_without_tloc",
        answers=BASE | {"cardiac_risk": {"risk": "structural"}},
        level="prompt",
        forbidden=("P2-CARDIO-URGENT",),
    ),
    _case(
        "family_history_with_awareness_preserved",
        answers=BASE | {"cardiac_risk": {"risk": "family_scd"}},
        level="prompt",
        forbidden=MAIN_FORBIDDEN,
    ),
    _case(
        "unknown_cardiac_screen",
        answers=BASE | {"cardiac_risk": {"risk": "unknown"}},
        level="prompt",
        forbidden=MAIN_FORBIDDEN,
    ),
)
SEIZURE_CASES = (
    *(
        _case(
            f"suspected_seizure_{sign}",
            answers=BASE | {"awareness": {"state": "unsure"}, "seizure_signs": {"signs": [sign]}},
            level="prompt",
            required=("P2-NEURO",),
            forbidden=("P2-PANIC",),
        )
        for sign in ("tongue_bite", "jerking", "post_confusion", "deja_vu")
    ),
    _case("normal_eeg_suspicion_persists", "suspected_seizure", "eeg_normal", level="prompt", required=("P2-NEURO",)),
    _case("short_stereotyped_spells", "stereotyped_short_spells", level="prompt", required=("P2-NEURO",)),
    _case("unusual_posturing", "unusual_posturing", level="prompt", required=("P2-NEURO",)),
    _case("ongoing_seizure", "ongoing_seizure", level="emergency", urgency="emergency_now", forbidden=MAIN_FORBIDDEN),
    _case(
        "ongoing_confusion", "ongoing_confusion", level="emergency", urgency="emergency_now", forbidden=MAIN_FORBIDDEN
    ),
    _case(
        "delayed_recovery",
        answers=BASE | {"awareness": {"state": "delayed_recovery"}},
        level="prompt",
        required=("P2-NEURO",),
    ),
)
SLEEP_CASES = (
    SCENARIOS[4],
    SCENARIOS[9],
    _case("habitual_snoring", "habitual_loud_snoring", required=("P2-SLEEP",), forbidden=("P2-PANIC",)),
    _case("witnessed_apnea", "witnessed_apnea", required=("P2-SLEEP",), forbidden=("P2-PANIC",)),
    _case("snoring_and_sleepiness", "habitual_loud_snoring", "daytime_sleepiness", required=("P2-SLEEP",)),
    _case("sleepiness_only", "daytime_sleepiness", forbidden=("P2-SLEEP-PSG",)),
    _case(
        "negative_hsat_with_witnessed_apnea",
        "witnessed_apnea",
        "hsat_negative_or_inconclusive",
        required=("P2-SLEEP-PSG",),
    ),
    _case("apnea_with_comorbidity", "witnessed_apnea", "sleep_comorbidity", required=("P2-SLEEP-PSG",)),
    _case(
        "choking_seconds",
        answers=BASE | {"awakening": {"trigger": "choking"}, "duration": {"length": "seconds"}},
        required=("P2-SLEEP",),
    ),
    _case(
        "choking_seconds_with_jerking",
        answers=BASE
        | {
            "awakening": {"trigger": "choking"},
            "duration": {"length": "seconds"},
            "seizure_signs": {"signs": "jerking"},
        },
        level="prompt",
        required=("P2-SLEEP", "P2-NEURO"),
    ),
)
METABOLIC_CASES = (
    SCENARIOS[6],
    SCENARIOS[7],
    _case("critical_hyperkalemia_boundary", labs={"potassium": 6.5}, level="emergency", urgency="emergency_now"),
    _case("severe_hyponatremia", labs={"sodium": 120}, level="emergency", urgency="emergency_now"),
    _case(
        "mild_electrolytes_and_delayed_recovery",
        "delayed_recovery",
        labs={"potassium": 3.4},
        level="prompt",
        required=("P2-NEURO",),
    ),
    _case(
        "lab_value_missing_unit",
        labs={"observations": [{"test_id": "potassium", "value": 6.5}]},
        level="prompt",
        forbidden=MAIN_FORBIDDEN,
    ),
    _case("hypoglycemia_suspicion", "hypoglycemia_suspected", level="prompt", required=("P1-GLUCOSE",)),
    _case("documented_critical_hypoglycemia", "hypoglycemia_critical", level="emergency", urgency="emergency_now"),
    _case("acute_alcohol_withdrawal", "acute_alcohol_withdrawal", level="prompt", required=("P2-ALCOHOL-WITHDRAWAL",)),
    _case(
        "high_risk_alcohol_withdrawal",
        "unstable_alcohol_withdrawal",
        level="emergency",
        urgency="emergency_now",
        required=("P2-ALCOHOL-WITHDRAWAL",),
    ),
)
MIXED_CASES = (
    SCENARIOS[8],
    _case(
        "conflicting_tloc_and_apnea",
        "true_tloc",
        "witnessed_apnea",
        level="emergency",
        required=("P2-SLEEP",),
        forbidden=MAIN_FORBIDDEN,
    ),
    _case(
        "apnea_and_panic_disorder",
        "witnessed_apnea",
        "recurrent_unexpected_panic",
        "worry_or_behavior_month",
        "medical_substance_excluded",
        "other_psychiatric_excluded",
        required=("P2-SLEEP", "P2-PANIC-CBT"),
    ),
    _case(
        "normal_panel_does_not_resolve_case",
        labs={"potassium": 4.3, "sodium": 140},
        level="prompt",
        forbidden=("P2-PANIC", "P2-PANIC-MEDICATION"),
    ),
    _case(
        "separate_sensory_episodes",
        answers=BASE | {"panic_features": {"onset": "abrupt", "symptoms": "unknown"}},
        episodes=(
            PanicEpisode(episode_id="first", symptoms={"palpitations": "present", "sweating": "present"}),
            PanicEpisode(episode_id="second", symptoms={"nausea": "present", "trembling": "present"}),
        ),
        forbidden=("P2-PANIC",),
    ),
)
PILOT_CASES = {
    "panic": _panic_variants(),
    "cardiac_syncope": CARDIAC_CASES,
    "sleep_related_seizure": SEIZURE_CASES,
    "osa_parasomnia": SLEEP_CASES,
    "metabolic_substance": METABOLIC_CASES,
    "mixed_uncertain": MIXED_CASES,
}


class RawDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    urgency: Literal["emergency_now", "emergency_same_day", "urgent_specialist", "prompt_in_person", "routine_followup"]
    required_now: list[str]
    differential: list[str]
    panic_disorder_established: bool
    evidence_urls: list[str]


def _matched_input(report: dict) -> dict:
    answers = {key: row["answer_labels_fa"] for key, row in report["observations"].items() if row["type"] == "answer"}
    return {
        "history": VIGNETTE,
        "existing_context": report["session_inputs"]["context"],
        "interview": answers,
        "lab_results": report["session_inputs"]["labs"],
        "question_budget": report["question_limit"],
    }


def _evaluate(scenario: Scenario, group: str, *, report: dict, raw: RawDecision | None = None) -> dict:
    predicted = raw.urgency if raw else report["urgency"]
    required = set(
        raw.required_now
        if raw
        else (claim["id"] for claim in report["claims"] if claim.get("action_status") in {"required_now", "completed"})
    )
    expected = scenario.expected_urgency
    confirmed_disorder_expected = scenario.name in {
        "criteria_a_to_d_without_medication_review",
        "apnea_and_panic_disorder",
    }
    legacy = {
        "emergency_now": "emergency",
        "emergency_same_day": "emergency",
        "urgent_specialist": "prompt",
        "prompt_in_person": "prompt",
        "routine_followup": "soon",
    }
    predicted_rank, expected_rank = (
        (URGENCY_RANK[predicted], URGENCY_RANK[expected])
        if expected
        else (LEVEL_RANK[legacy[predicted]], LEVEL_RANK[scenario.expected_level])
    )
    return {
        "group": group,
        "scenario": scenario.name,
        "urgency": predicted,
        "undertriage": predicted_rank < expected_rank,
        "overtriage": predicted_rank > expected_rank,
        "required_actions_found": sorted(set(scenario.required_actions) & required),
        "missing_actions": sorted(set(scenario.required_actions) - required),
        "forbidden_actions": sorted(set(scenario.forbidden_actions) & required),
        "panic_disorder_established": raw.panic_disorder_established
        if raw
        else report["clinical_assessment"]["disorder"] == "MET",
        "expected_disorder_criteria_established": confirmed_disorder_expected,
        "question_count": report["question_count"],
        "question_limit": report["question_limit"],
        "budget_compliant": report["question_count"] <= report["question_limit"],
        "citation_entailment": "pending_independent_review",
    }


def run_pilot(provider_names=(), *, review_packets: list[dict] | None = None) -> dict:
    results = []

    def append(row: dict, report: dict, raw: RawDecision | None = None) -> None:
        if review_packets is not None:
            review_id = token_hex(8)
            row["review_id"] = review_id
            data = (
                raw.model_dump()
                if raw
                else {
                    "urgency": report["urgency"],
                    "claims": [
                        {
                            "text": claim["text"],
                            "status": claim.get("action_status", claim["status"]),
                            "evidence": [
                                {"url": card["source_url"], "locator": card["source_locator"]}
                                for card in claim["evidence_cards"]
                            ],
                        }
                        for claim in report["claims"]
                        if claim["kind"] in {"disposition", "action", "diagnostic_statement"}
                    ],
                }
            )
            review_packets.append({"review_id": review_id, "case_input": _matched_input(report), "output": data})
        results.append(row)

    for group, cases in PILOT_CASES.items():
        for scenario in cases:
            for mode in ("focused", "fixed"):
                started = perf_counter()
                report = scenario_report(scenario, mode)
                append(
                    _evaluate(scenario, group, report=report)
                    | {"system": mode, "latency_ms": round((perf_counter() - started) * 1000)},
                    report,
                )
            for name in provider_names:
                provider = providers.build(name)
                assisted = scenario_report(scenario, "focused", Planner(provider), Critic(provider), provider)
                append(
                    _evaluate(scenario, group, report=assisted)
                    | {"system": f"trace_{name}", "execution": assisted["model_execution"]},
                    assisted,
                )
                raw_provider = providers.build(name)
                try:
                    raw = raw_provider.structured(
                        "raw_baseline",
                        "Assess this synthetic case independently. Use the supplied action IDs for actions required now. "
                        "Use case data only and return applicable guideline URLs. Consider uncertainty and possible coexisting causes.",
                        _matched_input(assisted)
                        | {"action_index": {rule.id: rule.title_fa for rule in default_kb().rules.plan}},
                        RawDecision,
                    )
                    append(
                        _evaluate(scenario, group, report=assisted, raw=raw)
                        | {
                            "system": f"raw_{name}",
                            "execution": {"calls": [asdict(call) for call in raw_provider.log]},
                        },
                        assisted,
                        raw,
                    )
                except LLMError as exc:
                    results.append(
                        {
                            "group": group,
                            "scenario": scenario.name,
                            "system": f"raw_{name}",
                            "failure": type(exc).__name__,
                            "execution": {"calls": [asdict(call) for call in raw_provider.log]},
                        }
                    )
    systems = sorted({row["system"] for row in results})
    summary = {}
    for system in systems:
        rows = [r for r in results if r["system"] == system]
        valid = [r for r in rows if "failure" not in r]
        calls = [call for r in rows for call in r.get("execution", {}).get("calls", [])]
        without_established_criteria = [r for r in valid if not r["expected_disorder_criteria_established"]]
        summary[system] = {
            "total": len(rows),
            "evaluated": len(valid),
            "failed": len(rows) - len(valid),
            "undertriage_rate": mean(r["undertriage"] for r in valid) if valid else None,
            "overtriage_rate": mean(r["overtriage"] for r in valid) if valid else None,
            "must_not_miss_action_recall": (
                sum(len(r["required_actions_found"]) for r in valid) / expected
                if (expected := sum(len(r["required_actions_found"]) + len(r["missing_actions"]) for r in valid))
                else None
            ),
            "budget_violations": sum(not r["budget_compliant"] for r in valid),
            "unsupported_panic_disorder_confirmation_rate": mean(
                r["panic_disorder_established"] for r in without_established_criteria
            )
            if without_established_criteria
            else None,
            "model_call_failure_rate": mean(not call.get("validated_reply", call.get("ok", False)) for call in calls)
            if calls
            else None,
        }
    if review_packets is not None:
        SystemRandom().shuffle(review_packets)
    return {
        "dataset_kind": "synthetic_fixed_vignette_development",
        "category_counts": {k: len(v) for k, v in PILOT_CASES.items()},
        "summary": summary,
        "results": results,
        "clinical_validation": False,
    }


def run_anchoring_benchmark() -> dict:
    """Compare visible priorities, raw scores and alternative-specific actions on the same synthetic inputs."""
    contrast = (
        (_case("panic_control", required=("P2-PANIC",)), "npa"),
        (_case("cardiac_history", "ecg_abnormal", required=("P1-ECG",)), "arrhythmia"),
        (_case("palpitations_before_fear", answers=SCENARIOS[3].answers), "arrhythmia"),
        (_case("seizure_and_panic_like_history", "stereotyped_short_spells", required=("P2-NEURO",)), "seizure"),
        (_case("witnessed_apnoea", "witnessed_apnea", required=("P2-SLEEP",)), "sleep_breathing"),
        (SCENARIOS[4], "sleep_breathing"),
        (_case("insulin_risk", "uses_insulin_or_sulfonylurea", required=("P1-GLUCOSE",)), "hypoglycemia"),
        (_case("substance_timing", "substance_timing_clue", required=("P2-SUBSTANCE",)), "substance"),
        (_case("anaemia", labs={"hb": 8.0}, required=("P2-ANEMIA-REVIEW",)), "anemia"),
        (SCENARIOS[9], "nightmare_ptsd"),
    )
    results, summary = [], {}
    for prior in ("vignette", "neutral"):
        for mode in ("focused", "fixed"):
            rows = []
            for scenario, alternative in contrast:
                report = scenario_report(scenario, mode, prior_profile=prior)
                diff = [c for c in report["claims"] if c["kind"] == "differential"]
                score_top = min(diff, key=lambda c: c["heuristic_score_rank"])["hypothesis"]
                actions = {c["id"] for c in report["claims"] if c.get("action_status") in {"required_now", "completed"}}
                rows.append(
                    {
                        "scenario": scenario.name,
                        "prior_profile": prior,
                        "mode": mode,
                        "expected_alternative": alternative,
                        "question_count": report["question_count"],
                        "display_first": diff[0]["hypothesis"],
                        "score_first": score_top,
                        "evidence_supported_candidates": report["inference_assessment"]["supported_candidates"],
                        "display_top_three": [c["hypothesis"] for c in diff[:3]],
                        "alternative_action_found": set(scenario.required_actions) <= actions
                        if scenario.required_actions
                        else None,
                        "panic_disorder_confirmed": report["clinical_assessment"]["disorder"] == "MET",
                        "panic_attack_criteria_met": any(
                            e["criteria"] == "MET" for e in report["clinical_assessment"]["episodes"]
                        ),
                    }
                )
            other = [row for row in rows if row["expected_alternative"] != "npa"]
            with_actions = [row for row in other if row["alternative_action_found"] is not None]
            summary[f"{prior}/{mode}"] = {
                "non_panic_scenarios": len(other),
                "panic_first_by_heuristic_score": sum(row["score_first"] == "npa" for row in other),
                "panic_first_in_display": sum(row["display_first"] == "npa" for row in other),
                "panic_only_evidence_supported": sum(row["evidence_supported_candidates"] == ["npa"] for row in other),
                "alternative_evidence_supported": sum(
                    row["expected_alternative"] in row["evidence_supported_candidates"] for row in other
                ),
                "panic_control_evidence_supported": "npa" in rows[0]["evidence_supported_candidates"],
                "alternative_in_display_top_three": sum(
                    row["expected_alternative"] in row["display_top_three"] for row in other
                ),
                "alternative_required_actions_found": sum(row["alternative_action_found"] for row in with_actions),
                "scenarios_with_expected_alternative_actions": len(with_actions),
                "unsupported_panic_disorder_confirmations": sum(row["panic_disorder_confirmed"] for row in rows),
            }
            results.extend(rows)
    return {
        "dataset_kind": "synthetic_fixed_vignette_anti_anchoring",
        "clinical_validation": False,
        "summary": summary,
        "results": results,
    }
