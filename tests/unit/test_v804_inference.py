"""Mathematical contracts of the reported-answer model, not clinical validation."""

import math

import pytest

from trace_cad.engine import bayes, lookahead
from trace_cad.engine.answers import unknown_answer, validate
from trace_cad.engine.session import Session


def test_neutral_default_and_historical_profile(kb):
    assert Session().prior_profile == "neutral"
    assert len(set(bayes.prior(kb).values())) == 1
    assert bayes.prior(kb, "vignette")["npa"] == pytest.approx(0.36)


@pytest.mark.parametrize("profile", ["neutral", "vignette"])
def test_prediction_and_actual_update_are_identical(kb, profile):
    dist = bayes.prior(kb, profile)
    for q in kb.questions:
        rows = list(bayes.outcomes(q, dist))
        assert sum(m for _, m, _ in rows) == pytest.approx(1.0)
        for answer, _, predicted in rows:
            actual = bayes.update(dist, bayes.answer_factors(q, validate(q, answer), dist))
            assert actual == pytest.approx(predicted)
        for h in dist:
            assert sum(m * p[h] for _, m, p in rows) == pytest.approx(dist[h])
        assert bayes.update(dist, bayes.answer_factors(q, unknown_answer(q), dist)) == dist


def test_count_band_uses_lower_bound_without_symptom_identity(kb):
    part = kb.question("panic_features").part("symptoms")
    for h in kb.hypothesis_ids:
        assert bayes.part_factor(part, (part.items[0],), h) == bayes.part_factor(part, part.items[:2], h)
        assert bayes.part_factor(part, part.items[:3], h) == bayes.part_factor(part, part.items[-4:], h)
        assert bayes.part_factor(part, ("unknown",), h) is None


def test_multiselect_order_invariant_and_unknown_neutral(kb):
    q = kb.question("cardiac_risk")
    part = q.parts[0]
    for h in kb.hypothesis_ids:
        selected = part.items[:2]
        assert bayes.part_factor(part, selected, h) == bayes.part_factor(part, selected[::-1], h)
        assert bayes.part_factor(part, ("conflicting",), h) is None
        assert bayes.part_factor(part, ("unknown",), h) is None


def test_lookahead_exact_one_step_and_budget(kb):
    d = bayes.prior(kb)
    w = bayes.weights(kb)
    danger = [h.id for h in kb.hypotheses if h.group == "must_not_miss"]

    def loss(p):
        weighted = [p[h] * w[h] for h in p]
        risk = sum(p[h] for h in danger)
        return bayes.weighted_entropy(p, w) + sum(weighted) - max(weighted) + min(4 * risk, 1 - risk)

    questions = ["cardiac_risk", "awakening", "background"]
    scores = lookahead.plan(kb, d, questions, 1, atomic=True)
    assert set(scores) == {"cardiac_risk", "awakening"}
    for qid, value in scores.items():
        exact = loss(d) - lookahead.CARD_COST - sum(m * loss(p) for _, m, p in bayes.outcomes(kb.question(qid), d))
        assert value == pytest.approx(max(0, exact), abs=1e-6)
    deep = lookahead.plan(kb, d, questions, 2, atomic=True)
    assert all(math.isfinite(v) and v >= 0 for v in deep.values())
    assert all(deep[q] + 1e-6 >= v for q, v in scores.items())


def test_neutral_tie_is_not_unique_top_fact(kb):
    from trace_cad.engine.facts import build

    d = bayes.prior(kb)
    assert set(bayes.top_candidates(d)) == set(d)
    assert not any(token.startswith("top:") for token in build(kb, {}, d).tokens)
