import pytest

from trace_cad.benchmark import SCENARIOS, run_scenario
from trace_cad.crawler.http import HttpClient
from trace_cad.crawler.pipeline import CrawlConfig, plan_queries, support_candidates
from trace_cad.crawler.quality import evidence_level
from trace_cad.crawler.records import Record
from trace_cad.engine import bayes, policy
from trace_cad.engine.answers import AnswerError, validate
from trace_cad.engine.lookahead import _predictive_rows, plan
from trace_cad.engine.session import Session
from trace_cad.report.builder import build_report, checksum
from trace_cad.report.verification import validate_assessments


def finished_session():
    session = Session()
    session.next_question()
    session.submit("awareness", {"state": "lost"})
    return session


def test_lookahead_probability_mass(kb):
    hyps = kb.hypothesis_ids
    for q in kb.questions:
        rows = _predictive_rows(q.model_dump_json(), hyps)
        assert len(rows) == len(bayes.predictive_rows(q.model_dump_json(), hyps))
        assert len(rows) > 0
        for i in range(len(hyps)):
            assert sum(row[i] for row in rows) == pytest.approx(1.0, abs=1e-8)


def test_lookahead_remaining_horizon(kb):
    d = bayes.prior(kb)
    assert plan(kb, d, ["awakening"], 0) == {}
    values = plan(kb, d, ["awakening", "background"], 2)
    assert set(values) == {"awakening", "background"}
    assert all(v >= 0 for v in values.values())
    a = {
        "awareness": {"state": ("aware",)},
        "cardiac_risk": {"risk": ("none",)},
        "awakening": {"trigger": ("unknown",)},
    }
    candidates, reason = policy.legal_candidates(kb, d, a)
    assert reason == "bounded_adaptive_lookahead"
    assert all(c.horizon == 2 and c.cost <= 2 and c.lookahead_value is not None for c in candidates)


def test_semantic_requires_real_cited_excerpt():
    r = build_report(finished_session())
    c = r["claims"][0]
    ref = c["evidence"][0]
    s = next(st["text"] for src in r["evidence"].values() for st in src["statements"].values() if st["ref"] == ref)
    good = {"claim_id": c["id"], "verdict": "partial", "evidence_ref": ref, "excerpt": s[:60], "reason": "test"}
    assert validate_assessments(r, [good])["counts"]["partial"] == 1
    for bad in (
        {**good, "excerpt": "invented words here"},
        {**good, "evidence_ref": "fake"},
        {**good, "claim_id": "fake"},
    ):
        assert validate_assessments(r, [bad])["counts"] == {"unverified": len(r["claims"])}
    assert validate_assessments(r, [good, good])["counts"] == {"unverified": len(r["claims"])}


def test_critic_cannot_mutate_report():
    def hostile(r):
        r["claims"].clear()
        r["disposition"] = "soon"
        return {
            "status": "completed",
            "flags": [{"claim_id": "A-EMERGENCY", "category": "internal_inconsistency", "comment": "test"}],
        }

    r = build_report(finished_session(), critic=hostile)
    assert r["disposition"] == "emergency"
    assert "A-EMERGENCY" in r["revision"]["changed_annotations"]
    assert not r["revision"]["medical_claims_changed"]
    assert r["integrity"]["sha256"] == checksum(r)


def test_report_trace_is_snapshot():
    s = finished_session()
    r = build_report(s)
    s.trace.clear()
    assert r["trace"] and r["integrity"]["sha256"] == checksum(r)


def test_crawler_rejects_compromised_support(kb):
    _, st = kb.statement("CRASKE-2005.s2")
    record = Record(title="Retracted panic paper", abstract=st.text, retracted=True)
    assert not any(support_candidates(kb, [record]).values())
    assert evidence_level(Record(title="publisher page", kind="web"))[0] == 7
    queries = plan_queries(kb, CrawlConfig())
    assert len({q.hypothesis for q in queries[: len(kb.hypotheses)]}) == len(kb.hypotheses)


def test_cache_separates_response_formats(tmp_path):
    client = HttpClient(cache_dir=tmp_path, fetch=lambda url, headers, params: headers["Accept"].encode())
    assert client.get("https://example.test", {"Accept": "application/xml"}) == b"application/xml"
    assert client.get("https://example.test") == b"application/json"


@pytest.mark.parametrize("bad", [12, {"state": "lost"}, [None], [[]]])
def test_bad_answer_types(kb, bad):
    with pytest.raises(AnswerError):
        validate(kb.question("awareness"), {"state": bad})


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda s: s.name)
def test_adaptive_benchmark(scenario):
    result = run_scenario(scenario, "adaptive")
    assert result["pass"], result
