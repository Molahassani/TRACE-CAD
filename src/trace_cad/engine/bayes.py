"""Transparent Bayesian bookkeeping over the competing explanations.

This is deliberately simple: a categorical posterior over the hypotheses,
updated by the likelihood tables in ``questions.yaml``. It ranks the
differential and scores how informative each question is. It is not a
calibrated probability model; reports show only tiers derived from it.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Iterable, Iterator, Mapping

from .kb import KnowledgeBase, Part, Question

Distribution = dict[str, float]
Answer = Mapping[str, tuple[str, ...]]

TIERS = (("high", 0.35), ("moderate", 0.15), ("low", 0.05), ("unlikely", 0.0))
TIER_ORDER = {"unlikely": 0, "low": 1, "moderate": 2, "high": 3}
TIER_FA = {"high": "وزن بالا", "moderate": "وزن متوسط", "low": "وزن کم", "unlikely": "وزن بسیار کم"}


def prior(kb: KnowledgeBase) -> Distribution:
    return normalise({h.id: h.prior for h in kb.hypotheses})


def normalise(dist: Mapping[str, float]) -> Distribution:
    total = sum(dist.values())
    if total <= 0:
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
def part_factor(part: Part, selected: tuple[str, ...], hypothesis: str) -> float | None:
    """P(observed answer to this part | hypothesis), or None if uninformative."""
    chosen = tuple(selected)
    if not chosen or "conflicting" in chosen:
        return None
    if part.kind == "single":
        if chosen == ("lost_delayed_recovery",) and "lost_delayed_recovery" in part.option_ids:
            return part.row(hypothesis)["lost"]
        if chosen[0] in part.skip_update or chosen[0] in ("unknown", "unsure"):
            return None
        return part.row(hypothesis)[chosen[0]]
    if part.unknown_option and part.unknown_option in chosen:
        return None
    present = set(chosen) - {part.none_option}
    if part.kind == "count":
        if present:
            # A positive checklist is a lower bound, not an exhaustive denial.
            return sum(
                prob
                for band, prob in part.row(hypothesis).items()
                if any(part.band_for(n) == band for n in range(len(present), len(part.items) + 1))
            )
        return part.row(hypothesis)[part.band_for(0)]
    factor = 1.0
    for item in part.items:
        p = part.item_probability(item, hypothesis)
        if item in present:
            factor *= p
        elif part.none_option in chosen:
            factor *= 1 - p
    return factor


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
def _part_outcomes(part: Part) -> Iterator[tuple[tuple[str, ...], dict]]:
    """Enumerate informative outcomes of one part with P(outcome | h) tables.

    Yields (selected option IDs, {hypothesis: probability}). For count parts a
    band is represented by a canonical selection with that many items.
    """
    if part.kind == "single":
        for option in part.option_ids:
            if option not in part.skip_update:
                yield (option,), {"__single__": option}
        return
    if part.kind == "count":
        # For entropy and Bayes risk, all subsets in a band have identical
        # likelihood by construction. No symptom-specific action is simulated.
        for band in part.bands:
            yield tuple(part.items[: band.min]) or (part.none_option or "",), {"__band__": band.id}
        return
    items = part.items
    for mask in itertools.product((False, True), repeat=len(items)):
        chosen = tuple(i for i, on in zip(items, mask, strict=True) if on)
        yield chosen or ((part.none_option,) if part.none_option else ()), {"__multi__": frozenset(chosen)}


def _outcome_probability(part: Part, spec: dict, hypothesis: str) -> float:
    if "__single__" in spec:
        return part.row(hypothesis)[spec["__single__"]]
    if "__band__" in spec:
        return part.row(hypothesis)[spec["__band__"]]
    present = spec["__multi__"]
    value = 1.0
    for item in part.items:
        p = part.item_probability(item, hypothesis)
        value *= p if item in present else 1 - p
    return value


def outcomes(
    question: Question, dist: Mapping[str, float]
) -> Iterator[tuple[dict[str, tuple[str, ...]], float, Distribution]]:
    """Every informative answer with its marginal probability and posterior."""
    hyps = list(dist)
    per_part = []
    for part in question.parts:
        rows = []
        for selected, spec in _part_outcomes(part):
            rows.append((part.id, selected, {h: _outcome_probability(part, spec, h) for h in hyps}))
        per_part.append(rows)
    for combo in itertools.product(*per_part):
        likelihood = {h: math.prod(row[2][h] for row in combo) for h in hyps}
        marginal = sum(dist[h] * likelihood[h] for h in hyps)
        if marginal <= 1e-12:
            continue
        posterior = {h: dist[h] * likelihood[h] / marginal for h in hyps}
        yield {row[0]: row[1] for row in combo}, marginal, posterior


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


def sensitivity(session) -> dict:
    """Deterministic perturbations, not confidence intervals or calibration."""
    kb = session.kb
    original = prior(kb)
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
        "scenarios": len(results),
        "top_candidates": sorted({ranked(d)[0][0] for d in results}),
        "rank_ranges": {
            h: [
                min(r for d in results for r, (k, _) in enumerate(ranked(d), 1) if k == h),
                max(r for d in results for r, (k, _) in enumerate(ranked(d), 1) if k == h),
            ]
            for h in original
        },
    }
