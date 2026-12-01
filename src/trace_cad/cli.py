"""Command line: run the interview, a scripted demo, or the evidence crawler.

trace-cad interview --provider haiku|gemma|offline
trace-cad demo [--answers answers.json] [--out report.json]
trace-cad crawl --out runs/ [--sources pubmed,europepmc,...] [--snowball]
trace-cad kb-check
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .agents.agents import Critic, Planner, interpret_with_model
from .engine.answers import AnswerError, unknown_answer
from .engine.case import VIGNETTE
from .engine.clinical import ClinicalContext, ClinicalObservation
from .engine.kb import load
from .engine.policy import BUDGET_UNITS, configured_budget_unit
from .engine.session import Session
from .llm import providers
from .llm.base import LLMError
from .report.builder import ReportError, build_report, replay_report, technical_audit
from .report.render import to_html, to_markdown


def _agents(name: str):
    provider = providers.build(name)
    if provider is None:
        return None, None, None, {"provider": "offline", "model": None}
    return provider, Planner(provider), Critic(provider), provider.describe()


def _write(report: dict, out: str | None) -> None:
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if not out:
        print(text)
        return
    path = Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.with_suffix(".md").write_text(to_markdown(report), encoding="utf-8")
    path.with_suffix(".html").write_text(to_html(report), encoding="utf-8")
    print(f"wrote {path}, {path.with_suffix('.md')}, {path.with_suffix('.html')}", file=sys.stderr)


def _context(path: str | None) -> ClinicalContext:
    return ClinicalContext.model_validate_json(Path(path).read_text(encoding="utf-8-sig")) if path else ClinicalContext()


def _finish_run(session, provider, critic, model, out) -> None:
    report = build_report(session, model=model, critic=critic, provider=provider)
    _write(report, out)
    if provider and report["model_execution"]["status"] != "validated_reply_received":
        raise SystemExit(
            "The selected model returned no schema-enforced validated reply. See the saved model_execution status."
        )


def interview(args) -> None:
    provider, planner, critic, model = _agents(args.provider)
    session = Session(planning_mode="focused", context=_context(args.context), budget_unit=args.budget_unit)
    print(VIGNETTE, "\n")
    print(
        "اگر اکنون درد قفسه سینه، تنگی نفس شدید، غش یا کاهش هوشیاری دارید، منتظر مصاحبه نمانید و با اورژانس محلی تماس بگیرید."
    )
    while (qid := session.next_question(planner)) is not None:
        question = session.kb.question(qid)
        first = session.question_count + 1
        last = session.question_count + session.question_cost(qid)
        position = str(first) if first == last else f"{first}–{last}"
        print(f"\n[{position}/{session.limit}] {question.text_fa}")
        while True:
            raw = input("پاسخ بیمار > ").strip()
            if raw == "/urgent-self-harm":
                session.record_existing_observation(
                    ClinicalObservation(
                        finding="immediate_self_harm_risk",
                        assertion="present",
                        source="patient",
                        note="Operator confirmed a volunteered report of immediate self-harm risk.",
                    )
                )
                break
            reading = interpret_with_model(provider, question, raw)
            answer = unknown_answer(question) | reading.answer
            print(
                "تفسیر:",
                {k: list(v) for k, v in answer.items()},
                "(نیاز به تأیید)" if reading.unresolved else "",
            )
            if input("تأیید؟ [Enter=بله / n] ").strip().lower() in ("n", "no", "نه"):
                continue
            try:
                session.submit(qid, answer, raw_text=raw, interpretation=reading)
                break
            except AnswerError as exc:
                print("پاسخ نامعتبر:", exc)
    disposition = session.evaluate().disposition
    if disposition.level == "emergency":
        print(disposition.label_fa, flush=True)
        critic = None
    _finish_run(session, provider, critic, model, args.out)


def demo(args) -> None:
    provider, planner, critic, model = _agents(args.provider)
    scripted = json.loads(Path(args.answers).read_text(encoding="utf-8-sig")) if args.answers else {}
    if not isinstance(scripted, dict):
        raise ValueError("Scripted answers must be a JSON object")
    context = _context(args.context) if args.context else ClinicalContext.model_validate(scripted.get("context", {}))
    session = Session(
        strategy="lab" if args.lab else "interview",
        planning_mode="focused",
        context=context,
        budget_unit=args.budget_unit,
    )
    while (qid := session.next_question(planner)) is not None:
        question = session.kb.question(qid)
        answer = scripted.get(qid)
        if isinstance(answer, str):
            if answer.strip():
                reading = interpret_with_model(provider, question, answer)
                session.submit(qid, unknown_answer(question) | reading.answer, raw_text=answer, interpretation=reading)
            else:
                session.submit(qid, unknown_answer(question))
        else:
            session.submit(qid, answer or unknown_answer(question))
    if session.awaiting_labs:
        from .engine.labs import LabResults

        session.submit_labs(LabResults(**scripted.get("labs", {})))
    if session.evaluate().disposition.level == "emergency":
        critic = None
    _finish_run(session, provider, critic, model, args.out)


def crawl(args) -> None:
    from .crawler.pipeline import CrawlConfig, run

    config = CrawlConfig(
        sources=tuple(args.sources.split(",")) if args.sources else CrawlConfig().sources,
        per_query=args.per_query,
        snowball=args.snowball,
        fulltext_limit=args.fulltext_limit,
        max_records=args.max_records,
        since_year=args.since,
        cache_dir=Path(args.cache) if args.cache else None,
    )
    manifest = run(config, Path(args.out))
    print(json.dumps(manifest["summary"], ensure_ascii=False, indent=2))


def benchmark(args) -> None:
    from .benchmark import run_benchmark

    _, planner, critic, model = _agents(args.provider)
    result = run_benchmark(planner, critic)
    result["model"] = model
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        path = Path(args.out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    print(json.dumps(result["summary"], indent=2))


def pilot(args) -> None:
    from .pilot import run_pilot

    for name in args.provider:
        providers.build(name)
    packets: list[dict] | None = [] if args.review_out else None
    result = run_pilot(tuple(dict.fromkeys(args.provider)), review_packets=packets)
    if args.out:
        path = Path(args.out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.review_out:
        path = Path(args.review_out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(packets, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result["summary"], indent=2))


def anchoring(args) -> None:
    from .pilot import run_anchoring_benchmark

    result = run_anchoring_benchmark()
    if args.out:
        path = Path(args.out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=2))


def provider_smoke(args) -> None:
    from .agents.agents import PlannerChoice

    provider = providers.build(args.provider)
    if provider is None:
        raise LLMError("A live provider is required")
    provider.timeout = 15
    provider.max_network_retries = 1
    expected_mode = "strict_tool" if args.provider == "haiku" else "json_schema"
    if isinstance(provider, providers.Gemma):
        provider.modes = ["json_schema"]
    reply = provider.structured(
        "provider_smoke",
        "This is a synthetic transport test. Return the supplied synthetic question ID and a brief reason.",
        {"question_id": "smoke_only"},
        PlannerChoice,
    )
    call = provider.log[-1]
    if reply.question_id != "smoke_only" or call.output_mode != expected_mode:
        raise LLMError("Live smoke reply failed the mode or content check")
    print(
        json.dumps(
            {
                "provider": args.provider,
                "model_id": call.model_id,
                "schema_version": call.schema_version,
                "output_mode": call.output_mode,
                "latency_ms": call.latency_ms,
                "validated_reply": call.ok,
            },
            indent=2,
        )
    )


def kb_check(_args) -> None:
    kb = load()
    print(
        json.dumps(
            {
                "version": kb.version,
                "sources": len(kb.sources),
                "statements": len(kb.statement_refs()),
                "hypotheses": len(kb.hypotheses),
                "questions": len(kb.questions),
                "plan_rules": len(kb.rules.plan),
            },
            indent=2,
        )
    )


def kb_doc(_args) -> None:
    from .report.kbdoc import generate

    print(generate(load()))


def audit(args) -> None:
    report = json.loads(Path(args.report).read_text(encoding="utf-8"))
    technical_audit(report, load())
    print("Technical trace audit passed.")
    if args.source_review:
        from .report.verification import validate_source_review

        attestation = json.loads(Path(args.source_review).read_text(encoding="utf-8"))
        print(json.dumps(validate_source_review(report, attestation), indent=2))
    if args.clinical_release:
        raise SystemExit(
            "Clinical release requires independent review and applicable approvals. This is a research build."
        )


def replay(args) -> None:
    report = json.loads(Path(args.report).read_text(encoding="utf-8"))
    reproduced = replay_report(report, load())
    print("Clinical result and safety trace matched.", file=sys.stderr)
    _write(reproduced, args.out)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="trace-cad", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--version", action="version", version=f"TRACE-CAD {__version__}")
    parser.add_argument("--debug", action="store_true", help="show tracebacks for command errors")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("interview", help="interactive five-question interview")
    p.add_argument("--provider", default="offline", choices=["offline", "haiku", "gemma"])
    p.add_argument("--out")
    p.add_argument("--context", help="JSON with existing confirmed observations and episode records")
    p.add_argument("--budget-unit", choices=BUDGET_UNITS, help="override TRACE_BUDGET_UNIT (default: part)")
    p.set_defaults(func=interview)
    p = sub.add_parser("demo", help="scripted answers (unknown for anything missing)")
    p.add_argument("--provider", default="offline", choices=["offline", "haiku", "gemma"])
    p.add_argument("--answers", help="Synthetic JSON answers by question ID (option object or free-text string)")
    p.add_argument("--lab", action="store_true", help="force the 1 question + lab panel route")
    p.add_argument("--context", help="JSON with existing confirmed observations and episode records")
    p.add_argument("--out")
    p.add_argument("--budget-unit", choices=BUDGET_UNITS, help="override TRACE_BUDGET_UNIT (default: part)")
    p.set_defaults(func=demo)
    p = sub.add_parser("crawl", help="evidence discovery (needs internet)")
    p.add_argument("--out", required=True)
    p.add_argument("--sources", help="comma list; default all keyless sources")
    p.add_argument("--per-query", type=int, default=20)
    p.add_argument("--since", type=int, default=2005)
    p.add_argument("--snowball", action="store_true")
    p.add_argument("--fulltext-limit", type=int, default=0, help="maximum open-access PMC texts (0–100)")
    p.add_argument("--max-records", type=int, default=3000)
    p.add_argument("--cache")
    p.set_defaults(func=crawl)
    p = sub.add_parser("benchmark", help="synthetic greedy/adaptive comparison")
    p.add_argument("--provider", default="offline", choices=["offline", "haiku", "gemma"])
    p.add_argument("--out")
    p.set_defaults(func=benchmark)
    p = sub.add_parser("pilot", help="run the fixed-vignette synthetic pilot")
    p.add_argument(
        "--provider",
        action="append",
        default=[],
        choices=["haiku", "gemma"],
        help="enable the assisted and matched-input raw baselines for a configured provider",
    )
    p.add_argument("--out")
    p.add_argument("--review-out", help="write shuffled, model-name-blind review packets")
    p.set_defaults(func=pilot)
    p = sub.add_parser("anchoring", help="compare priors and question policies on synthetic challenge cases")
    p.add_argument("--out")
    p.set_defaults(func=anchoring)
    p = sub.add_parser("provider-smoke", help="check a live provider's constrained output on synthetic input")
    p.add_argument("provider", choices=["haiku", "gemma"])
    p.set_defaults(func=provider_smoke)
    sub.add_parser("kb-check", help="validate the knowledge base").set_defaults(func=kb_check)
    sub.add_parser("kb-doc", help="print docs/CLINICAL_LOGIC.md").set_defaults(func=kb_doc)
    p = sub.add_parser("audit", help="verify report integrity and technical trace")
    p.add_argument("report")
    p.add_argument("--source-review", help="JSON attestation for an original-source review of this report")
    p.add_argument("--clinical-release", action="store_true", help="check the separate clinical release gate")
    p.set_defaults(func=audit)
    p = sub.add_parser("replay", help="rebuild the clinical result and safety trace offline")
    p.add_argument("report")
    p.add_argument("--out")
    p.set_defaults(func=replay)
    for command in sub.choices.values():
        command.add_argument("--debug", action="store_true", default=argparse.SUPPRESS, help="show error tracebacks")
    args = parser.parse_args(argv)
    if args.command in {"demo", "interview"} and args.budget_unit is None:
        try:
            args.budget_unit = configured_budget_unit()
        except ValueError as exc:
            parser.error(str(exc))
    try:
        args.func(args)
    except (ReportError, LLMError) as exc:
        if args.debug:
            raise
        parser.exit(1, f"TRACE-CAD: {exc}\n")
    except (TypeError, ValueError):
        if args.debug:
            raise
        parser.exit(1, "TRACE-CAD: invalid input structure or value. See the input format in the documentation.\n")


if __name__ == "__main__":
    main()
