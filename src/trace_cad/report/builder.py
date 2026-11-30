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
from ..engine.facts import panic_symptom_count
from ..engine.kb import Condition, KnowledgeBase
from ..engine.session import Session
from .verification import isolated_review, revise_presentation, validate_assessments

PROTOCOL = "trace-cad-nocturnal-v7"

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
UNINFORMATIVE = {"unknown", "unsure"}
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
        if token.startswith("H1."):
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
            labels[part.id] = [part.option(o).label_fa for o in record.answer[part.id]]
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
        obs["L:panel"] = {"type": "labs", "values": session.labs.values()}
    return obs


def _differential(kb: KnowledgeBase, session: Session) -> list[dict]:
    rows = []
    for rank, (hid, p) in enumerate(bayes.ranked(session.posterior), start=1):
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
                HYPOTHESIS_FINDINGS[hid]
                + [m["observation"] for m in movement]
                + (["L:panel"] if session.labs is not None else []),
                rule_id=f"bayes-rank:{kb.version}",
                status="listed"
                if (t != "unlikely" or hid in ALWAYS_LISTED or h.group == "must_not_miss")
                else "considered_less_likely",
                extra={
                    "hypothesis": hid,
                    "rank": rank,
                    "tier": t,
                    "tier_fa": bayes.TIER_FA[t],
                    "group": h.group,
                    "score": round(p, 4),
                    "movement": movement,
                    "name_en": h.name_en,
                },
            )
        )
    return rows


def _diagnostic_statements(kb: KnowledgeBase, session: Session, facts: F.FactSet, diff: list[dict]) -> list[dict]:
    answers = session.answers
    has = facts.__contains__
    out = []
    count = panic_symptom_count(answers)
    asked_panic = "panic_features" in answers
    obs_panic = ["H1.near_loc", "H1.dread", "H1.from_sleep"] + (["A:panic_features"] if asked_panic else [])
    if has("panic_attack_criteria_met"):
        text = (
            f"الگوی حمله با معیارهای علامتی حمله‌ی پانیک سازگار است (شروع ناگهانی با اوج "
            f"در چند دقیقه و {fa(count)} علامت گزارش‌شده از ۱۳). تأیید نهایی مشروط به رد علت طبی/دارویی است."
        )
        status = "criteria_pattern_met"
    elif has("panic_attack_criteria_not_met"):
        text = "با پاسخ‌های ثبت‌شده، شروع ناگهانی با اوج در چند دقیقه و دست‌کم چهار علامت هم‌زمان احراز نشد."
        status = "criteria_not_met"
    else:
        text = "معیارهای علامتی حمله‌ی پانیک به‌طور کامل بررسی نشد؛ احساس غش و ترس گزارش شده و شمار علائم هم‌زمان یا زمان رسیدن به اوج هنوز روشن نیست."
        status = "insufficient_information"
    out.append(
        _claim(
            "DXS-PANIC-ATTACK",
            "diagnostic_statement",
            text,
            "حمله‌ی پانیک (DSM-5-TR): موج ناگهانی ترس با اوج در چند دقیقه و دست‌کم ۴ علامت از ۱۳؛ علت طبی یا دارویی باید جداگانه بررسی شود.",
            ["DSM5TR-PANIC.s1", "AAFP-2022-ANXIETY.s1"],
            obs_panic,
            rule_id="dsm5tr-panic-attack-specifier",
            status=status,
            title="حمله‌ی پانیک",
        )
    )
    pattern = answers.get("pattern_history", {})
    long_worry = pattern.get("worry") == ("month_plus",)
    recurrent = pattern.get("prior_attacks", ("",))[0] in ("daytime_too", "night_before")
    if (
        has("panic_attack_criteria_met")
        and long_worry
        and recurrent
        and answers.get("awakening", {}).get("trigger") == ("sudden",)
    ):
        text = (
            "اختلال پانیک محتمل است (حملات مکرر و بیش از یک ماه نگرانی/تغییر رفتار)؛ "
            "تأیید پس از ارزیابی طبی و بررسی کامل معیارهای DSM-5-TR."
        )
        status = "probable_pending_exclusion"
    else:
        reason = (
            "معیارهای حملات غیرمنتظره و نگرانی یا تغییر رفتار یک‌ماهه به‌طور کامل احراز نشده‌اند"
            if "pattern_history" in answers
            else "فقط حملات یک هفته‌ی اخیر گزارش شده و معیار یک ماه نگرانی/تغییر رفتار بررسی نشده است"
        )
        text = f"اختلال پانیک فعلاً قابل تشخیص نیست: {reason}. «حمله‌ی پانیک» معادل «اختلال پانیک» نیست."
        status = "not_established"
    out.append(
        _claim(
            "DXS-PANIC-DISORDER",
            "diagnostic_statement",
            text,
            "اختلال پانیک: حملات مکرر غیرمنتظره + دست‌کم یک ماه نگرانی پایدار یا تغییر رفتار ناسازگار، پس از رد علل دیگر.",
            ["DSM5TR-PANIC.s2"],
            [
                "H1.frequency",
                *(f"A:{qid}" for qid in ("pattern_history", "panic_features", "awakening") if qid in answers),
            ],
            rule_id="dsm5tr-panic-disorder",
            status=status,
            title="اختلال پانیک",
        )
    )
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
    elif all(option in UNINFORMATIVE for answer in answers.values() for values in answer.values() for option in values):
        parts = ["علت حملات نامشخص است. احساس غش و گیجی نیاز به ارزیابی دارند."]
    elif has("awakening.trigger=choking"):
        parts = [
            "بیداری با خفگی یا گزارش وقفهٔ تنفسی، ارزیابی اختلال تنفس در خواب را ایجاب می‌کند. برای تعیین علت رویداد به ارزیابی بالینی نیاز است."
        ]
    elif top["hypothesis"] == "npa" and not has("panic_attack_criteria_met"):
        parts = ["علت حملات هنوز روشن نیست. پانیک شبانه یکی از احتمالات است."]
    elif top["group"] == "must_not_miss":
        parts = [f"اولویت بررسی از نظر ایمنی: {top['text']}. شرح حال فعلی برای تأیید این علت کافی نیست."]
    else:
        parts = [f"تشخیص کاری: {top['text']} (رتبه‌بندی تخمینی {top['tier_fa']})."]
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
                        *(["AASM-2017-OSA.s1"] if has("awakening.trigger=choking") else []),
                        "NHS-CONFUSION.s1",
                        "NICE-CG109.s8",
                        "AAFP-2022-ANXIETY.s2",
                        "MERCK-PANIC.s1",
                    ]
                )
            ),
            ["H1", *(f"A:{q}" for q in answers), *(["L:panel"] if session.labs is not None else [])],
            rule_id="impression-from-ranking",
            status="working_impression",
            title="جمع‌بندی تشخیصی",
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
        extra={"conditions_met": F.supporting(d.when, facts)},
    )
    plan = []
    for rule in kb.rules.plan:
        active = rule.id in outcome.active_plan
        if not active and (not rule.branch_fa or _refuted(rule, tracer.answered, answers)):
            continue
        met = F.supporting(rule.when, facts)
        plan.append(
            _claim(
                rule.id,
                "action",
                rule.text_fa if active else rule.branch_fa,
                rule.rationale_fa if active else BRANCH_RATIONALE,
                rule.evidence,
                tracer.observations(met) if active and met else ["H1"],
                rule_id=rule.id,
                status="recommended" if active else "conditional_branch",
                title=rule.title_fa,
                extra={"step": rule.step, "conditions_met": met},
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
        if not (r.unless != Condition() and F.holds(r.unless, facts))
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
    for claim in report["claims"]:
        if not claim["rule_id"] or not claim["observations"]:
            raise ReportError(f"{claim['id']} lacks a rule or observation")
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
    diff = _differential(kb, session)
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
        "disposition": sections["disposition"][0]["status"],
        "claims": claims,
        "derived_facts": {k: v for k, v in outcome.facts.derivations.items()},
        "limitations_fa": LIMITATIONS_FA,
        "trace": deepcopy(session.trace),
        "ranking_sensitivity": bayes.sensitivity(session),
        "finding_status": finding_status(session),
        "lab_screening_unvalidated": [f.__dict__ for f in session.labs.findings()] if session.labs else [],
        "question_budget_semantics": (
            "one question per independently answered part"
            if session.planning_mode == "focused"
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
    report["evidence"] = _evidence_section(kb, cited)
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
    calls = [{"role": call.role, "validated_reply": call.ok} for call in getattr(runtime, "log", ())]
    report["model_execution"] = {
        "calls": calls,
        "status": (
            "validated_reply_received"
            if any(call["validated_reply"] for call in calls)
            else "no_validated_reply"
            if calls
            else "not_run"
        ),
    }
    _verify(report, kb)
    report["integrity"] = {
        "sha256": None,
        "references_verified": True,
        "semantic_support_verified": False,
        "clinical_validation": False,
    }
    report["integrity"]["sha256"] = checksum(report)
    return report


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
                    else "present"
                    if item in selected
                    else "absent"
                    if part.none_option in selected
                    else "unknown"
                )
    return out
