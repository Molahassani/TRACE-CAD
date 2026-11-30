"""Appraisal signals for discovered records: evidence level, relevance,
recency, citation impact and integrity flags.

These are screening signals to order a human review queue. They are not a
methodological quality appraisal (no risk-of-bias assessment is attempted).
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from .records import Record

LEVELS = (
    (
        1,
        "guideline_or_consensus",
        r"practice guideline|guideline|consensus|position statement|position paper|recommendation",
    ),
    (2, "systematic_review_or_meta_analysis", r"systematic review|meta-analysis|meta analysis"),
    (3, "randomised_trial", r"randomi[sz]ed controlled trial|clinical trial, phase|randomi[sz]ed"),
    (4, "observational_study", r"cohort|case-control|cross-sectional|observational|prospective|retrospective"),
    (5, "narrative_review", r"\breview\b"),
    (6, "case_report_or_opinion", r"case report|editorial|comment|letter|news"),
)
LEVEL_WEIGHT = {1: 1.0, 2: 0.9, 3: 0.75, 4: 0.55, 5: 0.45, 6: 0.15, 7: 0.3}
STOP = set(
    [
        "the",
        "of",
        "and",
        "in",
        "to",
        "a",
        "for",
        "with",
        "on",
        "by",
        "is",
        "are",
        "was",
        "were",
        "from",
        "at",
        "as",
        "an",
        "or",
        "be",
        "this",
        "that",
        "its",
        "their",
    ]
)


def evidence_level(record: Record) -> tuple[int, str]:
    if record.kind == "web":
        return 7, "unverified_web_page"
    hay = " ".join([*record.pub_types, record.title]).lower()
    for level, label, pattern in LEVELS:
        if re.search(pattern, hay):
            return level, label
    return 7, "unclassified_article"


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z][a-z\-]{2,}", text.lower()) if t not in STOP]


class BM25:
    """Okapi BM25 over title (double weight) + abstract."""

    def __init__(self, docs: list[list[str]], k1: float = 1.4, b: float = 0.75):
        self.docs = docs
        self.k1, self.b = k1, b
        self.avg = sum(map(len, docs)) / max(len(docs), 1) or 1.0
        self.df = Counter(t for d in docs for t in set(d))
        self.n = len(docs)

    def score(self, i: int, query: list[str]) -> float:
        doc = self.docs[i]
        tf = Counter(doc)
        total = 0.0
        for term in set(query):
            if term not in tf:
                continue
            idf = math.log(1 + (self.n - self.df[term] + 0.5) / (self.df[term] + 0.5))
            denom = tf[term] + self.k1 * (1 - self.b + self.b * len(doc) / self.avg)
            total += idf * tf[term] * (self.k1 + 1) / denom
        return total


@dataclass
class Appraisal:
    level: int
    level_label: str
    relevance: float  # 0..1 within this run
    recency: float  # 0..1
    impact: float  # 0..1
    integrity_flags: list[str]
    score: float

    def as_dict(self) -> dict:
        return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in self.__dict__.items()}


def integrity_flags(record: Record, now_year: int) -> list[str]:
    flags = []
    if record.retracted or re.match(r"^\s*(retracted|withdrawn)\b", record.title, re.I):
        flags.append("retracted_or_withdrawn")
    for notice in sorted(record.notices):
        if notice:
            flags.append(f"notice:{notice}")
    if record.identifier_conflict:
        flags.append("identifier_conflict")
    if record.kind == "article" and not record.abstract:
        flags.append("no_abstract_available")
    if record.year and record.year < now_year - 15 and evidence_level(record)[0] > 1:
        flags.append("older_than_15_years")
    return flags


def appraise(records: list[Record], query_terms: dict[str, list[str]], now_year: int) -> list[Appraisal]:
    docs = [tokens(r.title) * 2 + tokens(r.abstract) for r in records]
    bm25 = BM25(docs)
    raw = []
    for i, record in enumerate(records):
        terms = [t for h in record.hypotheses for t in query_terms.get(h, [])] or tokens(" ".join(record.queries))
        raw.append(bm25.score(i, terms))
    top = max(raw, default=1.0) or 1.0
    out = []
    for record, rel in zip(records, raw, strict=True):
        level, label = evidence_level(record)
        age = max(now_year - (record.year or now_year - 20), 0)
        recency = math.exp(-age / 12)
        per_year = (record.cited_by or 0) / max(age, 1)
        impact = min(math.log1p(per_year) / math.log1p(50), 1.0)
        flags = integrity_flags(record, now_year)
        relevance = rel / top
        score = 0.45 * relevance + 0.30 * LEVEL_WEIGHT[level] + 0.15 * recency + 0.10 * impact
        if any(f in ("retracted_or_withdrawn", "identifier_conflict") or f.startswith("notice:") for f in flags):
            score = 0.0
        out.append(Appraisal(level, label, relevance, recency, impact, flags, round(score, 4)))
    return out
