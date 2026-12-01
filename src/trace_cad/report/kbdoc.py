"""Generate docs/CLINICAL_LOGIC.md from the knowledge base (keeps docs in sync)."""

from __future__ import annotations

from ..engine import bayes, policy
from ..engine.answers import unknown_answer
from ..engine.kb import Condition, KnowledgeBase
from ..engine.session import Session

PREFACE = """# منطق بالینی TRACE-CAD

> فایل تولیدشده از پایگاه دانش؛ نمونه پژوهشی، نیازمند داوری پزشکی.

## مصاحبه با سقف پنج سؤال

1. هوشیاری در حمله ابتدا بررسی می‌شود. قطع واقعی هوشیاری در این شرح حال تکرارشونده
   به توقف محافظه‌کارانه و ارزیابی فوری منجر می‌شود؛ وضعیت درازکش فرض نمی‌شود.
2. در مسیر مصاحبه کارت خطر قلبی اجباری است؛ در هوشیاری نامشخص، نشانه‌های تشنج نیز اجباری‌اند.
3. در مسیر بیمار، الگوی بیداری، وضعیت هوشیاری و ظرفیت باقیمانده تعیین می‌کنند کدام سؤال مناسب است؛ برای انتخاب بین موارد باقی‌مانده از رتبه‌بندی تخمینی استفاده می‌شود.
   این مطلوبیت کالیبره نیست و اثر درمانی یا EVSI بالینی اثبات‌شده نیست.
4. مسیر پیش‌فرض مصاحبه است؛ مقایسه عددی پنل و سؤال‌ها اکتشافی است. پنل ناقص احتمال بیماری را کاهش نمی‌دهد.
5. پس از هر پاسخ و پنل، قواعد فوریت اجرا می‌شوند؛ در وضعیت اورژانسی یا سقف سؤال، مصاحبه پایان می‌یابد.
   هر بخش با پاسخ مستقل یک سؤال به حساب می‌آید. گیجی فعلی پیش از درخواست آزمایش به توقف منجر می‌شود.

پیشین پیش‌فرض خنثی و برابر است؛ وزن‌های YAML تنها مقایسه‌گر تاریخی‌اند. سازگاری شواهد مستقل از وزن‌های برنامه‌ریزی است. مدل پاسخ و محدودیت‌ها در `INFERENCE_MODEL.md` ثبت شده‌اند.

## مسیرهای نمونه (همه‌ی پاسخ‌ها «نمی‌دانم» به‌جز سؤال اول)
"""


def _cond(c: Condition) -> str:
    if c == Condition():
        return "همیشه"
    parts = []
    if c.all:
        parts.append("همه: " + ", ".join(f"`{t}`" for t in c.all))
    if c.any:
        parts.append("هرکدام: " + ", ".join(f"`{t}`" for t in c.any))
    if c.none:
        parts.append("هیچ‌کدام: " + ", ".join(f"`{t}`" for t in c.none))
    return " · ".join(parts)


def _refs(refs) -> str:
    return ", ".join(f"`{r}`" for r in refs)


def generate(kb: KnowledgeBase) -> str:
    out = [PREFACE]
    for state in ("aware", "unsure", "lost", "delayed_recovery", "ongoing_confusion"):
        s = Session(kb=kb)
        while (qid := s.next_question()) is not None:
            s.submit(qid, {"state": [state]} if qid == "awareness" else unknown_answer(kb.question(qid)))
        flow = " → ".join(kb.question(r.question_id).short_fa for r in s.records)
        out.append(f"- **{state}**: {flow}")
    gate = policy.strategy_gate(kb, bayes.prior(kb))
    out.append(
        f"\nدروازه‌ی راهبرد در شروع: پنل آزمایش {gate.lab_gain:.3f} واحد تخمینی؛ سؤال‌های جایگزین‌شونده: "
        + "، ".join(f"{kb.question(q).short_fa} {g:.3f}" for q, g in gate.replaced_question_gains)
        + f" ← **{gate.chosen}**\n"
    )
    out.append(
        "## فرضیه‌ها\n\n| شناسه | نام | گروه | پیشین تاریخی (نه پیش‌فرض) | شدت | منابع |\n|---|---|---|---|---|---|"
    )
    for h in kb.hypotheses:
        out.append(f"| `{h.id}` | {h.name_fa} | {h.group} | {h.prior:.2f} | {h.severity:.2f} | {_refs(h.evidence)} |")
    out.append("\n## بانک سؤال\n")
    for q in kb.questions:
        out.append(
            f"### `{q.id}` — {q.short_fa}\n\n**سؤال:** {q.text_fa}\n\n**چرا:** {q.rationale_fa}\n\n**منابع:** {_refs(q.evidence)}\n"
        )
        for part in q.parts:
            opts = " · ".join(f"`{o.id}` {o.label_fa}" for o in part.options)
            out.append(f"- بخش `{part.id}` ({part.kind}): {opts}")
        out.append("")
    rules = kb.rules
    out.append(
        "## فوریت\n\nهمهٔ قواعد مرتبط ثبت می‌شوند. بالاترین فوریت و کوتاه‌ترین مهلت اولویت دارند.\n\n| قاعده | سطح | مهلت به ساعت | مبنا | شرط | منابع |\n|---|---|---|---|---|---|"
    )
    for d in rules.disposition:
        deadline = d.max_hours if d.max_hours is not None else "—"
        policy_type = "سیاست پرونده" if d.local_policy else "راهنما"
        out.append(
            f"| `{d.id}` | `{d.urgency}` · {d.label_fa} | {deadline} | {policy_type} | {_cond(d.when)} | {_refs(d.evidence)} |"
        )
    out.append(
        "\n## برنامه\n\n| قاعده | گام | عنوان | مهلت مستقل به ساعت | شرط فعال شدن | منابع |\n|---|---|---|---|---|---|"
    )
    for r in rules.plan:
        out.append(
            f"| `{r.id}` | {r.step} | {r.title_fa} | {r.deadline_hours or '—'} | {_cond(r.when)} | {_refs(r.evidence)} |"
        )
    out.append("\n## اقدامات عمداً توصیه‌نشده\n\n| قاعده | اقدام | مگر | منابع |\n|---|---|---|---|")
    for r in rules.avoid:
        out.append(
            f"| `{r.id}` | {r.text_fa} | {_cond(r.unless) if r.unless != Condition() else '—'} | {_refs(r.evidence)} |"
        )
    out.append("\n## رجیستری شواهد\n")
    for s in kb.sources:
        ident = f" · PMID {s.pmid}" if s.pmid else ""
        out.append(f"### `{s.id}` — [{s.title}]({s.url})\n{s.publisher}, {s.year}{ident}\n")
        for st in s.statements:
            out.append(f"- `{s.id}.{st.id}` ({st.verification}) **{st.locator}** — {st.text}")
        out.append("")
    return "\n".join(out)
