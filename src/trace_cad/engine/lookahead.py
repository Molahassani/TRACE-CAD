"""Bounded adaptive planning over remaining optional question cards.
Predictive model is a design heuristic, not clinical EVSI. Actual safety wins.
"""

from __future__ import annotations

from functools import lru_cache
from math import log2

from . import bayes
from .kb import KnowledgeBase, Question

BRANCH_LIMIT = 3
BEAM_WIDTH = 2
CARD_COST = 0.015


@lru_cache(maxsize=64)
def _predictive_rows(serialized: str, hypotheses: tuple[str, ...]):
    question = Question.model_validate_json(serialized)
    uniform = dict.fromkeys(hypotheses, 1 / len(hypotheses))
    rows = sorted(bayes.outcomes(question, uniform), key=lambda row: -row[1])
    chosen = [tuple(m * p[h] * len(hypotheses) for h in hypotheses) for _, m, p in rows[:BRANCH_LIMIT]]
    residual = tuple(max(0.0, 1 - sum(row[i] for row in chosen)) for i in range(len(hypotheses)))
    return (*chosen, residual)


def plan(
    kb: KnowledgeBase, dist: dict, available: list[str], remaining: int, *, atomic: bool = False
) -> dict[str, float]:
    """Approximate adaptive terminal loss: compressed branches and beam search.
    No simulated symptom identity is used to trigger clinical actions.
    """
    if remaining < 1 or not available:
        return {}
    hyps = tuple(dist)
    weights = bayes.weights(kb)
    w = tuple(weights[h] for h in hyps)
    danger = tuple(kb.hypothesis(h).group == "must_not_miss" for h in hyps)
    tables = {q: _predictive_rows(kb.question(q).model_dump_json(), hyps) for q in available}
    costs = {q: len(kb.question(q).parts) if atomic else 1 for q in available}

    def loss(p):
        weighted = [v * weight for v, weight in zip(p, w, strict=True)]
        entropy = -sum(v * log2(x) for v, x in zip(weighted, p, strict=True) if x > 0)
        risk = sum(v for v, flag in zip(p, danger, strict=True) if flag)
        return entropy + sum(weighted) - max(weighted) + min(4 * risk, 1 - risk)

    def branches(p, q):
        for row in tables[q]:
            joint = tuple(a * b for a, b in zip(p, row, strict=True))
            mass = sum(joint)
            if mass > 1e-12:
                yield mass, tuple(v / mass for v in joint)

    def one(p, q):
        return CARD_COST * costs[q] + sum(m * loss(post) for m, post in branches(p, q))

    def best(p, options, depth):
        baseline = loss(p)
        options = tuple(q for q in options if costs[q] <= depth)
        if not options:
            return baseline
        ranked = sorted((one(p, q), q) for q in options)[:BEAM_WIDTH]
        if depth == 1:
            return min(baseline, ranked[0][0])
        return min(baseline, *(cost(p, options, q, depth) for _, q in ranked))

    def cost(p, options, q, depth):
        rest = tuple(i for i in options if i != q)
        return CARD_COST * costs[q] + sum(m * best(post, rest, depth - costs[q]) for m, post in branches(p, q))

    p = tuple(dist.values())
    depth = min(remaining, 3)
    return {q: round(max(0.0, loss(p) - cost(p, available, q, depth)), 6) for q in available}
