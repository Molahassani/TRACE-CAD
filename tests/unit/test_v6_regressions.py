import math

import pytest

from trace_cad.crawler.fulltext import retrieve
from trace_cad.crawler.http import HttpClient
from trace_cad.engine.answers import AnswerError, interpret
from trace_cad.engine.bayes import answer_factors, prior
from trace_cad.engine.labs import LabResults
from trace_cad.engine.session import Session
from trace_cad.report.builder import build_report, checksum


def test_no_nightmare_not_positive(kb):
    result = interpret(kb.question("awakening"), "کابوس نداشتم")
    assert result.answer.get("trigger") != ("nightmare",)


@pytest.mark.parametrize("text", ["دیابت دارم ولی دارو مصرف نمی‌کنم", "۲۵ سال دارم و یک فنجان قهوه می‌خورم"])
def test_no_false_medication_or_caffeine(kb, text):
    assert not set(interpret(kb.question("background"), text).answer.get("conditions", ())) & {"insulin_su", "caffeine"}


def test_unknown_awareness_no_update(kb):
    assert answer_factors(kb.question("awareness"), {"state": ("unsure",)}, prior(kb)) is None


@pytest.mark.parametrize("strategy", ["interview", "lab"])
def test_tloc_stops_and_blocks_lab(strategy):
    s = Session(strategy=strategy)
    s.next_question()
    s.submit("awareness", {"state": "lost"})
    assert s.finished and s.next_question() is None and not s.awaiting_labs
    assert build_report(s)["disposition"] == "emergency"
    with pytest.raises(AnswerError):
        s.submit_labs(LabResults(potassium=2.0))


def test_current_danger_stops():
    s = Session()
    s.next_question()
    s.submit("awareness", {"state": "aware"})
    assert s.next_question() == "cardiac_risk"
    s.submit("cardiac_risk", {"risk": ["current_danger"]})
    assert s.finished and build_report(s)["disposition"] == "emergency"


@pytest.mark.parametrize("kwargs", [{"potassium": 2.0}, {"potassium": 2.5}, {"potassium": 6.5}, {"sodium": 120}])
def test_critical_lab_escalates_and_traces(kwargs):
    s = Session(strategy="lab")
    s.next_question()
    s.submit("awareness", {"state": "aware"})
    s.submit_labs(LabResults(**kwargs))
    r = build_report(s)
    assert r["disposition"] == "emergency"
    claim = next(c for c in r["claims"] if c["kind"] == "disposition")
    assert "L:panel" in claim["observations"]
    assert r["integrity"]["sha256"] == checksum(r)
    assert r["integrity"]["semantic_support_verified"] is False
    assert not any(c["id"] == "P2-PANIC" and c["status"] == "recommended" for c in r["claims"])


@pytest.mark.parametrize("kwargs", [{"potassium": math.nan}, {"hb": -1}, {"tsat": 101}, {"sex": "wrong"}])
def test_invalid_labs_rejected(kwargs):
    with pytest.raises(ValueError):
        LabResults(**kwargs)


def test_partial_panel_does_not_reassure():
    s = Session(strategy="lab")
    s.next_question()
    s.submit("awareness", {"state": "aware"})
    before = dict(s.posterior)
    s.submit_labs(LabResults(hb=13.5))
    assert s.posterior == before
    r = build_report(s)
    assert "ناقص" in next(c for c in r["claims"] if c["id"] == "LAB-NORMAL")["text"]


def test_partial_checklist_status_and_sensitivity():
    s = Session()
    s.next_question()
    s.submit("awareness", {"state": "aware"})
    s.next_question()
    s.submit("cardiac_risk", {"risk": ["family_scd"]})
    from trace_cad.engine.answers import unknown_answer

    while (q := s.next_question()) is not None:
        s.submit(q, unknown_answer(s.kb.question(q)))
    r = build_report(s)
    assert r["finding_status"]["cardiac_risk.risk=structural"] == "unknown"
    assert r["finding_status"]["cardiac_risk.risk=family_scd"] == "present"
    assert r["ranking_sensitivity"]["scenarios"] == 36
    assert r["ranking_sensitivity"]["calibrated"] is False


def test_fulltext_fixed_endpoint_and_provenance():
    xml = b"<article><body><sec><title>Results</title><p>Example evidence text.</p></sec></body></article>"
    http = HttpClient(fetch=lambda url, headers, params: xml)
    doc = retrieve(http, "PMC12345")
    assert doc["paragraphs"][0]["section"] == "Results"
    assert len(doc["sha256"]) == 64
    with pytest.raises(ValueError):
        retrieve(http, "https://evil.test")
