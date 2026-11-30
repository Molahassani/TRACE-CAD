"""Evaluate the rule base for a given set of answers.

Shared by the report builder and by the question policy (to measure how often
an answer would change the disposition or the plan: decision value).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from . import facts as F
from .kb import Disposition, KnowledgeBase

LEVEL_RANK = {"soon": 0, "prompt": 1, "emergency": 2}


@dataclass(frozen=True)
class Outcome:
    disposition: Disposition
    active_plan: frozenset[str]
    facts: F.FactSet


def evaluate(
    kb: KnowledgeBase,
    answers: Mapping[str, Mapping[str, tuple]],
    posterior: Mapping[str, float],
    extra: set[str] | None = None,
) -> Outcome:
    facts = F.build(kb, answers, posterior, extra)
    disposition = next(d for d in kb.rules.disposition if F.holds(d.when, facts))
    active = frozenset(r.id for r in kb.rules.plan if F.holds(r.when, facts))
    return Outcome(disposition, active, facts)


def decision_distance(a: Outcome, b: Outcome) -> float:
    """How different two outcomes are for the patient.

    A change of disposition level counts 1 per level; each plan pathway that
    switches on or off counts 0.25.
    """
    level = abs(LEVEL_RANK[a.disposition.level] - LEVEL_RANK[b.disposition.level])
    return level + 0.25 * len(a.active_plan ^ b.active_plan)
