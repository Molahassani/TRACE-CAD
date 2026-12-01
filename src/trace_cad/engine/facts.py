"""Turn answers into fact tokens and evaluate rule conditions.

Derived facts are defined here, in one place, with the observations they rest
on, so every rule condition can be traced back to the patient's words.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from .bayes import TIER_ORDER, tier, top_candidates
from .case import BASE_FACTS
from .clinical import ClinicalContext, CriteriaState, FindingState, merge_findings, panic_assessment
from .kb import Condition, KnowledgeBase

SEIZURE_SIGNS = ("tongue_bite", "post_confusion", "jerking", "deja_vu", "posturing")
CARDIAC_FLAGS = (
    "palpitation_first",
    "cardiac_risk.risk=family_scd",
    "cardiac_risk.risk=exertional",
)


@dataclass
class FactSet:
    tokens: set[str] = field(default_factory=set)
    # derived fact -> facts it was derived from (for the trace)
    derivations: dict[str, list[str]] = field(default_factory=dict)
    clinical: dict = field(default_factory=dict)
    findings: dict = field(default_factory=dict)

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


def build(
    kb: KnowledgeBase,
    answers: Mapping[str, Mapping[str, tuple]],
    posterior: Mapping[str, float],
    extra: set[str] | None = None,
    context: ClinicalContext | None = None,
) -> FactSet:
    facts = FactSet(tokens=set(BASE_FACTS) | answer_tokens(kb, answers) | (extra or set()))
    facts.findings.update(
        {
            "presyncopal_sensation": {"state": "present", "observations": ["H1.near_loc"]},
            "subjective_confusion": {"state": "present", "observations": ["H1.confusion"]},
            "dread": {"state": "present", "observations": ["H1.dread"]},
        }
    )
    context = context or ClinicalContext()
    for key in dict.fromkeys(o.finding for o in context.observations):
        value = context.state(key)
        observations = context.sources(key)
        facts.findings[key] = {"state": value.value, "observations": observations}
        if value in (FindingState.PRESENT, FindingState.CONFLICTING):
            facts.derive(f"safety.{key}", observations)
        if value == FindingState.PRESENT:
            facts.derive(f"context.{key}", observations)
    has = facts.__contains__
    if "awareness" in answers and "cardiac_risk" not in answers and not has("context.cardiac_history_screen_complete"):
        facts.derive("cardiac_screen_unassessed", ["H1.near_loc", "M:cardiac_screen"])
    anemia_risks = [
        token
        for token in (
            "safety.current_anemia_symptoms",
            "safety.known_cardiovascular_disease",
            "cardiac_risk.risk=structural",
        )
        if has(token)
    ]
    if has("lab.anemia_severe") and anemia_risks:
        facts.derive("severe_anemia_with_risk", ["lab.anemia_severe", *anemia_risks])

    tloc = [
        t
        for t in (
            "awareness.state=lost",
            "awareness.state=lost_delayed_recovery",
            "safety.true_tloc",
            "safety.tloc_supine",
            "safety.tloc_exertion",
        )
        if has(t)
    ]
    if tloc:
        facts.derive("tloc_reported", tloc)
    reported = (
        "present"
        if has("awareness.state=lost") or has("awareness.state=lost_delayed_recovery")
        else "absent"
        if has("awareness.state=aware")
        else "conflicting"
        if has("awareness.state=conflicting")
        else "unknown"
    )
    tloc_observations = [
        *context.sources("true_tloc"),
        *context.sources("tloc_supine"),
        *context.sources("tloc_exertion"),
    ]
    if "awareness" in answers:
        tloc_observations.append("A:awareness")
    facts.findings["true_tloc"] = {
        "state": merge_findings(reported, "present" if tloc else "unknown", context.state("true_tloc")).value,
        "observations": tloc_observations,
    }
    flags_24h = [
        t
        for t in (
            "cardiac_risk.risk=family_scd",
            "safety.tloc_exertion",
            "safety.ecg_abnormal",
            "safety.heart_failure",
            "safety.cardiac_murmur",
            "safety.unexplained_breathlessness",
            "safety.inherited_cardiac_condition",
        )
        if has(t)
    ]
    loc_suspected = "tloc_reported" if tloc else "awareness.state=unsure" if has("awareness.state=unsure") else None
    if loc_suspected and flags_24h:
        facts.derive("cardiac_referral_24h", [loc_suspected, *flags_24h])
    palp = [t for t in ("palpitation_onset.sequence=palp_first", "cardiac_risk.risk=palp_first") if has(t)]
    if palp:
        facts.derive("palpitation_first", palp)
    flags = [f for f in (*CARDIAC_FLAGS, *flags_24h) if has(f)]
    if has("awareness.state=unsure") and flags:
        facts.derive("risk_unsure_tloc_plus_cardiac_flag", ["awareness.state=unsure", *flags])
    if has("background.age=ge60"):
        facts.derive("age_ge60", ["background.age=ge60"])
    signs = [f"seizure_signs.signs={s}" for s in SEIZURE_SIGNS if has(f"seizure_signs.signs={s}")]
    signs.extend(t for t in ("awareness.state=delayed_recovery", "awareness.state=lost_delayed_recovery") if has(t))
    if has("background.conditions=epilepsy") and (has("awareness.state=lost") or has("awareness.state=unsure")):
        signs.append("background.conditions=epilepsy")
    signs.extend(
        t
        for t in (
            "safety.suspected_seizure",
            "safety.delayed_recovery",
            "safety.unusual_posturing",
            "safety.stereotyped_short_spells",
        )
        if has(t)
    )
    if signs:
        facts.derive("seizure_feature_present", signs)
    if has("panic_features.symptoms=chest_pain"):
        facts.derive("chest_symptom_in_episode", ["panic_features.symptoms=chest_pain"])

    sleep = [
        t for t in ("awakening.trigger=choking", "safety.witnessed_apnea", "safety.habitual_loud_snoring") if has(t)
    ]
    if has("safety.daytime_sleepiness") and sleep:
        sleep.append("safety.daytime_sleepiness")
    if sleep:
        facts.derive("sleep_breathing_clue", sleep)
    rolling = [t for t in ("awakening.trigger=rolling", "context.rolling_trigger") if has(t)]
    spinning = [t for t in ("dizziness_quality.quality=spinning", "context.positional_vertigo") if has(t)]
    if rolling and spinning:
        facts.derive("positional_vertigo_pattern", [*rolling, *spinning])

    facts.clinical = panic_assessment(answers, context)
    episode = facts.clinical["episodes"][0]
    basis = [
        "H1.near_loc",
        *(["A:panic_features"] if "panic_features" in answers else []),
        *(["E:index"] if any(e.episode_id == "index" for e in context.episodes) else []),
    ]
    if episode["criteria"] == CriteriaState.MET:
        facts.derive("panic_attack_criteria_met", basis)
    elif episode["criteria"] == CriteriaState.NOT_MET:
        facts.derive("panic_attack_criteria_not_met", basis)
    if facts.clinical["disorder"] == CriteriaState.MET:
        facts.derive(
            "panic_disorder_established",
            [
                "H1.near_loc",
                *[f"C:{i}" for i, _ in enumerate(context.observations, 1)],
                *[f"E:{e.episode_id}" for e in context.episodes],
                *[f"A:{qid}" for qid in ("pattern_history", "panic_features") if qid in answers],
            ],
        )
    if facts.clinical["pharmacotherapy_eligibility"] == CriteriaState.MET:
        facts.derive("panic_pharmacotherapy_eligible", facts.derivations["panic_disorder_established"])

    leaders = top_candidates(posterior)
    if len(leaders) == 1:
        facts.tokens.add(f"top:{leaders[0]}")
    for h, p in posterior.items():
        facts.tokens.add(f"tier:{h}={tier(p)}")
    if (
        has("awareness.state=aware")
        and has("panic_attack_criteria_met")
        and episode["etiology_exclusion"] not in {CriteriaState.NOT_MET, CriteriaState.CONFLICTING}
        and has("cardiac_risk.risk=none")
        and not any(
            has(t)
            for t in (
                "palpitation_first",
                "seizure_feature_present",
                "sleep_breathing_clue",
                "awakening.trigger=sleep_paralysis",
                "awakening.trigger=confused_arousal",
                "tloc_reported",
                "safety.ecg_abnormal",
                "safety.current_danger",
                "safety.ongoing_confusion",
                "lab.potassium_critical",
                "lab.sodium_critical",
            )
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
