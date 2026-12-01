# TRACE-CAD 8.0.4 — Case-specific traceable clinical decision support

[گزارش جامع فارسی برای ارائه و داوری](docs/project-report.fa.html) شامل شرح حال، مسیر شرطی بیمار، نقشهٔ کد، شواهد و نتایج ممیزی است.

برای بازسازی گزارش در محیط نصب‌شده، از ریشهٔ مخزن `python scripts/build_project_report.py` را اجرا کنید. سازنده سه نمونه را با پایگاه دانش جاری بازپخش می‌کند و دو راهبرد را روی مجموعهٔ مصنوعی اجرا می‌کند. [نتایج آزمون نسخه](docs/TEST_RESULTS.txt)

> **Research / competition prototype; not a validated medical device.** This system cannot diagnose a patient or replace examination, ECG or professional judgement. In a real emergency, seek local emergency care without waiting for the software.

## دامنه پروژه

در سه شب از هفتهٔ گذشته بیمار با احساس نزدیک به غش، گیجی و ترس از وقوع اتفاق بد از خواب بیدار شده است. زمان بهبود و قطع واقعی هوشیاری نامشخص‌اند. متن اصلی انگلیسی و مسیر اولیه برای بیمار در [راهنمای قابل چاپ](examples/patient_brief.html) آمده است.

هدف: رتبه‌بندی افتراق‌ها، اقدامات مرحله‌ای و شرطی، پرهیز از اقدامات اضافه و ثبت مسیر مشاهده ← قاعده ← ادعا ← گزاره و محل منبع. دو مسیر مسابقه: حداکثر پنج سؤال، یا یک سؤال و نتایج موجود پنل خون. به‌صورت پیش‌فرض هر بخش با پاسخ مستقل یک سؤال است. گزارش شامل مشاهدات، منابع، نتیجهٔ اجرای مدل و فرم داوری پزشک در رابط کاربری است.

## اجرا در Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[ui,test]"
.\.venv\Scripts\python -m streamlit run streamlit_app.py
```

Linux/macOS: `python -m venv .venv && . .venv/bin/activate && pip install -e '.[ui,test]' && streamlit run streamlit_app.py`.

### مدل‌ها

حالت offline برای بازتولید قواعد بدون LLM است، **اجرای مجاز مسابقه با Haiku یا Gemma** باید جداگانه آزموده شود. اطلاعات سلامت را فقط با مجوز و در محیط مناسب به سرویس مدل بفرستید. کلیدها در متغیر محیطی، نه فایل Git. `.env.example` صرفاً الگوست؛ به‌صورت خودکار خوانده نمی‌شود.

```powershell
$env:ANTHROPIC_API_KEY = "YOUR_KEY"
$env:TRACE_HAIKU_MODEL = "claude-haiku-4-5"
# Alternatively, run a compatible local Gemma server and use:
$env:TRACE_GEMMA_PRESET = "vllm" # ollama | openrouter | google | custom
$env:TRACE_GEMMA_MODEL = "google/gemma-4-31B-it"
```

در Streamlit مدل را از sidebar انتخاب کنید. متغیرهای آدرس و کلید Gemma در `.env.example` آمده‌اند. مدل و توانایی JSON Schema را با سرور واقعی تطبیق دهید.

Haiku 4.5 از ابزار ساختاریافته با `strict: true` در API عمومی Anthropic استفاده می‌کند. تنظیمات نمونه‌گیری ۴٫۵ روی ۵٫۵ ارسال نمی‌شود. Gemma به‌طور پیش‌فرض اجرای JSON Schema سمت سرور را لازم می‌داند. حالت آزمایشی `TRACE_GEMMA_ALLOW_DEGRADED=1` در گزارش به‌عنوان اجرای بدون تضمین طرح سمت سرور ثبت می‌شود. تنها پس از انتخاب صریح یک مدل آنلاین، درخواست مدل ارسال می‌شود. [مستندات Anthropic](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)

```powershell
trace-cad interview --provider haiku
trace-cad demo --provider gemma --answers examples/answers_classic_panic.json --out out/gemma.json
trace-cad demo --answers examples/answers_classic_panic.json --out out/report.json
trace-cad demo --lab --answers examples/answers_critical_potassium.json --out out/lab.json
trace-cad crawl --out runs/review --max-records 300 --snowball --fulltext-limit 15
trace-cad kb-check
trace-cad benchmark --out out/benchmark.json
trace-cad pilot --out out/pilot.json
trace-cad anchoring --out out/anchoring.json
trace-cad provider-smoke haiku
trace-cad provider-smoke gemma
trace-cad audit out/report.json
trace-cad replay out/report.json --out out/replayed.json
python -m pytest -q
```

برای دموی مصنوعی با پاسخ متنی آزاد، ابتدا smoke را اجرا کنید. فایل نمونه برای هر کارت یک پاسخ متنی دارد و `demo` تفسیر آن را در گزارش ثبت می‌کند. در مصاحبهٔ تعاملی، ثبت تفسیر به تأیید کاربر نیاز دارد. پرچم `--debug` جزئیات خطا و traceback را نمایش می‌دهد.

```powershell
trace-cad provider-smoke haiku
trace-cad demo --provider haiku --budget-unit card --answers examples/answers_classic_panic_text.json --out out/haiku-text.json
trace-cad audit out/haiku-text.json
trace-cad replay out/haiku-text.json --out out/haiku-replayed.json
```

برای وارد کردن اطلاعاتی که از قبل در پرونده وجود دارند، در Streamlit فایل JSON را در نوار کناری بارگذاری کنید یا در CLI از `--context` استفاده کنید. قالب شامل `observations` برای یافته‌های تأییدشده و `episodes` برای داده‌های جداگانهٔ حمله‌هاست. فایل‌های خروجی ممکن است متن و یافته‌های پرونده را داشته باشند و برای استفادهٔ پژوهشی با دادهٔ مصنوعی‌اند. قالب داده و وضعیت پذیرش در [بازبینی نسخهٔ ۸](docs/V8_ACCEPTANCE.md) است.

### Architecture

```mermaid
flowchart TD
    V[Fixed vignette] --> S[Session: hard question budget]
    S --> P[Safety screens and trigger-directed interview]
    P --> L[Constrained Planner]
    L --> Q[Question + structured or free-text response]
    Q --> I[Interpreter proposal + human confirmation]
    I --> R[Shared report model + deterministic clinical rules]
    R --> E{Emergency or finished?}
    E -- No --> S
    E -- Yes --> D[Independent evidence compatibility]
    D --> C[Traceable report + sensitivity analysis]
    C --> A[Advisory critic + evidence verifier + annotation revision]
    A --> O[JSON / Markdown / HTML]
    X[Multi-source crawler + optional PMC full text] --> H[Human evidence review]
    H -. versioned manual curation .-> K[Knowledge YAML]
    K --> R
```

- `engine`: deterministic question budget, safety checks, conservative uncertainty, ranking, lab checks.
- `agents`: Planner, Interpreter, Critic and advisory Evidence Verifier. The model may suggest questions or answer interpretations; it cannot change clinical rules or add clinical claims.
- `knowledge`: YAML with 11 hypotheses, 10 question cards, a versioned evidence registry; assumptions are uncalibrated. The first question assesses awareness; the next cardiac screen is mandatory in interview mode; uncertain awareness triggers seizure screening. Emergency findings stop the interview.
- `report`: observation and rule IDs, evidence locators, sensitivity under 36 perturbation scenarios, pending human review and hash integrity. Hash and reference resolution do **not** prove medical accuracy.
- `crawler`: PubMed, Europe PMC, Crossref, OpenAlex, Semantic Scholar, guideline search via optional Brave/Tavily. Bounded batches and optional OA JATS retrieval. Review queue contains term-overlap pointers, not semantic entailment. Network discovery does not change patient recommendations.
- `ui`: Persian RTL Streamlit, explicit confirmation, safety banner, trace, sensitivity, literature review and reports.

### Release and review

See [AUDIT.md](AUDIT.md), [Clinical logic](docs/CLINICAL_LOGIC.md), [Review protocol](docs/REVIEW_PROTOCOL.md). No formal clinician validation, calibrated likelihoods, clinical EVSI, judge rubric or validated diagnostic accuracy is claimed. No autonomous changes to medical rules. Some lab thresholds are general screening heuristics; extra raw panel values require local reference ranges and clinical interpretation. The current safety stop is deliberately conservative for this vignette, not a general syncope disposition guideline.

For repository maintenance and release steps see [GitHub handoff](docs/GITHUB_HANDOFF.md). Choose an appropriate licence before public distribution. Never commit patient data, API keys or literature cache.

### Planning and evaluation

The default patient workflow counts each independently answered part, and stops immediately for ongoing confusion. The displayed English handout uses the initial history only. In the report tab a clinician can record a diagnosis grade (−2 to +2), action credit (0 to 10), and an explicit deduction for unnecessary actions, with claim IDs and a written rationale. The form exports separately against the report checksum. No grade is assigned before review. The report field `model_execution` records successful structured replies and failed calls. A selected model name alone is insufficient evidence of a model run.

The default budget unit is `part`. Set `TRACE_BUDGET_UNIT=card` for Streamlit or use `--budget-unit card` with `demo` or `interview` to test counting each card as one question. The organizer's ruling on compound questions is pending. The report records the selected unit and replay uses the recorded value. Under part counting the classic case uses five parts across four cards and the report points to Step 1 for the omitted medication and substance history. Under card counting it fits both the panic features and the medication and substance history. After the safety screens and awakening history, the model can choose the order of those two cards when both fit. Other adaptive decisions use a bounded forecast of ranking, safety and action changes.

The 60-scenario development pilot compares focused and fixed planning. Optional `pilot --provider haiku --provider gemma` adds the assisted workflows and raw models given the same observed input from each assisted interview. The anti-anchoring comparison keeps heuristic scores distinct from visible clinical priorities. Clinical adjudication and validation require independent data and reviewers. See the [research release audit](docs/V8_ACCEPTANCE.md).

در PowerShell 5.1 برای ساخت بستهٔ بازبینی، طرف خواندن و نوشتن را UTF-8 مشخص کنید. در نمونهٔ زیر `$reviewFiles` فهرست مسیرهای انتخاب‌شده است.

```powershell
$reviewFiles | ForEach-Object {
    "===== $_"
    Get-Content -LiteralPath $_ -Raw -Encoding UTF8
} | Out-File -LiteralPath review_bundle.txt -Encoding UTF8
```


### Inference maintenance 8.0.4

- Default neutral prior; historical vignette prior retained only for comparison. No disease probability is claimed.
- Shared normalized reported-answer model; exact one-step forecast, bounded selective continuation and deterministic safety overrides. Unknown/conflicting answers remain neutral.
- Independent, non-exclusive evidence compatibility with explicit risk factors, observed clues and opposing criteria; not derived from the display rank.
- Offline calibration evaluator (not deployed); development/held-out patient-disjoint splits and explicit single-leading-explanation target.

See [inference specification](docs/INFERENCE_MODEL.md), [8.0.4 change log](docs/PATCH_8.0.4.md), [calibration protocol](docs/CALIBRATION_PROTOCOL.md), [test results](docs/TEST_RESULTS.txt), and [historical 8.0.3 patch](docs/PATCH_8.0.3.md). The raw heuristic remains imperfect and calibration is pending independent data. Earlier acceptance reports are historical; no live provider success is recorded.
