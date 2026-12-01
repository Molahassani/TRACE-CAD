from trace_cad.engine import bayes, policy
from trace_cad.engine.session import Session


def test_awareness_is_always_first(kb):
    session = Session()
    assert session.next_question() == "awareness"
    candidates, reason = policy.legal_candidates(kb, bayes.prior(kb), {})
    assert reason == "mandatory_safety_question" and len(candidates) == 1


def test_gains_are_non_negative_and_ranked(kb):
    ranked = policy.score(kb, bayes.prior(kb), set())
    assert all(c.information_gain >= 0 and c.decision_value >= 0 for c in ranked)
    assert [c.utility for c in ranked] == sorted((c.utility for c in ranked), reverse=True)


def test_strategy_gate_prefers_interview_and_is_explained(kb):
    gate = policy.strategy_gate(kb, bayes.prior(kb))
    assert gate.chosen == "interview"
    assert all(g > gate.lab_gain for _, g in gate.replaced_question_gains)
    assert gate.evidence


def test_budget_is_enforced(kb):
    session = Session()
    for _ in range(5):
        qid = session.next_question()
        from trace_cad.engine.answers import unknown_answer

        session.submit(qid, unknown_answer(kb.question(qid)))
    assert session.finished
    assert session.next_question() is None
    assert len(session.records) == 5


def test_stale_and_out_of_order_answers_rejected(kb):
    import pytest

    from trace_cad.engine.answers import AnswerError

    session = Session()
    assert session.next_question() == "awareness"
    with pytest.raises(AnswerError):
        session.submit("awakening", {"trigger": ["sudden"]})
    session.submit("awareness", {"state": ["aware"]})
    with pytest.raises(AnswerError):
        session.submit("awareness", {"state": ["aware"]})


def test_bayes_update_direction(kb):
    d = bayes.prior(kb)
    q = kb.question("awakening")
    after = bayes.update(d, bayes.answer_factors(q, {"trigger": ("choking",)}, d))
    assert after["sleep_breathing"] > 2 * d["sleep_breathing"]
    # Direction of comparative evidence is invariant to the neutral starting mix.
    assert after["sleep_breathing"] / after["npa"] > d["sleep_breathing"] / d["npa"]
    unknown = bayes.answer_factors(kb.question("duration"), {"length": ("unknown",)}, d)
    assert unknown is None
