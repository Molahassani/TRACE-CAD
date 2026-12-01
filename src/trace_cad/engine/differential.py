"""Independent, non-probabilistic evidence compatibility for the differential.

This layer is deliberately multi-label: a risk factor, a compatible phenotype
and another candidate cause may coexist. No invented clinical likelihood ratio
is applied to context or lab findings. These flags are not confirmed diagnoses.
"""

from __future__ import annotations

from dataclasses import dataclass

from .facts import FactSet

MODEL_ID = "DX-COMPATIBILITY-V1"


@dataclass(frozen=True)
class Compatibility:
    hypothesis: str
    clues: tuple[str, ...]
    risk_factors: tuple[str, ...]
    opposing: tuple[str, ...]
    role: str

    @property
    def supported(self) -> bool:
        return bool(self.clues or self.risk_factors) and not self.opposing

    @property
    def status(self) -> str:
        if self.opposing:
            return "mixed" if self.clues or self.risk_factors else "opposing_clue"
        if self.clues:
            return "compatible_phenotype_or_clue"
        if self.risk_factors:
            return "risk_factor_only"
        return "unresolved"


# Tokens are existing clinical findings (not treatment decisions or dataset labels).
# Each clue is traced to the hypothesis and any related rule evidence in the report.
CLUES = {
    "npa": ("panic_attack_criteria_met", "panic_disorder_established"),
    "arrhythmia": ("palpitation_first", "context.ecg_abnormal"),
    "reflex_orthostatic": ("awakening.trigger=standing", "context.standing_trigger"),
    "sleep_breathing": ("awakening.trigger=choking", "context.witnessed_apnea"),
    "seizure": (
        "seizure_signs.signs=tongue_bite",
        "seizure_signs.signs=post_confusion",
        "seizure_signs.signs=jerking",
        "seizure_signs.signs=deja_vu",
        "seizure_signs.signs=posturing",
        "awareness.state=delayed_recovery",
        "awareness.state=lost_delayed_recovery",
        "context.suspected_seizure",
        "context.delayed_recovery",
        "context.unusual_posturing",
        "context.stereotyped_short_spells",
    ),
    "nightmare_ptsd": ("awakening.trigger=nightmare",),
    "substance": ("context.substance_timing_clue", "context.acute_alcohol_withdrawal"),
    "hypoglycemia": ("context.hypoglycemia_suspected", "context.hypoglycemia_critical"),
    "thyrotoxicosis": ("context.thyroid_suspected",),
    "vestibular": ("positional_vertigo_pattern",),
    "anemia": ("lab.anemia", "lab.anemia_severe", "lab.hb_very_low"),
}
RISKS = {
    "arrhythmia": (
        "cardiac_risk.risk=structural",
        "cardiac_risk.risk=family_scd",
        "cardiac_risk.risk=exertional",
        "context.inherited_cardiac_condition",
        "context.heart_failure",
        "context.tloc_supine",
        "context.tloc_exertion",
    ),
    "sleep_breathing": ("context.habitual_loud_snoring",),
    "seizure": ("background.conditions=epilepsy",),
    "substance": tuple(
        f"background.conditions={x}" for x in ("caffeine", "alcohol_sedative", "stimulants", "new_medication")
    ),
    "hypoglycemia": ("background.conditions=insulin_su", "context.uses_insulin_or_sulfonylurea"),
    "thyrotoxicosis": ("background.conditions=thyroid",),
}
OPPOSING = {"npa": ("panic_attack_criteria_not_met",)}
ROLES = {
    "npa": "phenotype_or_possible_cause",
    "anemia": "possible_contributor",
    "substance": "possible_cause_or_contributor",
}


def assess(hypotheses: tuple[str, ...], facts: FactSet) -> dict[str, Compatibility]:
    """Keep every candidate independently; absence of a clue is not exclusion."""
    return {
        h: Compatibility(
            h,
            tuple(t for t in CLUES.get(h, ()) if t in facts),
            tuple(t for t in RISKS.get(h, ()) if t in facts),
            tuple(t for t in OPPOSING.get(h, ()) if t in facts),
            ROLES.get(h, "possible_cause"),
        )
        for h in hypotheses
    }


def supported_candidates(rows: dict[str, Compatibility]) -> tuple[str, ...]:
    """Unordered clinical consideration set; never a unique diagnosis assertion."""
    return tuple(sorted(h for h, row in rows.items() if row.supported))
