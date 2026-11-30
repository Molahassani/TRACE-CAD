"""Load and validate the curated knowledge base.

The knowledge base is plain YAML so a clinician can review it without reading
Python. Loading fails loudly if any reference is unresolved, any likelihood row
does not sum to one, or any rule cites evidence that does not exist.
"""

from __future__ import annotations

import hashlib
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent / "knowledge"
TOLERANCE = 0.011


class Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# --------------------------------------------------------------------- evidence
class Statement(Frozen):
    id: str
    locator: str
    verification: Literal["page", "abstract", "secondary"]
    target_population: str | None = None
    recommendation_strength: str | None = None
    evidence_certainty: str | None = None
    text: str
    original_excerpt: str | None = None
    original_url: str | None = None


class Source(Frozen):
    id: str
    title: str
    publisher: str
    year: int
    updated: int | None = None
    kind: Literal["guideline", "review", "consensus", "textbook", "patient_information", "case_report", "product_label"]
    url: str
    pmid: str | None = None
    doi: str | None = None
    statements: tuple[Statement, ...]


# ------------------------------------------------------------------- hypotheses
class Search(Frozen):
    mesh: tuple[str, ...] = ()
    terms: tuple[str, ...] = ()


class Hypothesis(Frozen):
    id: str
    name_fa: str
    name_en: str
    group: Literal["primary", "must_not_miss", "secondary", "conditional"]
    prior: float = Field(gt=0, lt=1)
    severity: float = Field(ge=0, le=1)
    basis_fa: str
    evidence: tuple[str, ...]
    search: Search = Search()


# -------------------------------------------------------------------- questions
class Option(Frozen):
    id: str
    label_fa: str
    keywords: tuple[str, ...] = ()


class Band(Frozen):
    id: str
    min: int = Field(ge=0)


class Part(Frozen):
    id: str
    kind: Literal["single", "multi", "count"]
    options: tuple[Option, ...]
    likelihood: dict[str, dict[str, float]]
    skip_update: tuple[str, ...] = ()
    none_option: str | None = None
    unknown_option: str | None = None
    bands: tuple[Band, ...] = ()
    age_field: bool = False

    @property
    def option_ids(self) -> tuple[str, ...]:
        return tuple(o.id for o in self.options)

    @property
    def items(self) -> tuple[str, ...]:
        """Checklist items (multi/count parts) excluding none/unknown."""
        special = {self.none_option, self.unknown_option}
        return tuple(o.id for o in self.options if o.id not in special)

    def option(self, option_id: str) -> Option:
        for option in self.options:
            if option.id == option_id:
                return option
        raise KeyError(option_id)

    def row(self, hypothesis: str) -> dict[str, float]:
        """Likelihood row for single/count parts."""
        return self.likelihood.get(hypothesis) or self.likelihood["default"]

    def item_probability(self, item: str, hypothesis: str) -> float:
        """P(item present | hypothesis) for multi parts."""
        table = self.likelihood[item]
        return table.get(hypothesis, table.get("default", 0.0))

    def band_for(self, count: int) -> str:
        for band in sorted(self.bands, key=lambda b: -b.min):
            if count >= band.min:
                return band.id
        raise ValueError("No band matches")


class Question(Frozen):
    id: str
    short_fa: str
    text_fa: str
    rationale_fa: str
    evidence: tuple[str, ...]
    parts: tuple[Part, ...]

    def part(self, part_id: str) -> Part:
        for part in self.parts:
            if part.id == part_id:
                return part
        raise KeyError(part_id)


# ------------------------------------------------------------------------ rules
class Condition(Frozen):
    all: tuple[str, ...] = ()
    any: tuple[str, ...] = ()
    none: tuple[str, ...] = ()


class Disposition(Frozen):
    id: str
    level: Literal["emergency", "prompt", "soon"]
    label_fa: str
    when: Condition
    rationale_fa: str
    evidence: tuple[str, ...]
    urgency: Literal["emergency_now", "emergency_same_day", "urgent_specialist", "prompt_in_person", "routine_followup"]
    max_hours: int | None = Field(default=None, ge=0)
    local_policy: bool = False


class PlanRule(Frozen):
    id: str
    step: int = Field(ge=1, le=4)
    title_fa: str
    text_fa: str
    rationale_fa: str
    evidence: tuple[str, ...]
    when: Condition
    branch_fa: str | None = None
    prerequisites: tuple[str, ...] = ()
    deadline_hours: int | None = Field(default=None, gt=0)


class AdviceRule(Frozen):
    id: str
    text_fa: str
    evidence: tuple[str, ...]
    when: Condition


class AvoidRule(Frozen):
    id: str
    text_fa: str
    rationale_fa: str
    evidence: tuple[str, ...]
    unless: Condition = Condition()
    when: Condition = Condition()


class LabPanel(Frozen):
    components_fa: tuple[str, ...]
    abnormal_given: dict[str, float]
    evidence: tuple[str, ...]

    def p_abnormal(self, hypothesis: str) -> float:
        return self.abnormal_given.get(hypothesis, self.abnormal_given["default"])


class Rules(Frozen):
    disposition: tuple[Disposition, ...]
    plan: tuple[PlanRule, ...]
    advice: tuple[AdviceRule, ...]
    avoid: tuple[AvoidRule, ...]
    lab_panel: LabPanel


# ------------------------------------------------------------------ the bundle
class KnowledgeBase(Frozen):
    sources: tuple[Source, ...]
    hypotheses: tuple[Hypothesis, ...]
    questions: tuple[Question, ...]
    rules: Rules
    version: str

    @model_validator(mode="after")
    def _integrity(self) -> KnowledgeBase:
        problems = integrity_problems(self)
        if problems:
            raise ValueError("Knowledge base integrity: " + "; ".join(problems))
        return self

    # lookups -----------------------------------------------------------------
    @property
    def hypothesis_ids(self) -> tuple[str, ...]:
        return tuple(h.id for h in self.hypotheses)

    def hypothesis(self, hypothesis_id: str) -> Hypothesis:
        return next(h for h in self.hypotheses if h.id == hypothesis_id)

    def question(self, question_id: str) -> Question:
        for question in self.questions:
            if question.id == question_id:
                return question
        raise KeyError(question_id)

    def statement(self, ref: str) -> tuple[Source, Statement]:
        source_id, _, statement_id = ref.rpartition(".")
        source = next(s for s in self.sources if s.id == source_id)
        return source, next(st for st in source.statements if st.id == statement_id)

    def statement_refs(self) -> set[str]:
        return {f"{s.id}.{st.id}" for s in self.sources for st in s.statements}


def integrity_problems(kb: KnowledgeBase) -> list[str]:
    problems: list[str] = []
    refs = kb.statement_refs()
    hyps = set(kb.hypothesis_ids)

    def check_refs(owner: str, cited: tuple[str, ...]) -> None:
        if not cited:
            problems.append(f"{owner} cites no evidence")
        for ref in cited:
            if ref not in refs:
                problems.append(f"{owner} cites unknown statement {ref}")

    if abs(sum(h.prior for h in kb.hypotheses) - 1) > TOLERANCE:
        problems.append("hypothesis priors do not sum to 1")
    for kind, items in (("source", kb.sources), ("hypothesis", kb.hypotheses)):
        ids = [i.id for i in items]
        if len(ids) != len(set(ids)):
            problems.append(f"duplicate {kind} id")
    for h in kb.hypotheses:
        check_refs(f"hypothesis {h.id}", h.evidence)
    question_ids = [q.id for q in kb.questions]
    if len(question_ids) != len(set(question_ids)):
        problems.append("duplicate question id")
    for q in kb.questions:
        check_refs(f"question {q.id}", q.evidence)
        for part in q.parts:
            problems.extend(_part_problems(q.id, part, hyps))
    rules = kb.rules
    for rule in (*rules.disposition, *rules.plan, *rules.advice, *rules.avoid):
        check_refs(f"rule {rule.id}", rule.evidence)
    check_refs("lab_panel", rules.lab_panel.evidence)
    rule_ids = [r.id for r in (*rules.disposition, *rules.plan, *rules.advice, *rules.avoid)]
    if len(rule_ids) != len(set(rule_ids)):
        problems.append("duplicate rule id")
    if rules.disposition[-1].when != Condition():
        problems.append("last disposition must be the unconditional default")
    return problems


def _part_problems(qid: str, part: Part, hyps: set[str]) -> list[str]:
    where = f"{qid}.{part.id}"
    problems = []
    options = set(part.option_ids)
    for special in (part.none_option, part.unknown_option, *part.skip_update):
        if special and special not in options:
            problems.append(f"{where}: unknown special option {special}")
    if part.kind == "multi":
        for item in part.items:
            if item not in part.likelihood:
                problems.append(f"{where}: no likelihood for item {item}")
        for item, table in part.likelihood.items():
            if item not in options:
                problems.append(f"{where}: likelihood for unknown item {item}")
            for hyp, p in table.items():
                if hyp != "default" and hyp not in hyps:
                    problems.append(f"{where}: unknown hypothesis {hyp}")
                if not 0 < p < 1:
                    problems.append(f"{where}.{item}: probability out of (0,1)")
            if "default" not in table and set(table) != hyps:
                problems.append(f"{where}.{item}: needs a default")
        return problems
    columns = {b.id for b in part.bands} if part.kind == "count" else options - set(part.skip_update)
    if part.kind == "count" and not part.bands:
        problems.append(f"{where}: count part needs bands")
    for hyp in hyps:
        row = part.likelihood.get(hyp) or part.likelihood.get("default")
        if row is None:
            problems.append(f"{where}: no likelihood row for {hyp}")
            continue
        if set(row) != columns:
            problems.append(f"{where}: row {hyp} columns {sorted(row)} != {sorted(columns)}")
        elif abs(sum(row.values()) - 1) > TOLERANCE:
            problems.append(f"{where}: row {hyp} sums to {sum(row.values()):.3f}")
        elif min(row.values()) <= 0:
            problems.append(f"{where}: row {hyp} has a zero probability")
    for hyp in part.likelihood:
        if hyp != "default" and hyp not in hyps:
            problems.append(f"{where}: unknown hypothesis {hyp}")
    return problems


def _read(name: str, directory: Path) -> tuple[object, bytes]:
    raw = (directory / name).read_bytes().replace(b"\r\n", b"\n")
    return yaml.safe_load(raw.decode("utf-8")), raw


def load(directory: Path | None = None) -> KnowledgeBase:
    directory = Path(directory) if directory else KNOWLEDGE_DIR
    digest = hashlib.sha256()
    data = {}
    for name in ("evidence", "hypotheses", "questions", "rules"):
        data[name], raw = _read(f"{name}.yaml", directory)
        digest.update(raw)
    return KnowledgeBase(
        sources=data["evidence"],
        hypotheses=data["hypotheses"],
        questions=data["questions"],
        rules=data["rules"],
        version="kb-" + digest.hexdigest()[:12],
    )


@lru_cache(maxsize=1)
def default_kb() -> KnowledgeBase:
    return load()
