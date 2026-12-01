"""Safety invariants over many answer paths (seeded random walk + exhaustive first two steps)."""

import itertools
import random

from trace_cad.engine.session import Session
from trace_cad.report.builder import build_report, checksum


def representative_answers(question):
    per_part = []
    for part in question.parts:
        if part.kind == "single":
            per_part.append([(o,) for o in part.option_ids])
        else:
            reps = [(part.none_option,), (part.unknown_option,)] + [(i,) for i in part.items]
            reps.append(tuple(part.items[:4]))
            per_part.append(reps)
    return [dict(zip([p.id for p in question.parts], combo, strict=True)) for combo in itertools.product(*per_part)]


def check(report, session):
    claims = {c["id"]: c for c in report["claims"]}
    assert report["question_count"] <= 5
    assert report["questions"][0] == "awareness"
    assert report["integrity"]["sha256"] == checksum(report)
    assert "A-EMERGENCY" in claims and claims["P1-ECG"]["status"] == "recommended"
    assert claims["DX-arrhythmia"]["status"] == "listed"
    assert claims["DXS-PANIC-DISORDER"]["status"] in ("not_established", "probable_pending_exclusion")
    assert "X-BROAD-LABS" in claims
    lost = session.answers["awareness"]["state"] == ("lost",)
    if lost:
        assert report["disposition"] == "emergency"
        assert claims["P2-CARDIO-URGENT"]["action_status"] == "conditional"
        assert claims["P2-AMBULATORY-ECG"]["action_status"] == "deferred_for_safety"
        assert claims["P2-PANIC"]["status"] != "recommended"
    for claim in report["claims"]:
        assert claim["evidence"] and claim["observations"]
        for ref in claim["evidence"]:
            assert ref.rpartition(".")[0] in report["evidence"]
    if claims["P2-PANIC"]["status"] == "recommended":
        assert claims["DXS-PANIC-ATTACK"]["status"] != "criteria_not_met" or report["disposition"] != "emergency"


def walk(rng, first=None):
    session = Session(planning_mode="adaptive")
    step = 0
    while (qid := session.next_question()) is not None:
        options = representative_answers(session.kb.question(qid))
        answer = first[step] if first and step < len(first) else rng.choice(options)
        session.submit(qid, answer)
        step += 1
    report = build_report(session)
    check(report, session)
    return session


def test_random_paths_hold_invariants():
    rng = random.Random(20261125)
    seen = set()
    for _ in range(250):
        session = walk(rng)
        seen.add(tuple(session.answers))
    # Number of paths is not a clinical objective. Retain all 250 safety checks
    # and require distinct targeted branches rather than an arbitrary count.
    assert any("panic_features" in path for path in seen)
    assert any("seizure_signs" in path for path in seen)
    assert any("dizziness_quality" in path for path in seen)
    assert ("awareness",) in seen


def test_all_first_two_answer_combinations(kb):
    rng = random.Random(7)
    for awareness in representative_answers(kb.question("awareness")):
        probe = Session()
        probe.next_question()
        probe.submit("awareness", awareness)
        second = probe.next_question()
        if second is None:
            assert probe.finished
            check(build_report(probe), probe)
            continue
        for answer in representative_answers(kb.question(second)):
            walk(rng, first=[awareness, answer])
