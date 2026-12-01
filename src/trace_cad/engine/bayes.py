"""Uncalibrated categorical planning weights and a shared report-space model.

The weights concern competing leading explanations, not marginal disease risks.
Observed positive checklists are not exhaustive negatives. Forecasts and actual
updates share the same normalized *reported-answer* model, conditional on an
informative response. See docs/INFERENCE_MODEL.md for assumptions and limitations.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Iterable, Iterator, Mapping
from functools import lru_cache
from typing import TypeVar

from .kb import KnowledgeBase, Part, Question

Distribution = dict[str, float]
Answer = Mapping[str, tuple[str, ...]]
K = TypeVar("K")

TIERS = (("high", 0.35), ("moderate", 0.15), ("low", 0.05), ("unlikely", 0.0))
TIER_ORDER = {"unlikely": 0, "low": 1, "moderate": 2, "high": 3}
TIER_FA = {"high": "وزن بالا", "moderate": "وزن متوسط", "low": "وزن کم", "unlikely": "وزن بسیار کم"}


MODEL_ID = "reported-answer-v2"
DEFAULT_PRIOR = "neutral"
PRIOR_PROFILES = ("neutral", "vignette", "uniform_comparator")


def prior(kb: KnowledgeBase, profile: str = DEFAULT_PRIOR) -> Distribution:
    if profile == "vignette":
        return normalise({h.id: h.prior for h in kb.hypotheses})
    if profile in {"neutral", "uniform_comparator"}:
        return dict.fromkeys(kb.hypothesis_ids, 1 / len(kb.hypotheses))
    raise ValueError(f"Unknown prior profile: {profile}")


def normalise(dist: Mapping[K, float]) -> dict[K, float]:
    total = sum(dist.values())
    if not math.isfinite(total) or total <= 0 or any(v < 0 or not math.isfinite(v) for v in dist.values()):
        raise ValueError("Degenerate distribution")
    return {k: v / total for k, v in dist.items()}


def tier(p: float) -> str:
    return next(name for name, threshold in TIERS if p >= threshold)


def weights(kb: KnowledgeBase) -> dict[str, float]:
    """Weight used in weighted entropy: dangerous hypotheses count more."""
    return {h.id: 1.0 + h.severity for h in kb.hypotheses}


def weighted_entropy(dist: Mapping[str, float], w: Mapping[str, float]) -> float:
    return -sum(w[h] * p * math.log2(p) for h, p in dist.items() if p > 0)


# ----------------------------------------------------------- likelihood model
def _report_class(part: Part, selected: tuple[str, ...]) -> tuple[str, ...] | None:
    """Map an actual answer to a modeled class; unknown/unsupported stays neutral."""
    if not selected or "conflicting" in selected:
        return None
    if part.kind == "single":
        if selected == ("lost_delayed_recovery",) and "lost_delayed_recovery" in part.option_ids:
            return ("lost",)
        if selected[0] in part.skip_update or selected[0] in ("unknown", "unsure"):
            return None
        return selected
    if part.unknown_option and part.unknown_option in selected:
        return None
    if part.none_option in selected:
        return (part.none_option,)
    if part.kind == "count":
        band = part.band_for(len(selected))
        return (band,)
    return tuple(i for i in part.items if i in selected)


@lru_cache(maxsize=256)
def _report_rows(serialized: str, hypothesis: str) -> dict[tuple[str, ...], float]:
    """Normalized compatibility potentials over informative reported answers.

    Equal base weight per positive checklist cardinality, shared over subsets.
    No unselected item is encoded as absent. Normalization is a modeling
    assumption, not a measured reporting distribution or clinical likelihood.
    """
    part = Part.model_validate_json(serialized)
    if part.kind == "single":
        potentials = {
            (option,): part.row(hypothesis)[option]
            for option in part.option_ids
            if option not in part.skip_update and option not in ("unknown", "unsure")
        }
    elif part.kind == "count":
        row = part.row(hypothesis)
        potentials = {}
        for band in part.bands:
            key = (band.id,) if band.min else (part.none_option,)
            # Positive report is a lower bound. Overlapping tail events are
            # normalized into disjoint report classes rather than treated as
            # probabilities of the latent exact count.
            potentials[key] = sum(row[b.id] for b in part.bands if b.min >= band.min) if band.min else row[band.id]
    else:
        items = part.items
        probs = {i: part.item_probability(i, hypothesis) for i in items}
        potentials = {(part.none_option,): math.prod(1 - p for p in probs.values())}
        for n in range(1, len(items) + 1):
            base = 1 / math.comb(len(items), n)
            for chosen in itertools.combinations(items, n):
                potentials[chosen] = base * math.prod(probs[i] for i in chosen)
    return normalise(potentials)


def part_factor(part: Part, selected: tuple[str, ...], hypothesis: str) -> float | None:
    key = _report_class(part, tuple(selected))
    if key is None:
        return None
    return _report_rows(part.model_dump_json(), hypothesis)[key]


def answer_factors(question: Question, answer: Answer, hypotheses: Iterable[str]) -> dict[str, float] | None:
    """Joint likelihood of a whole answer (parts independent given h)."""
    factors: dict[str, float] = {}
    informative = False
    for h in hypotheses:
        value = 1.0
        for part in question.parts:
            f = part_factor(part, tuple(answer.get(part.id, ())), h)
            if f is not None:
                value *= f
                informative = True
        factors[h] = value
    return factors if informative else None


def update(dist: Mapping[str, float], factors: Mapping[str, float] | None) -> Distribution:
    if factors is None:
        return dict(dist)
    return normalise({h: p * factors[h] for h, p in dist.items()})


# --------------------------------------------------- expected information gain
@lru_cache(maxsize=64)
def predictive_rows(serialized: str, hypotheses: tuple[str, ...]) -> tuple:
    """Exact informative report classes, with canonical count representatives.

    Returned rows are immutable tuples; count representatives are for inference
    only and must never be treated as simulated clinical symptom identities.
    """
    question = Question.model_validate_json(serialized)
    per_part = []
    for part in question.parts:
        tables = [_report_rows(part.model_dump_json(), h) for h in hypotheses]
        rows = []
        for key in tables[0]:
            selected = key
            if part.kind == "count" and key != (part.none_option,):
                band = next(b for b in part.bands if b.id == key[0])
                selected = tuple(part.items[: band.min])
            rows.append((part.id, selected, tuple(table[key] for table in tables)))
        per_part.append(rows)
    return tuple(
        (
            tuple((row[0], row[1]) for row in combo),
            tuple(math.prod(row[2][i] for row in combo) for i in range(len(hypotheses))),
        )
        for combo in itertools.product(*per_part)
    )


def outcomes(
    question: Question, dist: Mapping[str, float]
) -> Iterator[tuple[dict[str, tuple[str, ...]], float, Distribution]]:
    """Every modeled report class: same update as an actual informative answer."""
    hyps = tuple(dist)
    for answer, likelihood in predictive_rows(question.model_dump_json(), hyps):
        joint = tuple(dist[h] * factor for h, factor in zip(hyps, likelihood, strict=True))
        marginal = sum(joint)
        if marginal <= 0:
            continue
        yield dict(answer), marginal, {h: v / marginal for h, v in zip(hyps, joint, strict=True)}


def expected_gain(kb: KnowledgeBase, question: Question, dist: Mapping[str, float]) -> float:
    """Expected reduction of severity-weighted entropy from asking `question`."""
    w = weights(kb)
    before = weighted_entropy(dist, w)
    after = sum(m * weighted_entropy(post, w) for _, m, post in outcomes(question, dist))
    return max(before - after, 0.0)


def binary_test_gain(kb: KnowledgeBase, p_positive: Mapping[str, float], dist: Mapping[str, float]) -> float:
    """Expected weighted-entropy reduction of a single positive/negative test."""
    w = weights(kb)
    before = weighted_entropy(dist, w)
    after = 0.0
    for positive in (True, False):
        lik = {h: p_positive[h] if positive else 1 - p_positive[h] for h in dist}
        marginal = sum(dist[h] * lik[h] for h in dist)
        if marginal > 0:
            post = {h: dist[h] * lik[h] / marginal for h in dist}
            after += marginal * weighted_entropy(post, w)
    return max(before - after, 0.0)


def ranked(dist: Mapping[str, float]) -> list[tuple[str, float]]:
    return sorted(dist.items(), key=lambda kv: (-kv[1], kv[0]))


def top_candidates(dist: Mapping[str, float]) -> list[str]:
    """An equal planning weight is not a unique leading explanation."""
    highest = max(dist.values())
    return sorted(h for h, p in dist.items() if math.isclose(p, highest, rel_tol=1e-10, abs_tol=1e-12))


def sensitivity(session) -> dict:
    """Deterministic perturbations, not confidence intervals or calibration."""
    kb = session.kb
    original = prior(kb, session.prior_profile)
    results = []
    for focus in (None, *original):
        for power in (0.5, 1.0, 1.5):
            dist = normalise({h: v * (2 if h == focus else 1) for h, v in original.items()})
            for record in session.records:
                factors = answer_factors(kb.question(record.question_id), record.answer, dist)
                if factors:
                    dist = update(dist, {h: f**power for h, f in factors.items()})
            results.append(dist)
    return {
        "method": "one-at-a-time prior doubling; likelihood powers 0.5/1/1.5",
        "calibrated": False,
        "model_id": MODEL_ID,
        "prior_profile": session.prior_profile,
        "scenarios": len(results),
        "top_candidates": sorted({h for d in results for h in top_candidates(d)}),
        "rank_ranges": {
            h: [
                min(r for d in results for r, (k, _) in enumerate(ranked(d), 1) if k == h),
                max(r for d in results for r, (k, _) in enumerate(ranked(d), 1) if k == h),
            ]
            for h in original
        },
    }
