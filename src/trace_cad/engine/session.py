"""Interview session: the only object the UI, CLI and tests talk to.

The session enforces the competition constraints regardless of what any model
returns: at most five questions, the safety question first, answers must be
valid for the pending question, and every decision is appended to the trace.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Protocol

from . import bayes, facts, policy, rules_eval
from .answers import Answer, AnswerError, Interpretation, validate
from .kb import KnowledgeBase, default_kb
from .labs import LabResults


class Planner(Protocol):
    name: str

    def choose(self, session: Session, candidates: list[policy.Candidate]) -> tuple[str, str]:  # (question_id, reason)
        ...


@dataclass
class AnswerRecord:
    question_id: str
    answer: Answer
    raw_text: str | None
    interpretation: dict | None
    source: str  # "structured" | "free_text"
    posterior_before: dict[str, float]
    posterior_after: dict[str, float]
    factors: dict[str, float] | None


@dataclass
class Session:
    kb: KnowledgeBase = field(default_factory=default_kb)
    strategy: str = "interview"  # "interview" | "lab"
    records: list[AnswerRecord] = field(default_factory=list)
    trace: list[dict[str, Any]] = field(default_factory=list)
    pending: str | None = None
    finished: bool = False
    labs: LabResults | None = None
    posterior: dict[str, float] = field(default_factory=dict)
    gate: dict | None = None
    planning_mode: str = "focused"

    def __post_init__(self) -> None:
        if self.planning_mode not in ("focused", "adaptive", "greedy"):
            raise ValueError("Invalid planning mode")
        if not self.posterior:
            self.posterior = bayes.prior(self.kb)
        if self.strategy not in ("interview", "lab"):
            raise ValueError("strategy must be 'interview' or 'lab'")
        decision = policy.strategy_gate(self.kb, self.posterior)
        self.gate = decision.as_dict()
        self.gate["applied"] = self.strategy
        self.gate["override"] = self.strategy != decision.chosen
        self._log("strategy_gate", **self.gate)

    # ------------------------------------------------------------ properties
    @property
    def answers(self) -> dict[str, Answer]:
        return {r.question_id: r.answer for r in self.records}

    @property
    def limit(self) -> int:
        return 1 if self.strategy == "lab" else policy.QUESTION_LIMIT

    @property
    def question_count(self) -> int:
        if self.planning_mode == "focused":
            return sum(len(self.kb.question(r.question_id).parts) for r in self.records)
        return len(self.records)

    @property
    def awaiting_labs(self) -> bool:
        return not self.finished and self.strategy == "lab" and len(self.records) >= 1 and self.labs is None

    def evaluate(self) -> rules_eval.Outcome:
        extra = self.labs.facts() | {"lab_route_selected"} if self.labs is not None else set()
        return rules_eval.evaluate(self.kb, self.answers, self.posterior, extra)

    def _check_safety(self) -> str:
        outcome = self.evaluate()
        rule = outcome.disposition
        self._log(
            "safety_check",
            level=rule.level,
            rule=rule.id,
            conditions_met=facts.supporting(rule.when, outcome.facts),
            evidence=list(rule.evidence),
        )
        return rule.level

    def _log(self, event: str, **data: Any) -> None:
        self.trace.append({"seq": len(self.trace) + 1, "event": event, **data})

    # --------------------------------------------------------- the interview
    def next_question(self, planner: Planner | None = None) -> str | None:
        """Return the pending question, choosing one if needed."""
        if self.finished:
            return None
        if self.pending:
            return self.pending
        if self.question_count >= self.limit:
            if not self.awaiting_labs:
                self._finish("question_limit_reached")
            return None
        if self.planning_mode == "focused":
            candidates, reason = policy.focused_candidates(
                self.kb, self.posterior, self.answers, self.limit - self.question_count
            )
        else:
            candidates, reason = policy.legal_candidates(
                self.kb, self.posterior, self.answers, adaptive=self.planning_mode == "adaptive"
            )
        if not candidates:
            self._finish(reason)
            return None
        chosen = candidates[0].question_id
        decision = "deterministic_" + reason
        model_reason = None
        started = time.perf_counter()
        if planner is not None and len(candidates) > 1:
            try:
                picked, model_reason = planner.choose(self, candidates)
                if picked not in {c.question_id for c in candidates}:
                    raise ValueError(f"planner chose an illegal question: {picked!r}")
                chosen, decision = picked, "model_selected"
            except Exception as exc:
                decision = "model_failed_deterministic_fallback"
                model_reason = type(exc).__name__
        self.pending = chosen
        self._log(
            "question_selected",
            question_id=chosen,
            question_number=self.question_count + 1,
            candidates=[c.as_dict() for c in candidates],
            selection_rule=reason,
            decision=decision,
            planner=getattr(planner, "name", None),
            model_reason=model_reason,
            elapsed_ms=round((time.perf_counter() - started) * 1000),
            rationale_fa=self.kb.question(chosen).rationale_fa,
            evidence=list(self.kb.question(chosen).evidence),
        )
        return chosen

    def submit(
        self,
        question_id: str,
        answer: dict,
        *,
        raw_text: str | None = None,
        interpretation: Interpretation | dict | None = None,
    ) -> None:
        if self.finished or self.pending is None or question_id != self.pending:
            raise AnswerError("No such pending question (stale or out-of-order answer)")
        question = self.kb.question(question_id)
        clean = validate(question, answer)
        before = dict(self.posterior)
        factors = bayes.answer_factors(question, clean, before)
        self.posterior = bayes.update(before, factors)
        if isinstance(interpretation, Interpretation):
            interpretation = interpretation.as_dict()
        self.records.append(
            AnswerRecord(
                question_id,
                clean,
                raw_text,
                interpretation,
                "free_text" if raw_text else "structured",
                before,
                dict(self.posterior),
                factors,
            )
        )
        self.pending = None
        self._log(
            "answer_recorded",
            question_id=question_id,
            answer={k: list(v) for k, v in clean.items()},
            source="free_text" if raw_text else "structured",
            raw_text=raw_text,
            interpretation=interpretation,
            top_after=bayes.ranked(self.posterior)[:3],
        )
        if self._check_safety() == "emergency":
            self._finish("safety_stop")
        elif self.strategy == "interview" and self.question_count >= self.limit:
            self._finish("question_limit_reached")

    def submit_labs(self, labs: LabResults) -> None:
        if self.finished or self.strategy != "lab" or not self.records or self.labs is not None:
            raise AnswerError("Lab results are only accepted once, after the first question")
        before = dict(self.posterior)
        self.labs = labs
        factors = labs.factors(self.kb, before)
        self.posterior = bayes.update(before, factors)
        self._log(
            "labs_recorded",
            values=labs.values(),
            findings=[f.id for f in labs.findings()],
            top_after=bayes.ranked(self.posterior)[:3],
        )
        self._finish("safety_stop" if self._check_safety() == "emergency" else "lab_route_complete")

    def _finish(self, reason: str) -> None:
        if not self.finished:
            self.finished = True
            self.pending = None
            self._log("interview_finished", reason=reason, questions_asked=self.question_count)
