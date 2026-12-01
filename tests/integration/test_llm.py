"""Model adapters and agent guardrails, with mocked HTTP (no network)."""

import json
from pathlib import Path

import pytest

from trace_cad.agents.agents import Critic, Planner, PlannerChoice, Reading, Review, interpret_with_model
from trace_cad.cli import main
from trace_cad.llm import providers
from trace_cad.llm.base import HTTPStatusError, LLMError, ModelRefusal, ModelTruncation, extract_json
from trace_cad.llm.providers import Gemma, Haiku
from trace_cad.llm.schema import strict_schema
from trace_cad.report.builder import replay_report

from ..conftest import run_case


class Recorder:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, url, payload, headers, timeout):
        self.calls.append((url, payload, headers))
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def tool_reply(obj):
    return {"content": [{"type": "tool_use", "name": "submit", "input": obj}], "usage": {"input_tokens": 10}}


def chat_reply(text):
    return {"choices": [{"message": {"content": text}}], "usage": {}}


def test_strict_schema_is_closed_and_inlined():
    schema = strict_schema(Review)
    text = json.dumps(schema)
    assert "$ref" not in text and "$defs" not in text and "minLength" not in text
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {"verdict", "flags"}
    item = schema["properties"]["flags"]["items"]
    assert item["additionalProperties"] is False and "category" in item["required"]


def test_haiku_request_shape_and_parse(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    rec = Recorder(tool_reply({"question_id": "awakening", "reason": "x"}))
    provider = Haiku(transport=rec)
    out = provider.structured("planner", "sys", {"a": 1}, PlannerChoice)
    assert out.question_id == "awakening"
    url, payload, headers = rec.calls[0]
    assert url.endswith("/v1/messages")
    assert payload["tools"][0]["strict"] is True
    assert payload["tool_choice"] == {"type": "tool", "name": "submit"}
    assert payload["model"] == "claude-haiku-4-5"
    assert headers["x-api-key"] == "test-key"
    assert "anthropic-beta" not in headers
    assert "test-key" not in repr(provider)


def test_haiku_text_demo_selects_order_and_replays(kb, tmp_path, monkeypatch):
    fixture_path = Path(__file__).resolve().parents[2] / "examples" / "answers_classic_panic_text.json"
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
    quote = fixture["awareness"]
    empty_reading = tool_reply({"parts": [], "age_years": None, "observations": []})
    transport = Recorder(
        tool_reply(
            {
                "parts": [{"part_id": "state", "selected": ["aware"], "quote": quote, "start": 0, "end": len(quote)}],
                "age_years": None,
                "observations": [],
            }
        ),
        empty_reading,
        empty_reading,
        tool_reply({"question_id": "background", "reason": "Synthetic ordering decision."}),
        empty_reading,
        empty_reading,
        tool_reply({"verdict": "no_issue_identified", "flags": []}),
        tool_reply({"assessments": []}),
    )
    provider = Haiku(api_key="test-key", transport=transport)
    monkeypatch.setattr(providers, "build", lambda _name: provider)
    out = tmp_path / "report.json"
    main(["demo", "--provider", "haiku", "--budget-unit", "card", "--answers", str(fixture_path), "--out", str(out)])
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["questions"] == ["awareness", "cardiac_risk", "awakening", "background", "panic_features"]
    assert report["question_count"] == 5
    assert report["question_budget_unit"] == "card"
    execution = report["model_execution"]
    assert execution["status"] == "validated_reply_received"
    assert [call["role"] for call in execution["calls"] if call["validated_reply"]].count("interpreter") == 5
    assert [call["role"] for call in execution["calls"] if call["validated_reply"]].count("planner") == 1
    selected = [event for event in report["trace"] if event["event"] == "question_selected"]
    recorded = [event for event in report["trace"] if event["event"] == "answer_recorded"]
    assert all(event["source"] == "free_text" for event in recorded)
    assert "accepted ['state']" in recorded[0]["interpretation"]["method"]
    assert selected[3]["decision"] == "model_selected" and selected[3]["planner_called"]
    assert all(
        candidate["budget_cost"] == 1 and candidate["independent_answer_cost"] == 2
        for candidate in selected[3]["candidates"]
    )
    assert replay_report(report, kb)["question_budget_unit"] == "card"


def test_haiku_missing_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(LLMError):
        Haiku()


def test_repair_turn_after_invalid_output(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    rec = Recorder(tool_reply({"question_id": 5}), tool_reply({"question_id": "awakening", "reason": "ok"}))
    out = Haiku(transport=rec).structured("planner", "sys", {}, PlannerChoice)
    assert out.question_id == "awakening"
    assert "previous output was invalid" in rec.calls[1][1]["messages"][0]["content"]


def test_network_retry_then_success(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setattr("time.sleep", lambda *_: None)
    rec = Recorder(HTTPStatusError(529, "overloaded"), tool_reply({"question_id": "awakening", "reason": "ok"}))
    assert Haiku(transport=rec).structured("planner", "s", {}, PlannerChoice).question_id == "awakening"


def test_haiku_55_uses_version_compatible_strict_tool():
    recorder = Recorder(
        {
            "stop_reason": "tool_use",
            "content": [
                {"type": "thinking", "thinking": "ignored"},
                {"type": "tool_use", "name": "submit", "input": {"question_id": "awareness", "reason": "first"}},
            ],
        }
    )
    provider = Haiku(api_key="test-key", model="claude-haiku-5-5", transport=recorder)
    assert provider.structured("planner", "s", {}, PlannerChoice).question_id == "awareness"
    assert "temperature" not in recorder.calls[0][1]
    assert provider.log[0].output_mode == "strict_tool" and provider.log[0].schema_version


@pytest.mark.parametrize(("stop", "error"), [("refusal", ModelRefusal), ("max_tokens", ModelTruncation)])
def test_t20_refusal_and_truncation_are_never_reused(stop, error):
    reply = tool_reply({"question_id": "awareness", "reason": "synthetic"}) | {"stop_reason": stop}
    recorder = Recorder(reply)
    provider = Haiku(api_key="test-key", transport=recorder)
    with pytest.raises(error):
        provider.structured("planner", "s", {}, PlannerChoice)
    assert len(recorder.calls) == 1 and not provider.log[0].ok
    assert provider.log[0].error == error.__name__


def test_t19_strict_gemma_rejects_prose_and_incomplete_json():
    recorder = Recorder(chat_reply('prefix {"question_id":"awareness","reason":"r"}'), chat_reply('{"question_id":'))
    provider = Gemma(transport=recorder)
    with pytest.raises(LLMError, match="invalid structured output"):
        provider.structured("planner", "s", {}, PlannerChoice)
    assert all(call[1]["response_format"]["type"] == "json_schema" for call in recorder.calls)
    assert provider.log[0].network_attempts == 2 and not provider.log[0].ok


def test_gemma_falls_back_through_response_formats(monkeypatch):
    monkeypatch.delenv("TRACE_GEMMA_BASE_URL", raising=False)
    monkeypatch.delenv("TRACE_GEMMA_MODEL", raising=False)
    rec = Recorder(
        HTTPStatusError(400, "response_format json_schema not supported"),
        chat_reply('<think>hmm</think>```json\n{"question_id": "awakening", "reason": "r"}\n```'),
    )
    provider = Gemma(transport=rec, modes=["json_schema", "json_object", "prompt"])
    assert provider.structured("planner", "s", {}, PlannerChoice).question_id == "awakening"
    assert rec.calls[0][1]["response_format"]["type"] == "json_schema"
    assert rec.calls[1][1]["response_format"]["type"] == "json_object"
    assert provider.modes == ["json_object", "prompt"]
    assert rec.calls[0][0] == "http://127.0.0.1:8000/v1/chat/completions"


def test_gemma_rejects_wrong_model(monkeypatch):
    monkeypatch.setenv("TRACE_GEMMA_MODEL", "llama-3-8b")
    with pytest.raises(LLMError):
        Gemma()


def test_extract_json_handles_noise():
    assert extract_json('noise {"a": {"b": "}"}} tail') == {"a": {"b": "}"}}
    with pytest.raises(ValueError):
        extract_json("no json here")


class FakeProvider:
    name, model = "fake", "fake-1"

    def __init__(self, **outputs):
        self.outputs = outputs

    def describe(self):
        return {"provider": self.name, "model": self.model}

    def structured(self, role, system, payload, cls):
        value = self.outputs[role]
        if isinstance(value, Exception):
            raise value
        return cls.model_validate(value(payload) if callable(value) else value)


def test_planner_illegal_choice_falls_back(kb):
    planner = Planner(FakeProvider(planner={"question_id": "order_ct_scan", "reason": "x"}))
    session, report = run_case({}, planner=planner)
    decisions = [e["decision"] for e in session.trace if e["event"] == "question_selected"]
    assert decisions[0] == "deterministic_mandatory_safety_question"
    assert decisions[1] == "deterministic_mandatory_cardiac_screen"
    assert "model_failed_deterministic_fallback" in decisions[2:]
    assert report["question_count"] == 5


def test_planner_legal_choice_is_used(kb):
    planner = Planner(
        FakeProvider(planner=lambda p: {"question_id": p["candidates"][-1]["question_id"], "reason": "ok"})
    )
    session, _ = run_case({}, planner=planner)
    events = [e for e in session.trace if e["event"] == "question_selected" and len(e["candidates"]) > 1]
    assert all(e["decision"] == "model_selected" for e in events)
    assert all(e["question_id"] == e["candidates"][-1]["question_id"] for e in events)


def test_interpreter_requires_quotes(kb):
    q = kb.question("awareness")
    unsupported = FakeProvider(
        interpreter={"parts": [{"part_id": "state", "selected": ["lost"], "quote": "I fainted"}], "age_years": None}
    )
    reading = interpret_with_model(unsupported, q, "فقط حس کردم دارم از حال می‌روم، هوشیار بودم")
    assert reading.answer["state"] == ("aware",)  # model rejected, keyword reading kept
    supported = FakeProvider(
        interpreter={"parts": [{"part_id": "state", "selected": ["aware"], "quote": "هوشیار بودم"}], "age_years": None}
    )
    reading = interpret_with_model(supported, q, "فقط حس کردم دارم از حال می‌روم، هوشیار بودم")
    assert reading.answer["state"] == ("aware",) and "accepted ['state']" in reading.method
    broken = FakeProvider(interpreter=LLMError("down"))
    assert "model failed" in interpret_with_model(broken, q, "هوشیار بودم").method


def test_interpreter_sends_real_unknown_option_for_every_card(kb):
    class Capture(FakeProvider):
        def structured(self, role, system, payload, cls):
            self.options = [part["unknown_option"] for part in payload["parts"]]
            return Reading(parts=[], age_years=None)

    provider = Capture()
    for question in kb.questions:
        interpret_with_model(provider, question, "")
        assert all(option in {"unknown", "unsure"} for option in provider.options)


def test_interpreter_age_must_appear_in_text(kb):
    q = kb.question("background")
    fake = FakeProvider(
        interpreter={
            "parts": [
                {"part_id": "conditions", "selected": ["none"], "quote": ""},
                {"part_id": "age", "selected": ["ge60"], "quote": ""},
            ],
            "age_years": 70,
        }
    )
    reading = interpret_with_model(fake, q, "۲۵ سالمه، دارویی نمیخورم")
    assert reading.answer["age"] == ("lt40",)


def test_critic_can_only_flag_known_claims(kb):
    critic = Critic(
        FakeProvider(
            critic={
                "verdict": "needs_clinician_review",
                "flags": [
                    {"claim_id": "P2-THYROID", "category": "unnecessary_test_or_action", "comment": "x"},
                    {"claim_id": "INVENTED", "category": "overdiagnosis", "comment": "y"},
                ],
            }
        )
    )
    _, report = run_case({"awareness": {"state": ["aware"]}}, critic=critic)
    assert report["review"]["status"] == "completed"
    assert report["review"]["dropped_unknown_claim_ids"] == ["INVENTED"]
    thyroid = next(c for c in report["claims"] if c["id"] == "P2-THYROID")
    assert thyroid["review"]["model_flags"][0]["category"] == "unnecessary_test_or_action"
    assert "A-EMERGENCY" in {c["id"] for c in report["claims"]}  # nothing removed


def test_critic_failure_is_explicit(kb):
    critic = Critic(FakeProvider(critic=LLMError("timeout")))
    _, report = run_case({}, critic=critic)
    assert report["review"]["status"] == "failed_requires_human_review"


def test_reading_schema_has_no_open_maps():
    assert 'additionalProperties": true' not in json.dumps(strict_schema(Reading))
