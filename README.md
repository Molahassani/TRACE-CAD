# TRACE-CAD 7.0 — Case-specific traceable clinical decision support

> **Research / competition prototype; not a validated medical device.** This system cannot diagnose a patient or replace examination, ECG or professional judgement. In a real emergency, seek local emergency care without waiting for the software.

## دامنه پروژه

در سه شب از هفتهٔ گذشته بیمار با احساس نزدیک به غش، گیجی و ترس از وقوع اتفاق بد از خواب بیدار شده است. زمان بهبود و قطع واقعی هوشیاری نامشخص‌اند. متن اصلی انگلیسی و مسیر اولیه برای بیمار در [راهنمای قابل چاپ](examples/patient_brief.html) آمده است.

هدف: رتبه‌بندی افتراق‌ها، اقدامات مرحله‌ای و شرطی، پرهیز از اقدامات اضافه و ثبت مسیر مشاهده ← قاعده ← ادعا ← گزاره و محل منبع. دو مسیر مسابقه: حداکثر پنج سؤال، یا یک سؤال و نتایج موجود پنل خون. در مسیر بیمار هر بخش با پاسخ مستقل یک سؤال است. گزارش شامل مشاهدات، منابع، نتیجهٔ اجرای مدل و فرم داوری پزشک در رابط کاربری است.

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

```powershell
trace-cad interview --provider haiku
trace-cad demo --provider gemma --answers examples/answers_classic_panic.json --out out/gemma.json
trace-cad demo --answers examples/answers_classic_panic.json --out out/report.json
trace-cad demo --lab --answers examples/answers_critical_potassium.json --out out/lab.json
trace-cad crawl --out runs/review --max-records 300 --snowball --fulltext-limit 15
trace-cad kb-check
trace-cad benchmark --out out/benchmark.json
python -m pytest -q
```

### Architecture

```mermaid
flowchart TD
    V[Fixed vignette] --> S[Session: hard question budget]
    S --> P[Safety screens and trigger-directed interview]
    P --> L[Constrained Planner]
    L --> Q[Question + structured or free-text response]
    Q --> I[Interpreter proposal + human confirmation]
    I --> R[Update heuristic weights and rules]
    R --> E{Emergency or finished?}
    E -- No --> S
    E -- Yes --> C[Traceable report + sensitivity analysis]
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

This source archive excludes `.git`, build artifacts and caches. To retain your history, copy the source changes into your existing checkout, then inspect `git diff`, run tests, and commit. Choose an appropriate licence before public distribution. Never commit patient data, API keys or literature cache.

### Version 7 planning and evaluation

The default patient workflow counts each independently answered part, and stops immediately for ongoing confusion. The displayed English handout uses the initial history only. In the report tab a clinician can record a diagnosis grade (−2 to +2), action credit (0 to 10), and an explicit deduction for unnecessary actions, with claim IDs and a written rationale. The form exports separately against the report checksum. No grade is assigned before review. The report field `model_execution` records successful structured replies and failed calls. A selected model name alone is insufficient evidence of a model run.

The historical adaptive planner evaluates up to three remaining optional cards using a compressed predictive model (three representative outcomes plus residual mass, beam width two). Mandatory safety cards precede it, and a targeted medical screen follows a reported choking awakening. This is a surrogate decision-theoretic objective, not validated patient-outcome utility. The greedy baseline remains available for the synthetic benchmark. The Evidence Verifier audits curated paraphrases in batches and checks exact quoted excerpts; missing/invalid verdicts remain unverified. A bounded correction pass only annotates flagged claims for clinician review; it never rewrites medical advice, removes safety actions, or claims verification of original articles. The benchmark contains public synthetic development fixtures; it is not an official rubric or a held-out clinical test. See [V7 audit](AUDIT.md).
