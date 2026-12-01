"""Interview session: the only object the UI, CLI and tests talk to.

The session enforces the competition constraints regardless of what any model
returns: at most five questions, the safety question first, answers must be
valid for the pending question, and every decision is appended to the trace.
"""

from __future__ import annotations

import time
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Protocol

from . import bayes, facts, policy, rules_eval
from .answers import Answer, AnswerError, Interpretation, validate
from .clinical import ClinicalContext, ClinicalObservation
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
    context: ClinicalContext = field(default_factory=ClinicalContext)
    prior_profile: str = bayes.DEFAULT_PRIOR
    budget_unit: str = "part"

    def __post_init__(self) -> None:
        if self.planning_mode not in ("focused", "adaptive", "greedy", "fixed"):
            raise ValueError("Invalid planning mode")
        if self.prior_profile not in bayes.PRIOR_PROFILES:
            raise ValueError("Invalid prior profile")
        if self.budget_unit not in policy.BUDGET_UNITS:
            raise ValueError("Invalid question budget unit")
        if not self.posterior:
            self.posterior = bayes.prior(self.kb, self.prior_profile)
        if self.strategy not in ("interview", "lab"):
            raise ValueError("strategy must be 'interview' or 'lab'")
        decision = policy.strategy_gate(self.kb, self.posterior)
        self.gate = decision.as_dict()
        self.gate["prior_profile"] = self.prior_profile
        self.gate["inference_model"] = bayes.MODEL_ID
        self.gate["applied"] = self.strategy
        self.gate["override"] = self.strategy != decision.chosen
        self._log("strategy_gate", **self.gate)

    def record_existing_observation(self, observation: ClinicalObservation) -> None:
        if self.finished:
            raise AnswerError("The interview has already ended")
        candidate = ClinicalContext(
            observations=(*self.context.observations, observation), episodes=self.context.episodes
        )
        outcome = rules_eval.evaluate(self.kb, self.answers, self.posterior, context=candidate)
        self.context = candidate
        self._log("clinical_observation_recorded", observation_id=f"C:{len(candidate.observations)}")
        if self._check_safety(outcome) == "emergency":
            self._finish("safety_stop_on_existing_observation")

    # ------------------------------------------------------------ properties
    @property
    def answers(self) -> dict[str, Answer]:
        return {r.question_id: r.answer for r in self.records}

    @property
    def limit(self) -> int:
        return 1 if self.strategy == "lab" else policy.QUESTION_LIMIT

    @property
    def question_count(self) -> int:
        return sum(self.question_cost(record.question_id) for record in self.records)

    def question_cost(self, question_id: str) -> int:
        return policy.card_cost(self.kb, question_id, self.budget_unit)

    @property
    def awaiting_labs(self) -> bool:
        return not self.finished and self.strategy == "lab" and len(self.records) >= 1 and self.labs is None

    def evaluate(self) -> rules_eval.Outcome:
        extra = self.labs.facts() | {"lab_route_selected"} if self.labs is not None else set()
        return rules_eval.evaluate(self.kb, self.answers, self.posterior, extra, self.context)

    def _check_safety(self, outcome: rules_eval.Outcome | None = None) -> str:
        outcome = outcome or self.evaluate()
        rule = outcome.disposition
        self._log(
            "safety_check",
            level=rule.level,
            urgency=rule.urgency,
            rule=rule.id,
            conditions_met=facts.supporting(rule.when, outcome.facts),
            evidence=list(rule.evidence),
            matched_rules=[
                {
                    "rule_id": match.id,
                    "urgency": match.urgency,
                    "conditions_met": facts.supporting(match.when, outcome.facts),
                    "evidence": list(match.evidence),
                }
                for match in outcome.matched_dispositions
            ],
        )
        return rule.level

    def _log(self, event: str, **data: Any) -> None:
        self.trace.append({"seq": len(self.trace) + 1, "event": event, **data})

    # --------------------------------------------------------- the interview
    def next_question(self, planner: Planner | None = None) -> str | None:
        """Return the pending question, choosing one if needed."""
        if self.finished:
            return None
        remaining = self.limit - self.question_count
        if self.pending and self.question_cost(self.pending) <= remaining:
            return self.pending
        self.pending = None
        if not self.records and self.context.observations and self.evaluate().disposition.level == "emergency":
            self._check_safety()
            self._finish("safety_stop_on_existing_observation")
            return None
        if self.question_count >= self.limit:
            if not self.awaiting_labs:
                self._finish("question_limit_reached")
            return None
        if self.planning_mode == "fixed":
            candidates = [
                policy.evaluate_question(self.kb, qid, self.posterior, self.answers, budget_unit=self.budget_unit)
                for qid in ("awareness", "cardiac_risk", "awakening", "panic_features", "duration", "seizure_signs")
                if qid not in self.answers and self.question_cost(qid) <= remaining
            ][:1]
            reason = "fixed_atomic_baseline" if self.budget_unit == "part" else "fixed_card_baseline"
        elif self.planning_mode == "focused":
            candidates, reason = policy.focused_candidates(
                self.kb, self.posterior, self.answers, remaining, self.context, budget_unit=self.budget_unit
            )
        else:
            candidates, reason = policy.legal_candidates(
                self.kb,
                self.posterior,
                self.answers,
                adaptive=self.planning_mode == "adaptive",
                remaining=remaining,
                budget_unit=self.budget_unit,
            )
        candidates = [candidate for candidate in candidates if candidate.cost <= remaining]
        if not candidates:
            self._finish(reason)
            return None
        chosen = candidates[0].question_id
        decision = "deterministic_" + reason
        model_reason = None
        started = time.perf_counter()
        planner_called = False
        if planner is not None and len(candidates) > 1:
            planner_called = True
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
            planner_called=planner_called,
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
        if self.question_count + self.question_cost(question_id) > self.limit:
            raise AnswerError("Question budget exceeded")
        clean = validate(question, answer)
        before = dict(self.posterior)
        factors = bayes.answer_factors(question, clean, before)
        after = bayes.update(before, factors)
        if isinstance(interpretation, Interpretation):
            interpretation = interpretation.as_dict()
        if interpretation:
            interpretation = deepcopy({k: v for k, v in interpretation.items() if k != "input_text"})
        # Compute from the proposed answer before committing any clinical state.
        outcome = rules_eval.evaluate(self.kb, self.answers | {question_id: clean}, after, context=self.context)
        self.records.append(
            AnswerRecord(
                question_id,
                clean,
                raw_text,
                interpretation,
                "free_text" if raw_text else "structured",
                before,
                dict(after),
                factors,
            )
        )
        self.posterior = after
        self.pending = None
        self._log(
            "answer_recorded",
            question_id=question_id,
            answer={k: list(v) for k, v in clean.items()},
            source="free_text" if raw_text else "structured",
            raw_text=raw_text,
            interpretation=interpretation,
            top_after=[hid for hid, _ in bayes.ranked(self.posterior)[:3]],
            score_factors=factors,
            inference_model=bayes.MODEL_ID,
        )
        if self._check_safety(outcome) == "emergency":
            self._finish("safety_stop")
        elif self.strategy == "interview" and self.question_count >= self.limit:
            self._finish("question_limit_reached")

    def submit_labs(self, labs: LabResults) -> None:
        if self.finished or self.strategy != "lab" or not self.records or self.labs is not None:
            raise AnswerError("Lab results are only accepted once, after the first question")
        outcome = rules_eval.evaluate(self.kb, self.answers, self.posterior, labs.facts(), self.context)
        self.labs = labs
        self._log(
            "labs_recorded",
            values=labs.values(),
            findings=[f.id for f in labs.findings()],
            top_after=[hid for hid, _ in bayes.ranked(self.posterior)[:3]],
        )
        self._finish("safety_stop" if self._check_safety(outcome) == "emergency" else "lab_route_complete")

    def _finish(self, reason: str) -> None:
        if not self.finished:
            self.finished = True
            self.pending = None
            self._log("interview_finished", reason=reason, questions_asked=self.question_count)
