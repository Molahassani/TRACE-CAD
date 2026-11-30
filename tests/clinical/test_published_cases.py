"""Replay published pre-diagnostic histories through the fixed-vignette interview.

Run with pytest -s to print the actual questions, top three and recommended actions.
The published results are comparison labels only. The embedded H1 still applies.
"""

import pytest

from trace_cad.engine.answers import unknown_answer
from trace_cad.engine.session import Session
from trace_cad.report.builder import build_report, checksum

# Only symptoms/history known before definitive tests are eligible for input.
# No denied finding is inferred from silence in an article.
CASES = [
    # https://pmc.ncbi.nlm.nih.gov/articles/PMC10128295/  Case report, section 1.
    (
        "rem_osa",
        {
            "duration": {"length": "minutes"},
            "panic_features": {"onset": "unknown", "symptoms": ["palpitations", "sweating", "fear_dying"]},
            "background": {"age": "from40to59", "conditions": ["alcohol_sedative"]},
        },
        None,
    ),
    # https://pmc.ncbi.nlm.nih.gov/articles/PMC4173094/  Report of Case.
    (
        "frontal_seizures_with_osa",
        {
            "awareness": {"state": "aware"},
            "awakening": {"trigger": "choking"},
            "duration": {"length": "seconds"},
            "background": {"age": "lt40", "conditions": ["unknown"]},
        },
        "P2-SLEEP",
    ),
    # https://www.mdpi.com/2076-3425/11/2/137  Section 2: clear recall, partner, unstable angina history.
    (
        "suspected_nocturnal_panic",
        {
            "awareness": {"state": "aware"},
            "cardiac_risk": {"risk": ["structural"]},
            "panic_features": {"onset": "unknown", "symptoms": ["paresthesia"]},
        },
        "P1-ECG",
    ),
    # https://pmc.ncbi.nlm.nih.gov/articles/PMC2603537/  Reassessment after later witnessed convulsive spells.
    (
        "insular_seizures",
        {
            "awareness": {"state": "delayed_recovery"},
            "seizure_signs": {"signs": ["post_confusion"]},
            "awakening": {"trigger": "choking"},
        },
        "P2-NEURO",
    ),
]


@pytest.mark.parametrize(("case", "source_answers", "action"), CASES, ids=[row[0] for row in CASES])
def test_published_history(case, source_answers, action):
    session = Session()
    while qid := session.next_question():
        question = session.kb.question(qid)
        session.submit(qid, source_answers.get(qid, unknown_answer(question)))
    report = build_report(session)
    claims = {claim["id"]: claim for claim in report["claims"]}
    actions = [c["id"] for c in claims.values() if c["kind"] == "action" and c["status"] == "recommended"]
    ranked = [c["hypothesis"] for c in claims.values() if c["kind"] == "differential"]
    print(case, report["questions"], ranked[:3], report["disposition"], actions, len(claims))
    assert report["question_count"] <= 5
    assert checksum(report) == report["integrity"]["sha256"]
    assert "P1-ECG" in actions
    assert claims["DXS-PANIC-DISORDER"]["status"] == "not_established"
    if action:
        assert action in actions
    if case == "rem_osa":
        assert claims["DXS-PANIC-ATTACK"]["status"] == "insufficient_information"
        assert claims["P2-SLEEP"]["status"] == "conditional_branch"
    if case == "suspected_nocturnal_panic":
        disposition = next(c for c in claims.values() if c["kind"] == "disposition")
        assert report["urgency"] == "prompt_in_person"
        assert "A:cardiac_risk" in disposition["observations"]
        assert claims["P2-CARDIO-URGENT"]["action_status"] == "conditional"
    if action == "P2-SLEEP":
        assert "A:awakening" in claims[action]["observations"]
        assert "AASM-2017-OSA.s1" in claims[action]["evidence"]
        assert "TERZAGHI-2014-NFLE.s1" in claims[action]["evidence"]
        assert "sleep_breathing" in ranked[:3]
    if action == "P2-NEURO":
        assert "A:seizure_signs" in claims[action]["observations"]
        assert "NICE-NG217.s1" in claims[action]["evidence"]
        assert "P2-SLEEP" in actions and ranked[0] == "seizure"
    for claim in claims.values():
        assert claim["rule_id"] and claim["observations"] and claim["evidence"]
        assert set(claim["observations"]) <= report["observations"].keys()
        for ref in claim["evidence"]:
            sid, _, stmt = ref.rpartition(".")
            source = report["evidence"][sid]
            assert source["url"].startswith("https://") and source["statements"][stmt]["locator"]
