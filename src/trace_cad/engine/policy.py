"""Heuristic information gain and expected reduction in weighted ranking loss.
Mandatory safety screens override model selection. No calibrated clinical EVSI
or patient-outcome utility is claimed.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from os import environ

from .bayes import binary_test_gain, outcomes, weighted_entropy, weights
from .clinical import ClinicalContext
from .kb import KnowledgeBase
from .rules_eval import URGENCY_RANK, evaluate

QUESTION_LIMIT = 5
BUDGET_UNITS = ("part", "card")
BUDGET_SEMANTICS = {"part": "one question per independently answered part", "card": "one question per card"}
MANDATORY_FIRST = "awareness"
MANDATORY_EVIDENCE = ("ESC-2018-SYNCOPE.s1", "NICE-CG109.s1")
MIN_UTILITY = 0.01  # below this a question would not change anything
DECISION_WEIGHT = 1.0  # design weight, not clinically elicited


def configured_budget_unit() -> str:
    unit = environ.get("TRACE_BUDGET_UNIT", "part")
    if unit not in BUDGET_UNITS:
        raise ValueError("TRACE_BUDGET_UNIT must be 'part' or 'card'")
    return unit


def card_cost(kb: KnowledgeBase, question_id: str, budget_unit: str) -> int:
    return 1 if budget_unit == "card" else len(kb.question(question_id).parts)


@dataclass(frozen=True)
class Candidate:
    question_id: str
    information_gain: float  # expected severity-weighted entropy reduction (heuristic units)
    decision_value: float  # expected reduction in weighted ranking loss
    utility: float
    lookahead_value: float | None = None
    horizon: int = 1
    cost: int = 1
    safety_value: float = 0.0
    action_value: float = 0.0
    part_count: int = 1

    def as_dict(self) -> dict:
        return {
            "question_id": self.question_id,
            "information_gain_bits": self.information_gain,
            "decision_value": self.decision_value,
            "utility": self.utility,
            "lookahead_value": self.lookahead_value,
            "planning_horizon": self.horizon,
            "independent_answer_cost": self.part_count,
            "budget_cost": self.cost,
            "simulated_safety_change": self.safety_value,
            "simulated_action_change": self.action_value,
            "prediction_model": "reported-answer-v2",
            "prediction_condition": "informative_modeled_answer",
            "unknown_and_unmodeled_answers_have_no_numeric_update": True,
            "prediction_is_calibrated": False,
        }


def evaluate_question(
    kb: KnowledgeBase,
    question_id: str,
    dist: Mapping[str, float],
    answers: Mapping[str, Mapping[str, tuple]],
    *,
    budget_unit: str = "part",
) -> Candidate:
    """Score expected information and reduction in surrogate Bayes risk."""
    question = kb.question(question_id)
    w = weights(kb)

    # Explicit surrogate loss: missing a high-severity hypothesis costs more.
    # This is a model-based ranking loss, NOT calibrated patient outcome utility.
    def risk(d):
        losses = {h: d[h] * w[h] for h in d}
        return sum(losses.values()) - max(losses.values())

    baseline = risk(dist)
    before = weighted_entropy(dist, w)
    after = 0.0
    value = 0.0
    mass = 0.0
    for _, marginal, posterior in outcomes(question, dist):
        mass += marginal
        after += marginal * weighted_entropy(posterior, w)
        value += marginal * risk(posterior)
    # The tables describe informative outcomes conditional on an answer;
    # omitted mass is conservatively treated as no information.
    after += max(0.0, 1 - mass) * before
    value += max(0.0, 1 - mass) * baseline
    value = max(0.0, baseline - value)
    gain = round(max(before - after, 0.0), 4)
    value = round(value, 4)
    return Candidate(
        question_id,
        gain,
        value,
        round(gain + DECISION_WEIGHT * value, 4),
        cost=card_cost(kb, question_id, budget_unit),
        part_count=len(question.parts),
    )


def score(
    kb: KnowledgeBase,
    dist: Mapping[str, float],
    asked: set[str],
    answers: Mapping[str, Mapping[str, tuple]] | None = None,
    *,
    budget_unit: str = "part",
) -> list[Candidate]:
    answers = answers or {}
    candidates = [
        evaluate_question(kb, q.id, dist, answers, budget_unit=budget_unit) for q in kb.questions if q.id not in asked
    ]
    return sorted(candidates, key=lambda c: (-c.utility, c.question_id))


def legal_candidates(
    kb: KnowledgeBase,
    dist: Mapping[str, float],
    answers: Mapping[str, Mapping[str, tuple]],
    top_k: int = 3,
    *,
    adaptive: bool = True,
    remaining: int | None = None,
    budget_unit: str = "part",
) -> tuple[list[Candidate], str]:
    """Candidates the planner may choose from, and the reason for the set."""
    asked = set(answers)
    if remaining is None:
        remaining = QUESTION_LIMIT - sum(card_cost(kb, qid, budget_unit) for qid in asked)
    if remaining <= 0:
        return [], "question_budget_exhausted"
    if MANDATORY_FIRST not in asked:
        return [
            evaluate_question(kb, MANDATORY_FIRST, dist, answers, budget_unit=budget_unit)
        ], "mandatory_safety_question"
    if "cardiac_risk" not in asked:
        return [
            evaluate_question(kb, "cardiac_risk", dist, answers, budget_unit=budget_unit)
        ], "mandatory_cardiac_screen"
    if (
        answers.get("awareness", {}).get("state") == ("unsure",)
        and "seizure_signs" not in asked
        and card_cost(kb, "seizure_signs", budget_unit) <= remaining
    ):
        return [
            evaluate_question(kb, "seizure_signs", dist, answers, budget_unit=budget_unit)
        ], "mandatory_uncertain_awareness_screen"
    if "awakening" not in asked:
        return [
            evaluate_question(kb, "awakening", dist, answers, budget_unit=budget_unit)
        ], "targeted_awakening_history"
    if (
        answers["awakening"].get("trigger") == ("sudden",)
        and "panic_features" not in asked
        and card_cost(kb, "panic_features", budget_unit) <= remaining
    ):
        return [
            evaluate_question(kb, "panic_features", dist, answers, budget_unit=budget_unit)
        ], "targeted_panic_episode_criteria"
    if (
        answers["awakening"].get("trigger") in (("positional",), ("standing",), ("rolling",))
        and "dizziness_quality" not in asked
        and card_cost(kb, "dizziness_quality", budget_unit) <= remaining
    ):
        return [
            evaluate_question(kb, "dizziness_quality", dist, answers, budget_unit=budget_unit)
        ], "targeted_positional_history"
    ranked = [
        c
        for c in score(kb, dist, asked, answers, budget_unit=budget_unit)
        if c.utility >= MIN_UTILITY and c.cost <= remaining
    ]
    if not ranked:
        return [], "no_question_changes_the_differential"
    if not adaptive:
        return ranked[:top_k], "value_of_information"
    # A choking awakening has a competing sleep/medical pathway. The available
    # background card screens age, medications and medical alternatives; don't
    # spend this slot on panic history alone.
    if (
        answers.get("awakening", {}).get("trigger") == ("choking",)
        and "background" not in asked
        and card_cost(kb, "background", budget_unit) <= remaining
    ):
        return [
            evaluate_question(kb, "background", dist, answers, budget_unit=budget_unit)
        ], "targeted_sleep_medical_screen"
    from .lookahead import plan

    values = plan(kb, dict(dist), [c.question_id for c in ranked], remaining, atomic=budget_unit == "part")
    ranked = [replace(c, lookahead_value=values[c.question_id], horizon=min(remaining, 3)) for c in ranked]
    ranked.sort(key=lambda c: (-(c.lookahead_value or 0.0), -c.utility, c.question_id))
    return ranked[:top_k], "bounded_adaptive_lookahead"


def focused_candidates(
    kb, dist, answers, remaining, context: ClinicalContext | None = None, *, budget_unit: str = "part"
):
    """Patient workflow with mandatory screens before adaptive choices."""
    state = answers.get("awareness", {}).get("state", ())
    trigger = answers.get("awakening", {}).get("trigger", ())
    collect_background = budget_unit == "card" and state == ("aware",) and trigger == ("sudden",)
    required = [
        ("awareness", True),
        ("cardiac_risk", True),
        ("seizure_signs", state in (("unsure",), ("delayed_recovery",), ("conflicting",))),
        ("awakening", True),
        (
            "panic_features",
            trigger == ("sudden",)
            or (
                trigger in (("unknown",), ("conflicting",))
                and state == ("aware",)
                and answers.get("cardiac_risk", {}).get("risk") == ("none",)
            ),
        ),
        ("background", collect_background),
        ("duration", trigger == ("choking",)),
        ("seizure_signs", trigger == ("choking",) and answers.get("duration", {}).get("length") == ("seconds",)),
        ("dizziness_quality", trigger in (("positional",), ("standing",), ("rolling",))),
    ]
    for qid, relevant in required:
        if relevant and qid not in answers and card_cost(kb, qid, budget_unit) <= remaining:
            first = evaluate_question(kb, qid, dist, answers, budget_unit=budget_unit)
            if qid == "panic_features" and collect_background and "background" not in answers:
                # Both cards remain required. Let the planner choose their
                # order only when the session can still afford both of them.
                background = evaluate_question(kb, "background", dist, answers, budget_unit=budget_unit)
                if first.cost + background.cost <= remaining:
                    return [first, background], "targeted_history_order"
            return [first], "targeted_clinical_history"
    feasible = [
        c
        for c in score(kb, dist, set(answers), answers, budget_unit=budget_unit)
        if c.cost <= remaining and c.utility >= MIN_UTILITY
    ]
    if not feasible:
        return [], "remaining_question_budget"
    from .lookahead import plan

    values = plan(kb, dict(dist), [c.question_id for c in feasible], remaining, atomic=budget_unit == "part")
    baseline = evaluate(kb, answers, dist, context=context)
    scored = []
    for candidate in feasible:
        question = kb.question(candidate.question_id)
        safety_value = action_value = 0.0
        # Count-band predictions do not identify specific symptoms. Exact
        # single-part categorical/checklist outcomes contribute to rule changes.
        if len(question.parts) == 1 and question.parts[0].kind in {"single", "multi"}:
            for answer, mass, after in outcomes(question, dist):
                predicted = evaluate(kb, dict(answers) | {question.id: answer}, after, context=context)
                safety_value += mass * abs(
                    URGENCY_RANK[predicted.disposition.urgency] - URGENCY_RANK[baseline.disposition.urgency]
                )
                action_value += mass * len(predicted.active_plan ^ baseline.active_plan)
        scored.append(
            replace(
                candidate,
                lookahead_value=values[candidate.question_id],
                horizon=min(remaining, 3),
                safety_value=round(safety_value, 4),
                action_value=round(action_value, 4),
            )
        )
    ranked = sorted(
        scored,
        key=lambda c: (
            -((c.lookahead_value or 0.0) + 0.5 * c.safety_value + 0.25 * c.action_value),
            -c.utility / c.cost,
            c.question_id,
        ),
    )
    return ranked[:3], "budgeted_adaptive_lookahead"


# ------------------------------------------------------------- strategy gate
@dataclass(frozen=True)
class StrategyDecision:
    chosen: str  # "interview" | "lab"
    lab_gain: float
    replaced_question_gains: tuple[tuple[str, float], ...]
    rationale_fa: str
    evidence: tuple[str, ...]

    def as_dict(self) -> dict:
        return {
            "chosen": self.chosen,
            "decision_method": "clinical_policy",
            "utility_method": "severity_weighted_entropy_heuristic",
            "utility_calibrated": False,
            "lab_panel_expected_gain_bits": round(self.lab_gain, 4),
            "questions_the_lab_route_would_replace": [
                {"question_id": q, "expected_gain_bits": round(g, 4)} for q, g in self.replaced_question_gains
            ],
            "rationale_fa": self.rationale_fa,
            "evidence": list(self.evidence),
        }


def strategy_gate(kb: KnowledgeBase, dist: Mapping[str, float]) -> StrategyDecision:
    """Prefer interview clinically; expose exploratory panel gain separately."""
    panel = kb.rules.lab_panel
    lab_gain = binary_test_gain(kb, {h: panel.p_abnormal(h) for h in dist}, dist)
    ranked = [c for c in score(kb, dist, {MANDATORY_FIRST})][: QUESTION_LIMIT - 1]
    replaced = tuple((c.question_id, c.information_gain) for c in ranked)
    chosen = "interview"
    why = (
        "برای این شرح حال، مصاحبه مسیر پیش‌فرض است؛ پنل عمومی علل اصلی افتراق را رد نمی‌کند. "
        "امتیازهای زیر صرفاً تخمینی‌اند و مقایسه عددی آنها برتری بالینی مسیر را اثبات نمی‌کند."
    )
    return StrategyDecision(chosen, lab_gain, replaced, why, panel.evidence)
