"""Compile the traceable report.

Every claim carries: the rule that produced it, a short rationale, the
observation IDs it rests on (vignette findings ``H1.*`` and answers ``A:*``),
and evidence statement IDs that resolve to a source, a locator and a
paraphrase. The report is rejected (ValueError) if any reference is dangling.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from copy import deepcopy
from datetime import UTC, datetime
from typing import Any

from .. import __version__
from ..engine import bayes, rules_eval
from ..engine import facts as F
from ..engine.case import FINDINGS, HISTORY_FA, VIGNETTE
from ..engine.clinical import CriteriaState
from ..engine.kb import Condition, KnowledgeBase
from ..engine.labs import LabResults
from ..engine.session import Session
from .verification import isolated_review, revise_presentation, validate_assessments

PROTOCOL = "trace-cad-nocturnal-v8"

# Which words of the vignette make each hypothesis worth considering.
HYPOTHESIS_FINDINGS = {
    "npa": ["H1.from_sleep", "H1.dread", "H1.near_loc", "H1.frequency"],
    "arrhythmia": ["H1.near_loc", "H1.from_sleep"],
    "reflex_orthostatic": ["H1.near_loc"],
    "sleep_breathing": ["H1.from_sleep"],
    "seizure": ["H1.confusion", "H1.near_loc", "H1.from_sleep"],
    "nightmare_ptsd": ["H1.from_sleep", "H1.dread"],
    "substance": ["H1.dread", "H1.frequency"],
    "hypoglycemia": ["H1.from_sleep", "H1.near_loc"],
    "thyrotoxicosis": ["H1.dread", "H1.near_loc"],
    "vestibular": ["H1.near_loc"],
    "anemia": ["H1.near_loc"],
}
# Branches that depend on examination/ECG results, so they stay visible.
BRANCHES_PENDING_EXAMINATION = {"P2-CARDIO-URGENT", "P2-AMBULATORY-ECG", "P2-PANIC", "P2-THYROID"}
# Which question decides each derived fact (for pruning refuted branches).
DERIVED_QUESTIONS = {
    "tloc_reported": "awareness",
    "seizure_feature_present": "seizure_signs",
    "chest_symptom_in_episode": "panic_features",
    "age_ge60": "background",
    "palpitation_first": "cardiac_risk",
}
UNINFORMATIVE = {"unknown", "unsure", "conflicting"}
BRANCH_RATIONALE = "این اقدام به تأیید شرط ذکرشده در شرح حال، معاینه یا بررسی بعدی بستگی دارد."
# Cannot be set aside before an ECG, whatever the interview shows.
ALWAYS_LISTED = {"arrhythmia"}
BASE_FACT_FINDING = {
    "vignette.recurrent_recent": "H1.frequency",
    "vignette.awakening_from_sleep": "H1.from_sleep",
    "vignette.near_loc_feeling": "H1.near_loc",
    "vignette.confusion": "H1.confusion",
    "vignette.dread": "H1.dread",
}
LIMITATIONS_FA = [
    "پاسخ «نمی‌دانم» یا سؤالِ پرسیده‌نشده به معنی نبودِ آن علامت نیست.",
    "معاینه، علائم حیاتی و ECG هنوز در دسترس نیست؛ هیچ تشخیصی پیش از آن قطعی نیست.",
    "احتمالات داخلی از جداول درست‌نمایی تخمینی (فرضیات تنظیم‌نشده؛ نه نظر خبره مستند) محاسبه شده‌اند، نه از داده‌ی بیماران؛ فقط برای رتبه‌بندی استفاده می‌شوند.",
    "شواهد عمدتاً مربوط به بزرگسالان است؛ اگر بیمار زیر ۱۸ سال باشد مسیر باید بازبینی شود.",
    "این گزارش یک نمونه‌ی پژوهشی است، نه تشخیص پزشکی؛ قواعد و منابع هنوز توسط پزشک مستقل داوری نشده‌اند.",
]


_FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def fa(value) -> str:
    return str(value).translate(_FA)


class ReportError(ValueError):
    pass


def _claim(
    cid: str,
    kind: str,
    text: str,
    rationale: str,
    evidence: list[str] | tuple[str, ...],
    observations: list[str],
    *,
    rule_id: str,
    status: str,
    title: str | None = None,
    extra: dict | None = None,
) -> dict:
    claim = {
        "id": cid,
        "kind": kind,
        "title": title,
        "text": text,
        "rationale": rationale,
        "evidence": list(dict.fromkeys(evidence)),
        "observations": list(dict.fromkeys(observations)),
        "rule_id": rule_id,
        "status": status,
        "review": {"clinician": "pending", "model_flags": []},
    }
    if extra:
        claim.update(extra)
    return claim


class _Tracer:
    """Maps fact tokens back to observation IDs."""

    def __init__(self, facts: F.FactSet, answered: set[str]):
        self.facts = facts
        self.answered = answered

    def observations(self, tokens: list[str]) -> list[str]:
        out: list[str] = []
        for token in tokens:
            origins = self._one(token, depth=0)
            if not origins:
                raise ReportError(f"No observation for active condition {token}")
            out.extend(origins)
        return list(dict.fromkeys(out)) or ["H1"]

    def _one(self, token: str, depth: int) -> list[str]:
        if depth > 5:
            return []
        if token in BASE_FACT_FINDING:
            return [BASE_FACT_FINDING[token]]
        if token.startswith("lab.") or token == "lab_route_selected":
            return ["L:panel"]
        if token.startswith(("H1.", "A:", "C:", "E:")):
            return [token]
        qid = token.split(".", 1)[0].split(":")[-1]
        if qid in self.answered and not token.startswith(("top:", "tier:")):
            return [f"A:{qid}"]
        if token in self.facts.derivations:
            out = []
            for source in self.facts.derivations[token]:
                out.extend(self._one(source, depth + 1))
            return out
        if token.startswith(("top:", "tier:")):
            return ["H1", *(f"A:{q}" for q in sorted(self.answered))]
        if token.startswith("panic_features."):
            return ["A:panic_features"] if "panic_features" in self.answered else []
        return []


def _observations(kb: KnowledgeBase, session: Session) -> dict[str, Any]:
    obs: dict[str, Any] = {"H1": {"type": "vignette", "text": VIGNETTE}}
    for f in FINDINGS:
        start, end = f.span
        obs[f.id] = {"type": "vignette_finding", "label_fa": f.label_fa, "quote": f.quote, "span": [start, end]}
    for record in session.records:
        question = kb.question(record.question_id)
        labels = {}
        for part in question.parts:
            labels[part.id] = [
                "پاسخ متناقض" if o == "conflicting" else part.option(o).label_fa for o in record.answer[part.id]
            ]
        obs[f"A:{record.question_id}"] = {
            "type": "answer",
            "question_fa": question.text_fa,
            "answer": {k: list(v) for k, v in record.answer.items()},
            "answer_labels_fa": labels,
            "source": record.source,
            "raw_text": record.raw_text,
            "interpretation_method": (record.interpretation or {}).get("method"),
            "interpretation_proposal": record.interpretation,
            "proposal_span_basis": "normalized_text; not raw offsets; user-confirmed options authoritative",
        }
    if session.labs is not None:
        obs["L:panel"] = {"type": "labs", "values": session.labs.values(), "measurements": session.labs.measurements()}
    for i, observation in enumerate(session.context.observations, 1):
        obs[f"C:{i}"] = {
            "type": "clinical_observation",
            "text": observation.note,
            **observation.model_dump(mode="json"),
        }
    for episode in session.context.episodes:
        obs[f"E:{episode.episode_id}"] = {"type": "episode", **episode.model_dump(mode="json")}
    return obs


def _differential(kb: KnowledgeBase, session: Session, outcome: rules_eval.Outcome, tracer: _Tracer) -> list[dict]:
    rows = []
    links = {
        "seizure": ("P2-NEURO",),
        "sleep_breathing": ("P2-SLEEP", "P2-SLEEP-PSG"),
        "arrhythmia": ("P2-CARDIO-URGENT", "P2-INPATIENT-ECG", "P2-AMBULATORY-ECG"),
        "reflex_orthostatic": ("P2-ORTHOSTATIC",),
        "npa": ("P2-PANIC",),
        "hypoglycemia": ("P1-GLUCOSE",),
        "substance": ("P2-ALCOHOL-WITHDRAWAL", "P2-SUBSTANCE"),
        "nightmare_ptsd": ("P2-NIGHTMARE",),
        "thyrotoxicosis": ("P2-THYROID",),
        "vestibular": ("P2-BPPV",),
    }
    order = bayes.ranked(session.posterior)
    priority = {hid: i for i, hid in enumerate(("arrhythmia", "seizure", "sleep_breathing"))}
    order.sort(
        key=lambda row: priority.get(row[0], 3) if outcome.active_plan.intersection(links.get(row[0], ())) else 3
    )
    for rank, (hid, p) in enumerate(order, start=1):
        h = kb.hypothesis(hid)
        movement = []
        for record in session.records:
            before, after = record.posterior_before[hid], record.posterior_after[hid]
            ratio = after / before if before else 1.0
            if abs(ratio - 1) >= 0.1:
                movement.append(
                    {
                        "observation": f"A:{record.question_id}",
                        "direction": "up" if ratio > 1 else "down",
                        "ratio": round(ratio, 2),
                    }
                )
        evidence = list(h.evidence)
        active = [rule for rule in kb.rules.plan if rule.id in links.get(hid, ()) and rule.id in outcome.active_plan]
        support = [token for rule in active for token in F.supporting(rule.when, outcome.facts)]
        support_observations = tracer.observations(support) if support else []
        evidence.extend(ref for rule in active for ref in rule.evidence)
        for record in session.records:
            if any(m["observation"] == f"A:{record.question_id}" for m in movement):
                evidence.extend(kb.question(record.question_id).evidence)
        t = bayes.tier(p)
        rows.append(
            _claim(
                f"DX-{hid}",
                "differential",
                h.name_fa,
                h.basis_fa,
                evidence,
                HYPOTHESIS_FINDINGS[hid] + [m["observation"] for m in movement] + support_observations,
                rule_id=f"bayes-rank:{kb.version}",
                status="listed"
                if (active or t != "unlikely" or hid in ALWAYS_LISTED or h.group == "must_not_miss")
                else "considered_less_likely",
                extra={
                    "hypothesis": hid,
                    "rank": rank,
                    "tier": t,
                    "tier_fa": bayes.TIER_FA[t],
                    "group": h.group,
                    "compatibility": "supporting_clues" if active else "unresolved",
                    "urgency": "safety_priority" if h.group == "must_not_miss" else "depends_on_findings",
                    "evidence_confidence": "unvalidated",
                    "supporting_findings": support_observations,
                    "opposing_findings": [],
                    "unresolved_findings": ["etiology_not_confirmed"],
                    "triggered_actions": [rule.id for rule in active],
                    "movement": movement,
                    "name_en": h.name_en,
                },
            )
        )
    return rows


def differential_preview(session: Session) -> list[dict]:
    outcome = session.evaluate()
    return _differential(session.kb, session, outcome, _Tracer(outcome.facts, set(session.answers)))


def _diagnostic_statements(kb: KnowledgeBase, session: Session, facts: F.FactSet, diff: list[dict]) -> list[dict]:
    answers = session.answers
    has = facts.__contains__
    episode = facts.clinical["episodes"][0]
    criteria = episode["criteria"]
    attack_text, attack_status = {
        CriteriaState.MET: (
            f"در حملهٔ بررسی‌شده، الگوی شروع و {fa(episode['symptoms_present'])} نشانهٔ هم‌زمان با معیارهای علامتی حملهٔ پانیک سازگار است. علت باید جداگانه ارزیابی شود.",
            "criteria_pattern_met",
        ),
        CriteriaState.NOT_MET: (
            "یافته‌های ثبت‌شده دست‌کم یکی از معیارهای علامتی حملهٔ بررسی‌شده را رد می‌کنند.",
            "criteria_not_met",
        ),
        CriteriaState.CONFLICTING: ("یافته‌های متناقض دربارهٔ حمله ثبت شده‌اند و نیاز به روشن‌سازی دارند.", "conflicting"),
        CriteriaState.INDETERMINATE: (
            f"{fa(episode['symptoms_present'])} نشانه از ۱۳ ثبت شده است. برای احراز معیارهای علامتی حملهٔ پانیک، اطلاعات تکمیلی دربارهٔ همین رویداد لازم است.",
            "insufficient_information",
        ),
    }[criteria]
    index_observations = ["H1.near_loc", "H1.dread", "H1.from_sleep"]
    if "panic_features" in answers:
        index_observations.append("A:panic_features")
    if any(e.episode_id == "index" for e in session.context.episodes):
        index_observations.append("E:index")

    disorder = facts.clinical["disorder"]
    disorder_text = {
        CriteriaState.MET: "بر اساس ارزیابی‌های ثبت‌شده، معیارهای A تا D اختلال پانیک برقرارند.",
        CriteriaState.NOT_MET: "یافته‌های ثبت‌شده دست‌کم یکی از معیارهای A تا D اختلال پانیک را رد می‌کنند.",
        CriteriaState.CONFLICTING: "شواهد متناقض دربارهٔ معیارهای اختلال پانیک نیازمند بازبینی هستند.",
        CriteriaState.INDETERMINATE: "اطلاعات فعلی برای احراز اختلال پانیک کافی نیست. وجود حملات غیرمنتظرهٔ مکرر، مدت نگرانی یا تغییر رفتار و علت‌های جایگزین جداگانه بررسی می‌شوند.",
    }[disorder]
    disorder_observations = [
        "H1.frequency",
        *index_observations,
        *(f"A:{qid}" for qid in ("pattern_history", "awakening") if qid in answers),
        *(
            oid
            for finding in (
                "recurrent_unexpected_panic",
                "worry_or_behavior_month",
                "medical_substance_excluded",
                "other_psychiatric_excluded",
            )
            for oid in session.context.sources(finding)
        ),
        *(f"E:{e.episode_id}" for e in session.context.episodes),
    ]
    out = [
        _claim(
            "DXS-PANIC-ATTACK",
            "diagnostic_statement",
            attack_text,
            "ارزیابی موج ترس یا ناراحتی شدید، شروع ناگهانی، اوج ظرف چند دقیقه و چهار علامت هم‌زمان در یک رویداد.",
            ["DSM5TR-PANIC.s1", "AAFP-2022-ANXIETY.s1"],
            index_observations,
            rule_id="dsm5tr-panic-attack-specifier",
            status=attack_status,
            title="حملهٔ پانیک",
            extra={"criteria_state": criteria, "episode_id": "index"},
        ),
        _claim(
            "DXS-PANIC-DISORDER",
            "diagnostic_statement",
            disorder_text,
            "A: حملات مکرر و غیرمنتظره. B: نگرانی یا تغییر رفتار دست‌کم یک ماه. C: ارزیابی علل جسمانی و مواد. D: بررسی توضیح روان‌پزشکی جایگزین.",
            ["DSM5TR-PANIC.s2", "MERCK-PANIC.s1"],
            disorder_observations,
            rule_id="dsm5tr-panic-disorder",
            status="established" if disorder == CriteriaState.MET else "not_established",
            title="اختلال پانیک",
            extra={"criteria_state": disorder, "criteria_details": facts.clinical["disorder_criteria"]},
        ),
    ]
    listed = [d for d in diff if d["status"] == "listed"]
    top = listed[0]
    must = [d for d in diff if d["group"] == "must_not_miss" and d is not top]
    others = [d for d in listed[1:] if d not in must and d["tier"] != "unlikely"][:4]
    if has("awareness.state=ongoing_confusion"):
        parts = ["گیجی هنوز ادامه دارد. تعیین علت به ارزیابی فوری حضوری نیاز دارد."]
    elif has("awareness.state=delayed_recovery"):
        parts = [
            "گیجی پس از پایان حمله ادامه داشته و سپس برطرف شده است. شرح حال شاهد و بررسی علل عصبی و قلبی اهمیت دارند."
        ]
    elif has("sleep_breathing_clue"):
        parts = ["سرنخ تنفسی ثبت‌شده، ارزیابی اختلال تنفس در خواب را ایجاب می‌کند. علت رویداد هنوز نیاز به بررسی دارد."]
    elif has("seizure_feature_present"):
        parts = ["شرح رویداد به بررسی علت عصبی و مقایسه با علت‌های قلبی یا خواب نیاز دارد."]
    elif disorder == CriteriaState.MET:
        parts = ["معیارهای اختلال پانیک در داده‌های تأییدشده برقرارند. یافته‌های جسمانی مرتبط مستقلاً بررسی می‌شوند."]
    else:
        parts = ["علت حملات شبانه هنوز نامشخص است؛ پانیک، علت جسمانی یا علل هم‌زمان در افتراق باقی می‌مانند."]
    patient_summary = parts[0]
    if must:
        parts.append("باید رد شود: " + "؛ ".join(d["text"] for d in must) + ".")
    if others:
        parts.append("سایر افتراق‌ها: " + "؛ ".join(f"{d['text']} ({d['tier_fa']})" for d in others) + ".")
    lowered = []
    for d in diff:
        downs = [m for m in d["movement"] if m["direction"] == "down"]
        if d["status"] == "considered_less_likely" and downs:
            strongest = min(downs, key=lambda m: m["ratio"])
            question = kb.question(strongest["observation"][2:])
            lowered.append(f"{d['text'].split(' (')[0]} (با پاسخ «{question.short_fa}»)")
    if lowered:
        parts.append("بررسی و کم‌احتمال شد: " + "؛ ".join(lowered[:5]) + ".")
    strong = [d["hypothesis"] for d in listed if d["tier"] in ("moderate", "high")]
    if "npa" in strong and len(strong) > 1:
        parts.append("این علل می‌توانند هم‌زمان با پانیک وجود داشته باشند (مثلاً پانیک همراه آپنه‌ی خواب).")
    out.insert(
        0,
        _claim(
            "DXS-IMPRESSION",
            "diagnostic_statement",
            " ".join(parts),
            "جمع‌بندی رتبه‌بندی افتراق؛ علل خطرناک تا رد با ECG و ارزیابی بالینی در فهرست می‌مانند.",
            list(
                dict.fromkeys(
                    [
                        *top["evidence"],
                        *(ref for d in must + others for ref in d["evidence"]),
                        *(["AASM-2017-OSA.s1"] if has("sleep_breathing_clue") else []),
                        "NHS-CONFUSION.s1",
                        "NICE-CG109.s8",
                        "AAFP-2022-ANXIETY.s2",
                        "MERCK-PANIC.s1",
                    ]
                )
            ),
            [
                "H1",
                *disorder_observations,
                *(f"A:{q}" for q in answers),
                *(f"C:{i}" for i, _ in enumerate(session.context.observations, 1)),
                *(["L:panel"] if session.labs is not None else []),
            ],
            rule_id="impression-from-ranking",
            status="working_impression" if disorder == CriteriaState.MET else "undetermined",
            title="جمع‌بندی تشخیصی",
            extra={"patient_summary_fa": patient_summary},
        ),
    )
    return out


def _refuted(rule, answered: set[str], answers: dict) -> bool:
    """True if the questions that decide this branch were answered informatively.

    Such a branch was ruled out by the patient's own answers and is not shown.
    Branches that also depend on future findings (ECG, examination) are kept.
    """
    if rule.id in BRANCHES_PENDING_EXAMINATION:
        return False
    deciding = set()
    for token in (*rule.when.all, *rule.when.any):
        qid = DERIVED_QUESTIONS.get(token) or (token.split(".", 1)[0] if "." in token else None)
        if qid is None:
            return False
        deciding.add(qid)
    for qid in deciding:
        if qid not in answered:
            return False
        if any(set(v) & UNINFORMATIVE for v in answers[qid].values()):
            return False
        if qid in {"background", "cardiac_risk", "seizure_signs", "panic_features"} and any(
            key in {"conditions", "risk", "signs", "symptoms"} and tuple(v) != ("none",)
            for key, v in answers[qid].items()
        ):
            return False
    return bool(deciding)


def _rule_claims(kb: KnowledgeBase, outcome: rules_eval.Outcome, tracer: _Tracer, answers: dict) -> dict[str, list]:
    facts = outcome.facts
    d = outcome.disposition
    disposition = _claim(
        d.id,
        "disposition",
        d.label_fa,
        d.rationale_fa,
        d.evidence,
        tracer.observations(F.supporting(d.when, facts)) if d.when != Condition() else ["H1.frequency", "H1.near_loc"],
        rule_id=d.id,
        status=d.level,
        title="سطح فوریت",
        extra={
            "conditions_met": F.supporting(d.when, facts),
            "urgency": d.urgency,
            "max_hours": d.max_hours,
            "local_policy": d.local_policy,
            "matched_reasons": [
                {
                    "rule_id": r.id,
                    "label_fa": r.label_fa,
                    "urgency": r.urgency,
                    "max_hours": r.max_hours,
                    "local_policy": r.local_policy,
                    "evidence": list(r.evidence),
                    "observations": tracer.observations(F.supporting(r.when, facts)),
                }
                for r in outcome.matched_dispositions
                if r.when != Condition()
            ],
        },
    )
    plan = []
    for rule in kb.rules.plan:
        active = rule.id in outcome.active_plan
        if rule.id == "P2-PANIC-MEDICATION" and "panic_disorder_established" not in facts:
            continue
        if outcome.disposition.level == "emergency" and rule.id in {
            "P2-AMBULATORY-ECG",
            "P2-PANIC-CBT",
            "P2-PANIC-MEDICATION",
            "P3-FOLLOWUP",
        }:
            continue
        completed = rule.id == "P1-ECG" and any(t in facts for t in ("context.ecg_normal", "context.ecg_abnormal"))
        contraindicated = rule.id == "P2-PANIC-MEDICATION" and "context.ssri_contraindicated" in facts
        rhythm_clues = [
            token
            for token in (
                "tloc_reported",
                "palpitation_first",
                "cardiac_risk.risk=structural",
                "cardiac_risk.risk=family_scd",
                "safety.ecg_abnormal",
            )
            if token in facts
        ]
        pending = not active and (
            rule.id == "P2-PANIC-MEDICATION" or (rule.id == "P2-AMBULATORY-ECG" and bool(rhythm_clues))
        )
        if not active and (not rule.branch_fa or _refuted(rule, tracer.answered, answers)):
            continue
        met = F.supporting(rule.when, facts)
        if completed:
            met = [t for t in ("context.ecg_normal", "context.ecg_abnormal") if t in facts]
        support = (
            met
            if active
            else (
                ["context.ssri_contraindicated"]
                if contraindicated
                else rhythm_clues
                if pending and rule.id == "P2-AMBULATORY-ECG"
                else ["panic_disorder_established"]
                if pending and rule.id == "P2-PANIC-MEDICATION"
                else []
            )
        )
        plan.append(
            _claim(
                rule.id,
                "action",
                "نتیجهٔ ECG در پرونده ثبت شده است. تفسیر و نیاز به بررسی مجدد با پزشک است."
                if completed
                else "پزشک منع مصرف SSRI را ثبت کرده است. گزینه‌های درمانی با تیم درمان مرور شوند."
                if contraindicated
                else rule.text_fa
                if active
                else rule.branch_fa,
                rule.rationale_fa if active else BRANCH_RATIONALE,
                rule.evidence,
                tracer.observations(support)
                if support
                else ["H1.near_loc", "H1.confusion"]
                if rule.id in {"P1-ECG", "P1-ASSESS"}
                else ["H1"],
                rule_id=rule.id,
                status="completed" if completed else "recommended" if active else "conditional_branch",
                title=rule.title_fa,
                extra={
                    "step": rule.step,
                    "conditions_met": met,
                    "action_status": "completed"
                    if completed
                    else "contraindicated"
                    if contraindicated
                    else "required_now"
                    if active
                    else "pending_assessment"
                    if pending
                    else "conditional",
                    "indication_clues": rhythm_clues if rule.id == "P2-AMBULATORY-ECG" else [],
                    "prerequisites": list(rule.prerequisites),
                    "deadline_hours": rule.deadline_hours if active else None,
                },
            )
        )
    advice = [
        _claim(
            r.id,
            "patient_advice",
            r.text_fa,
            "",
            r.evidence,
            tracer.observations(F.supporting(r.when, facts)) if r.when != Condition() else ["H1"],
            rule_id=r.id,
            status="recommended",
        )
        for r in kb.rules.advice
        if F.holds(r.when, facts)
    ]
    avoid = [
        _claim(
            r.id,
            "not_recommended",
            r.text_fa,
            r.rationale_fa,
            r.evidence,
            ["H1"],
            rule_id=r.id,
            status="not_recommended_now",
        )
        for r in kb.rules.avoid
        if F.holds(r.when, facts)
        and not (r.unless != Condition() and F.holds(r.unless, facts))
        and not (r.id == "X-ADMIT" and outcome.disposition.level == "emergency")
    ]
    return {"disposition": [disposition], "plan": plan, "advice": advice, "avoid": avoid}


def _lab_claims(session: Session) -> list[dict]:
    if session.labs is None:
        return []
    findings = session.labs.findings()
    reportable = {
        "anemia",
        "iron_deficiency",
        "potassium_abnormal",
        "potassium_critical",
        "sodium_abnormal",
        "sodium_critical",
    }
    findings = [f for f in findings if f.id in reportable]
    if not findings:
        return [
            _claim(
                "LAB-NORMAL",
                "lab_finding",
                "در غربال محدود هموگلوبین، آهن، سدیم و پتاسیم، هشدار قابل گزارش ثبت نشد. پنل ممکن است ناقص یا خالی باشد. سایر مقادیر باید با محدوده و هشدار خود آزمایشگاه بررسی شوند.",
                "آزمایش طبیعی علل اصلی افتراق (پانیک، آریتمی، آپنه، تشنج) را تفکیک نمی‌کند.",
                ["AAFP-2023-SYNCOPE.s2"],
                ["L:panel"],
                rule_id="lab-thresholds",
                status="observed",
            )
        ]
    return [
        _claim(
            f"LAB-{f.id}",
            "lab_finding",
            f"{f.label_fa} ({f.basis})",
            "آستانه‌ی عمومی بزرگسالان؛ با محدوده‌ی آزمایشگاه محلی تطبیق داده شود.",
            (
                ["AAFP-2023-K.s1", "UKKA-2026-K.s1"]
                if f.id.startswith("potassium")
                else ["NHS-NA.s1", "YUN-HYPERNA-2023.s1"]
                if f.id.startswith("sodium")
                else ["WHO-HB-2024.s1"]
                if f.id == "anemia"
                else ["BSG-IRON-2021.s1"]
                if f.id == "iron_deficiency"
                else ["AAFP-2023-SYNCOPE.s2"]
            ),
            ["L:panel"],
            rule_id="lab-thresholds",
            status="observed",
        )
        for f in findings
    ]


def _evidence_section(kb: KnowledgeBase, cited: set[str]) -> dict:
    out: dict[str, Any] = {}
    for ref in sorted(cited):
        source, statement = kb.statement(ref)
        entry = out.setdefault(
            source.id,
            {
                "title": source.title,
                "publisher": source.publisher,
                "year": source.year,
                "kind": source.kind,
                "url": source.url,
                "pmid": source.pmid,
                "doi": source.doi,
                "statements": {},
            },
        )
        entry["statements"][statement.id] = {
            "ref": ref,
            "locator": statement.locator,
            "text": statement.text,
            "verification": statement.verification,
        }
    return out


def _verify(report: dict, kb: KnowledgeBase) -> None:
    refs = kb.statement_refs()
    rule_ids = {
        rule.id for group in (kb.rules.disposition, kb.rules.plan, kb.rules.advice, kb.rules.avoid) for rule in group
    }
    rule_ids.update(
        {
            "dsm5tr-panic-attack-specifier",
            "dsm5tr-panic-disorder",
            "impression-from-ranking",
            "lab-thresholds",
            f"bayes-rank:{kb.version}",
        }
    )
    for claim in report["claims"]:
        if claim["rule_id"] not in rule_ids or not claim["observations"]:
            raise ReportError(f"{claim['id']} has an unknown rule ID or lacks observations")
        if not claim["evidence"]:
            raise ReportError(f"{claim['id']} has no evidence")
        missing = set(claim["evidence"]) - refs
        if missing:
            raise ReportError(f"{claim['id']} cites unknown evidence {missing}")
        unresolved = set(claim["observations"]) - report["observations"].keys()
        if unresolved:
            raise ReportError(f"{claim['id']} cites unknown observations {unresolved}")
        if "evidence" in report:
            for ref in claim["evidence"]:
                sid, _, statement_id = ref.rpartition(".")
                source, statement = kb.statement(ref)
                exported = report["evidence"].get(sid, {})
                item = exported.get("statements", {}).get(statement_id, {})
                if (
                    exported.get("url") != source.url
                    or item.get("ref") != ref
                    or item.get("locator") != statement.locator
                    or item.get("text") != statement.text
                ):
                    raise ReportError(f"{claim['id']} has incomplete or mismatched exported evidence for {ref}")


def technical_audit(report: dict, kb: KnowledgeBase) -> None:
    if report["knowledge_base"] != kb.version:
        raise ReportError("Knowledge-base version differs from the report")
    if checksum(report) != report.get("integrity", {}).get("sha256"):
        raise ReportError("Report checksum does not match")
    _verify(report, kb)
    claims = {claim["id"] for claim in report["claims"]}
    if len(claims) != len(report["claims"]):
        raise ReportError("Duplicate claim ID")
    observations = report["observations"]
    for claim in report["claims"]:
        for row in claim.get("matched_reasons", []):
            if not set(row["observations"]) <= observations.keys() or not set(row["evidence"]) <= kb.statement_refs():
                raise ReportError(f"Unresolved reason for {claim['id']}")


def _clinical_fingerprint(report: dict) -> str:
    claims = [{key: value for key, value in claim.items() if key != "review"} for claim in report["claims"]]
    content = {
        key: report[key]
        for key in ("knowledge_base", "observations", "urgency", "clinical_assessment", "derived_facts")
    }
    content["claims"] = claims
    content["safety_trace"] = [
        {key: event[key] for key in ("rule", "urgency", "conditions_met", "matched_rules")}
        for event in report["trace"]
        if event["event"] == "safety_check"
    ]
    return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def checksum(report: dict) -> str:
    body = {k: v for k, v in report.items() if k != "integrity"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def build_report(
    session: Session,
    *,
    model: dict | None = None,
    critic: Callable[[dict], dict] | None = None,
    provider=None,
    now: datetime | None = None,
) -> dict:
    if not session.finished:
        raise ReportError("The interview is not finished")
    kb = session.kb
    outcome = session.evaluate()
    tracer = _Tracer(outcome.facts, set(session.answers))
    diff = _differential(kb, session, outcome, tracer)
    sections = _rule_claims(kb, outcome, tracer, session.answers)
    claims = [
        *_diagnostic_statements(kb, session, outcome.facts, diff),
        *diff,
        *sections["disposition"],
        *sections["plan"],
        *sections["advice"],
        *sections["avoid"],
        *_lab_claims(session),
    ]
    report: dict[str, Any] = {
        "protocol": f"{PROTOCOL}-focused" if session.planning_mode == "focused" else PROTOCOL,
        "software_version": __version__,
        "knowledge_base": kb.version,
        "generated_at": (now or datetime.now(UTC)).isoformat(timespec="seconds"),
        "research_only": True,
        "clinical_state_version": 1,
        "clinical_assessment": outcome.facts.clinical,
        "clinical_findings": outcome.facts.findings,
        "diagnostic_resolution": "established_panic_disorder"
        if outcome.facts.clinical["disorder"] == CriteriaState.MET
        else "undetermined",
        "model": model or {"provider": "offline", "model": None},
        "case": {
            "vignette": VIGNETTE,
            "history_fa": HISTORY_FA,
            "history_observations": [f.id for f in FINDINGS],
            "findings": [f.id for f in FINDINGS],
        },
        "strategy": session.gate,
        "planning_mode": session.planning_mode,
        "question_count": session.question_count,
        "questions": [r.question_id for r in session.records],
        "lab_panel_requested": session.strategy == "lab" and session.labs is not None,
        "question_limit": session.limit,
        "observations": _observations(kb, session),
        "session_inputs": {
            "context": session.context.model_dump(mode="json"),
            "labs": session.labs.values()
            | {"observations": [row.model_dump(mode="json") for row in session.labs.observations]}
            if session.labs
            else None,
        },
        "disposition": sections["disposition"][0]["status"],
        "urgency": outcome.disposition.urgency,
        "claims": claims,
        "derived_facts": {k: v for k, v in outcome.facts.derivations.items()},
        "limitations_fa": LIMITATIONS_FA,
        "trace": deepcopy(session.trace),
        "ranking_sensitivity": bayes.sensitivity(session),
        "finding_status": finding_status(session),
        "lab_screening_unvalidated": [f.__dict__ for f in session.labs.findings()] if session.labs else [],
        "question_budget_semantics": (
            "one question per independently answered part"
            if session.planning_mode in {"focused", "fixed"}
            else "historical benchmark: one card, possibly multiple questions"
        ),
        "review": {"status": "not_run", "flags": []},
    }
    _verify(report, kb)
    # Model audit is advisory. Every generated claim remains pending a human
    # support/clinical check and the report never claims automatic validation.
    report["evidence_review_queue"] = [
        {
            "claim_id": c["id"],
            "rule_id": c["rule_id"],
            "evidence": c["evidence"],
            "semantic_support": "pending",
            "clinical_appropriateness": "pending",
        }
        for c in claims
    ]
    cited = {ref for c in claims for ref in c["evidence"]}
    for event in session.trace:
        cited.update(event.get("evidence", []))
        for row in event.get("matched_rules", []):
            cited.update(row["evidence"])
    report["evidence"] = _evidence_section(kb, cited)
    for claim in claims:
        claim["rule_version"] = kb.version
        claim["evidence_cards"] = [
            {
                "ref": ref,
                "source_type": source.kind,
                "source_url": source.url,
                "source_locator": statement.locator,
                "target_population": statement.target_population,
                "applicability": "indirect"
                if claim["id"] == "P1-ECG" and ref == "NICE-CG109.s2" and "tloc_reported" not in outcome.facts
                else "pending_review",
                "recommendation_strength": statement.recommendation_strength,
                "evidence_certainty": statement.evidence_certainty,
                "clinical_review_status": "pending",
                "reviewed_by": None,
                "review_date": None,
                "local_policy": claim.get("local_policy", False),
            }
            for ref in claim["evidence"]
            for source, statement in (kb.statement(ref),)
        ]
        if claim["kind"] == "not_recommended":
            claim["action_status"] = "not_routinely_indicated"
    if critic is not None:
        try:
            report["review"] = isolated_review(critic, report)
            if not isinstance(report["review"], dict):
                raise TypeError("Invalid review")
        except Exception as exc:
            report["review"] = {"status": "failed_requires_human_review", "error": type(exc).__name__, "flags": []}
        for flag in report["review"].get("flags", []):
            for claim in claims:
                if claim["id"] == flag["claim_id"]:
                    claim["review"]["model_flags"].append(flag)
    report["semantic_review"] = validate_assessments(report, [])
    report["semantic_review"]["status"] = "not_run"
    verifier = getattr(critic, "verify_evidence", None)
    if callable(verifier) and report["review"]["status"] != "failed_requires_human_review":
        try:
            result = verifier(deepcopy(report))
            report["semantic_review"] = validate_assessments(report, result["assessments"])
        except Exception:
            report["semantic_review"]["status"] = "failed_requires_human_review"
    report["revision"] = revise_presentation(report)
    runtime = provider or getattr(critic, "provider", None)
    calls = [
        {
            "role": call.role,
            "validated_reply": call.ok,
            "model_id": call.model_id,
            "schema_version": call.schema_version,
            "output_mode": call.output_mode,
            "provider_schema_enforced": call.output_mode in {"strict_tool", "json_schema"},
            "attempts": call.attempts,
            "network_attempts": call.network_attempts,
            "retries": call.retries,
            "latency_ms": call.latency_ms,
            "error": call.error,
            "usage": call.usage,
        }
        for call in getattr(runtime, "log", ())
    ]
    report["model_execution"] = {
        "calls": calls,
        "status": (
            "validated_reply_received"
            if any(call["validated_reply"] and call["provider_schema_enforced"] for call in calls)
            else "validated_without_provider_schema"
            if any(call["validated_reply"] for call in calls)
            else "no_validated_reply"
            if calls
            else "not_run"
        ),
    }
    _verify(report, kb)
    report["clinical_release"] = {"status": "pending_independent_review", "approved": False}
    report["clinical_fingerprint"] = _clinical_fingerprint(report)
    report["integrity"] = {
        "sha256": None,
        "references_verified": True,
        "semantic_support_verified": False,
        "clinical_validation": False,
    }
    report["integrity"]["sha256"] = checksum(report)
    return report


def replay_report(report: dict, kb: KnowledgeBase) -> dict:
    """Re-run recorded choices and facts without contacting a model."""
    from ..engine.clinical import ClinicalContext

    technical_audit(report, kb)
    events = report["trace"]
    additions = [event for event in events if event["event"] == "clinical_observation_recorded"]
    inputs = report["session_inputs"]
    context = ClinicalContext.model_validate(inputs["context"])
    initial_count = len(context.observations) - len(additions)
    session = Session(
        kb=kb,
        strategy=report["strategy"]["applied"],
        planning_mode=report["planning_mode"],
        context=ClinicalContext(observations=context.observations[:initial_count], episodes=context.episodes),
    )

    class RecordedChoice:
        name = "recorded_choice"

        def __init__(self, question_id: str):
            self.question_id = question_id

        def choose(self, _session, _candidates):
            return self.question_id, "recorded"

    for event in events:
        if event["event"] == "question_selected":
            expected = event["question_id"]
            if session.next_question(RecordedChoice(expected)) != expected:
                raise ReportError(f"Recorded question is no longer legal: {expected}")
        elif event["event"] == "answer_recorded":
            session.submit(
                event["question_id"],
                event["answer"],
                raw_text=event["raw_text"],
                interpretation=event["interpretation"],
            )
        elif event["event"] == "clinical_observation_recorded":
            position = int(event["observation_id"].removeprefix("C:")) - 1
            session.record_existing_observation(context.observations[position])
        elif event["event"] == "labs_recorded":
            session.submit_labs(LabResults(**inputs["labs"]))
    if not session.finished:
        session.next_question()
    reproduced = build_report(session, now=datetime.fromisoformat(report["generated_at"]))
    if reproduced["clinical_fingerprint"] != report["clinical_fingerprint"]:
        raise ReportError("Reproduced clinical result or safety trace differs")
    return reproduced


def finding_status(session: Session) -> dict:
    out = {}
    for q in session.kb.questions:
        for part in q.parts:
            if part.kind == "single":
                continue
            selected = session.answers.get(q.id, {}).get(part.id, ())
            for item in part.items:
                out[f"{q.id}.{part.id}={item}"] = (
                    "not_asked"
                    if not selected
                    else "conflicting"
                    if "conflicting" in selected
                    else "present"
                    if item in selected
                    else "absent"
                    if part.none_option in selected
                    else "unknown"
                )
    return out
