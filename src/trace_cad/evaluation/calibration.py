"""Offline calibration audit of the single-leading-explanation planning model.

A development split fits one temperature; an untouched, patient-disjoint split
estimates performance. Neither the fitted parameter nor the evaluation output
is consumed by the clinical engine. A supplied provenance label is not proof
of independent adjudication or clinical validity.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from statistics import mean

from ..engine.bayes import MODEL_ID

EPS = 1e-15
TARGET = "single_adjudicated_leading_explanation"


def temperature_scale(weights: Mapping[str, float], temperature: float) -> dict[str, float]:
    if not math.isfinite(temperature) or temperature <= 0:
        raise ValueError("Temperature must be positive and finite")
    if not weights or any(not math.isfinite(p) or p < 0 for p in weights.values()):
        raise ValueError("Invalid planning weights")
    if not math.isclose(sum(weights.values()), 1.0, abs_tol=1e-8):
        raise ValueError("Planning weights must sum to one")
    logits = {h: math.log(max(p, EPS)) / temperature for h, p in weights.items()}
    highest = max(logits.values())
    exp = {h: math.exp(v - highest) for h, v in logits.items()}
    total = sum(exp.values())
    return {h: v / total for h, v in exp.items()}


def _metrics(cases: Sequence[dict], classes: tuple[str, ...], temperature: float) -> dict:
    predictions = [(c["label"], temperature_scale(c["weights"], temperature)) for c in cases]
    return {
        "n": len(cases),
        "log_loss": mean(-math.log(max(p[y], EPS)) for y, p in predictions),
        "multiclass_brier": mean(sum((p[h] - (h == y)) ** 2 for h in classes) for y, p in predictions),
        "top1_fractional_tie_accuracy": mean(
            (1 / sum(v == max(p.values()) for v in p.values())) if p[y] == max(p.values()) else 0
            for y, p in predictions
        ),
        "classwise": {
            h: {
                "n_positive": sum(y == h for y, _ in predictions),
                "mean_weight": mean(p[h] for _, p in predictions),
                "observed_fraction": mean(y == h for y, _ in predictions),
                "reliability_bins": _bins(h, predictions),
            }
            for h in classes
        },
    }


def _bins(h: str, predictions: list) -> list[dict]:
    rows = []
    for i in range(5):
        lo, hi = i / 5, (i + 1) / 5
        selected = [(y, p[h]) for y, p in predictions if lo <= p[h] < hi or (i == 4 and p[h] == 1)]
        rows.append(
            {
                "interval": [lo, hi],
                "n": len(selected),
                "mean_weight": mean(p for _, p in selected) if selected else None,
                "observed_fraction": mean(y == h for y, _ in selected) if selected else None,
            }
        )
    return rows


def _validate(dataset: dict) -> tuple[str, ...]:
    if dataset.get("model_id") != MODEL_ID or dataset.get("target") != TARGET:
        raise ValueError("Wrong model or target (multilabel calibration is a separate task)")
    if dataset.get("dataset_kind") not in {"synthetic_development", "independent_clinical"}:
        raise ValueError("Declare dataset provenance")
    for key in ("dataset_id", "kb_version", "prior_profile", "reference_standard", "sampling_description"):
        if not isinstance(dataset.get(key), str) or not dataset[key].strip():
            raise ValueError(f"Missing {key}")
    classes = tuple(dataset.get("classes", ()))
    if len(classes) < 2 or len(set(classes)) != len(classes) or any(not isinstance(h, str) or not h for h in classes):
        raise ValueError("Invalid class list")
    seen_cases, group_split = set(), {}
    for split in ("development", "held_out"):
        cases = dataset.get(split)
        if not isinstance(cases, list) or not cases:
            raise ValueError(f"Missing {split} cases")
        for case in cases:
            cid, group = case.get("case_id"), case.get("patient_group_id")
            if not isinstance(cid, str) or not cid or cid in seen_cases:
                raise ValueError("Missing or duplicate case ID")
            if not isinstance(group, str) or not group or group_split.get(group, split) != split:
                raise ValueError("Missing group ID or patient leakage between splits")
            seen_cases.add(cid)
            group_split[group] = split
            if case.get("label") not in classes or set(case.get("weights", {})) != set(classes):
                raise ValueError("Unknown outcome or weight class")
            temperature_scale(case["weights"], 1.0)
    return classes


def evaluate(dataset: dict) -> dict:
    """Fit on development only, then evaluate on the untouched held-out split."""
    classes = _validate(dataset)
    dev, test = dataset["development"], dataset["held_out"]
    # Predefined grid; one scalar cannot repair class-specific bias or missing features.
    grid = sorted({1.0, *(10 ** (i / 40) for i in range(-40, 41))})

    def objective(t):
        return mean(-math.log(max(temperature_scale(c["weights"], t)[c["label"]], EPS)) for c in dev)

    t = min(grid, key=lambda x: (objective(x), abs(math.log(x)), x))
    return {
        "dataset_id": dataset["dataset_id"],
        "dataset_kind_as_declared": dataset["dataset_kind"],
        "model_id": dataset["model_id"],
        "kb_version": dataset["kb_version"],
        "prior_profile": dataset["prior_profile"],
        "target": TARGET,
        "temperature_fit_development_only": t,
        "temperature_at_grid_boundary": t in (grid[0], grid[-1]),
        "development_n": len(dev),
        "held_out_uncalibrated": _metrics(test, classes, 1.0),
        "held_out_temperature_scaled": _metrics(test, classes, t),
        "class_coverage_development": sorted({c["label"] for c in dev}),
        "class_coverage_held_out": sorted({c["label"] for c in test}),
        "clinical_validation": False,
        "approved_for_runtime": False,
        "limitations": [
            "Reference standard, cohort sampling, independence and provenance require human verification.",
            "Conditional single-leading-explanation target only; coexisting and unresolved etiologies require separate evaluation.",
            "No sample-size adequacy or confidence intervals assessed; sparse bins are descriptive only.",
            "Temperature scaling cannot fix missing features, class-specific bias, or unsafe actions.",
        ],
    }
