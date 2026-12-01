"""Confirmed clinical observations and episode-scoped diagnostic criteria."""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum
from typing import Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, model_validator


class FindingState(StrEnum):
    PRESENT = "present"
    ABSENT = "absent"
    UNKNOWN = "unknown"
    CONFLICTING = "conflicting"


class CriteriaState(StrEnum):
    MET = "MET"
    NOT_MET = "NOT_MET"
    INDETERMINATE = "INDETERMINATE"
    CONFLICTING = "CONFLICTING"


class ClinicalInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


PanicSymptom = Literal[
    "faintness",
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
]


class PanicEpisode(ClinicalInput):
    episode_id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9_-]+$")
    intense_fear_or_discomfort: FindingState = FindingState.UNKNOWN
    abrupt_onset: FindingState = FindingState.UNKNOWN
    peak_within_minutes: FindingState = FindingState.UNKNOWN
    symptoms: dict[PanicSymptom, FindingState] = Field(default_factory=dict)
    medical_cause_excluded: FindingState = FindingState.UNKNOWN
    substance_cause_excluded: FindingState = FindingState.UNKNOWN

    @property
    def symptom_count(self) -> int:
        return sum(value == FindingState.PRESENT for value in self.symptoms.values())

    @property
    def criteria(self) -> CriteriaState:
        states = tuple(self.symptoms.values())
        if FindingState.CONFLICTING in states:
            symptoms = FindingState.CONFLICTING
        elif self.symptom_count >= 4:
            symptoms = FindingState.PRESENT
        elif 13 - states.count(FindingState.ABSENT) < 4:
            symptoms = FindingState.ABSENT
        else:
            symptoms = FindingState.UNKNOWN
        return evaluate_all(self.intense_fear_or_discomfort, self.abrupt_onset, self.peak_within_minutes, symptoms)


ContextFinding = Literal[
    "ongoing_confusion",
    "current_danger",
    "ongoing_seizure",
    "immediate_self_harm_risk",
    "true_tloc",
    "delayed_recovery",
    "tloc_supine",
    "tloc_exertion",
    "high_risk_tloc_recent_fully_recovered",
    "cardiac_history_screen_complete",
    "unexplained_anxiety_after_initial_assessment",
    "mental_health_concern",
    "ecg_abnormal",
    "ecg_normal",
    "heart_failure",
    "cardiac_murmur",
    "unexplained_breathlessness",
    "inherited_cardiac_condition",
    "rhythm_monitor_indicated",
    "initial_cardiac_assessment_complete",
    "outpatient_monitor_safe",
    "suspected_seizure",
    "eeg_normal",
    "focal_neurology",
    "head_injury",
    "stereotyped_short_spells",
    "unusual_posturing",
    "witnessed_apnea",
    "habitual_loud_snoring",
    "daytime_sleepiness",
    "hsat_negative_or_inconclusive",
    "sleep_comorbidity",
    "hypoglycemia_suspected",
    "hypoglycemia_critical",
    "thyroid_suspected",
    "standing_trigger",
    "rolling_trigger",
    "positional_vertigo",
    "acute_alcohol_withdrawal",
    "unstable_alcohol_withdrawal",
    "recurrent_unexpected_panic",
    "worry_or_behavior_month",
    "medical_substance_excluded",
    "other_psychiatric_excluded",
    "adult_medication_review",
    "pregnancy_lactation_review",
    "bipolar_review",
    "self_harm_review",
    "interaction_contraindication_review",
    "severity_preference_review",
    "followup_arranged",
    "ssri_contraindicated",
    "suspected_active_blood_loss",
    "significant_ongoing_bleeding",
    "hemodynamic_instability",
    "current_anemia_symptoms",
    "known_cardiovascular_disease",
    "symptoms_improved_after_food",
    "uses_insulin_or_sulfonylurea",
    "substance_timing_clue",
]


class ClinicalObservation(ClinicalInput):
    finding: ContextFinding
    assertion: Literal["present", "absent", "unknown"]
    source: Literal["clinician", "patient", "witness", "test_record"]
    note: str = Field(min_length=1, max_length=800)


class ClinicalContext(ClinicalInput):
    """Existing, confirmed information. LLM suggestions never populate this input."""

    observations: tuple[ClinicalObservation, ...] = ()
    episodes: tuple[PanicEpisode, ...] = ()

    @model_validator(mode="after")
    def distinct_episode_ids(self) -> ClinicalContext:
        ids = [episode.episode_id for episode in self.episodes]
        if len(ids) != len(set(ids)):
            raise ValueError("Episode IDs must be unique")
        return self

    def sources(self, finding: str) -> list[str]:
        return [f"C:{i}" for i, observation in enumerate(self.observations, 1) if observation.finding == finding]

    def state(self, finding: str) -> FindingState:
        values = [o.assertion for o in self.observations if o.finding == finding]
        # Diagnostic exclusions and medication clearance require clinician assessment.
        if finding in CLINICIAN_ASSESSMENTS:
            clinician_values = [
                o.assertion for o in self.observations if o.finding == finding and o.source == "clinician"
            ]
            if finding == "ssri_contraindicated" and "absent" in clinician_values and "present" in values:
                return FindingState.CONFLICTING
            values = clinician_values
        return merge_findings(*values)


MEDICATION_CHECKS = (
    "adult_medication_review",
    "pregnancy_lactation_review",
    "bipolar_review",
    "self_harm_review",
    "interaction_contraindication_review",
    "severity_preference_review",
    "followup_arranged",
)
CLINICIAN_ASSESSMENTS = frozenset(
    (
        *MEDICATION_CHECKS,
        "medical_substance_excluded",
        "other_psychiatric_excluded",
        "ssri_contraindicated",
        "initial_cardiac_assessment_complete",
        "cardiac_history_screen_complete",
        "high_risk_tloc_recent_fully_recovered",
        "unexplained_anxiety_after_initial_assessment",
        "rhythm_monitor_indicated",
        "outpatient_monitor_safe",
    )
)


def merge_findings(*states: str) -> FindingState:
    observed = set(states) - {FindingState.UNKNOWN}
    if FindingState.CONFLICTING in observed or len(observed) > 1:
        return FindingState.CONFLICTING
    return FindingState(next(iter(observed), FindingState.UNKNOWN))


def evaluate_all(*states: FindingState) -> CriteriaState:
    if FindingState.CONFLICTING in states:
        return CriteriaState.CONFLICTING
    if FindingState.ABSENT in states:
        return CriteriaState.NOT_MET
    if states and all(s == FindingState.PRESENT for s in states):
        return CriteriaState.MET
    return CriteriaState.INDETERMINATE


def panic_assessment(answers: Mapping[str, Mapping[str, tuple]], context: ClinicalContext) -> dict:
    """Assess each episode independently. The interview asks about the fixed index episode."""
    recorded = next(
        (episode for episode in context.episodes if episode.episode_id == "index"), PanicEpisode(episode_id="index")
    )
    supplied = answers.get("panic_features", {})
    onset = supplied.get("onset", ())
    symptoms = dict(recorded.symptoms)
    symptoms["faintness"] = merge_findings(FindingState.PRESENT, symptoms.get("faintness", FindingState.UNKNOWN))
    selected = supplied.get("symptoms", ())
    for name in get_args(PanicSymptom):
        if name == "faintness":
            continue
        value = (
            FindingState.CONFLICTING
            if "conflicting" in selected
            else FindingState.PRESENT
            if name in selected
            else FindingState.ABSENT
            if "none" in selected
            else FindingState.UNKNOWN
        )
        symptoms[name] = merge_findings(value, symptoms.get(name, FindingState.UNKNOWN))
    index = recorded.model_copy(
        update={
            "intense_fear_or_discomfort": merge_findings(
                recorded.intense_fear_or_discomfort,
                "present" if "abrupt" in onset else "absent" if "no_intense" in onset else "unknown",
            ),
            "abrupt_onset": merge_findings(
                recorded.abrupt_onset,
                "present"
                if any(s in onset for s in ("abrupt", "late_peak"))
                else "absent"
                if "gradual" in onset
                else "conflicting"
                if "conflicting" in onset
                else "unknown",
            ),
            "peak_within_minutes": merge_findings(
                recorded.peak_within_minutes,
                "present" if "abrupt" in onset else "absent" if "late_peak" in onset else "unknown",
            ),
            "symptoms": symptoms,
        }
    )
    episodes = [index, *(episode for episode in context.episodes if episode.episode_id != "index")]
    history = answers.get("pattern_history", {})
    worry = history.get("worry", ())
    a = context.state("recurrent_unexpected_panic")
    # A previous event alone cannot establish recurrence of full, unexpected panic attacks.
    if a == FindingState.PRESENT and not any(episode.criteria == CriteriaState.MET for episode in episodes):
        a = FindingState.UNKNOWN
    # Denying worry alone leaves the behavioural-change alternative open.
    worry_states = {"month_plus": "present", "recent": "absent", "conflicting": "conflicting"}
    b = merge_findings(context.state("worry_or_behavior_month"), *(worry_states.get(w, "unknown") for w in worry))
    criteria = {
        "A": a,
        "B": b,
        "C": context.state("medical_substance_excluded"),
        "D": context.state("other_psychiatric_excluded"),
    }
    disorder = evaluate_all(*criteria.values())
    contraindication = context.state("ssri_contraindicated")
    clearance = {
        FindingState.PRESENT: FindingState.ABSENT,
        FindingState.ABSENT: FindingState.PRESENT,
    }.get(contraindication, contraindication)
    medication = evaluate_all(*(context.state(name) for name in MEDICATION_CHECKS), clearance)
    if disorder != CriteriaState.MET:
        medication = CriteriaState.INDETERMINATE
    return {
        "episodes": [
            episode.model_dump(mode="json")
            | {
                "criteria": episode.criteria.value,
                "symptoms_present": episode.symptom_count,
                "etiology_exclusion": evaluate_all(
                    episode.medical_cause_excluded, episode.substance_cause_excluded
                ).value,
            }
            for episode in episodes
        ],
        "disorder": disorder.value,
        "disorder_criteria": {key: value.value for key, value in criteria.items()},
        "pharmacotherapy_eligibility": medication.value,
        "medication_checks": {name: context.state(name).value for name in MEDICATION_CHECKS},
        "ssri_contraindication": contraindication.value,
    }
