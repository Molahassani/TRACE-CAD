"""Evaluate the rule base for a given set of answers.

Shared by the report builder and by the question policy (to measure how often
an answer would change the disposition or the plan: decision value).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from . import facts as F
from .clinical import ClinicalContext, CriteriaState
from .kb import Disposition, KnowledgeBase

LEVEL_RANK = {"soon": 0, "prompt": 1, "emergency": 2}
URGENCY_RANK = {
    "routine_followup": 0,
    "prompt_in_person": 1,
    "urgent_specialist": 2,
    "emergency_same_day": 3,
    "emergency_now": 4,
}


@dataclass(frozen=True)
class Outcome:
    disposition: Disposition
    matched_dispositions: tuple[Disposition, ...]
    active_plan: frozenset[str]
    facts: F.FactSet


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
    active = frozenset(r.id for r in kb.rules.plan if F.holds(r.when, facts))
    return Outcome(matched[0], matched, active, facts)


def decision_distance(a: Outcome, b: Outcome) -> float:
    """How different two outcomes are for the patient.

    A change of disposition level counts 1 per level; each plan pathway that
    switches on or off counts 0.25.
    """
    level = abs(URGENCY_RANK[a.disposition.urgency] - URGENCY_RANK[b.disposition.urgency])
    return level + 0.25 * len(a.active_plan ^ b.active_plan)
