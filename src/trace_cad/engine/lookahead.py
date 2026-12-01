"""Bounded adaptive planning with exact terminal branches and selective continuation.

Forecasts use the same reported-answer model as Session. This remains a
surrogate decision objective, not calibrated clinical EVSI. Actual safety wins.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache
from math import log2

from . import bayes
from .kb import KnowledgeBase
from .policy import card_cost

BRANCH_LIMIT = 3
BEAM_WIDTH = 2
CARD_COST = 0.015
MAX_HORIZON = 3


@lru_cache(maxsize=64)
def _predictive_rows(serialized: str, hypotheses: tuple[str, ...]) -> tuple:
    return tuple(row for _, row in bayes.predictive_rows(serialized, hypotheses))


def plan(
    kb: KnowledgeBase, dist: dict, available: Sequence[str], remaining: int, *, atomic: bool = False
) -> dict[str, float]:
    """Exact one-step loss; bounded continuation, never an invented residual answer.

    At deeper nodes expand the most probable branches plus the branch with the
    strongest posterior for each must-not-miss hypothesis. All other branches
    retain their exact terminal loss. Clinical red flags themselves remain the
    responsibility of mandatory screens and the deterministic safety rules.
    """
    if remaining < 1 or not available:
        return {}
    hyps = tuple(dist)
    weights = bayes.weights(kb)
    w = tuple(weights[h] for h in hyps)
    danger = tuple(i for i, h in enumerate(hyps) if kb.hypothesis(h).group == "must_not_miss")
    budget_unit = "part" if atomic else "card"
    costs = {q: card_cost(kb, q, budget_unit) for q in available}
    depth = min(remaining, MAX_HORIZON)
    available = tuple(q for q in dict.fromkeys(available) if costs[q] <= depth)
    tables = {q: _predictive_rows(kb.question(q).model_dump_json(), hyps) for q in available}

    def loss(p):
        weighted = [v * weight for v, weight in zip(p, w, strict=True)]
        entropy = -sum(v * log2(x) for v, x in zip(weighted, p, strict=True) if x > 0)
        risk = sum(p[i] for i in danger)
        # Pick the cheaper binary decision: missing danger costs 4× a false
        # alarm. At risk = 0.2 both cost the same. Beyond it, increasing
        # confidence in the danger class reduces the cost of a false alarm.
        return entropy + sum(weighted) - max(weighted) + min(4 * risk, 1 - risk)

    def branches(p, q):
        result = []
        for row in tables[q]:
            joint = tuple(a * b for a, b in zip(p, row, strict=True))
            mass = sum(joint)
            if mass > 0:
                post = tuple(v / mass for v in joint)
                result.append((mass, post, loss(post)))
        return result

    def one(rows, q):
        return CARD_COST * costs[q] + sum(m * terminal for m, _, terminal in rows)

    def continuation_indices(rows):
        selected = set(sorted(range(len(rows)), key=lambda i: (-rows[i][0], i))[:BRANCH_LIMIT])
        for h in danger:
            selected.add(max(range(len(rows)), key=lambda i: (rows[i][1][h], rows[i][0], -i)))
        return sorted(selected)

    def best(p, options, left):
        baseline = loss(p)
        choices = []
        for q in options:
            if costs[q] <= left:
                rows = branches(p, q)
                choices.append((one(rows, q), q, rows))
        if not choices:
            return baseline
        ranked = sorted(choices, key=lambda x: (x[0], x[1]))[:BEAM_WIDTH]
        if left == 1:
            return min(baseline, ranked[0][0])
        return min(baseline, *(cost(options, q, left, rows, immediate) for immediate, q, rows in ranked))

    def cost(options, q, left, rows, immediate):
        rest = tuple(i for i in options if i != q and costs[i] <= left - costs[q])
        if not rest or not rows:
            return immediate
        improvement = 0.0
        for i in continuation_indices(rows):
            mass, post, terminal = rows[i]
            improvement += mass * max(0.0, terminal - best(post, rest, left - costs[q]))
        return immediate - improvement

    p = tuple(dist.values())
    baseline = loss(p)
    result = {}
    for q in available:
        rows = branches(p, q)
        result[q] = round(max(0.0, baseline - cost(available, q, depth, rows, one(rows, q))), 6)
    return result
