from pathlib import Path

import pytest
import yaml

from trace_cad.engine import kb as K


def test_knowledge_base_loads_and_is_consistent(kb):
    assert K.integrity_problems(kb) == []
    assert abs(sum(h.prior for h in kb.hypotheses) - 1) < 1e-6
    assert len(kb.questions) >= 8


def test_every_rule_and_question_cites_resolvable_evidence(kb):
    refs = kb.statement_refs()
    for rule in (*kb.rules.disposition, *kb.rules.plan, *kb.rules.advice, *kb.rules.avoid):
        assert rule.evidence and set(rule.evidence) <= refs, rule.id
    for q in kb.questions:
        assert q.evidence and set(q.evidence) <= refs, q.id


def test_sources_have_locators_and_links(kb):
    for source in kb.sources:
        assert source.url.startswith("https://")
        for st in source.statements:
            assert st.locator and len(st.text) > 30


def test_broken_likelihood_row_is_rejected(tmp_path: Path):
    for name in ("evidence", "hypotheses", "questions", "rules"):
        (tmp_path / f"{name}.yaml").write_bytes((K.KNOWLEDGE_DIR / f"{name}.yaml").read_bytes())
    data = yaml.safe_load((tmp_path / "questions.yaml").read_text(encoding="utf-8"))
    data[0]["parts"][0]["likelihood"]["npa"]["lost"] = 0.5
    (tmp_path / "questions.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ValueError, match="sums to"):
        K.load(tmp_path)


def test_dangling_evidence_is_rejected(tmp_path: Path):
    for name in ("evidence", "hypotheses", "questions", "rules"):
        (tmp_path / f"{name}.yaml").write_bytes((K.KNOWLEDGE_DIR / f"{name}.yaml").read_bytes())
    data = yaml.safe_load((tmp_path / "rules.yaml").read_text(encoding="utf-8"))
    data["plan"][0]["evidence"] = ["NOPE.s1"]
    (tmp_path / "rules.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ValueError, match="unknown statement"):
        K.load(tmp_path)
