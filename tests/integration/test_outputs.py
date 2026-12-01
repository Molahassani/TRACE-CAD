"""Exports, CLI and the Streamlit app (AppTest)."""

import json
from pathlib import Path

import pytest

from trace_cad.cli import main
from trace_cad.report.render import to_html, to_markdown

from ..clinical.test_scenarios import CLASSIC_PANIC
from ..conftest import run_case

APP = Path(__file__).resolve().parents[2] / "streamlit_app.py"


def test_markdown_and_html_exports():
    _, report = run_case(CLASSIC_PANIC)
    md = to_markdown(report)
    assert "## قدم‌های بعدی" in md and "NICE-CG109" in md and report["integrity"]["sha256"] in md
    page = to_html(report)
    assert page.startswith("<!doctype html>") and "dir='rtl'" in page and "<script" not in page


def test_cli_demo_writes_three_files(tmp_path):
    answers = tmp_path / "answers.json"
    answers.write_text(json.dumps(CLASSIC_PANIC), encoding="utf-8")
    out = tmp_path / "report.json"
    main(["demo", "--answers", str(answers), "--out", str(out)])
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["question_count"] == 5
    assert report["question_budget_unit"] == "part"
    assert "گام ۱" in report["question_budget_note_fa"]
    assert report["question_budget_note_fa"] in out.with_suffix(".md").read_text(encoding="utf-8")
    assert out.with_suffix(".md").exists() and out.with_suffix(".html").exists()


def test_cli_lab_route(tmp_path):
    out = tmp_path / "lab.json"
    main(["demo", "--lab", "--out", str(out)])
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["question_count"] == 1 and report["lab_panel_requested"]


def app_test():
    return pytest.importorskip("streamlit.testing.v1").AppTest


@pytest.mark.ui
def test_ui_full_interview_and_report():
    at = app_test().from_file(str(APP), default_timeout=60).run()
    assert not at.exception
    next(b for b in at.button if b.label == "شروع ارزیابی").click().run()
    for _ in range(5):
        state = at.session_state["tc"]["session"]
        if state.finished:
            break
        qid = state.pending
        question = state.kb.question(qid)
        offset = len(at.session_state[f"draft:{qid}"]) if f"draft:{qid}" in at.session_state else 0
        for part in question.parts[offset : offset + 1]:
            if part.age_field:
                at.number_input(key=f"age:{qid}").set_value(30)
            elif part.kind == "single":
                at.radio(key=f"w:{qid}:{part.id}").set_value(part.option_ids[0])
            else:
                at.session_state[f"w:{qid}:{part.id}"] = [part.none_option or part.items[0]]
        at.run()
        next(b for b in at.button if b.key == f"submit:{qid}").click().run()
        assert not at.exception, at.exception
    assert at.session_state["tc"]["session"].finished
    assert at.session_state["tc"]["report"] is not None
    labels = [d.label for d in at.get("download_button")]
    assert any("JSON" in label for label in labels)
    at.selectbox(key="trace_claim").select("P1-ECG").run()
    assert not at.exception
    assert any("NICE-CG109.s2" in block.value for block in at.markdown)
    next(b for b in at.button if b.label == "شروع مجدد").click().run()
    assert at.session_state["tc"]["session"] is None


@pytest.mark.ui
def test_ui_free_text_interpretation():
    at = app_test().from_file(str(APP), default_timeout=60).run()
    next(b for b in at.button if b.label == "شروع ارزیابی").click().run()
    at.text_area(key="free:awareness").input("نه، از هوش نرفتم، فقط حس می‌کردم الان غش می‌کنم").run()
    next(b for b in at.button if b.key == "interp-btn:awareness").click().run()
    assert at.radio(key="w:awareness:state").value == "aware"
    at.text_area(key="free:awareness").input("اطلاعات بیشتری ندارم").run()
    next(b for b in at.button if b.key == "interp-btn:awareness").click().run()
    assert at.radio(key="w:awareness:state").value is None
    at.text_area(key="free:awareness").input("هوشیار بودم").run()
    next(b for b in at.button if b.key == "interp-btn:awareness").click().run()
    next(b for b in at.button if b.key == "submit:awareness").click().run()
    record = at.session_state["tc"]["session"].records[0]
    assert record.source == "free_text" and record.raw_text
    assert not at.exception


@pytest.mark.ui
def test_ui_other_tabs_render_without_network():
    at = app_test().from_file(str(APP), default_timeout=60).run()
    assert not at.exception
    assert "crawl" not in at.session_state
