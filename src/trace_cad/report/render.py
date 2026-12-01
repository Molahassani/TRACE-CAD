"""Human-readable exports of a report (Markdown and standalone RTL HTML)."""

from __future__ import annotations

import html

LEVEL_FA = {"emergency": "اورژانسی", "prompt": "زودهنگام", "soon": "غیر اورژانسی"}
URGENCY_FA = {
    "emergency_now": "اورژانس فوری",
    "emergency_same_day": "ارزیابی اورژانسی امروز",
    "urgent_specialist": "ارجاع تخصصی فوری",
    "prompt_in_person": "ارزیابی حضوری زودهنگام",
    "routine_followup": "پیگیری برنامه‌ریزی‌شده",
}
ACTION_FA = {
    "required_now": "لازم در این مرحله",
    "conditional": "مشروط",
    "pending_assessment": "در انتظار ارزیابی",
    "not_routinely_indicated": "بدون اندیکاسیون روتین",
    "contraindicated": "دارای منع مصرف",
    "completed": "انجام‌شده",
    "deferred_for_safety": "موکول به رفع خطر فوری",
}
CRITERIA_FA = {"MET": "احراز شده", "NOT_MET": "برقرار نیست", "INDETERMINATE": "نامشخص", "CONFLICTING": "متناقض"}
STEP_FA = {1: "گام ۱ — ارزیابی اولیه", 2: "گام ۲ — شاخه‌های تصمیم", 3: "گام ۳ — پیگیری"}
_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


COMPATIBILITY_FA = {
    "compatible_phenotype_or_clue": "الگو یا سرنخ سازگار",
    "risk_factor_only": "فقط عامل خطر",
    "opposing_clue": "شاهد مخالف معیار",
    "mixed": "شواهد متعارض",
    "unresolved": "در دست بررسی",
}


def compatibility_label(claim):
    return COMPATIBILITY_FA.get(claim.get("evidence_compatibility"), "در دست بررسی")


def fa_digits(value) -> str:
    return str(value).translate(_FA_DIGITS)


def _by_kind(report: dict, kind: str) -> list[dict]:
    return [c for c in report["claims"] if c["kind"] == kind]


def _observation_text(row: dict) -> str:
    if row["type"] == "answer":
        labels = [label for values in row["answer_labels_fa"].values() for label in values]
        return row["question_fa"] + " — " + "، ".join(labels)
    if row["type"] == "labs":
        if "measurements" in row:
            return ", ".join(f"{m['test_id']} = {m['value']} {m['unit'] or ''}" for m in row["measurements"])
        return ", ".join(f"{key} = {value}" for key, value in row["values"].items())
    if row["type"] == "episode":
        return f"رویداد {row['episode_id']} · نشانه‌های ثبت‌شده " + ", ".join(
            f"{k}={v}" for k, v in row["symptoms"].items()
        )
    return row.get("quote") or row["text"]


def _refs(report: dict, claim: dict) -> list[tuple[str, str, str]]:
    out = []
    for ref in claim["evidence"]:
        source_id = ref.rpartition(".")[0]
        source = report["evidence"].get(source_id)
        if source:
            st = next(s for s in source["statements"].values() if s["ref"] == ref)
            out.append((ref, f"{source['title']} — {st['locator']}", source["url"]))
    return out


def _action_label(claim: dict) -> str:
    label = ACTION_FA.get(
        claim.get("action_status", ""), "مشروط" if claim["status"] == "conditional_branch" else "لازم در این مرحله"
    )
    if hours := claim.get("deadline_hours"):
        label += (
            f" · ظرف {fa_digits(hours // 24)} روز"
            if hours > 48 and hours % 24 == 0
            else f" · ظرف {fa_digits(hours)} ساعت"
        )
    return label


def to_markdown(report: dict) -> str:
    unit = "کارت" if report.get("question_budget_unit") == "card" else "سؤال"
    lines = [
        "# TRACE-CAD — گزارش قابل ردیابی",
        "",
        f"> {report['case']['vignette']}",
        "",
        report["case"].get("history_fa", ""),
        "",
        f"- پروتکل: `{report['protocol']}` · پایگاه دانش: `{report['knowledge_base']}` · "
        f"مدل: `{report['model'].get('model') or 'offline'}`",
        f"- وضعیت پاسخ مدل: `{report.get('model_execution', {}).get('status', 'unknown')}`",
        f"- {unit}‌های پرسیده‌شده: {fa_digits(report['question_count'])} از {fa_digits(report.get('question_limit', 5))} · پنل آزمایش: "
        f"{'بله' if report['lab_panel_requested'] else 'خیر'}",
        f"- فوریت: **{URGENCY_FA.get(report.get('urgency', ''), LEVEL_FA[report['disposition']])}**",
        "",
        "## جمع‌بندی تشخیصی",
    ]
    for claim in _by_kind(report, "diagnostic_statement"):
        lines.append(f"- **{claim['title']}:** {claim['text']}  `[{', '.join(claim['evidence'])}]`")
    lines += ["", "## تشخیص‌های افتراقی", "", "| ترتیب بررسی | تشخیص | وضعیت |", "|---|---|---|"]
    for claim in _by_kind(report, "differential"):
        state = compatibility_label(claim)
        lines.append(f"| {fa_digits(claim['rank'])} | {claim['text']} | {state} |")
    lines += ["", "## فوریت"]
    for claim in _by_kind(report, "disposition"):
        lines.append(f"**{claim['text']}** — {claim['rationale']}  `[{', '.join(claim['evidence'])}]`")
    lines += ["", "## قدم‌های بعدی"]
    for step in (1, 2, 3):
        rows = sorted(
            (c for c in _by_kind(report, "action") if c["step"] == step),
            key=lambda c: c["status"] != "recommended",
        )
        if not rows:
            continue
        lines += ["", f"### {STEP_FA[step]}"]
        if step == 1 and (note := report.get("question_budget_note_fa")):
            lines.append(note)
        for claim in rows:
            lines.append(
                f"- **{claim['title']}** · {_action_label(claim)}. {claim['text']}  `[{', '.join(claim['evidence'])}]`"
            )
    lines += ["", "## توصیه به بیمار"]
    lines += [f"- {c['text']}  `[{', '.join(c['evidence'])}]`" for c in _by_kind(report, "patient_advice")]
    lines += ["", "## عمداً توصیه نشد (اقدام غیرضروری در این مرحله)"]
    lines += [f"- ✖ {c['text']} — {c['rationale']}" for c in _by_kind(report, "not_recommended")]
    labs = _by_kind(report, "lab_finding")
    if labs:
        lines += ["", "## یافته‌های آزمایش"] + [f"- {c['text']}" for c in labs]
    lines += ["", "## مسیر استناد", ""]
    for c in report["claims"]:
        links = " · ".join(f"[{ref}]({url})" for ref, _, url in _refs(report, c))
        lines.append(f"- `{c['id']}` · {c['text']} · `{', '.join(c['observations'])}` → `{c['rule_id']}` · {links}")
    lines += ["", "## مشاهدات مبنای گزارش", ""]
    for oid, row in report["observations"].items():
        lines.append(f"- `{oid}` · {_observation_text(row)}")
    lines += [
        "",
        "## ممیزی شواهد (صرفاً بازگویی منابع)",
        f"وضعیت: {report.get('semantic_review', {}).get('status', 'not_run')}",
    ]
    lines += [
        f"- {c['id']}: {c['review']['presentation_note_fa']}"
        for c in report["claims"]
        if c["review"].get("presentation_note_fa")
    ]
    lines += ["", "## محدودیت‌ها"] + [f"- {x}" for x in report["limitations_fa"]]
    lines += ["", "## منابع"]
    for sid, source in report["evidence"].items():
        lines.append(f"- **{sid}** — [{source['title']}]({source['url']}) ({source['publisher']}, {source['year']})")
        for st in source["statements"].values():
            lines.append(f"  - `{st['ref']}` {st['locator']}: {st['text']}")
    lines += ["", f"SHA-256: `{report['integrity']['sha256']}`", ""]
    return "\n".join(lines)


_CSS = """
body{font-family:Vazirmatn,Tahoma,sans-serif;direction:rtl;max-width:960px;margin:2rem auto;
color:#16302d;line-height:1.9;padding:0 1rem}
h1{color:#0f4c45;border-bottom:3px solid #c9a227;padding-bottom:.4rem}
h2{color:#0f4c45;margin-top:2rem}.card{border:1px solid #d5e0db;border-radius:12px;padding:.8rem 1rem;
margin:.6rem 0;background:#fbfdfc}.cond{border-inline-start:4px solid #c9a227}
.rec{border-inline-start:4px solid #1f8a70}.no{border-inline-start:4px solid #b3261e}
.badge{display:inline-block;padding:.1rem .6rem;border-radius:99px;font-size:.85rem;
background:#e6f2ee;color:#0f4c45}.emergency{background:#fde8e7;color:#8c1d18}
.prompt{background:#fff4d6;color:#7a5a00}small,code{direction:ltr;unicode-bidi:embed;color:#55706b}
a{color:#0f6b5f}table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #e3ebe7;
padding:.35rem;text-align:start}
"""


def to_html(report: dict) -> str:
    e = html.escape

    def refs(claim):
        return " ".join(
            f'<a href="{e(url)}" title="{e(label)}"><code>{e(ref)}</code></a>'
            for ref, label, url in _refs(report, claim)
        )

    level = report["disposition"]
    unit = "کارت" if report.get("question_budget_unit") == "card" else "سؤال"
    out = [
        f"<!doctype html><html lang='fa' dir='rtl'><head><meta charset='utf-8'><title>TRACE-CAD report</title>"
        f"<style>{_CSS}</style></head><body>",
        "<h1>TRACE-CAD — گزارش قابل ردیابی</h1>",
        f"<small>{e(report['model'].get('model') or 'offline')} · {e(report.get('model_execution', {}).get('status', 'unknown'))}</small>",
        f"<p>{e(report['case'].get('history_fa', ''))}</p><blockquote dir='auto'>{e(report['case']['vignette'])}</blockquote>",
        f"<p><span class='badge {level}'>فوریت: {URGENCY_FA.get(report.get('urgency', ''), LEVEL_FA[level])}</span> "
        f"<span class='badge'>{unit}: {fa_digits(report['question_count'])} از {fa_digits(report.get('question_limit', 5))}</span></p>",
        "<h2>جمع‌بندی تشخیصی</h2>",
    ]
    for c in _by_kind(report, "disposition"):
        out.insert(-1, f"<div class='card {level}'><b>{e(c['text'])}</b><br>{e(c['rationale'])}<br>{refs(c)}</div>")
    for c in _by_kind(report, "diagnostic_statement"):
        out.append(f"<div class='card'><b>{e(c['title'])}:</b> {e(c['text'])}<br><small>{refs(c)}</small></div>")
    out.append("<h2>تشخیص‌های افتراقی</h2><table><tr><th>ترتیب بررسی</th><th>تشخیص</th><th>وضعیت</th></tr>")
    for c in _by_kind(report, "differential"):
        status = compatibility_label(c)
        out.append(f"<tr><td>{fa_digits(c['rank'])}</td><td>{e(c['text'])}</td><td>{status}</td></tr>")
    out.append("</table><h2>قدم‌های بعدی</h2>")
    for step in (1, 2, 3):
        rows = sorted(
            (c for c in _by_kind(report, "action") if c["step"] == step),
            key=lambda c: c["status"] != "recommended",
        )
        if rows:
            out.append(f"<h3>{STEP_FA[step]}</h3>")
        if step == 1 and (note := report.get("question_budget_note_fa")):
            out.append(f"<p>{e(note)}</p>")
        for c in rows:
            cls = "rec" if c["status"] == "recommended" else "cond"
            out.append(
                f"<div class='card {cls}'><b>{e(c['title'])}</b> · {e(_action_label(c))}<br>{e(c['text'])}<br><small>{refs(c)}</small></div>"
            )
    out.append("<h2>توصیه به بیمار</h2><ul>")
    out += [f"<li>{e(c['text'])} <small>{refs(c)}</small></li>" for c in _by_kind(report, "patient_advice")]
    out.append("</ul><h2>عمداً توصیه نشد</h2>")
    out += [
        f"<div class='card no'>✖ {e(c['text'])}<br><small>{e(c['rationale'])}</small></div>"
        for c in _by_kind(report, "not_recommended")
    ]
    if labs := _by_kind(report, "lab_finding"):
        out.append("<h2>یافته‌های آزمایش</h2>")
        out.extend(f"<div class='card'>{e(c['text'])}<br>{refs(c)}</div>" for c in labs)
    out.append("<details><summary>مسیر استناد هر گزاره</summary>")
    for c in report["claims"]:
        out.append(
            f"<p>{e(c['text'])}<br><code>{e(', '.join(c['observations']))} → {e(c['rule_id'])} → {e(c['id'])}</code> · {refs(c)}</p>"
        )
    out.append("</details>")
    out.append("<details><summary>مشاهدات مبنای گزارش</summary>")
    for oid, row in report["observations"].items():
        out.append(f"<p><code>{e(oid)}</code> · {e(_observation_text(row))}</p>")
    out.append("</details>")
    out.append(
        "<h2>ممیزی شواهد (صرفاً بازگویی منابع)</h2><ul>"
        + "".join(
            f"<li>{e(c['id'])}: {e(c['review']['presentation_note_fa'])}</li>"
            for c in report["claims"]
            if c["review"].get("presentation_note_fa")
        )
        + "</ul>"
    )
    out.append("<h2>محدودیت‌ها</h2><ul>" + "".join(f"<li>{e(x)}</li>" for x in report["limitations_fa"]) + "</ul>")
    out.append("<h2>منابع</h2><ul>")
    for sid, s in report["evidence"].items():
        out.append(
            f"<li><a href='{e(s['url'])}'>{e(s['title'])}</a> — {e(s['publisher'])} ({s['year']}) <code>{e(sid)}</code></li>"
        )
    out.append(f"</ul><p><small>SHA-256 {e(report['integrity']['sha256'])}</small></p></body></html>")
    return "\n".join(out)
