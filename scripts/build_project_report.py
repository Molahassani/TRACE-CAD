"""Rebuild the standalone Persian presentation from the KB and audited example exports."""

import json
from html import escape
from pathlib import Path

from trace_cad import __version__
from trace_cad.engine.case import FINDINGS, HISTORY_FA, VIGNETTE
from trace_cad.engine.kb import KnowledgeBase, load
from trace_cad.pilot import run_pilot
from trace_cad.report.builder import replay_report

ROOT = Path(__file__).resolve().parents[1]


def refs(items):
    return " · ".join(f'<a href="#{escape(ref)}"><bdi>{escape(ref)}</bdi></a>' for ref in items)


def registry(kb: KnowledgeBase):
    entries = []
    for source in kb.sources:
        statements = "".join(
            f'<li id="{source.id}.{st.id}"><b>{source.id}.{st.id}</b> · {escape(st.locator)} '
            f"<small>({st.verification})</small><br>{escape(st.text)}</li>"
            for st in source.statements
        )
        entries.append(
            f'<article dir="ltr" lang="en"><h3><a href="{escape(source.url)}">{escape(source.title)}</a></h3>'
            f"<p>{escape(source.publisher)} · {source.updated or source.year}</p><ul>{statements}</ul></article>"
        )
    return "".join(entries)


def example(kb, name, title):
    report = json.loads((ROOT / "examples" / f"report_{name}.json").read_text(encoding="utf-8"))
    replay_report(report, kb)
    disp = next(claim for claim in report["claims"] if claim["kind"] == "disposition")
    questions = "، ".join(kb.question(q).short_fa for q in report["questions"])
    return (
        f"<article><h3>{title}</h3><p>{questions} · {report['question_count']} پاسخ مستقل</p>"
        f"<strong>{escape(disp['text'])}</strong><p>مشاهده <bdi>{', '.join(disp['observations'])}</bdi> ← "
        f"قاعده <bdi>{disp['rule_id']}</bdi> ← {refs(disp['evidence'])}</p>"
        f'<p><a href="../examples/report_{name}.html">گزارش بیمار</a> · '
        f'<a href="../examples/report_{name}.json">رویدادها و داده‌های بازپخش</a></p></article>'
    )


def render():
    kb = load()
    pilot = run_pilot()["summary"]
    pilot_rows = "".join(
        f"<tr><th>{name}</th><td>{s['evaluated']}</td><td>{round(s['undertriage_rate'] * s['evaluated'])}</td>"
        f"<td>{s['budget_violations']}</td><td>{s['must_not_miss_action_recall']:.1%}</td></tr>"
        for name, s in pilot.items()
    )
    examples = "".join(
        example(kb, name, title)
        for name, title in (
            ("classic_panic", "الگوی علامتی پانیک"),
            ("true_syncope", "گزارش قطع واقعی هوشیاری"),
            ("critical_potassium", "پتاسیم ۲ میلی‌مول بر لیتر"),
        )
    )
    spans = "".join(
        f'<tr><td><bdi>{f.id}</bdi></td><td lang="en" dir="ltr">{escape(f.quote)}</td><td>{f.label_fa}</td></tr>'
        for f in FINDINGS
    )
    return f"""<!doctype html>
<html lang="fa" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>پروندهٔ بیداری شبانه | گزارش فنی و بالینی TRACE-CAD</title>
<style>
*{{box-sizing:border-box}}html{{scroll-behavior:smooth}}body{{margin:0;background:#f4f6f5;color:#182f39;font:16px/1.95 Vazirmatn,Tahoma,Arial,sans-serif}}
main{{max-width:1080px;margin:auto;padding:clamp(12px,4vw,48px)}}header,section{{padding:clamp(18px,4vw,40px);margin-bottom:18px;border-radius:16px}}
header{{background:#113f48;color:white;border-bottom:6px solid #61cab5}}header p{{max-width:76ch}}h1{{font-size:clamp(1.7rem,4vw,2.7rem);line-height:1.5;margin:.2em 0}}
section{{background:white;border:1px solid #ccdcd9}}h2,h3{{line-height:1.55}}h2{{margin:0 0 .65em;color:#11555c}}
nav,.cards{{display:flex;flex-wrap:wrap;gap:12px}}nav{{margin:0 0 18px}}nav a{{padding:.24em .85em;background:#dcefeb;border-radius:1em}}
a{{color:#075b62;text-underline-offset:.2em}}article{{border-top:1px solid #d5e0dc;padding:.65rem 0}}article h3{{margin:.2em 0}}
.cards article{{flex:1 1 220px;background:#f3f8f6;padding:1em;border-radius:9px}}aside{{padding:1em;background:#fff2eb;border-inline-start:4px solid #a34a24}}
blockquote,pre{{margin:1em 0;padding:1em;background:#f1f6f6;border-radius:8px}}code,bdi,pre{{direction:ltr;unicode-bidi:isolate;overflow-wrap:anywhere}}
pre{{text-align:left;overflow:auto;line-height:1.7}}table{{width:100%;border-collapse:collapse;font-size:.95em}}th,td{{padding:.55em;border-bottom:1px solid #d8e4e0;text-align:start;vertical-align:top}}
.scroll{{overflow:auto}}li{{margin:.5em 0}}[dir=ltr]{{text-align:left}}:target{{background:#fff3bf}}a:focus-visible,summary:focus-visible{{outline:3px solid #c27020}}
@media print{{main{{max-width:none;padding:0}}body{{background:white;font-size:10pt}}nav{{display:none}}section,header{{border-radius:0;padding:1em}}h2,h3{{break-after:avoid}}article,tr{{break-inside:avoid}}}}
</style><main><header><small><bdi>TRACE-CAD {__version__} · {kb.version}</bdi></small>
<h1>بیداری شبانه با گیجی و احساس غش</h1><p>گزارش بالینی و معماری تصمیم‌یار برای داوری مسابقه · بازبینی ۱ دسامبر ۲۰۲۶</p></header>
<nav aria-label="فهرست"><a href="#case">شرح حال</a><a href="#care">اقدام بعدی</a><a href="#flow">پایپلاین</a><a href="#trace">ردیابی</a><a href="#audit">ممیزی و داوری</a><a href="#sources">منابع</a></nav>
<section id="case"><h2>شرح حال یک‌خطی</h2><p>{HISTORY_FA}</p><blockquote dir="ltr" lang="en">{escape(VIGNETTE)}</blockquote>
<p>برداشت اولیه، سه رویداد شبانهٔ توضیح‌داده‌نشده است. پانیک شبانه یکی از احتمالات است. برای احراز الگوی حمله باید در یک رویداد، موج ناگهانی ترس یا ناراحتی شدید ظرف چند دقیقه به اوج برسد و دست‌کم چهار علامت مشخص وجود داشته باشد. تنها احساس نزدیک به غش به یک علامت قابل‌شمارش نگاشت شده است. گیجی و ترس مبهم از اتفاق بد را نمی‌توان خودبه‌خود دو علامت دیگر شمرد. سن، معاینه، ECG و پاسخ مصاحبه در دست نیست. {refs(["DSM5TR-PANIC.s1", "NICE-CG109.s8"])}</p>
<p>احراز اختلال پانیک به حملات غیرمنتظرهٔ مکرر، دست‌کم یک ماه نگرانی یا تغییر رفتار و بررسی توضیح‌های جسمانی، دارویی و روان‌پزشکی دیگر بستگی دارد. مدت شرح حال حاضر به‌تنهایی سابقهٔ پیش از این هفته را روشن نمی‌کند. <a href="https://www.nimh.nih.gov/health/publications/panic-disorder-when-fear-overwhelms">NIMH، تشخیص اختلال پانیک</a> · {refs(["DSM5TR-PANIC.s2"])}</p></section>
<section id="care"><h2>پاسخ به بیمار و اقدام بعدی</h2>
<aside><strong>اگر هنوز گیج هستید، تنگی نفس شدید یا درد قفسهٔ سینه دارید، یا در حالت درازکش یا حین فعالیت واقعاً بیهوش شدید، همین حالا با اورژانس محلی تماس بگیرید. خودتان رانندگی نکنید.</strong> {refs(["NHS-CONFUSION.s1", "NHS-FAINT.s1", "NHS-PALPITATIONS.s1"])}</aside>
<p>اگر کاملاً به حال عادی برگشته‌اید، امروز برای هماهنگی ویزیت حضوری تماس بگیرید. علت این زمان‌بندی احتیاطی در این پرونده، تکرار سه‌بارهٔ گیجی همراه با احساس غش است. اگر شاهدی بوده، شرح او از پاسخ‌گویی شما و زمان بهبود را همراه ببرید. {refs(["NICE-CG109.s1", "NICE-CG109.s8"])}</p>
<div class="scroll"><table><thead><tr><th>چه یافته‌ای مسیر را تغییر می‌دهد؟</th><th>قدم متناسب</th></tr></thead><tbody>
<tr><td>قطع هوشیاری محتمل یا بازگشت نامعلوم به حالت عادی</td><td>پزشک شرح واقعه، داروها، شاهد، علائم حیاتی و معاینهٔ قلبی و عصبی را بررسی می‌کند. در شک به قطع گذرای هوشیاری، ECG دوازده‌اشتقاقی بخشی از ارزیابی اولیه است. راهنمای CG109 برای افراد ۱۶ سال به بالا است. {refs(["NICE-CG109.s1", "NICE-CG109.s2"])}</td></tr>
<tr><td>قطع هوشیاری همراه ECG غیرطبیعی، سابقهٔ خانوادگی مرگ ناگهانی زیر ۴۰ سال یا علائم خطر قلبی دیگر</td><td>پس از رسیدگی فوری، ارجاع قلبی برای اولویت‌بندی متخصص ظرف ۲۴ ساعت. اگر آریتمی مطرح بماند، نوع پایش با فراوانی رویدادها انتخاب می‌شود. {refs(["NICE-CG109.s3", "NICE-CG109.s4"])}</td></tr>
<tr><td>گیجی پس از حمله، گازگرفتگی زبان یا حرکات طولانی مشاهده‌شده</td><td>شرح شاهد و بررسی اولین تشنج مشکوک؛ پس از تثبیت، ارزیابی متخصص ظرف دو هفته. EEG طبیعی صرع را رد نمی‌کند. {refs(["NICE-CG109.s6", "NICE-NG217.s1", "NICE-NG217.s4"])}</td></tr>
<tr><td>خفگی شبانه یا وقفهٔ تنفسی مشاهده‌شده</td><td>ارزیابی خواب و در صورت اندیکاسیون، تست مناسب آپنه. {refs(["AASM-2017-OSA.s1", "AASM-2017-OSA.s2"])}</td></tr>
<tr><td>سرنخ متابولیک، مثلاً مصرف انسولین</td><td>بررسی قند در ارتباط زمانی با علائم و مرور داروها. در مسیر پنل مسابقه، قندِ اندازه‌گیری‌نشده نامعلوم می‌ماند. {refs(["ADA-2026-HYPO.s1", "ENDO-2009-HYPO.s1"])}</td></tr>
<tr><td>شواهد کافی به نفع پانیک پس از بررسی خطرها</td><td>آموزش و پیگیری؛ در اختلال پانیک تأییدشده، گفت‌وگو دربارهٔ CBT و در صورت اندیکاسیون درمان دارویی با پزشک. شروع دارو، EEG یا تصویربرداری همگانی از این شرح حال قابل استنتاج نیست. {refs(["NICE-CG113.s1", "NICE-CG113.s3", "NICE-CG113.s4", "NICE-CG109.s5"])}</td></tr></tbody></table></div></section>
<section id="flow"><h2>از روایت تا گزارش</h2>
<ol><li><b>ورودی.</b> روایت ثابت و محل دقیق پنج عبارت آن در <code>engine/case.py</code> ثبت می‌شود. اطلاعات موجود پرونده و هر حمله شناسهٔ جداگانه دارند.</li>
<li><b>انتخاب مسیر.</b> برای این شرح حال، مصاحبهٔ حداکثر پنج‌سؤالی انتخاب پیش‌فرض است. سؤال اول دربارهٔ هوشیاری از شروع تا بهبود است. در صورت ادامه، سؤال بعدی خطر قلبی را می‌سنجد. در هوشیاری نامعلوم، نشانه‌های تشنج در اولویت‌اند. در بیداری ناگهانی یا علت بیداری نامشخص با هوشیاری حفظ‌شده و غربال قلبی منفی، شروع و اوج ترس و سپس علائم همان رویداد دو سهم مستقل می‌گیرند. هر خطر اورژانسی می‌تواند مصاحبه را زودتر متوقف کند. {refs(["NICE-CG109.s8", "NICE-CG109.s6", "DSM5TR-PANIC.s1"])}</li>
<li><b>مسیر پنل.</b> یک سؤال هوشیاری و نتایج موجود CBC با افتراق، آهن، کبد و کلیه. واحد، مرجع، کیفیت و پرچم بحرانی در ورودی ساختاریافته بررسی می‌شوند. طبیعی بودن پنل آریتمی، تشنج یا پانیک را تعیین نمی‌کند. {refs(["NICE-CG113.s1", "NICE-CG109.s1"])}</li>
<li><b>نقش مدل.</b> Haiku یا Gemma 4 31B فقط از میان گزینه‌های مجاز پیشنهاد می‌دهد. پاسخ آزاد با نقل‌قول و تأیید کاربر ثبت می‌شود. منتقد و بازبین منبع نقش مشورتی دارند. فراخوانی، مدل، وضعیت اعتبارسنجی، تلاش‌ها و خطا در <code>model_execution</code> می‌مانند.</li>
<li><b>تصمیم و بازپخش.</b> وضعیت یافته‌ها، معیارهای هر حمله، فوریت و اقدام‌ها در موتور قواعد محاسبه می‌شوند. رتبه‌بندی افتراقی برآورد اکتشافی است. JSON شامل ورودی و رویدادهاست؛ HTML و Markdown برای خواندن و ارائه‌اند. فرمان replay انتخاب‌ها را بازاجرا و اثرانگشت بالینی را مقایسه می‌کند.</li></ol>
<h3>نقشهٔ ساختار تحویلی</h3><pre dir="ltr">streamlit_app.py → src/trace_cad/ui/app.py
src/trace_cad/
  cli.py, __main__.py        interview / demo / audit / replay
  engine/                   session, policy, clinical, facts, labs, rules_eval
  knowledge/                questions / hypotheses / rules / evidence (YAML)
  agents/ + llm/            planner, interpreter, critic, provider adapters
  report/                   claims, provenance, source verification, exports
  crawler/                  literature discovery → human review
  benchmark.py, pilot.py    synthetic comparisons
tests/                      unit / clinical / integration
examples/                   inputs and replayable reports
docs/                       review protocol and clinical logic</pre>
<p>جست‌وجوی مقاله‌ها صف بازبینی انسانی می‌سازد. تغییر قاعده به ویرایش پایگاه دانش، کنترل ارجاعات و آزمون مجدد وابسته است. <a href="CLINICAL_LOGIC.md">جدول کامل قواعد و شرایط</a></p></section>
<section id="trace"><h2>یافته، قاعده و مدرک</h2><div class="scroll"><table><tr><th>شناسه</th><th>عبارت دقیق بیمار</th><th>برداشت مجاز</th></tr>{spans}</table></div>
<h3>سه اجرای مصنوعی برای بازرسی مسیر</h3><p>این مثال‌ها پاسخ‌های متفاوتی به شرح حال اضافه می‌کنند. هر سه گزارش در زمان ساخت این صفحه بازپخش شده‌اند.</p><div class="cards">{examples}</div></section>
<section id="audit"><h2>ممیزی و شواهد اجرا</h2><ul>
<li>تریاژ غش واقعی در حالت درازکش یا حین فعالیت به تماس فوری وصل شد. فرض درازکش بودن از روی «شب» مجاز نیست. {refs(["NHS-FAINT.s1"])}</li>
<li>در معیار B، «فقط از همین هفته» ثبت می‌شود؛ ناسازگاری با سابقهٔ یک‌ماهه به بازبینی می‌رود. انکار نگرانی به‌تنهایی تغییر رفتار را رد نمی‌کند. پاسخ متناقض در غربال خطر قلبی نیز سطح پیگیری همان‌روز را حفظ می‌کند.</li>
<li>در قرارداد مفسر، گزینهٔ نامعلوم از خود کارت خوانده می‌شود. پیش‌تر ممکن بود «هنوز گیجم» در درخواست مدل به‌عنوان نامعلوم معرفی شود. فیلترهای پایین‌دست و تأیید کاربر همچنان لازم‌اند.</li>
<li>در بازتفسیر متن، پیشنهاد قبلی از فیلد پاسخ پاک می‌شود اگر متن جدید از آن پشتیبانی نکند. گزارش بیمار به شناسهٔ مشاهدات و منابع توصیه‌ها دسترسی دارد.</li>
<li>تعارض گزارش منع مصرف SSRI با ثبت نبودِ منع مصرف، تصمیم دارویی را تا روشن شدن اختلاف معلق می‌کند. مبدأ هر دو گزارش در پرونده می‌ماند.</li>
<li>در فرم آزمایش، فایل و داده‌های دستی هم‌زمان می‌توانستند باعث حذف خاموش ورودی دستی شوند. چهار گروه آزمایش اکنون واحد و روش ورود مشخص دارند و تعارض ورودی پیش از ثبت اعلام می‌شود.</li>
<li>ممیزی گزارش اکنون دستکاری پرچم اعتبار بالینی خارج از بدنهٔ چک‌سام و تغییر سطح بازبینی منبع را کنترل می‌کند. چک‌سام بدون امضای دیجیتال هویت صادرکننده را اثبات نمی‌کند.</li></ul>
<h3>مقایسه روی مجموعهٔ توسعه</h3><div class="scroll"><table><tr><th>سیاست پرسش</th><th>سناریو</th><th>کم‌برآورد فوریت</th><th>تخطی از سقف</th><th>بازیابی اقدامات ضروری برچسب‌خورده</th></tr>{pilot_rows}</table></div>
<p>نسخهٔ جاری از پیشین خنثی و مدل مشترک پاسخ استفاده می‌کند. ترتیب بررسی بالینی، سازگاری شواهد و وزن برنامه‌ریزی جداگانه‌اند. <a href="INFERENCE_MODEL.md">مدل استنباط</a> · <a href="PATCH_8.0.4.md">گزارش اصلاحات</a> · <a href="TEST_RESULTS.txt">نتایج آزمون واقعی و محدودیت‌ها</a>. اجرای زنده مدل و کالیبراسیون مستقل هنوز تأیید نشده است.</p>
<p>هر دو سیاست روی همان سناریوهای مصنوعی اجرا شده‌اند. برچسب‌ها را توسعه‌دهندگان تعریف کرده‌اند. برای تخمین دقت روی بیمار واقعی، دادهٔ مستقل و نظر پزشکان لازم است. وزن‌های تشخیصی کالیبره نشده‌اند. برای این نسخه اجرای زندهٔ موفق مدل ثبت نشده است؛ کلید Haiku در محیط نبود و سرور Gemma پاسخ نداد.</p>
<p><b>داوری مسابقه.</b> پزشک تشخیص را از ۲− تا ۲+ و اقدامات را تا ۱۰ امتیاز می‌دهد. امتیاز نهایی فرم برابر مجموع این دو منهای جریمهٔ اقدام اضافه است. داور شناسهٔ گزاره، منبع و دلیل را همراه چک‌سام ثبت می‌کند. هیچ نمرهٔ رسمی یا رتبه‌ای به این تحویل تخصیص نیافته است. <a href="REVIEW_PROTOCOL.md">پروتکل داوری</a></p>
<h3>اجرای قابل تکرار در محیط نصب‌شده</h3><pre dir="ltr">python -m streamlit run streamlit_app.py
python -m trace_cad kb-check
python -m trace_cad audit examples/report_classic_panic.json
python -m trace_cad replay examples/report_classic_panic.json --out out/replayed.json
python -m trace_cad provider-smoke haiku
python -m trace_cad demo --provider haiku --answers examples/answers_classic_panic.json --out out/haiku.json
python -m trace_cad pilot --out out/pilot.json
python -m pytest -q</pre><p>برای اجرای Gemma، در دو فرمان مدل نام gemma را جایگزین کنید. فایل .env.example تنظیمات هر سرویس را نشان می‌دهد. <a href="../README.md">راهنمای نصب و اجرا</a></p></section>
<section id="sources"><h2>دفتر شواهد</h2><p>{len(kb.sources)} منبع و {len(kb.statement_refs())} گزارهٔ ثبت‌شده. برای هر گزاره محل مراجعه و نوع بررسی آمده است. page یعنی بررسی صفحه، abstract یعنی چکیده و secondary یعنی اتکا به منبع ثانویه. بازبینی این تحویل بر منابع محوری تریاژ، تشنج و پانیک متمرکز است. مرور نظام‌مند تمام ادبیات یا تأیید مستقل همهٔ گزاره‌ها انجام نشده است.</p>{registry(kb)}</section></main></html>"""


if __name__ == "__main__":
    (ROOT / "docs" / "project-report.fa.html").write_text(render(), encoding="utf-8")
