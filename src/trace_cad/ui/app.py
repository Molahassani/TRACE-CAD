"""Streamlit workbench for the fixed nocturnal-episode vignette."""

from __future__ import annotations

import html
import json
from pathlib import Path
from tempfile import mkdtemp
from typing import Any

import streamlit as st

from ..agents.agents import Critic, Planner, interpret_with_model
from ..engine.answers import AnswerError, age_band, validate
from ..engine.case import FINDINGS, HISTORY_FA, VIGNETTE
from ..engine.clinical import ClinicalContext, ClinicalObservation
from ..engine.kb import Part, Question, default_kb
from ..engine.labs import UNITS, LabResults
from ..engine.policy import configured_budget_unit
from ..engine.session import Session
from ..llm import providers
from ..llm.base import LLMError
from ..report.brief import patient_handout
from ..report.builder import build_report, differential_preview
from ..report.render import (
    ACTION_FA,
    CRITERIA_FA,
    LEVEL_FA,
    STEP_FA,
    URGENCY_FA,
    compatibility_label,
    fa_digits,
    to_html,
    to_markdown,
)
from .style import CSS

MODELS = {
    "offline": "پیش‌نمایش آفلاین",
    "haiku": "Claude Haiku",
    "gemma": "Gemma",
}
GROUP_FA = {"must_not_miss": "نباید از دست برود", "primary": "اصلی", "secondary": "افتراقی", "conditional": "مشروط"}
e = html.escape


# ----------------------------------------------------------------- helpers
def state() -> dict:
    if "tc" not in st.session_state:
        st.session_state.tc = {"session": None, "report": None, "provider": None, "model": None, "error": None}
    return st.session_state.tc


def refs_html(kb, refs) -> str:
    links = []
    for ref in dict.fromkeys(refs):
        source, statement = kb.statement(ref)
        tip = e(f"{source.title} — {statement.locator}: {statement.text}")
        links.append(
            f'<a class="tc-ref" href="{e(source.url)}" target="_blank" rel="noopener noreferrer" title="{tip}">{e(ref)}</a>'
        )
    return '<div class="tc-refs">' + "".join(links) + "</div>"


def vignette_html() -> str:
    text = VIGNETTE
    spans = sorted((f.span, f) for f in FINDINGS)
    out, cursor = [], 0
    for (start, end), f in spans:
        out.append(e(text[cursor:start]))
        out.append(f'<mark title="{e(f.id + " · " + f.label_fa)}">{e(text[start:end])}</mark>')
        cursor = end
    out.append(e(text[cursor:]))
    return '<div class="tc-vignette" lang="en" dir="ltr">' + "".join(out) + "</div>"


def stepper(session: Session) -> None:
    count = budget_used(session)
    unit = "کارت" if session.budget_unit == "card" else "پاسخ"
    st.progress(count / session.limit, text=f"{unit} ثبت‌شده · {fa_digits(count)} از {fa_digits(session.limit)}")


def budget_used(session: Session) -> int:
    draft = st.session_state.get(f"draft:{session.pending}", {})
    return session.question_count + (len(draft) if session.budget_unit == "part" else 0)


def short_name(name: str) -> str:
    """Name without the parenthetical detail, for compact lists."""
    return name.split(" (")[0]


def mini_differential(session: Session, n: int = 5) -> None:
    rows = []
    for claim in differential_preview(session)[:n]:
        has_clue = claim["compatibility"] == "supporting_clues"
        label = compatibility_label(claim)
        marker = fa_digits(claim["rank"]) if has_clue else "·"
        rows.append(
            f'<div class="tc-dx"><div class="rank">{marker}</div>'
            f'<div class="name">{e(short_name(claim["text"]))}</div>'
            f'<span class="tc-tier {"high" if has_clue else ""}">{label}</span></div>'
        )
    st.markdown("".join(rows), unsafe_allow_html=True)
    st.caption("ترتیب بررسی بر پایهٔ اولویت ایمنی و سرنخ‌های ثبت‌شده است.")


# ------------------------------------------------------------------ sidebar
def sidebar() -> None:
    tc = state()
    with st.sidebar:
        st.markdown("<div class='tc-brand' dir='ltr'>TRACE<span>–</span>CAD</div>", unsafe_allow_html=True)
        st.subheader("تنظیمات ارزیابی")
        status = providers.status()
        labels = {name: status.get(name, {}).get("model", label) for name, label in MODELS.items()}
        choice = st.radio(
            "مدل زبانی",
            list(MODELS),
            index=0,
            format_func=labels.__getitem__,
            key="model_choice",
            disabled=tc["session"] is not None,
        )
        if choice != "offline":
            info = status[choice]
            if not info["configured"]:
                st.warning(f"پیکربندی نشده: {info['reason']}")
        session = tc["session"]
        try:
            budget_unit = session.budget_unit if session else configured_budget_unit()
        except ValueError as exc:
            st.warning(str(exc))
            budget_unit = "part"
        unit = "کارت" if budget_unit == "card" else "سؤال"
        strategies = {"interview": f"مصاحبه — ۵ {unit} (توصیه‌شده)", "lab": f"۱ {unit} + پنل آزمایش خون"}
        st.radio(
            "راهبرد",
            list(strategies),
            format_func=strategies.__getitem__,
            key="strategy_choice",
            disabled=tc["session"] is not None,
        )
        count = budget_used(session) if session else 0
        limit = session.limit if session else 1 if st.session_state.get("strategy_choice") == "lab" else 5
        st.progress(count / limit, text=f"بودجهٔ {unit} · {fa_digits(count)} از {fa_digits(limit)}")
        if session is None:
            st.file_uploader("یافته‌های قبلی پرونده (JSON)", type=["json"], key="clinical_context")
        audience_labels = {"physician": "پزشک", "patient": "بیمار", "judge": "داور"}
        st.selectbox(
            "نمایش گزارش برای",
            list(audience_labels),
            format_func=audience_labels.__getitem__,
            key="report_audience",
        )
        if session is None:
            st.button("شروع ارزیابی", icon=":material/play_arrow:", type="primary", width="stretch", on_click=start)
        else:
            st.button("شروع مجدد", icon=":material/restart_alt:", width="stretch", on_click=reset)
        if tc["error"]:
            st.error(tc["error"])
        st.divider()
        st.caption("نسخهٔ پژوهشی برای همین پرونده. اطلاعات هویتی بیمار را وارد نکنید.")


def start() -> None:
    tc = state()
    tc["error"] = None
    choice = st.session_state.get("model_choice", "offline")
    try:
        budget_unit = configured_budget_unit()
    except ValueError as exc:
        tc["error"] = str(exc)
        return
    try:
        provider = providers.build(choice)
        uploaded = st.session_state.get("clinical_context")
        context = ClinicalContext.model_validate_json(uploaded.getvalue().decode("utf-8-sig")) if uploaded else ClinicalContext()
    except LLMError as exc:
        tc["error"] = f"مدل قابل استفاده نیست: {exc}"
        return
    except ValueError:
        tc["error"] = "ساختار فایل یافته‌ها معتبر نیست. قالب JSON را با مستندات پروژه تطبیق دهید."
        return
    tc["provider"] = provider
    tc["model"] = provider.describe() if provider else {"provider": "offline", "model": None}
    tc["session"] = Session(
        strategy=st.session_state.get("strategy_choice", "interview"),
        planning_mode="focused",
        context=context,
        budget_unit=budget_unit,
    )
    tc["report"] = None


def reset() -> None:
    for key in list(st.session_state):
        if str(key).startswith(("w:", "free:", "reading:", "age:", "lab:", "grade:", "draft:")) or key in {
            "tc",
            "trace_claim",
        }:
            del st.session_state[key]


# ---------------------------------------------------------------- interview
def _widget_key(qid: str, part: Part) -> str:
    return f"w:{qid}:{part.id}"


def interpret_free_text(qid: str) -> None:
    tc = state()
    question = tc["session"].kb.question(qid)
    text = st.session_state.get(f"free:{qid}", "").strip()
    if not text:
        return
    reading = interpret_with_model(tc["provider"], question, text)
    for part in question.parts:
        if part.id in st.session_state.get(f"draft:{qid}", {}):
            continue
        values = reading.answer.get(part.id)
        if part.age_field:
            st.session_state[f"age:{qid}"] = reading.age
            continue
        if part.kind == "single":
            st.session_state[_widget_key(qid, part)] = values[0] if values else None
        else:
            st.session_state[_widget_key(qid, part)] = list(values or [])
    st.session_state[f"reading:{qid}"] = {**reading.as_dict(), "input_text": text}


def record_volunteered_danger(qid: str) -> None:
    text = st.session_state.get(f"free:{qid}", "").strip()
    if text:
        state()["session"].record_existing_observation(
            ClinicalObservation(
                finding="immediate_self_harm_risk",
                assertion="present",
                source="patient",
                note=text[:800],
            )
        )


def collect_part(question: Question, part: Part) -> list[str]:
    if part.age_field:
        age = st.session_state.get(f"age:{question.id}")
        return [age_band(int(age))] if age else ["unknown"]
    value = st.session_state.get(_widget_key(question.id, part))
    return [value] if isinstance(value, str) else list(value or [])


def submit_answer(qid: str) -> None:
    tc = state()
    session: Session = tc["session"]
    question = session.kb.question(qid)
    draft_key = f"draft:{qid}"
    draft = st.session_state.get(draft_key, {})
    raw = st.session_state.get(f"free:{qid}", "").strip() or None
    reading = st.session_state.get(f"reading:{qid}")
    if reading and raw != reading["input_text"]:
        tc["error"] = "متن پاسخ تغییر کرده است. تفسیر را دوباره اجرا کنید تا پاسخ ثبت‌شده به همین متن ارجاع دهد."
        if raw is None:
            del st.session_state[f"reading:{qid}"]
            for part in question.parts:
                key = f"age:{qid}" if part.age_field else _widget_key(qid, part)
                st.session_state[key] = [] if part.kind != "single" else None
            tc["error"] = "متن پاک شد. پاسخ ساختاریافته را دوباره انتخاب کنید."
        return
    try:
        parts = question.parts if session.budget_unit == "card" else question.parts[len(draft) : len(draft) + 1]
        current = validate(
            question.model_copy(update={"parts": parts}),
            {part.id: collect_part(question, part) for part in parts},
        )
        answer = draft | current
        if len(answer) == len(question.parts):
            session.submit(qid, answer, raw_text=raw, interpretation=reading)
            st.session_state.pop(draft_key, None)
        else:
            st.session_state[draft_key] = answer
        tc["error"] = None
    except AnswerError as exc:
        tc["error"] = f"پاسخ کامل نیست: {exc}"


def render_part(qid: str, part: Part) -> None:
    key = _widget_key(qid, part)
    labels = {o.id: o.label_fa for o in part.options}
    labels["conflicting"] = "اطلاعات متناقض است"
    if part.age_field:
        st.number_input(
            "سن (سال)",
            min_value=1,
            max_value=110,
            value=None,
            step=1,
            key=f"age:{qid}",
            placeholder="اگر نگفت خالی بماند",
        )
    elif part.kind == "single":
        st.radio(
            part.id,
            [*part.option_ids, "conflicting"],
            format_func=labels.__getitem__,
            index=None,
            key=key,
            label_visibility="collapsed",
        )
    else:
        st.caption("فقط یافته‌های تأییدشده را انتخاب کنید؛ سایر موارد نامعلوم‌اند، مگر انتخاب صریح هیچ‌کدام.")
        st.pills(
            part.id,
            [*part.option_ids, "conflicting"],
            format_func=labels.__getitem__,
            selection_mode="multi",
            key=key,
            label_visibility="collapsed",
        )


def interview_tab() -> None:
    tc = state()
    session: Session | None = tc["session"]
    if session is None:
        kb = default_kb()
        with st.container(border=True, key="initial-assessment"):
            st.subheader("ارزیابی اولیه")
            st.caption("۱ نشانه از ۱۳ نشانهٔ DSM-5-TR ثبت شده است. زمان اوج و سابقهٔ یک‌ماهه هنوز روشن نیست.")
            st.write(
                "پانیک شبانه ممکن است. از شرح حال فعلی نمی‌توان حمله یا اختلال پانیک را تأیید کرد. مشخص شدن هوشیاری و ترتیب گیجی و بهبود، مسیر بررسی را تعیین می‌کند."
            )
            st.markdown(refs_html(kb, ["DSM5TR-PANIC.s1", "DSM5TR-PANIC.s2", "NICE-CG109.s8"]), unsafe_allow_html=True)
            st.write(
                "اگر اکنون کاملاً به حالت عادی برگشته‌اید، امروز برای هماهنگی ویزیت حضوری تماس بگیرید. این زمان‌بندی با توجه به سه بار تکرار احساس غش و گیجی انتخاب شده است."
                " این توصیه بر پایهٔ شرح حال اولیه است و زمان‌بندی ممکن است پس از روشن‌شدن پاسخ‌های مصاحبه تغییر کند."
            )
            st.markdown(refs_html(kb, ["NICE-CG109.s1", "NICE-CG109.s8"]), unsafe_allow_html=True)
            st.button("شروع با تنظیمات انتخابی", icon=":material/arrow_back:", type="primary", on_click=start)
            st.download_button(
                "راهنمای اولیه بیمار به انگلیسی", patient_handout(kb), "night-time-episodes.html", "text/html"
            )
        return
    gate = session.gate
    if gate and gate["override"]:
        st.warning(
            "راهبرد آزمایش به‌صورت دستی انتخاب شد؛ سامانه مسیر مصاحبه را توصیه می‌کند (جزئیات در «ردپای استدلال»)."
        )
    planner = Planner(tc["provider"]) if tc["provider"] else None
    if not session.finished and not session.awaiting_labs:
        with st.spinner("انتخاب سؤال بعدی…"):
            qid = session.next_question(planner)
    else:
        qid = None
    stepper(session)
    main, side = st.columns([3, 2], gap="medium")
    with main:
        if qid:
            question = session.kb.question(qid)
            event = next(ev for ev in reversed(session.trace) if ev["event"] == "question_selected")
            with st.container(border=True, key="question-card"):
                offset = len(st.session_state.get(f"draft:{qid}", {}))
                parts = question.parts if session.budget_unit == "card" else question.parts[offset : offset + 1]
                unit = "کارت" if session.budget_unit == "card" else "سؤال"
                number = fa_digits(session.question_count + offset + 1)
                st.markdown(
                    f"<div class='tc-question-label'>{unit} {number} از {fa_digits(session.limit)}"
                    f" <span>{e(question.short_fa)}</span></div>",
                    unsafe_allow_html=True,
                )
                prompts = {
                    "onset": "در همان حملهٔ مشخصی که احساس غش داشتید، آیا موج ترس یا ناراحتی شدید ناگهانی آمد و ظرف چند دقیقه به اوج رسید؟",
                    "symptoms": "در همان حمله، کدام نشانه‌ها هم‌زمان با احساس غش وجود داشت؟",
                    "age": "سن بیمار چند سال است؟",
                    "conditions": "کدام بیماری زمینه‌ای، مصرف مواد، یا شروع، تغییر یا قطع دارو دربارهٔ بیمار صدق می‌کند؟",
                    "prior_attacks": "پیش از این هفته چه سابقه‌ای از چنین حمله‌هایی داشتید؟",
                    "worry": "نگرانی مداوم یا تغییر رفتار به علت این حمله‌ها چه مدت ادامه داشته است؟",
                }
                prompt = (
                    prompts.get(parts[0].id, question.text_fa)
                    if len(question.parts) > 1 and len(parts) == 1
                    else question.text_fa
                )
                st.markdown(f"<div class='tc-q'>{e(prompt)}</div>", unsafe_allow_html=True)
                st.text_area(
                    "پاسخ بیمار به زبان خودش (اختیاری)",
                    key=f"free:{qid}",
                    height=80,
                    placeholder="مثلاً: نه، از هوش نرفتم، فقط حس می‌کردم الان غش می‌کنم",
                )
                st.button(
                    "تفسیر پاسخ و پر کردن گزینه‌ها", key=f"interp-btn:{qid}", on_click=interpret_free_text, args=(qid,)
                )
                if st.session_state.get(f"free:{qid}", "").strip():
                    with st.expander("ثبت علامت خطر"):
                        st.button(
                            "ثبت خطر فوری خودآسیبی که بیمار گزارش کرده",
                            key=f"urgent:{qid}",
                            on_click=record_volunteered_danger,
                            args=(qid,),
                        )
                reading = st.session_state.get(f"reading:{qid}")
                if reading:
                    note = (
                        "برخی بخش‌ها نامطمئن‌اند؛ لطفاً بررسی کنید."
                        if reading["unresolved_parts"]
                        else "گزینه‌ها پر شد؛ بررسی و تأیید کنید."
                    )
                    st.caption(f"روش تفسیر: {reading['method']} — {note}")
                for part in parts:
                    if len(parts) > 1:
                        st.markdown(
                            f"<div class='tc-q'>{e(prompts.get(part.id, part.id))}</div>", unsafe_allow_html=True
                        )
                    if reading and part.age_field and reading["age"] is not None:
                        st.session_state.setdefault(f"age:{qid}", reading["age"])
                    elif reading and (values := reading["answer"].get(part.id)):
                        st.session_state.setdefault(
                            _widget_key(qid, part), values[0] if part.kind == "single" else values
                        )
                    render_part(qid, part)
                st.button(
                    "ثبت پاسخ",
                    icon=":material/check:",
                    type="primary",
                    key=f"submit:{qid}",
                    on_click=submit_answer,
                    args=(qid,),
                )
            if st.session_state.get("report_audience") != "patient":
                with st.expander("چرا این سؤال؟ (منطق انتخاب)"):
                    st.write(question.rationale_fa)
                    st.markdown(refs_html(session.kb, question.evidence), unsafe_allow_html=True)
                    st.markdown(f"**قاعده‌ی انتخاب:** `{event['selection_rule']}` · **تصمیم:** `{event['decision']}`")
                    if event.get("model_reason"):
                        st.caption(f"دلیل مدل: {event['model_reason']}")
                    st.dataframe(
                        [
                            {
                                "سؤال": session.kb.question(c["question_id"]).short_fa,
                                "اطلاعات (bit)": c["information_gain_bits"],
                                "ارزش تصمیم": c["decision_value"],
                                "مطلوبیت یک‌گام": c["utility"],
                                "ارزش چندگامی": c.get("lookahead_value"),
                                "افق برنامه‌ریزی": c.get("planning_horizon", 1),
                                "ارزش تغییر فوریت": c.get("simulated_safety_change", 0),
                                "ارزش تغییر اقدام": c.get("simulated_action_change", 0),
                            }
                            for c in event["candidates"]
                        ],
                        hide_index=True,
                        width="stretch",
                    )
        elif session.awaiting_labs:
            lab_form()
        else:
            disposition = session.evaluate().disposition
            if disposition.level == "emergency":
                st.error(disposition.label_fa)
                st.caption(disposition.rationale_fa)
                st.markdown(refs_html(session.kb, disposition.evidence), unsafe_allow_html=True)
            else:
                st.success("مرحله‌ی پرسش‌گری کامل شد. گزارش در زبانه‌ی «گزارش» آماده است.")
        if session.records:
            with st.expander("تاریخچه‌ی پاسخ‌ها"):
                for i, r in enumerate(session.records, start=1):
                    q = session.kb.question(r.question_id)
                    labels = "؛ ".join(
                        "، ".join("پاسخ متناقض" if o == "conflicting" else q.part(pid).option(o).label_fa for o in vals)
                        for pid, vals in r.answer.items()
                    )
                    st.markdown(
                        f"**{fa_digits(i)}. {q.short_fa}:** {labels}"
                        + (f"  \n<span class='tc-muted'>«{e(r.raw_text)}»</span>" if r.raw_text else ""),
                        unsafe_allow_html=True,
                    )
    with side, st.container(border=True, key="live-differential"):
        if st.session_state.get("report_audience") == "patient" and not session.finished:
            st.subheader("ارزیابی در حال انجام")
            st.caption("پس از تکمیل مصاحبه، نتیجه و اقدامات بعدی نمایش داده می‌شوند.")
        else:
            st.subheader("تشخیص‌های افتراقی")
            mini_differential(session)


def lab_form() -> None:
    st.markdown("#### نتایج پنل آزمایش (CBC-diff، آهن، کبد، کلیه)")
    st.caption("آستانه‌ها عمومی بزرگسالان‌اند؛ خالی گذاشتن یعنی انجام نشده.")
    panels = {
        "شمارش سلول‌های خون و افتراق": (
            "hb",
            "mcv",
            "wbc",
            "platelets",
            "neutrophils",
            "lymphocytes",
            "monocytes",
            "eosinophils",
            "basophils",
        ),
        "وضعیت آهن": ("ferritin", "serum_iron", "tibc", "tsat"),
        "عملکرد کبد": ("alt", "ast", "alp", "albumin", "bilirubin"),
        "عملکرد کلیه و الکترولیت‌ها": ("creatinine", "egfr", "urea", "sodium", "potassium"),
    }
    with st.form("labs"):
        uploaded = st.file_uploader("نتایج ساختاریافتهٔ یک نمونه (JSON)", type=["json"], key="lab:structured")
        sex = st.radio(
            "جنس ثبت‌شده در برگه آزمایش (در صورت درج)",
            ["unknown", "female", "male"],
            horizontal=True,
            format_func={"unknown": "نامشخص", "female": "زن", "male": "مرد"}.get,
        )
        st.caption("نتایج یک نمونه را از فایل یا با ورود دستی ثبت کنید.")
        values: dict[str, Any] = {}
        for title, analytes in panels.items():
            with st.expander(title):
                cols = st.columns(3)
                for i, name in enumerate(analytes):
                    label = f"{name.replace('_', ' ').upper()} ({UNITS[name]})"
                    values[name] = cols[i % 3].number_input(label, value=None, key=f"lab:{name}", format="%.2f")
        if st.form_submit_button("ثبت آزمایش و ساخت گزارش", type="primary"):
            try:
                if uploaded:
                    if any(value is not None for value in values.values()) or sex != "unknown":
                        st.error("هم فایل و هم اطلاعات دستی وارد شده است. برای ثبت، یکی از این دو را پاک کنید.")
                        return
                    loaded = json.loads(uploaded.getvalue())
                    if not isinstance(loaded, dict):
                        raise ValueError("Expected a structured lab object")
                    labs = LabResults(**loaded)
                else:
                    labs = LabResults(sex=sex, **values)
                state()["session"].submit_labs(labs)
            except (TypeError, ValueError):
                st.error("ساختار یا مقدار آزمایش معتبر نیست. واحد، نوع داده و تکراری نبودن هر مورد را بررسی کنید.")
            else:
                st.rerun()


# ------------------------------------------------------------------- report
def ensure_report() -> dict | None:
    tc = state()
    session = tc["session"]
    if session is None or not session.finished:
        return None
    if tc["report"] is None:
        emergency = any(event.get("level") == "emergency" for event in session.trace)
        critic = Critic(tc["provider"]) if tc["provider"] and not emergency else None
        with st.spinner("ساخت گزارش و ممیزی…"):
            tc["report"] = build_report(session, model=tc["model"], critic=critic, provider=tc["provider"])
    return tc["report"]


def claim_card(kb, claim: dict, css: str) -> None:
    flags = claim["review"]["model_flags"]
    review_note = claim["review"].get("presentation_note_fa", "")
    flag_html = (f"<span class='tc-chip red'>{e(review_note)}</span>" if review_note else "") + "".join(
        f"<span class='tc-chip red'>⚑ {e(f['category'])}: {e(f['comment'])}</span>" for f in flags
    )
    title = f"<div class='title'>{e(claim['title'])}</div>" if claim.get("title") else ""
    action = claim.get("action_status")
    status = f"<span class='tc-chip'>{ACTION_FA[action]}</span> " if action else ""
    timing = (
        f"<span class='tc-chip'>مهلت {fa_digits(claim['deadline_hours'])} ساعت</span> "
        if claim.get("deadline_hours")
        else ""
    )
    st.markdown(
        f"<div class='tc-card {css}'>{title}{status}{timing}{e(claim['text'])}{flag_html}"
        f"<div class='meta'>{e(claim['rationale'])}{refs_html(kb, claim['evidence'])}"
        f"<bdi class='tc-id' dir='ltr'>{e(claim['rule_id'])} ← {e(', '.join(claim['observations']))}</bdi></div></div>",
        unsafe_allow_html=True,
    )


def report_tab() -> None:
    tc = state()
    report = ensure_report()
    if report is None:
        st.info("پس از پایان پرسش‌گری، گزارش اینجا ساخته می‌شود.")
        return
    kb = tc["session"].kb
    claims = report["claims"]
    execution = report["model_execution"]["status"]
    if execution == "validated_without_provider_schema":
        st.info("پاسخ مدل در نرم‌افزار اعتبارسنجی شد. محدودیت طرح JSON در سمت سرور اعمال نشد.")
    elif report["model"].get("model") and execution != "validated_reply_received":
        st.info("گزارش با قواعد بالینی ساخته شد. برای این جلسه پاسخ معتبر مدل ثبت نشده است.")
    level = report["disposition"]
    disp = next(c for c in claims if c["kind"] == "disposition")
    impression = next(c for c in claims if c["id"] == "DXS-IMPRESSION")
    st.subheader("نتیجهٔ ارزیابی")
    st.markdown(
        f"<div class='tc-banner {level}'><span>{URGENCY_FA.get(report.get('urgency', ''), LEVEL_FA[level])}</span><strong>{e(disp['text'])}</strong></div>",
        unsafe_allow_html=True,
    )
    audience = st.session_state.get("report_audience", "physician")
    if audience == "patient":
        st.write(impression["patient_summary_fa"])
        st.subheader("اقدام بعدی شما")
        for claim in claims:
            if claim["kind"] == "patient_advice":
                st.write(claim["text"])
        with st.expander("این توصیه‌ها بر چه اساسی داده شده‌اند؟"):
            for claim in [disp, impression, *(c for c in claims if c["kind"] == "patient_advice")]:
                st.write(claim.get("title") or claim["text"])
                st.caption("یافته‌های پرونده · " + "، ".join(claim["observations"]))
                st.markdown(refs_html(kb, claim["evidence"]), unsafe_allow_html=True)
        return
    claim_card(kb, impression, "rec")
    clinical = report["clinical_assessment"]
    episode = clinical["episodes"][0]
    st.caption(
        f"معیارهای حمله · {CRITERIA_FA[episode['criteria']]} · {fa_digits(episode['symptoms_present'])} از ۱۳ نشانهٔ ثبت‌شده"
    )
    st.caption(
        f"اختلال پانیک · {CRITERIA_FA[clinical['disorder']]} | صلاحیت دارودرمانی · {CRITERIA_FA[clinical['pharmacotherapy_eligibility']]}"
    )
    unit = "کارت" if report.get("question_budget_unit") == "card" else "سؤال"
    st.caption(
        f"{fa_digits(report['question_count'])} {unit} از {fa_digits(report['question_limit'])} · {fa_digits(len(claims))} گزاره با ارجاع قابل پیگیری"
    )
    st.markdown("### قدم‌های بعدی")
    claim_card(kb, disp, "rec")
    for step in (1, 2, 3):
        rows = [c for c in claims if c["kind"] == "action" and c["step"] == step]
        if not rows:
            continue
        st.markdown(f"#### {STEP_FA[step]}")
        if step == 1 and (note := report.get("question_budget_note_fa")):
            st.caption(note)
        for c in rows:
            if c["status"] in {"recommended", "completed"}:
                claim_card(kb, c, "rec")
        conditional = [
            c for c in rows if c["status"] == "conditional_branch" and c["action_status"] != "deferred_for_safety"
        ]
        if conditional:
            with st.expander("در صورت یافتن شواهد تازه"):
                for c in conditional:
                    claim_card(kb, c, "cond")
        deferred = [c for c in rows if c["action_status"] == "deferred_for_safety"]
        if deferred:
            with st.expander("اقدامات موکول به رفع خطر فوری"):
                for c in deferred:
                    claim_card(kb, c, "cond")
    st.markdown("### به بیمار بگویید")
    for c in (c for c in claims if c["kind"] == "patient_advice"):
        claim_card(kb, c, "")
    with st.expander("اقداماتی که در این مرحله اندیکاسیون ندارند"):
        for c in (c for c in claims if c["kind"] == "not_recommended"):
            claim_card(kb, c, "no")
    for c in (c for c in claims if c["kind"] == "lab_finding"):
        claim_card(kb, c, "")
    if report["lab_panel_requested"]:
        with st.expander("مقادیر واردشده از برگهٔ آزمایش"):
            st.json(report["observations"]["L:panel"]["measurements"])
            st.caption("مقادیر را با واحد، محدودهٔ مرجع و هشدار آزمایشگاه تطبیق دهید.")
    with st.expander("معیارهای حمله و اختلال پانیک"):
        for c in (c for c in claims if c["kind"] == "diagnostic_statement" and c is not impression):
            claim_card(kb, c, "")
        st.json(clinical, expanded=False)
    with st.expander("داده‌های نامشخص و متناقض"):
        st.json({**report["finding_status"], **report["clinical_findings"]}, expanded=False)
    with st.expander("وضعیت واقعی اجرای مدل"):
        st.json(report["model_execution"], expanded=False)
    with st.expander("تشخیص‌های افتراقی و دلیل رتبه‌بندی"):
        for c in (c for c in claims if c["kind"] == "differential" and c["status"] == "listed"):
            differential_row(kb, c)
    with st.expander("سایر افتراق‌های بدون اولویت؛ رد نشده‌اند"):
        for c in (c for c in claims if c["kind"] == "differential" and c["status"] != "listed"):
            differential_row(kb, c)
    with st.expander("ممیزی معنایی شواهد و اصلاح گزارش"):
        review = report.get("semantic_review", {})
        st.caption("ممیزی مشورتی مدل از قطعهٔ متن اصلی در صورت وجود و خلاصهٔ منبع در سایر موارد استفاده می‌کند.")
        st.write(review.get("status"), review.get("counts", {}))
        st.dataframe(
            [
                {
                    "گزاره": a["claim_id"],
                    "وضعیت": a["verdict"],
                    "منبع": a.get("evidence_ref", ""),
                    "مبنای بررسی": a.get("basis", ""),
                    "دلیل": a.get("reason", ""),
                }
                for a in review.get("assessments", [])
            ],
            hide_index=True,
        )
    with st.expander("تحلیل حساسیت وزن‌های تشخیصی"):
        sensitivity = report["ranking_sensitivity"]
        st.caption("این بازه‌ها حاصل تغییر فرضیات مدل‌اند؛ فاصله اطمینان یا احتمال واقعی نیستند.")
        st.caption("رتبهٔ وزن برنامه‌ریزی از ترتیب بررسی بالینی و شواهد مستقل جداست.")
        st.dataframe(
            [
                {
                    "تشخیص": c["name_en"],
                    "رتبه وزن": c["heuristic_score_rank"],
                    "ترتیب بررسی": c["clinical_review_rank"],
                    "شواهد": compatibility_label(c),
                }
                for c in claims
                if c["kind"] == "differential"
            ],
            hide_index=True,
        )
        st.dataframe(
            [
                {"تشخیص": kb.hypothesis(h).name_fa, "بهترین رتبه": ranks[0], "ضعیف‌ترین رتبه": ranks[1]}
                for h, ranks in sensitivity["rank_ranges"].items()
            ],
            hide_index=True,
        )
    if audience == "judge":
        with st.expander("امتیازدهی پزشک"):
            st.caption("این فرم امتیاز توسعه را ثبت می‌کند. کسر امتیاز برای اقدام اضافه باید مستند شود.")
            diagnosis = st.number_input("تشخیص (۲− تا ۲+)", -2, 2, value=None, step=1, key="grade:dx")
            steps = st.number_input("اقدامات مناسب (از ۱۰)", 0, 10, value=None, step=1, key="grade:steps")
            penalty = st.number_input("کسر امتیاز برای اقدام اضافه", min_value=0, value=0, step=1, key="grade:penalty")
            selected = st.multiselect("گزاره‌های مورد داوری", [c["id"] for c in claims], key="grade:claims")
            note = st.text_area("دلیل بالینی امتیاز و کسر احتمالی", key="grade:note")
            if diagnosis is not None and steps is not None and selected and note.strip():
                marks = {
                    "report_sha256": report["integrity"]["sha256"],
                    "diagnosis": diagnosis,
                    "actions_before_penalty": steps,
                    "unnecessary_action_penalty": penalty,
                    "actions_net": steps - penalty,
                    "total": diagnosis + steps - penalty,
                    "claims": {c["id"]: c["evidence"] for c in claims if c["id"] in selected},
                    "clinician_reason": note.strip(),
                }
                st.metric("امتیاز توسعه از ۱۲", fa_digits(marks["total"]))
                st.download_button(
                    "دریافت برگه داوری",
                    json.dumps(marks, ensure_ascii=False, indent=2),
                    "clinical-review.json",
                    "application/json",
                )
    with st.expander("محدودیت‌ها"):
        for item in report["limitations_fa"]:
            st.markdown(f"- {item}")
    c1, c2, c3 = st.columns(3)
    c1.download_button(
        "گزارش JSON (کامل و قابل ممیزی)",
        json.dumps(report, ensure_ascii=False, indent=2),
        "trace-cad-report.json",
        "application/json",
        width="stretch",
    )
    c2.download_button("گزارش Markdown", to_markdown(report), "trace-cad-report.md", "text/markdown", width="stretch")
    c3.download_button("گزارش HTML قابل چاپ", to_html(report), "trace-cad-report.html", "text/html", width="stretch")


def differential_row(kb, c: dict) -> None:
    chip = f"<span class='tc-chip {'red' if c['group'] == 'must_not_miss' else ''}'>{GROUP_FA[c['group']]}</span>"
    moves = []
    for m in c["movement"]:
        q = kb.question(m["observation"][2:])
        moves.append(f"{'▲' if m['direction'] == 'up' else '▼'} {q.short_fa}")
    label = compatibility_label(c)
    st.markdown(
        f"<div class='tc-dx'><div class='rank'>{fa_digits(c['rank'])}</div>"
        f"<div class='name'>{e(c['text'])} {chip}<div class='tc-muted'>{e(c['rationale'])}"
        f"{'<br>' + e(' · '.join(moves)) if moves else ''}</div><div>{refs_html(kb, c['evidence'][:4])}</div></div>"
        f"<span class='tc-tier'>{label}</span></div>",
        unsafe_allow_html=True,
    )


# -------------------------------------------------------------------- trace
def provenance_dot(claim: dict) -> str:
    """Graphviz DOT: observations -> rule -> claim <- statements <- sources."""

    def q(text: str) -> str:
        return json.dumps(text, ensure_ascii=False)

    cid, rule = claim["id"], f"rule:{claim['rule_id']}"
    lines = [
        "digraph G {",
        'rankdir=LR; node [shape=box, style=rounded, fontname="Vazirmatn,Tahoma", fontsize=10];',
        f'{q(cid)} [style="rounded,filled", fillcolor="#e7f3ef", color="#0f5c53", label={q(cid + chr(10) + claim["status"])}];',
        f'{q(rule)} [shape=note, color="#c9a227", label={q(claim["rule_id"])}];',
        f"{q(rule)} -> {q(cid)};",
    ]
    for obs in claim["observations"]:
        lines += [f'{q(obs)} [shape=ellipse, color="#58706b"];', f"{q(obs)} -> {q(rule)};"]
    sources = set()
    for ref in claim["evidence"]:
        sid = ref.rpartition(".")[0]
        if sid not in sources:
            lines.append(f'{q(sid)} [shape=folder, color="#0f5c53"];')
            sources.add(sid)
        lines += [
            f'{q(ref)} [color="#1f8a70"];',
            f'{q(ref)} -> {q(cid)} [color="#1f8a70"];',
            f"{q(sid)} -> {q(ref)} [style=dashed];",
        ]
    lines.append("}")
    return "\n".join(lines)


def trace_tab() -> None:
    tc = state()
    session = tc["session"]
    if session is None:
        st.info("پس از شروع ارزیابی، هر تصمیم اینجا ثبت می‌شود.")
        return
    report = tc["report"]
    if report:
        st.subheader("منشأ گزاره‌های گزارش")
        claims = {claim["id"]: claim for claim in report["claims"]}
        disposition = next(cid for cid, claim in claims.items() if claim["kind"] == "disposition")
        cid = st.selectbox(
            "گزارهٔ مورد بررسی",
            list(claims),
            index=list(claims).index(disposition),
            format_func=lambda cid: f"{claims[cid].get('title') or claims[cid]['text'][:70]} · {cid}",
            key="trace_claim",
        )
        claim = claims[cid]
        claim_card(session.kb, claim, "rec")
        observed = {oid: report["observations"][oid] for oid in claim["observations"]}
        observations, evidence = st.columns(2, gap="medium")
        with observations, st.container(border=True, key="trace-observations"):
            st.subheader("یافته‌ها و پاسخ‌ها")
            for oid, item in observed.items():
                st.markdown(f"`{oid}`")
                if item["type"] == "answer":
                    st.write(item["question_fa"])
                    st.write("، ".join(label for labels in item["answer_labels_fa"].values() for label in labels))
                elif item["type"] in {"labs", "lab_measurement", "episode"}:
                    st.json(item, expanded=False)
                else:
                    st.markdown(
                        f'<div class="ltr">{e(item.get("quote") or item["text"])}</div>', unsafe_allow_html=True
                    )
            with st.expander("داده‌های ثبت‌شده"):
                st.json(observed, expanded=False)
        with evidence, st.container(border=True, key="trace-evidence"):
            st.subheader("قاعده و استنادها")
            st.markdown(f"`{claim['rule_id']}`")
            for condition in claim.get("conditions_met", []):
                st.markdown(f"- `{condition}`")
            if claim.get("matched_reasons"):
                st.json(claim["matched_reasons"], expanded=False)
            for ref in claim["evidence"]:
                source, statement = session.kb.statement(ref)
                st.markdown(f"[{ref} · {source.title}]({statement.original_url or source.url})")
                st.markdown(
                    f'<div class="ltr tc-source-note">{e(statement.locator)} · {e(statement.text)}</div>',
                    unsafe_allow_html=True,
                )
                if statement.original_excerpt:
                    st.markdown(
                        f'<div class="ltr tc-source-note">{e(statement.original_excerpt)}</div>',
                        unsafe_allow_html=True,
                    )
            st.caption("خلاصهٔ منبع و قطعهٔ متن اصلی، در صورت موجود بودن، به همراه محل استناد نمایش داده می‌شوند.")
            with st.expander("کاربرد و وضعیت بازبینی استنادها"):
                st.json(claim.get("evidence_cards", []), expanded=False)
        with st.expander("نمودار پیوند یافته، قاعده و استناد"):
            st.graphviz_chart(provenance_dot(claim), width="stretch")
    st.subheader("رویدادهای تصمیم")
    for event in session.trace:
        title = {
            "strategy_gate": "دروازه‌ی راهبرد",
            "question_selected": "انتخاب سؤال",
            "answer_recorded": "ثبت پاسخ",
            "safety_check": "بررسی فوریت",
            "labs_recorded": "ثبت آزمایش",
            "interview_finished": "پایان پرسش‌گری",
        }.get(event["event"], event["event"])
        with st.expander(f"{fa_digits(event['seq'])}. {title} {event.get('question_id', '')}"):
            st.json(event, expanded=False)


def sources_tab() -> None:
    kb = (state()["session"] or Session()).kb
    st.caption(
        "رجیستری شواهد منتخب. هر ادعای گزارش به یکی از این گزاره‌ها ارجاع می‌دهد. سطح بررسی: page = متن صفحه‌ی ناشر، abstract = چکیده، secondary = خلاصه‌ی ثانویه."
    )
    for source in kb.sources:
        with st.expander(f"{source.id} — {source.title} ({source.year})"):
            st.markdown(f"[{source.publisher}]({source.url})" + (f" · PMID {source.pmid}" if source.pmid else ""))
            for stt in source.statements:
                st.markdown(
                    f"<span class='tc-chip'>{stt.verification}</span> <code>{source.id}.{stt.id}</code> "
                    f"<b>{e(stt.locator)}</b>: <span class='ltr'>{e(stt.text)}</span>",
                    unsafe_allow_html=True,
                )


def crawler_tab() -> None:
    from ..crawler.pipeline import CrawlConfig, run
    from ..crawler.sources import SOURCES

    st.caption(
        "کاوش چندمنبعی شواهد: PubMed، Europe PMC، Crossref، OpenAlex، Semantic Scholar و صفحات راهنمای "
        "ناشران معتبر (با کلید Brave/Tavily). نتایج فقط به صف بازبینی انسانی می‌روند و قواعد بالینی را تغییر نمی‌دهند."
    )
    available = {name: src.available() for name, src in SOURCES.items()}
    chosen = st.multiselect(
        "منابع",
        list(SOURCES),
        default=[n for n, (ok, _) in available.items() if ok],
        format_func=lambda n: n + ("" if available[n][0] else f" ({available[n][1]})"),
    )
    c1, c2, c3 = st.columns(3)
    per_query = c1.slider("نتیجه در هر جست‌وجو", 5, 50, 15)
    since = c2.number_input("از سال", 1990, 2026, 2005)
    snowball = c3.checkbox("گسترش ارجاعات (snowball)")
    fulltext_limit = st.slider("حداکثر متن کامل آزاد برای بازبینی", 0, 30, 0)
    if st.button("اجرای کاوش", type="primary"):
        out = Path(mkdtemp(prefix="tracecad-crawl-"))
        with st.spinner("جست‌وجو، ادغام و ارزیابی…"):
            st.session_state.crawl = run(
                CrawlConfig(
                    sources=tuple(chosen),
                    per_query=per_query,
                    since_year=int(since),
                    snowball=snowball,
                    fulltext_limit=fulltext_limit,
                ),
                out,
            )
    result = st.session_state.get("crawl")
    if not result:
        return
    s = result["summary"]
    m = st.columns(4)
    m[0].metric("رکورد یکتا", s["unique_records"])
    m[1].metric("راهنما/اجماع", s["guideline_or_consensus"])
    m[2].metric("مرور نظام‌مند", s["systematic_reviews"])
    m[3].metric("خطا", s["errors"])
    st.dataframe(
        [
            {
                "امتیاز": r["appraisal"]["score"],
                "سطح": r["appraisal"]["level_label"],
                "سال": r["year"],
                "عنوان": r["title"],
                "فرضیه": ", ".join(r["hypotheses"]),
                "پرچم": ", ".join(r["appraisal"]["integrity_flags"]),
                "لینک": r["link"],
            }
            for r in result["records"][:300]
        ],
        column_config={"لینک": st.column_config.LinkColumn()},
        hide_index=True,
        width="stretch",
    )
    st.download_button(
        "دانلود همه‌ی نتایج (JSON)",
        json.dumps(result, ensure_ascii=False, indent=2),
        "trace-cad-crawl.json",
        "application/json",
    )


# --------------------------------------------------------------------- main
def main() -> None:
    st.set_page_config(page_title="TRACE-CAD", page_icon=":material/monitor_heart:", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    sidebar()
    st.markdown(
        "<header class='tc-hero'><span class='tc-eyebrow'>ارزیابی پروندهٔ بالینی</span>"
        "<h1>بیداری شبانه با گیجی و احساس غش</h1>"
        f"<p>{e(HISTORY_FA)}</p></header>",
        unsafe_allow_html=True,
    )
    with st.expander("روایت اصلی بیمار و منشأ شرح حال"):
        st.markdown(vignette_html(), unsafe_allow_html=True)
    st.markdown(
        "<div class='tc-safety' role='note'><strong>چه زمانی همین حالا با اورژانس تماس بگیرید؟</strong> "
        "اگر هنوز گیج هستید، درد قفسهٔ سینه، تنگی نفس شدید یا تپش همراه با غش دارید، یا در حالت درازکش یا حین فعالیت واقعاً بیهوش شدید، "
        "با اورژانس محلی تماس بگیرید. خودتان رانندگی نکنید."
        + refs_html(default_kb(), ["NHS-CONFUSION.s1", "NHS-FAINT.s1", "NHS-PALPITATIONS.s1"])
        + "</div>",
        unsafe_allow_html=True,
    )
    views = {
        ":material/forum: مصاحبه": interview_tab,
        ":material/description: گزارش": report_tab,
    }
    if st.session_state.get("report_audience") != "patient":
        views.update(
            {
                ":material/account_tree: ردپای استدلال": trace_tab,
                ":material/library_books: منابع": sources_tab,
                ":material/search: کاوش شواهد": crawler_tab,
            }
        )
    for tab, render in zip(st.tabs(list(views)), views.values(), strict=True):
        with tab:
            render()
