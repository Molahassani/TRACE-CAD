"""Evaluate the rule base for a given set of answers.

Shared by the report builder and by the question policy (to measure how often
an answer would change the disposition or the plan: decision value).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from . import facts as F
from .clinical import ClinicalContext, CriteriaState
from .kb import AvoidRule, Condition, Disposition, KnowledgeBase, PlanRule

LEVEL_RANK = {"soon": 0, "prompt": 1, "emergency": 2}
URGENCY_RANK = {
    "routine_followup": 0,
    "prompt_in_person": 1,
    "urgent_specialist": 2,
    "emergency_same_day": 3,
    "emergency_now": 4,
}


# Branches that depend on examination/ECG results, so they stay visible.
BRANCHES_PENDING_EXAMINATION = {"P2-CARDIO-URGENT", "P2-AMBULATORY-ECG", "P2-PANIC", "P2-THYROID"}
# Which question decides each derived fact (for pruning refuted branches).
DERIVED_QUESTIONS = {
    "tloc_reported": "awareness",
    "seizure_feature_present": "seizure_signs",
    "chest_symptom_in_episode": "panic_features",
    "age_ge60": "background",
    "palpitation_first": "cardiac_risk",
}
UNINFORMATIVE = {"unknown", "unsure", "conflicting"}
SAFETY_DEFERRED = {
    "P2-AMBULATORY-ECG",
    "P2-PANIC",
    "P2-PANIC-CBT",
    "P2-PANIC-MEDICATION",
    "P2-MENTAL-HEALTH-ASSESSMENT",
    "P2-PARASOMNIA",
    "P3-FOLLOWUP",
}
RHYTHM_CLUES = (
    "tloc_reported",
    "palpitation_first",
    "cardiac_risk.risk=structural",
    "cardiac_risk.risk=family_scd",
    "safety.ecg_abnormal",
)


@dataclass(frozen=True)
class ActionDecision:
    rule: PlanRule
    status: str
    support: tuple[str, ...]
    conditions_met: tuple[str, ...]
    indication_clues: tuple[str, ...] = ()


@dataclass(frozen=True)
class Outcome:
    disposition: Disposition
    matched_dispositions: tuple[Disposition, ...]
    actions: tuple[ActionDecision, ...]
    avoid: tuple[AvoidRule, ...]
    facts: F.FactSet

    @property
    def active_plan(self) -> frozenset[str]:
        return frozenset(a.rule.id for a in self.actions if a.status == "required_now")


def _refuted(rule: PlanRule, answers: Mapping[str, Mapping[str, tuple]]) -> bool:
    """True if the questions that decide this branch were answered informatively.

    Such a branch was ruled out by the patient's own answers and is not shown.
    Branches that also depend on future findings (ECG, examination) are kept.
    """
    if rule.id in BRANCHES_PENDING_EXAMINATION:
        return False
    deciding = set()
    for token in (*rule.when.all, *rule.when.any):
        qid = DERIVED_QUESTIONS.get(token) or (token.split(".", 1)[0] if "." in token else None)
        if qid is None:
            return False
        deciding.add(qid)
    for qid in deciding:
        if qid not in answers:
            return False
        if any(set(v) & UNINFORMATIVE for v in answers[qid].values()):
            return False
        if qid in {"background", "cardiac_risk", "seizure_signs", "panic_features"} and any(
            key in {"conditions", "risk", "signs", "symptoms"} and tuple(v) != ("none",)
            for key, v in answers[qid].items()
        ):
            return False
    return bool(deciding)


def _actions(
    kb: KnowledgeBase, answers: Mapping[str, Mapping[str, tuple]], facts: F.FactSet, disposition: Disposition
) -> tuple[ActionDecision, ...]:
    decisions = []
    rhythm_clues = tuple(token for token in RHYTHM_CLUES if token in facts)
    ecg = tuple(token for token in ("context.ecg_normal", "context.ecg_abnormal") if token in facts)
    for rule in kb.rules.plan:
        medication = rule.id == "P2-PANIC-MEDICATION"
        if medication and "panic_disorder_established" not in facts:
            continue
        active = F.holds(rule.when, facts)
        if not active and (not rule.branch_fa or _refuted(rule, answers)):
            continue
        met = tuple(F.supporting(rule.when, facts))
        clues = rhythm_clues if rule.id == "P2-AMBULATORY-ECG" else ()
        if rule.id == "P1-ECG" and ecg:
            status, support = "completed", ecg
        elif medication and "context.ssri_contraindicated" in facts:
            status, support = "contraindicated", ("context.ssri_contraindicated",)
        elif disposition.level == "emergency" and rule.id in SAFETY_DEFERRED:
            status, support = "deferred_for_safety", (*met, *F.supporting(disposition.when, facts))
        elif rule.id == "P2-THYROID" and met == ("context.unexplained_anxiety_after_initial_assessment",):
            # NG145 recommends considering testing, not automatic ordering.
            status, support = "pending_assessment", met
        elif active:
            status, support = "required_now", met
        elif medication and "safety.ssri_contraindicated" in facts:
            status, support = "pending_assessment", ("safety.ssri_contraindicated",)
        elif medication or clues:
            status, support = "pending_assessment", clues or ("panic_disorder_established",)
        else:
            status, support = "conditional", ()
        decisions.append(ActionDecision(rule, status, support, met, clues))
    return tuple(decisions)


def evaluate(
    kb: KnowledgeBase,
    answers: Mapping[str, Mapping[str, tuple]],
    posterior: Mapping[str, float],
    extra: set[str] | None = None,
    context: ClinicalContext | None = None,
) -> Outcome:
    facts = F.build(kb, answers, posterior, extra, context)
    matched = tuple(
        sorted(
            (d for d in kb.rules.disposition if F.holds(d.when, facts)),
            key=lambda d: (-URGENCY_RANK[d.urgency], d.max_hours if d.max_hours is not None else float("inf")),
        )
    )
    if matched[0].level == "emergency" and facts.clinical["pharmacotherapy_eligibility"] == CriteriaState.MET:
        facts.clinical["pharmacotherapy_eligibility"] = CriteriaState.INDETERMINATE.value
        facts.clinical["medication_deferred_for_safety"] = True
        facts.tokens.discard("panic_pharmacotherapy_eligible")
        facts.derivations.pop("panic_pharmacotherapy_eligible", None)
    disposition = matched[0]
    avoid = tuple(
        rule
        for rule in kb.rules.avoid
        if F.holds(rule.when, facts)
        and (rule.unless == Condition() or not F.holds(rule.unless, facts))
        and (rule.id != "X-ADMIT" or disposition.level != "emergency")
    )
    return Outcome(disposition, matched, _actions(kb, answers, facts, disposition), avoid, facts)


def decision_distance(a: Outcome, b: Outcome) -> float:
    """How different two outcomes are for the patient.

    A change of disposition level counts 1 per level; each plan pathway that
    switches on or off counts 0.25.
    """
    level = abs(URGENCY_RANK[a.disposition.urgency] - URGENCY_RANK[b.disposition.urgency])
    return level + 0.25 * len(a.active_plan ^ b.active_plan)
