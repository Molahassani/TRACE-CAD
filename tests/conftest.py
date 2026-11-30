import pytest

from trace_cad.engine.answers import unknown_answer
from trace_cad.engine.clinical import ClinicalContext
from trace_cad.engine.kb import default_kb
from trace_cad.engine.session import Session
from trace_cad.report.builder import build_report


@pytest.fixture(scope="session")
def kb():
    return default_kb()


def run_case(answers: dict, planner=None, strategy="interview", labs=None, critic=None, context=None):
    """Drive a full session; questions not in `answers` get 'unknown'."""
    session = Session(strategy=strategy, planning_mode="adaptive", context=context or ClinicalContext())
    while (qid := session.next_question(planner)) is not None:
        session.submit(qid, answers.get(qid) or unknown_answer(session.kb.question(qid)))
    if session.awaiting_labs:
        session.submit_labs(labs)
    return session, build_report(session, critic=critic)


@pytest.fixture
def case():
    return run_case
