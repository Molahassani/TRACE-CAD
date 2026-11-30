"""Turn answers into fact tokens and evaluate rule conditions.

Derived facts are defined here, in one place, with the observations they rest
on, so every rule condition can be traced back to the patient's words.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from .bayes import TIER_ORDER, tier
from .case import BASE_FACTS, VIGNETTE_PANIC_SYMPTOMS
from .kb import Condition, KnowledgeBase

SEIZURE_SIGNS = ("tongue_bite", "post_confusion", "jerking", "deja_vu")
CARDIAC_FLAGS = (
    "palpitation_first",
    "cardiac_risk.risk=structural",
    "cardiac_risk.risk=family_scd",
    "cardiac_risk.risk=exertional",
)
DSM_ITEMS_IN_QUESTION = (
    "palpitations",
    "sweating",
    "trembling",
    "dyspnea",
    "choking_sx",
    "chest_pain",
    "nausea",
    "heat_chills",
    "paresthesia",
    "derealization",
    "fear_control",
    "fear_dying",
)


@dataclass
class FactSet:
    tokens: set[str] = field(default_factory=set)
    # derived fact -> facts it was derived from (for the trace)
    derivations: dict[str, list[str]] = field(default_factory=dict)

    def __contains__(self, token: str) -> bool:
        return token in self.tokens

    def derive(self, name: str, because: list[str]) -> None:
        self.tokens.add(name)
        self.derivations[name] = because


def answer_tokens(kb: KnowledgeBase, answers: Mapping[str, Mapping[str, tuple]]) -> set[str]:
    tokens = set()
    for qid, answer in answers.items():
        tokens.add(f"asked:{qid}")
        question = kb.question(qid)
        for part in question.parts:
            for option in answer.get(part.id, ()):
                tokens.add(f"{qid}.{part.id}={option}")
    return tokens


def panic_symptom_count(answers: Mapping[str, Mapping[str, tuple]]) -> int | None:
    """Count reported symptoms including faintness once, or return None."""
    chosen = answers.get("panic_features", {}).get("symptoms")
    if not chosen or "unknown" in chosen:
        return None
    return VIGNETTE_PANIC_SYMPTOMS + len(set(chosen) & set(DSM_ITEMS_IN_QUESTION))


def build(
    kb: KnowledgeBase,
    answers: Mapping[str, Mapping[str, tuple]],
    posterior: Mapping[str, float],
    extra: set[str] | None = None,
) -> FactSet:
    facts = FactSet(tokens=set(BASE_FACTS) | answer_tokens(kb, answers) | (extra or set()))
    has = facts.__contains__

    if has("awareness.state=lost"):
        facts.derive("tloc_reported", ["awareness.state=lost"])
    palp = [t for t in ("palpitation_onset.sequence=palp_first", "cardiac_risk.risk=palp_first") if has(t)]
    if palp:
        facts.derive("palpitation_first", palp)
    flags = [f for f in CARDIAC_FLAGS if has(f)]
    if has("awareness.state=unsure") and flags:
        facts.derive("risk_unsure_tloc_plus_cardiac_flag", ["awareness.state=unsure", *flags])
    if has("background.age=ge60"):
        facts.derive("age_ge60", ["background.age=ge60"])
    signs = [f"seizure_signs.signs={s}" for s in SEIZURE_SIGNS if has(f"seizure_signs.signs={s}")]
    if has("awareness.state=delayed_recovery"):
        signs.append("awareness.state=delayed_recovery")
    if has("background.conditions=epilepsy") and (has("awareness.state=lost") or has("awareness.state=unsure")):
        signs.append("background.conditions=epilepsy")
    if signs:
        facts.derive("seizure_feature_present", signs)
    if has("panic_features.symptoms=chest_pain"):
        facts.derive("chest_symptom_in_episode", ["panic_features.symptoms=chest_pain"])

    count = panic_symptom_count(answers)
    onset = (answers.get("panic_features", {}).get("onset") or ("",))[0]
    basis = ["H1.near_loc", "panic_features.symptoms", "panic_features.onset"]
    if count is not None and onset == "abrupt" and count >= 4:
        facts.derive("panic_attack_criteria_met", basis)
    elif onset == "gradual" or (onset == "abrupt" and answers.get("panic_features", {}).get("symptoms") == ("none",)):
        facts.derive("panic_attack_criteria_not_met", basis)

    top = max(posterior, key=posterior.get)
    facts.tokens.add(f"top:{top}")
    for h, p in posterior.items():
        facts.tokens.add(f"tier:{h}={tier(p)}")
    if (
        has("awareness.state=aware")
        and has("panic_attack_criteria_met")
        and has("cardiac_risk.risk=none")
        and not any(
            has(t)
            for t in ("palpitation_first", "seizure_feature_present", "lab.potassium_critical", "lab.sodium_critical")
        )
    ):
        facts.derive(
            "panic_pathway_active", ["awareness.state=aware", "cardiac_risk.risk=none", "panic_attack_criteria_met"]
        )
    return facts


def _atom(token: str, facts: FactSet) -> bool:
    if token.startswith("tier:") and ">=" in token:
        hyp, _, wanted = token[5:].partition(">=")
        current = next(
            (t.split("=", 1)[1] for t in facts.tokens if t.startswith(f"tier:{hyp}=")),
            "unlikely",
        )
        return TIER_ORDER[current] >= TIER_ORDER[wanted]
    return token in facts


def holds(condition: Condition, facts: FactSet) -> bool:
    if condition.all and not all(_atom(t, facts) for t in condition.all):
        return False
    if condition.any and not any(_atom(t, facts) for t in condition.any):
        return False
    return not any(_atom(t, facts) for t in condition.none)


def supporting(condition: Condition, facts: FactSet) -> list[str]:
    """Tokens of a condition that are currently true (for the trace)."""
    return [t for t in (*condition.all, *condition.any) if _atom(t, facts)]
