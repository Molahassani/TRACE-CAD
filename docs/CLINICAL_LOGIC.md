# منطق بالینی TRACE-CAD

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

- **aware**: هوشیاری در حمله → خطر قلبی → علت بیدار شدن → سن، بیماری و دارو/مواد
- **unsure**: هوشیاری در حمله → خطر قلبی → نشانه‌های تشنج → علت بیدار شدن → ترتیب تپش و غش
- **lost**: هوشیاری در حمله
- **delayed_recovery**: هوشیاری در حمله → خطر قلبی → نشانه‌های تشنج → علت بیدار شدن → مدت حمله
- **ongoing_confusion**: هوشیاری در حمله

دروازه‌ی راهبرد در شروع: پنل آزمایش 0.286 واحد تخمینی؛ سؤال‌های جایگزین‌شونده: علت بیدار شدن 0.915، سن، بیماری و دارو/مواد 0.796، نشانه‌های تشنج 0.420، نوع سرگیجه 0.296 ← **interview**

## فرضیه‌ها

| شناسه | نام | گروه | پیشین تاریخی (نه پیش‌فرض) | شدت | منابع |
|---|---|---|---|---|---|
| `npa` | حملات پانیک شبانه (Nocturnal panic attacks) | primary | 0.36 | 0.35 | `CRASKE-2005.s1`, `CRASKE-2005.s2`, `DSM5TR-PANIC.s1` |
| `arrhythmia` | آریتمی قلبی (برادی/تاکی‌آریتمی، کانالوپاتی‌هایی مثل بروگادا یا QT طولانی، WPW) | must_not_miss | 0.13 | 1.00 | `ESC-2018-SYNCOPE.s1`, `AAFP-2022-ANXIETY.s3`, `AAFP-2022-ANXIETY.s2` |
| `reflex_orthostatic` | پرسنکوپ/سنکوپ رفلکسی یا وضعیتی (وازوواگال، حین ادرار، افت فشار وضعیتی) | secondary | 0.08 | 0.45 | `NICE-CG109.s7`, `ESC-2018-SYNCOPE.s2`, `AAFP-2017-SYNCOPE.s1` |
| `sleep_breathing` | اختلال تنفسی خواب (آپنه انسدادی خواب؛ کمتر شایع: ریفلاکس/لارنگواسپاسم شبانه) | secondary | 0.10 | 0.45 | `CRASKE-2005.s2`, `AASM-2017-OSA.s1` |
| `seizure` | تشنج شبانه (صرع هیپرموتور مرتبط با خواب، تشنج لوب تمپورال با ترس ایکتال) | must_not_miss | 0.05 | 0.80 | `TINUPER-2016-SHE.s1`, `NICE-CG109.s6` |
| `nightmare_ptsd` | کابوس/بیداری ناشی از رؤیا (اختلال کابوس، PTSD) | secondary | 0.07 | 0.30 | `CRASKE-2005.s2`, `AASM-2018-NIGHTMARE.s1` |
| `substance` | علت دارویی/مواد (کافئین یا انرژی‌زا، محرک‌ها، ترک الکل یا آرام‌بخش، داروی جدید) | secondary | 0.08 | 0.45 | `AAFP-2022-ANXIETY.s1`, `NICE-CG113.s2`, `MERCK-PANIC.s1` |
| `hypoglycemia` | افت قند شبانه (در مصرف انسولین یا سولفونیل‌اوره) | conditional | 0.03 | 0.70 | `ADA-2026-HYPO.s1`, `ADA-2026-HYPO.s2` |
| `thyrotoxicosis` | پرکاری تیروئید | conditional | 0.03 | 0.40 | `AAFP-2022-ANXIETY.s1`, `AAFP-2022-ANXIETY.s3` |
| `vestibular` | سرگیجه‌ی وضعیتی خوش‌خیم (BPPV) با واکنش اضطرابی | conditional | 0.04 | 0.15 | `AAO-2017-BPPV.s1` |
| `anemia` | کم‌خونی (به‌عنوان عامل تشدیدکننده‌ی سرگیجه/تپش) | conditional | 0.03 | 0.30 | `AAFP-2023-SYNCOPE.s2` |

## بانک سؤال

### `awareness` — هوشیاری در حمله

**سؤال:** کدام گزینه وضعیت هوشیاری شما را از شروع حمله تا بهبود بهتر توصیف می‌کند؟

**چرا:** مهم‌ترین گره‌ی تصمیم: ازدست‌رفتن واقعی هوشیاری با وضعیت بدنی نامشخص (سنکوپ/تشنج) یک یافته‌ی پرخطر است و مسیر را اورژانسی می‌کند؛ در پانیک، هوشیاری حفظ می‌شود و فقط «احساس» غش وجود دارد.

**منابع:** `NICE-CG109.s1`, `NICE-CG109.s8`, `NHS-CONFUSION.s1`, `ESC-2018-SYNCOPE.s1`, `AAFP-2017-SYNCOPE.s1`

- بخش `state` (single): `lost` واقعاً بیهوش شدم یا شاهدی دید که پاسخ نمی‌دادم · `aware` هوشیار ماندم و بعد از حمله به حالت عادی برگشتم · `unsure` مطمئن نیستم / تنها بودم و کسی ندید · `delayed_recovery` پس از پایان حمله مدتی گیج ماندم، ولی اکنون به حالت عادی برگشته‌ام · `lost_delayed_recovery` بیهوش شدم و بعد از به هوش آمدن مدتی گیج ماندم، اکنون بهترم · `ongoing_confusion` هنوز گیجم یا هوشیاری‌ام به حالت عادی برنگشته است

### `awakening` — علت بیدار شدن

**سؤال:** چه چیزی در شروع حمله توجه شما را جلب کرد؟

**چرا:** پانیک شبانه از خواب غیر REM و بدون رؤیا رخ می‌دهد و از کابوس، آپنه‌ی خواب و بیداری ناشی از رؤیا متمایز است؛ شروع با برخاستن یا ادرار به سنکوپ وضعیتی/ موقعیتی و شروع با غلت زدن به BPPV اشاره دارد.

**منابع:** `CRASKE-2005.s2`, `NICE-CG109.s7`, `AASM-2017-OSA.s1`, `AAO-2017-BPPV.s1`, `NREM-PARASOMNIA-2023.s1`, `SLEEP-PARALYSIS-2016.s1`

- بخش `trigger` (single): `nightmare` با کابوس یا خواب ترسناکی که یادم هست · `choking` با خفگی، نفس‌نفس زدن یا قطع نفس (یا خروپف شدید) · `sudden` بی‌دلیل و ناگهانی، بدون خواب دیدن · `positional` با تغییر وضعیت، نوع حرکت معلوم نیست · `standing` با برخاستن از تخت یا ادرار کردن · `rolling` با غلت زدن در تخت یا چرخاندن سر · `sleep_paralysis` هنگام بیداری هوشیار بودم اما موقتاً نمی‌توانستم حرکت کنم · `confused_arousal` با گیجی و بیداری ناقص از خواب برخاستم · `unknown` نمی‌دانم

### `panic_features` — الگو و علائم حمله

**سؤال:** یک حمله مشخص را در نظر بگیرید که در آن احساس غش داشتید. آیا موج ترس یا ناراحتی شدید ناگهانی آمد و ظرف چند دقیقه به اوج رسید؟ در همان حمله کدام‌یک از نشانه‌های فهرست‌شده همراه احساس غش بود؟

**چرا:** حمله‌ی پانیک طبق DSM-5-TR موجی ناگهانی است که ظرف چند دقیقه به اوج می‌رسد و دست‌کم ۴ علامت از ۱۳ علامت دارد؛ «احساس غش» در شرح حال وجود دارد، پس دست‌کم ۳ علامت دیگر لازم است. درد قفسه سینه یا تنگی نفس هم برای ایمنی ثبت می‌شود.

**منابع:** `DSM5TR-PANIC.s1`, `AAFP-2022-ANXIETY.s2`

- بخش `onset` (single): `abrupt` بله، ترس یا ناراحتی شدید ناگهانی آمد و ظرف چند دقیقه به اوج رسید · `gradual` نه، شروع تدریجی بود · `late_peak` شروع ناگهانی بود، ولی اوج پس از چند دقیقه بود · `no_intense` موج ترس یا ناراحتی شدید نداشتم · `unknown` یادم نیست
- بخش `symptoms` (count): `palpitations` تپش قلب یا ضربان تند · `sweating` تعریق · `trembling` لرزش · `dyspnea` احساس تنگی نفس · `choking_sx` احساس خفگی · `chest_pain` درد یا فشار قفسه سینه · `nausea` تهوع یا ناراحتی شکم · `heat_chills` گر گرفتن یا لرز · `paresthesia` گزگز یا بی‌حسی · `derealization` احساس غیرواقعی بودن یا جدا شدن از خود · `fear_control` ترس از دست دادن کنترل یا دیوانه شدن · `fear_dying` ترس از مردن · `none` هیچ‌کدام · `unknown` یادم نیست

### `background` — سن، بیماری و دارو/مواد

**سؤال:** چند سال دارید، و آیا بیماری زمینه‌ای دارید یا دارو یا ماده‌ای مصرف می‌کنید (یا اخیراً قطع کرده‌اید)؟ مثلاً دیابت با انسولین یا قرص قند، تیروئید، صرع، آسم یا ریفلاکس، قهوه/چای پررنگ یا انرژی‌زای زیاد، الکل یا داروی آرام‌بخش و خواب‌آور، مواد محرک، یا داروی تازه.

**چرا:** تشخیص پانیک مستلزم رد علت دارویی/مواد و بیماری طبی (مثل پرکاری تیروئید) است و NICE دریافت سابقه‌ی شخصی و خوددرمانی را جزء فرایند تشخیص می‌داند؛ سن بالا احتمال علت قلبی را بالا می‌برد و شروع پانیک را آتیپیک می‌کند.

**منابع:** `AAFP-2022-ANXIETY.s1`, `NICE-CG113.s2`, `ADA-2026-HYPO.s1`, `ESC-2018-SYNCOPE.s1`

- بخش `age` (single): `lt40` کمتر از ۴۰ سال · `from40to59` ۴۰ تا ۵۹ سال · `ge60` ۶۰ سال یا بیشتر · `unknown` نگفت
- بخش `conditions` (multi): `insulin_su` دیابت با انسولین یا قرص پایین‌آورنده‌ی قند · `thyroid` بیماری تیروئید یا مصرف قرص تیروئید · `epilepsy` سابقه‌ی صرع یا تشنج · `asthma_reflux` آسم یا ریفلاکس شبانه · `caffeine` قهوه، چای پررنگ یا انرژی‌زای زیاد · `alcohol_sedative` مصرف یا قطع اخیر الکل یا داروی آرام‌بخش/خواب‌آور · `stimulants` مواد محرک (آمفتامین، شیشه، کوکائین، ریتالین) یا حشیش · `new_medication` داروی تازه (مثلاً ضدافسردگی، اسپری آسم، ضداحتقان، کورتون، داروی فشار) · `none` هیچ‌کدام · `unknown` نامشخص

### `cardiac_risk` — خطر قلبی

**سؤال:** کدام‌یک از نشانه‌ها یا سوابق خطر قلبی فهرست‌شده دربارهٔ شما صدق می‌کند؟

**چرا:** بیماری ساختاری قلب، سابقه‌ی خانوادگی مرگ ناگهانی زیر ۴۰ سال و علائم حین فعالیت، معیارهای خطر بالا هستند و ارجاع قلبی ظرف ۲۴ ساعت را لازم می‌کنند؛ «تپش ناگهانی که بلافاصله به غش برسد» نیز معیار خطر بالاست. کانالوپاتی‌هایی مثل بروگادا و QT طولانی ممکن است رویداد شبانه بدهند.

**منابع:** `NICE-CG109.s3`, `ESC-2018-SYNCOPE.s1`

- بخش `risk` (multi): `current_danger` اکنون درد قفسه سینه یا تنگی نفس شدید یا اختلال هوشیاری دارم · `structural` بیماری قلبی شناخته‌شده در خودم · `family_scd` مرگ ناگهانی زیر ۴۰ سال یا بیماری ارثی قلب در خانواده · `exertional` احساس غش یا تنگی نفس با فعالیت · `palp_first` اول تپش ناگهانی قلب آمد، بعد احساس غش · `none` هیچ‌کدام · `unknown` نمی‌دانم

### `palpitation_onset` — ترتیب تپش و غش

**سؤال:** آیا قبل از اینکه احساس غش و ترس بیاید، ناگهان قلبتان شروع به تپیدن تند یا نامنظم کرد (یعنی تپش اول بود)، یا تپش بعد از ترس آمد؟

**چرا:** «تپش ناگهانی که بلافاصله به غش منجر شود» از معیارهای خطر بالای سنکوپ قلبی است؛ تپشِ بعد از ترس بیشتر با پانیک سازگار است ولی آریتمی را رد نمی‌کند.

**منابع:** `ESC-2018-SYNCOPE.s1`, `ESC-2018-SYNCOPE.s3`

- بخش `sequence` (single): `palp_first` اول تپش آمد، بعد احساس غش و ترس · `palp_after` اول ترس بود، تپش بعدش آمد · `no_palp` تپش قلب نداشتم · `unknown` متوجه نشدم

### `seizure_signs` — نشانه‌های تشنج

**سؤال:** شما یا شاهد حمله کدام‌یک از این نشانه‌ها را مشاهده کردید؟

**چرا:** گاز گرفتن زبان، گیجی پس از حمله، حرکات تکانی طول‌کشیده، وضعیت غیرعادی بدن و دژاوو از ویژگی‌های تشنج‌اند و ارجاع سریع به متخصص صرع را لازم می‌کنند.

**منابع:** `NICE-CG109.s6`, `NICE-NG217.s1`, `TINUPER-2016-SHE.s1`

- بخش `signs` (multi): `tongue_bite` گاز گرفتن زبان · `incontinence` بی‌اختیاری ادرار · `post_confusion` گیجی و منگی طول‌کشیده بعد از حمله · `jerking` حرکات تکانی طولانی یا وضعیت غیرعادی بدن (به گفته‌ی شاهد) · `deja_vu` حس «قبلاً دیده‌ام» پیش از حمله · `none` هیچ‌کدام · `unknown` نمی‌دانم / شاهدی نبود

### `pattern_history` — سابقه و نگرانی

**سؤال:** پیش از این هفته چه سابقه‌ای از چنین حمله‌هایی داشتید؟ نگرانی مداوم یا تغییر رفتار به علت این حمله‌ها چه مدت ادامه داشته است؟

**چرا:** برای اختلال پانیک، حملات مکرر غیرمنتظره و دست‌کم یک ماه نگرانی پایدار یا تغییر رفتار لازم است؛ این پاسخ بین «حمله‌ی پانیک» و «اختلال پانیک» تمایز می‌گذارد.

**منابع:** `DSM5TR-PANIC.s2`, `CRASKE-2005.s1`

- بخش `prior_attacks` (single): `daytime_too` بله، در طول روز هم حمله داشته‌ام · `night_before` قبلاً هم فقط شب‌ها داشته‌ام · `first_time` نه، فقط همین هفته · `unknown` نامشخص
- بخش `worry` (single): `month_plus` دست‌کم یک ماه است که نگران حملهٔ بعدی هستم یا به علت حمله‌ها رفتارم تغییر کرده است · `recent` نگرانی یا تغییر رفتار ناشی از حمله‌ها فقط از همین هفته شروع شده است · `no_worry` نه، نگرانی خاصی ندارم · `unknown` نامشخص

### `dizziness_quality` — نوع سرگیجه

**سؤال:** اگر هنگام حمله احساس ناپایداری داشتید، چه حسی بود: چرخش اتاق، یا سبکی سر و سیاهی رفتن چشم مثل اینکه دارید غش می‌کنید، یا بیشتر عدم تعادل؟

**چرا:** سرگیجه‌ی چرخشی با غلت زدن به BPPV اشاره دارد؛ سبکی سر و سیاهی رفتن چشم (پرسنکوپ) مسیر ارزیابی سنکوپ/قلبی را حفظ می‌کند.

**منابع:** `AAO-2017-BPPV.s1`, `AAFP-2017-SYNCOPE.s1`

- بخش `quality` (single): `spinning` اتاق دور سرم می‌چرخید · `lightheaded` سبکی سر و سیاهی رفتن چشم · `unsteady` بیشتر عدم تعادل · `unknown` نمی‌توانم توضیح دهم

### `duration` — مدت حمله

**سؤال:** هر حمله تقریباً چقدر طول کشید تا کاملاً حالتان سر جایش بیاید؟

**چرا:** مدت تا بهبود کامل به افتراق کمک می‌کند. زمان اوج علائم و بهبود بعد از غذا جداگانه ثبت می‌شوند.

**منابع:** `DSM5TR-PANIC.s1`, `TINUPER-2016-SHE.s1`

- بخش `length` (single): `seconds` کمتر از ۲ دقیقه · `two_to_five` از ۲ تا کمتر از ۵ دقیقه · `minutes` از ۵ تا کمتر از ۳۰ دقیقه · `thirty_to_sixty` از ۳۰ تا کمتر از ۶۰ دقیقه · `long` ۶۰ دقیقه یا بیشتر · `unknown` یادم نیست

## فوریت

همهٔ قواعد مرتبط ثبت می‌شوند. بالاترین فوریت و کوتاه‌ترین مهلت اولویت دارند.

| قاعده | سطح | مهلت به ساعت | مبنا | شرط | منابع |
|---|---|---|---|---|---|
| `DISP-HIGH-RISK-FAINT` | `emergency_now` · برای غش در حالت درازکش یا حین فعالیت همین حالا با اورژانس محلی تماس بگیرید | 0 | راهنما | هرکدام: `safety.tloc_supine`, `safety.tloc_exertion` · هیچ‌کدام: `context.high_risk_tloc_recent_fully_recovered` | `NHS-FAINT.s1` |
| `DISP-HIGH-RISK-FAINT-RESOLVED` | `emergency_same_day` · ارزیابی فوری بیمارستانی امروز برای غش پرخطر اخیر | 24 | سیاست پرونده | همه: `context.high_risk_tloc_recent_fully_recovered` · هرکدام: `safety.tloc_supine`, `safety.tloc_exertion` | `ESC-2018-SYNCOPE.s1`, `ESC-2018-SYNCOPE.s5` |
| `DISP-INCOMPLETE-RECOVERY` | `emergency_now` · همین حالا با اورژانس محلی تماس بگیرید | 0 | سیاست پرونده | هرکدام: `awareness.state=ongoing_confusion`, `cardiac_risk.risk=current_danger`, `safety.ongoing_confusion`, `safety.current_danger` | `NHS-CONFUSION.s1`, `NICE-CG109.s8`, `NHS-FAINT.s1`, `NHS-PALPITATIONS.s1` |
| `DISP-ONGOING-SEIZURE` | `emergency_now` · همین حالا برای تشنج در جریان با اورژانس محلی تماس بگیرید | 0 | سیاست پرونده | همه: `safety.ongoing_seizure` | `NICE-NG217-EMERGENCY.s1`, `NHS-FAINT.s1` |
| `DISP-SEVERE-HYPOGLYCEMIA` | `emergency_now` · همین حالا برای افت قند شدید گزارش‌شده کمک فوری پزشکی بگیرید | 0 | سیاست پرونده | همه: `safety.hypoglycemia_critical` | `ADA-2026-HYPO.s2`, `ENDO-2009-HYPO.s1` |
| `DISP-LAB-CRITICAL` | `emergency_now` · ارزیابی فوری بیمارستانی برای اختلال شدید الکترولیت | 0 | سیاست پرونده | هرکدام: `lab.potassium_critical`, `lab.sodium_critical` | `AAFP-2023-K.s1`, `UKKA-2026-K.s1`, `NHS-NA.s1`, `YUN-HYPERNA-2023.s1` |
| `DISP-ACTIVE-BLEEDING` | `emergency_now` · همین حالا برای خون‌ریزی قابل‌توجه یا ناپایداری علائم حیاتی با اورژانس محلی تماس بگیرید | 0 | سیاست پرونده | هرکدام: `safety.significant_ongoing_bleeding`, `safety.hemodynamic_instability` | `NICE-CG141.s1` |
| `DISP-ANEMIA-HIGH-RISK` | `emergency_same_day` · امروز برای ارزیابی بیمارستانی هموگلوبین پایین همراه با عامل خطر یا احتمال خون‌ریزی اقدام کنید | 24 | سیاست پرونده | هرکدام: `lab.hb_very_low`, `severe_anemia_with_risk`, `safety.suspected_active_blood_loss` | `WHO-HB-2024.s2`, `NICE-CG141.s1` |
| `DISP-ANEMIA-SEVERE` | `prompt_in_person` · امروز برای ارزیابی حضوری هموگلوبین در محدودهٔ کم‌خونی شدید اقدام کنید | 24 | سیاست پرونده | همه: `lab.anemia_severe` | `WHO-HB-2024.s2` |
| `DISP-LAB-FLAG` | `emergency_same_day` · همین حالا با تیم درمان برای تطبیق هشدار بحرانی تماس بگیرید | 24 | سیاست پرونده | همه: `lab.critical_flag_pending` | `AAFP-2023-K.s1`, `UKKA-2026-K.s1`, `NHS-NA.s1` |
| `DISP-EMERGENCY` | `emergency_same_day` · ارزیابی اورژانسی امروز (اورژانس بیمارستان) | 24 | سیاست پرونده | هرکدام: `tloc_reported`, `risk_unsure_tloc_plus_cardiac_flag` | `ESC-2018-SYNCOPE.s1`, `NICE-CG109.s3`, `NHS-FAINT.s1` |
| `DISP-SELF-HARM` | `emergency_now` · تماس فوری با اورژانس محلی برای خطر فعلی خودآسیبی | 0 | سیاست پرونده | همه: `safety.immediate_self_harm_risk` | `NICE-NG225.s1` |
| `DISP-ALCOHOL-WITHDRAWAL` | `emergency_now` · ارزیابی فوری بیمارستانی برای علائم شدید ترک الکل | 0 | راهنما | همه: `safety.unstable_alcohol_withdrawal` | `NICE-CG100.s1` |
| `DISP-CARDIAC-REFERRAL` | `urgent_specialist` · ارجاع قلبی با اولویت‌گذاری متخصص ظرف ۲۴ ساعت | 24 | راهنما | همه: `cardiac_referral_24h` | `NICE-CG109.s3`, `NICE-CG109.s8` |
| `DISP-LAB-ABNORMAL` | `prompt_in_person` · بازبینی حضوری زودهنگام یافته آزمایشگاهی | — | سیاست پرونده | هرکدام: `lab.potassium_abnormal`, `lab.sodium_abnormal` | `AAFP-2023-K.s1`, `UKKA-2026-K.s1`, `NHS-NA.s1`, `YUN-HYPERNA-2023.s1` |
| `DISP-RECOVERY-UNCERTAIN` | `prompt_in_person` · امروز برای ارزیابی حضوری اقدام کنید | 24 | سیاست پرونده | هرکدام: `awareness.state=unsure`, `awareness.state=conflicting`, `awareness.state=delayed_recovery`, `safety.delayed_recovery` | `NICE-CG109.s8`, `NICE-CG109.s6` |
| `DISP-PROMPT` | `prompt_in_person` · ویزیت حضوری ظرف ۲۴ تا ۴۸ ساعت | 48 | سیاست پرونده | هرکدام: `palpitation_first`, `cardiac_risk.risk=family_scd`, `cardiac_risk.risk=exertional`, `cardiac_risk.risk=structural`, `safety.ecg_abnormal`, `age_ge60`, `seizure_feature_present`, `chest_symptom_in_episode`, `background.conditions=insulin_su`, `safety.uses_insulin_or_sulfonylurea`, `safety.hypoglycemia_suspected`, `safety.acute_alcohol_withdrawal` | `ESC-2018-SYNCOPE.s1`, `NICE-CG109.s3`, `NICE-NG217.s1`, `AAFP-2022-ANXIETY.s2` |
| `DISP-LAB-UNSCREENED` | `prompt_in_person` · امروز برای بررسی حضوری تماس بگیرید | 24 | سیاست پرونده | همه: `cardiac_screen_unassessed` | `NICE-CG109.s8`, `NICE-CG109.s1`, `NICE-CG113.s1` |
| `DISP-CARDIAC-UNKNOWN` | `prompt_in_person` · امروز برای بررسی حضوری تماس بگیرید | 24 | سیاست پرونده | هرکدام: `cardiac_risk.risk=unknown`, `cardiac_risk.risk=conflicting` | `NICE-CG109.s1`, `NICE-CG109.s2`, `ESC-2018-SYNCOPE.s1` |
| `DISP-UNSCREENED` | `prompt_in_person` · امروز برای ارزیابی حضوری تماس بگیرید | 24 | سیاست پرونده | هیچ‌کدام: `asked:awareness` | `NICE-CG109.s1`, `NICE-CG109.s8` |
| `DISP-SOON` | `routine_followup` · ویزیت حضوری غیر اورژانسی ظرف چند روز (حداکثر یک هفته) | 168 | سیاست پرونده | همیشه | `AAFP-2022-ANXIETY.s2`, `NICE-CG113.s1` |

## برنامه

| قاعده | گام | عنوان | مهلت مستقل به ساعت | شرط فعال شدن | منابع |
|---|---|---|---|---|---|
| `P1-ASSESS` | 1 | ارزیابی بالینی اولیه | — | همیشه | `NICE-CG109.s1`, `AAFP-2023-SYNCOPE.s1`, `AAFP-2017-SYNCOPE.s1`, `NICE-CG113.s2` |
| `P1-ECG` | 1 | نوار قلب ۱۲ اشتقاقی | — | همیشه | `NICE-CG109.s2`, `AAFP-2022-ANXIETY.s2`, `NICE-CG113.s1` |
| `P1-GLUCOSE` | 1 | قند خون مویرگی | — | هرکدام: `background.conditions=insulin_su`, `safety.uses_insulin_or_sulfonylurea`, `safety.hypoglycemia_suspected` | `ADA-2026-HYPO.s1`, `ADA-2026-HYPO.s2`, `NICE-CG109.s9`, `ENDO-2009-HYPO.s1` |
| `P2-CARDIO-URGENT` | 2 | ارجاع فوری قلب | 24 | همه: `cardiac_referral_24h` | `NICE-CG109.s3`, `ESC-2018-SYNCOPE.s1`, `AAFP-2023-SYNCOPE.s3` |
| `P2-AMBULATORY-ECG` | 2 | پایش سرپایی ریتم | — | همه: `context.initial_cardiac_assessment_complete`, `context.rhythm_monitor_indicated`, `context.outpatient_monitor_safe` | `NICE-CG109.s4`, `ESC-2018-SYNCOPE.s3` |
| `P2-INPATIENT-ECG` | 2 | بررسی نیاز به پایش ریتم در بیمارستان | — | هرکدام: `risk_unsure_tloc_plus_cardiac_flag`, `safety.tloc_supine`, `safety.tloc_exertion`, `cardiac_referral_24h` | `ESC-2018-SYNCOPE.s4` |
| `P2-SLEEP` | 2 | ارزیابی تخصصی خواب | — | همه: `sleep_breathing_clue` | `AASM-2017-OSA.s1`, `AASM-2017-OSA.s2`, `CRASKE-2005.s3`, `TERZAGHI-2014-NFLE.s1` |
| `P2-SLEEP-PSG` | 2 | پلی‌سومنوگرافی در آزمایشگاه خواب | — | همه: `sleep_breathing_clue` · هرکدام: `safety.hsat_negative_or_inconclusive`, `safety.sleep_comorbidity` | `AASM-2017-OSA.s3` |
| `P2-NEURO` | 2 | ارجاع سریع مغز و اعصاب | 336 | هرکدام: `seizure_feature_present` | `NICE-CG109.s6`, `NICE-NG217.s1`, `NICE-NG217.s2`, `NICE-NG217.s3`, `NICE-NG217.s4` |
| `P2-NIGHTMARE` | 2 | بررسی کابوس و تروما | — | همه: `awakening.trigger=nightmare` | `CRASKE-2005.s2`, `AASM-2018-NIGHTMARE.s1`, `AASM-2018-NIGHTMARE.s2` |
| `P2-SUBSTANCE` | 2 | اصلاح عامل دارویی/مواد | — | هرکدام: `background.conditions=caffeine`, `background.conditions=alcohol_sedative`, `safety.substance_timing_clue`, `background.conditions=stimulants`, `background.conditions=new_medication` | `AAFP-2022-ANXIETY.s1`, `AAFP-2022-ANXIETY.s3`, `NHS-PALPITATIONS.s2` |
| `P2-ALCOHOL-WITHDRAWAL` | 2 | ارزیابی تخصصی ترک حاد الکل | — | هرکدام: `safety.acute_alcohol_withdrawal`, `safety.unstable_alcohol_withdrawal` | `NICE-CG100.s1`, `NICE-CG100.s2` |
| `P2-THYROID` | 2 | آزمایش هدفمند تیروئید | — | هرکدام: `background.conditions=thyroid`, `context.thyroid_suspected`, `context.unexplained_anxiety_after_initial_assessment` | `AAFP-2022-ANXIETY.s1`, `AAFP-2022-ANXIETY.s3`, `MERCK-PANIC.s1`, `NICE-NG145.s1` |
| `P2-RENAL-REVIEW` | 2 | بازبینی نتیجهٔ کلیه | — | همه: `lab.renal_impairment` | `KDIGO-2024-CKD.s1` |
| `P2-ANEMIA-REVIEW` | 2 | بررسی هدفمند هموگلوبین پایین و احتمال از دست دادن خون | — | هرکدام: `lab.anemia`, `safety.suspected_active_blood_loss`, `safety.significant_ongoing_bleeding` | `WHO-HB-2024.s2`, `NICE-CG141.s1` |
| `P2-HEPATIC-REVIEW` | 2 | بازبینی یافتهٔ کبدی ثبت‌شده | — | هرکدام: `lab.transaminases_raised`, `lab.bilirubin_raised` | `ACG-2017-LIVER.s1` |
| `P2-ORTHOSTATIC` | 2 | مدیریت علت وضعیتی/موقعیتی | — | هرکدام: `awakening.trigger=standing`, `context.standing_trigger` · هیچ‌کدام: `dizziness_quality.quality=spinning` | `NICE-CG109.s7`, `ESC-2018-SYNCOPE.s2`, `AAFP-2023-SYNCOPE.s1` |
| `P2-BPPV` | 2 | بررسی BPPV | — | همه: `positional_vertigo_pattern` | `AAO-2017-BPPV.s1` |
| `P2-PARASOMNIA` | 2 | افتراق پاراسومنیا و فلج خواب | — | هرکدام: `awakening.trigger=sleep_paralysis`, `awakening.trigger=confused_arousal` | `NREM-PARASOMNIA-2023.s1`, `SLEEP-PARALYSIS-2016.s1` |
| `P2-PANIC` | 2 | ارزیابی علت الگوی پانیک | — | هرکدام: `panic_pathway_active` | `NICE-CG113.s1`, `DSM5TR-PANIC.s1`, `DSM5TR-PANIC.s2` |
| `P2-MENTAL-HEALTH-ASSESSMENT` | 2 | ارزیابی سلامت روان و اختلالات همراه | — | هرکدام: `panic_pathway_active`, `panic_disorder_established`, `context.mental_health_concern` | `NICE-CG113.s7`, `NICE-NG225.s1` |
| `P2-PANIC-CBT` | 2 | بررسی گزینه‌های روان‌درمانی | — | همه: `panic_disorder_established` | `NICE-CG113.s3`, `DSM5TR-PANIC.s2` |
| `P2-PANIC-MEDICATION` | 2 | تصمیم مشترک دربارهٔ درمان دارویی | — | همه: `panic_pharmacotherapy_eligible` | `NICE-CG113.s4`, `NICE-CG113.s6`, `FDA-SERTRALINE.s1` |
| `P3-FOLLOWUP` | 3 | پیگیری | — | همیشه | `NICE-CG109.s1`, `NHS-PALPITATIONS.s2` |

## اقدامات عمداً توصیه‌نشده

| قاعده | اقدام | مگر | منابع |
|---|---|---|---|
| `X-BROAD-LABS` | درخواست پنل آزمایش جدید و گسترده بدون اندیکاسیون. نتیجهٔ موجود را براساس واحد و شرایط نمونه مرور کنید. | هرکدام: `lab_route_selected` | `AAFP-2023-SYNCOPE.s2`, `AAFP-2017-SYNCOPE.s1`, `NICE-CG113.s1` |
| `X-NEUROIMAGING` | CT یا MRI مغز به‌صورت روتین | هرکدام: `seizure_feature_present`, `safety.focal_neurology`, `safety.head_injury` | `AAFP-2017-SYNCOPE.s1` |
| `X-EEG` | EEG روتین | هرکدام: `seizure_feature_present` | `NICE-CG109.s5`, `NICE-NG217.s3` |
| `X-TILT` | تست تیلت پیش از ارزیابی اولیه و پایش ریتم | — | `NICE-CG109.s5` |
| `X-ECHO` | اکوکاردیوگرافی روتین بدون شک به بیماری ساختاری | هرکدام: `cardiac_risk.risk=structural`, `safety.heart_failure`, `safety.cardiac_murmur` | `AAFP-2023-SYNCOPE.s3` |
| `X-CAROTID` | داپلر کاروتید روتین برای بررسی غش | هرکدام: `safety.focal_neurology` | `AAFP-2023-SYNCOPE.s4` |
| `X-SLEEP-STUDY` | مطالعهٔ خواب روتین در غیاب سرنخ یا اندیکاسیون مشخص اختلال خواب | هرکدام: `sleep_breathing_clue`, `seizure_feature_present`, `safety.sleep_comorbidity` | `AASM-2017-OSA.s1` |
| `X-BENZO` | بنزودیازپین یا آنتی‌هیستامین آرام‌بخش برای پانیک | — | `NICE-CG113.s5`, `AAFP-2022-ANXIETY.s4` |
| `X-ADMIT` | بستری برای حمله‌ی پانیک | هرکدام: `tloc_reported`, `awareness.state=ongoing_confusion`, `cardiac_risk.risk=structural`, `cardiac_risk.risk=current_danger`, `lab.potassium_critical`, `lab.sodium_critical`, `safety.immediate_self_harm_risk`, `safety.unstable_alcohol_withdrawal` | `NICE-CG113.s1` |

## رجیستری شواهد

### `NHS-CONFUSION` — [Sudden confusion (delirium)](https://www.nhs.uk/symptoms/confusion/)
NHS, 2024

- `NHS-CONFUSION.s1` (page) **Immediate action required** — New sudden confusion warrants immediate emergency assessment. A person affected should not drive themselves.

### `NICE-CG109` — [Transient loss of consciousness ('blackouts') in over 16s](https://www.nice.org.uk/guidance/cg109/chapter/Recommendations)
NICE (UK) clinical guideline CG109, 2010

- `NICE-CG109.s1` (page) **Section 1.1 (initial assessment)** — Everyone with transient loss of consciousness (TLoC) needs an initial assessment: detailed account of the event (from a witness if possible), vital signs, cardiovascular and neurological examination and a 12-lead ECG.
- `NICE-CG109.s2` (page) **Recommendations 1.1.2.2 and 1.1.2.3 (12-lead ECG and red flags)** — Record a 12-lead ECG in the initial assessment. Treat these ECG findings as red flags: conduction abnormality (bundle branch block, any heart block), long or short QT, ST/T abnormalities, persistent inappropriate bradycardia, ventricular arrhythmia or ectopy, ventricular pre-excitation, paced rhythm.
- `NICE-CG109.s3` (page) **Rec 1.1.4.2 (refer within 24 hours)** — Refer for specialist cardiovascular assessment within 24 hours anyone with TLoC plus an ECG abnormality, heart failure, TLoC during exertion, family history of sudden cardiac death under 40 or an inherited cardiac condition, new or unexplained breathlessness, or a heart murmur.
- `NICE-CG109.s4` (page) **Recommendation 1.3.2.4 (ambulatory ECG and episode frequency)** — Match ambulatory ECG to event frequency: Holter (up to 48 h) if several times a week, external event recorder if every 1-2 weeks, implantable recorder if less than once every 2 weeks.
- `NICE-CG109.s5` (page) **Recommendations 1.2.2.1 and 1.3.2.5 (EEG and tilt testing)** — Do not routinely use EEG to investigate TLoC; do not offer a tilt test before ambulatory ECG.
- `NICE-CG109.s6` (page) **Recommendation 1.2.2.1 (features suggesting epileptic seizure)** — Bitten tongue, head-turning to one side, unusual posturing, prolonged limb jerking, confusion after the event, prodromal deja vu/jamais vu, or unremembered witnessed abnormal behaviour suggest an epileptic seizure and warrant referral to an epilepsy specialist.
- `NICE-CG109.s7` (page) **Section 1.1 (situational syncope; postural hypotension)** — Situational syncope is diagnosed when events are consistently provoked by straining at micturition, cough or swallowing; suspect postural hypotension when symptoms follow standing and no alternative diagnosis is suggested.
- `NICE-CG109.s8` (page) **Recommendations 1.1.1.1–1.1.1.4 (event history, recovery and uncertainty)** — Document recovery and confusion after the event. Incomplete recovery requires assessment of urgency. When loss of consciousness remains uncertain, manage it as suspected transient loss of consciousness.
- `NICE-CG109.s9` (page) **Recommendation 1.1.2.4 (targeted tests in the initial assessment)** — Investigate suspected contributors to transient loss of consciousness with targeted tests, including blood glucose for suspected diabetic hypoglycemia and hemoglobin for suspected anemia or bleeding.

### `ESC-2018-SYNCOPE` — [2018 ESC Guidelines for the diagnosis and management of syncope](https://pubmed.ncbi.nlm.nih.gov/29562304/)
European Society of Cardiology (Eur Heart J 2018;39:1883-1948), 2018 · PMID 29562304

- `ESC-2018-SYNCOPE.s1` (secondary) **Table 5 (high-risk features at initial evaluation)** — Major high-risk features include syncope during exertion or when supine, sudden palpitation immediately followed by syncope, new chest discomfort or breathlessness, and structural heart disease; family history of sudden cardiac death at a young age is a minor high-risk feature.
- `ESC-2018-SYNCOPE.s2` (secondary) **Table 5 (low-risk features)** — Low-risk features include a typical reflex prodrome (light-headedness, warmth, sweating, nausea), triggers such as micturition, and symptoms on standing from lying or sitting.
- `ESC-2018-SYNCOPE.s3` (secondary) **Section 4 (ECG and ECG monitoring)** — Prolonged ECG monitoring (external or implantable) is indicated for recurrent unexplained events with clinical or ECG features suggesting arrhythmic syncope.
- `ESC-2018-SYNCOPE.s4` (secondary) **Section 4.2.4.1 (in-hospital ECG monitoring)** — High-risk patients whose presentation suggests arrhythmic syncope may need immediate in-hospital rhythm monitoring.
- `ESC-2018-SYNCOPE.s5` (page) **Section 4.1.2 and Table 7 (management of high-risk syncope)** — High-risk syncope requires rapid intensive evaluation; ED observation or fast-track syncope assessment may be appropriate, with admission when indicated.

### `AAFP-2023-SYNCOPE` — [Syncope: Evaluation and Differential Diagnosis](https://www.aafp.org/pubs/afp/issues/2023/1100/syncope.html)
American Family Physician 2023;108(5):454-463, 2023 · PMID 37983697

- `AAFP-2023-SYNCOPE.s1` (page) **Abstract; initial evaluation** — Evaluation centres on history, physical examination including orthostatic blood pressure, and the ECG; further testing is for inconclusive cases with possible adverse outcomes.
- `AAFP-2023-SYNCOPE.s2` (page) **Laboratory tests** — Laboratory tests should be guided by history and examination (for example haemoglobin when bleeding is suspected) rather than ordered routinely.
- `AAFP-2023-SYNCOPE.s3` (page) **Further testing** — Prolonged ECG monitoring, stress testing and echocardiography are for patients at higher risk of cardiac syncope; testing otherwise has limited utility.
- `AAFP-2023-SYNCOPE.s4` (page) **Clinical recommendations and Table 5 (carotid ultrasonography)** — Carotid ultrasonography is not part of routine syncope evaluation in the absence of focal neurologic findings.

### `AAFP-2017-SYNCOPE` — [Syncope: Evaluation and Differential Diagnosis](https://www.aafp.org/pubs/afp/issues/2017/0301/p303.html)
American Family Physician 2017;95(5):303-312, 2017

- `AAFP-2017-SYNCOPE.s1` (page) **Abstract** — Patients with presyncope have prognoses similar to syncope and should undergo a similar evaluation; laboratory testing and neuroimaging have low yield and are ordered only if clinically indicated.

### `AAFP-2022-ANXIETY` — [Generalized Anxiety Disorder and Panic Disorder in Adults](https://www.aafp.org/pubs/afp/issues/2022/0800/generalized-anxiety-disorder-panic-disorder.html)
American Family Physician 2022;106(2):157-164, 2022 · PMID 35977134

- `AAFP-2022-ANXIETY.s1` (page) **Diagnosis (DSM-5-TR criteria table)** — For a diagnosis of panic disorder, the disturbance must not be attributable to a substance, medication or another medical condition such as hyperthyroidism.
- `AAFP-2022-ANXIETY.s2` (page) **Diagnosis** — Panic attacks that are nocturnal or lack fear require a more extensive work-up, although such attacks are not uncommon in panic disorder.
- `AAFP-2022-ANXIETY.s3` (page) **Diagnosis, comorbidity and screening** — Panic symptoms can suggest medical diagnoses including hyperthyroidism, arrhythmias and asthma; substance use disorders often co-occur and should be treated concurrently.
- `AAFP-2022-ANXIETY.s4` (abstract) **Abstract; treatment** — CBT and antidepressants (SSRIs, SNRIs) are effective; benzodiazepines are not recommended first line or long term.

### `DSM5TR-PANIC` — [Panic Disorder (StatPearls) - DSM-5-TR panic attack and panic disorder criteria](https://www.ncbi.nlm.nih.gov/books/NBK430973/)
StatPearls Publishing, NCBI Bookshelf, 2024 · PMID 28613692

- `DSM5TR-PANIC.s1` (secondary) **Evaluation (DSM-5-TR panic attack specifier)** — A panic attack is an abrupt surge of intense fear or discomfort that peaks within minutes with at least 4 of 13 symptoms (palpitations, sweating, trembling, shortness of breath, choking, chest discomfort, nausea, dizziness or faintness, chills or heat, paraesthesia, derealisation, fear of losing control, fear of dying).
- `DSM5TR-PANIC.s2` (secondary) **Evaluation (DSM-5-TR panic disorder)** — Panic disorder requires recurrent unexpected attacks followed by at least one month of persistent worry about further attacks or a maladaptive change in behaviour, not better explained by a substance, a medical condition or another mental disorder.

### `MERCK-PANIC` — [Panic Attacks and Panic Disorder](https://www.merckmanuals.com/professional/psychiatric-disorders/anxiety-and-trauma-and-stressor-related-disorders/panic-attacks-and-panic-disorder)
Merck Manual Professional Edition, 2024

- `MERCK-PANIC.s1` (secondary) **Diagnosis** — Because panic symptoms overlap with serious medical disorders (cardiac, pulmonary, endocrine, substance related), these must be excluded clinically before panic disorder is diagnosed.

### `CRASKE-2005` — [Assessment and treatment of nocturnal panic attacks](https://pubmed.ncbi.nlm.nih.gov/15893248/)
Craske MG, Tsao JC. Sleep Med Rev 2005;9(3):173-184, 2005 · PMID 15893248

- `CRASKE-2005.s1` (abstract) **Abstract** — Nocturnal panic is waking from sleep in a state of panic; 44-71% of people with panic disorder report at least one such attack.
- `CRASKE-2005.s2` (abstract) **Abstract** — Nocturnal panic arises from non-REM sleep and is distinct from sleep terrors, sleep apnoea, nightmares and dream-induced arousals.
- `CRASKE-2005.s3` (abstract) **Abstract** — Assessment focuses on ruling out other explanations, using interview and, where needed, polysomnography or ambulatory sleep recording.
- `CRASKE-2005.s4` (abstract) **Abstract** — CBT targeting misappraisal of bodily sensations, hyperventilation and conditioned responses to internal cues is supported for nocturnal panic; controlled drug trials specific to nocturnal panic are lacking.

### `NICE-CG113` — [Generalised anxiety disorder and panic disorder in adults: management](https://www.nice.org.uk/guidance/cg113/chapter/Recommendations#panic-disorder)
NICE (UK) clinical guideline CG113, 2011

- `NICE-CG113.s1` (page) **Rec 1.3.6 (panic attack presenting to A&E/other settings)** — A person presenting with a panic attack should be asked about current treatment, undergo only the minimum investigations needed to exclude acute physical problems, not usually be admitted, be referred to primary care and be given written information about panic attacks.
- `NICE-CG113.s2` (page) **Rec 1.3.2 (diagnostic process)** — The diagnostic process should elicit relevant information such as personal history and any self-medication.
- `NICE-CG113.s3` (page) **Rec 1.3.15 (CBT duration)** — CBT in the optimal range (7-14 hours in total) should be offered for panic disorder.
- `NICE-CG113.s4` (page) **Rec 1.3.25 (SSRI)** — Unless otherwise indicated, an SSRI licensed for panic disorder should be offered when medication is chosen.
- `NICE-CG113.s5` (page) **Recs 1.3.20–1.3.21 (pharmacological interventions)** — Benzodiazepines should not be prescribed for panic disorder; sedating antihistamines or antipsychotics should not be prescribed either.
- `NICE-CG113.s6` (page) **Rec 1.3.41 (medication review)** — After starting medication, review efficacy and side effects within 2 weeks and again at 4, 6 and 12 weeks.
- `NICE-CG113.s7` (page) **Recommendations 1.3.3–1.3.4 (comorbidity and assessment priorities)** — Assess comorbid depression and substance misuse in panic disorder and agree priorities for assessment and treatment.

### `NICE-NG145` — [Thyroid disease assessment and management](https://www.nice.org.uk/guidance/ng145/chapter/recommendations)
NICE clinical guideline NG145, 2019

- `NICE-NG145.s1` (page) **Recommendation 1.2.3** — Consider thyroid dysfunction testing in people with depression or unexplained anxiety.

### `AASM-2017-OSA` — [Clinical Practice Guideline for Diagnostic Testing for Adult Obstructive Sleep Apnea](https://pubmed.ncbi.nlm.nih.gov/28162150/)
Kapur VK et al. J Clin Sleep Med 2017;13(3):479-504 (AASM), 2017 · PMID 28162150

- `AASM-2017-OSA.s1` (secondary) **Good practice statement; Recommendation 1** — Diagnostic testing for OSA should be performed together with a comprehensive sleep evaluation; questionnaires and prediction tools should not be used to diagnose OSA without polysomnography or home sleep apnoea testing.
- `AASM-2017-OSA.s2` (secondary) **Recommendations 2-3** — Polysomnography, or a technically adequate home sleep apnoea test in uncomplicated adults with signs of moderate-severe OSA, is used to diagnose OSA.
- `AASM-2017-OSA.s3` (page) **Recommendations 3 and 4 (negative HSAT and populations requiring PSG)** — Use polysomnography after a negative, inconclusive or inadequate home study when OSA is suspected. Prefer polysomnography initially in affected comorbid populations such as significant cardiorespiratory disease.

### `TERZAGHI-2014-NFLE` — [Choking in the Night Due to NFLE Seizures in a Patient with Comorbid OSA](https://pmc.ncbi.nlm.nih.gov/articles/PMC4173094/)
Journal of Clinical Sleep Medicine, 2014 · PMID 25317097

- `TERZAGHI-2014-NFLE.s1` (page) **Video-PSG Analysis (Baseline and CPAP Treatment); Discussion** — In this case, stereotyped choking arousals persisted despite control of respiratory events on CPAP. Video-polysomnography helped distinguish sleep-related seizures from coexisting obstructive sleep apnea.

### `AASM-2018-NIGHTMARE` — [Position Paper for the Treatment of Nightmare Disorder in Adults](https://pubmed.ncbi.nlm.nih.gov/29852917/)
Morgenthaler TI et al. J Clin Sleep Med 2018;14(6):1041-1055 (AASM), 2018 · PMID 29852917

- `AASM-2018-NIGHTMARE.s1` (abstract) **Abstract (introduction)** — Nightmare disorder affects about 4% of adults and may occur alone or as part of PTSD.
- `AASM-2018-NIGHTMARE.s2` (abstract) **Abstract (position statements)** — Image rehearsal therapy is recommended for PTSD-associated nightmares and nightmare disorder; CBT and other psychological therapies may be used.

### `NICE-NG217` — [Epilepsies in children, young people and adults](https://www.nice.org.uk/guidance/ng217/chapter/1-Diagnosis-and-assessment-of-epilepsy)
NICE (UK) guideline NG217, 2022

- `NICE-NG217.s1` (page) **Rec 1.1.1 (referral after a first seizure)** — Refer adults urgently, for an appointment within 2 weeks, to a clinician with expertise in first seizures after a first suspected seizure.
- `NICE-NG217.s2` (page) **Rec 1.1.6 (information after a first seizure)** — After a first seizure give information on recognising a further seizure and on first aid and safety.
- `NICE-NG217.s3` (page) **Rationale (EEG and imaging)** — Routine interictal EEG has low sensitivity; witness reports and video footage increase the accuracy of an expert diagnosis.
- `NICE-NG217.s4` (page) **Recommendations 1.2.6 to 1.2.9 (EEG)** — Do not use normal EEG to exclude epilepsy. If EEG is requested after a first seizure, aim for testing ideally within 72 hours.

### `NICE-NG217-EMERGENCY` — [Treating status epilepticus, repeated or cluster seizures, and prolonged seizures](https://www.nice.org.uk/guidance/ng217/chapter/treating-status-epilepticus-repeated-or-cluster-seizures-and-prolonged-seizures)
NICE, 2022

- `NICE-NG217-EMERGENCY.s1` (page) **Recommendations 7.1.1 and 7.3.1 (emergency treatment and prolonged seizures)** — Provide emergency treatment for prolonged convulsive seizures, including convulsive status epilepticus lasting at least five minutes.

### `TINUPER-2016-SHE` — [Definition and diagnostic criteria of sleep-related hypermotor epilepsy](https://pubmed.ncbi.nlm.nih.gov/27164717/)
Tinuper P et al. Neurology 2016;86(19):1834-1842, 2016 · PMID 27164717

- `TINUPER-2016-SHE.s1` (abstract) **Abstract** — Sleep-related hypermotor (nocturnal frontal lobe) epilepsy is uncommon and difficult to distinguish from parasomnias and psychogenic events; misdiagnosis has substantial consequences.

### `ADA-2026-HYPO` — [6. Glycemic Goals, Hypoglycemia, and Hyperglycemic Crises: Standards of Care in Diabetes-2026](https://pubmed.ncbi.nlm.nih.gov/41358894/)
American Diabetes Association. Diabetes Care 2026;49(Suppl 1):S132-S149, 2026 · PMID 41358894

- `ADA-2026-HYPO.s1` (secondary) **Hypoglycemia (risk and assessment)** — People treated with insulin or insulin secretagogues (sulfonylureas, meglitinides) are at risk of hypoglycaemia; glucose monitoring (BGM or CGM) and review of these medicines are used to detect and prevent it.
- `ADA-2026-HYPO.s2` (secondary) **Hypoglycemia (symptoms)** — Hypoglycaemia causes adrenergic symptoms such as shakiness, sweating, palpitations and anxiety, and neuroglycopenic symptoms up to loss of consciousness.

### `ENDO-2009-HYPO` — [Evaluation and Management of Adult Hypoglycemic Disorders](https://doi.org/10.1210/jc.2008-1410)
Endocrine Society, 2009

- `ENDO-2009-HYPO.s1` (page) **Recommendations 1.1 and 2.1 (Whipple's triad and testing during symptoms)** — Establish Whipple's triad before the specific workup for a hypoglycemic disorder. Glucose measured during a suspected episode can help document whether the triad is present.

### `NICE-NG225` — [Self-harm, assessment, management and preventing recurrence](https://www.nice.org.uk/guidance/ng225/chapter/Recommendations)
NICE, 2022

- `NICE-NG225.s1` (page) **Recommendations 1.7.2 and 1.7.12 to 1.7.13 (immediate safety and assessment)** — Assess immediate physical and psychological safety and urgent healthcare needs at presentation following self-harm. Arrange timely psychosocial assessment alongside medical care.

### `NICE-CG100` — [Alcohol-use disorders, physical complications](https://www.nice.org.uk/guidance/cg100/chapter/Recommendations)
NICE, 2010

- `NICE-CG100.s1` (page) **Recommendation 1.1.1.1 (hospital admission)** — Offer hospital admission for medically assisted withdrawal to people with acute alcohol withdrawal and current or high risk of withdrawal seizures or delirium tremens.
- `NICE-CG100.s2` (page) **Recommendation 1.1.3 (pharmacotherapy for acute withdrawal)** — Benzodiazepines are a clinician-directed option for acute alcohol withdrawal based on monitoring and the clinical setting.

### `FDA-SERTRALINE` — [Sertraline hydrochloride prescribing information](https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=61835f25-bfe4-49ac-9dbf-3d6387866e78)
DailyMed, 2026

- `FDA-SERTRALINE.s1` (page) **Sections 2.3, 4, 5, 7 and 8 (prescribing safety)** — Assess history of bipolar disorder, mania or hypomania before starting treatment. Review contraindications, interactions, suicide risk, special populations and monitoring needs.

### `AAO-2017-BPPV` — [Clinical Practice Guideline: Benign Paroxysmal Positional Vertigo (Update)](https://pubmed.ncbi.nlm.nih.gov/28248609/)
Bhattacharyya N et al. Otolaryngol Head Neck Surg 2017;156(3 Suppl):S1-S47, 2017 · PMID 28248609

- `AAO-2017-BPPV.s1` (secondary) **Key action statements 1-4** — Diagnose posterior-canal BPPV with the Dix-Hallpike manoeuvre when vertigo is provoked by change in head position (e.g. rolling in bed), treat with canalith repositioning, and avoid routine imaging or vestibular testing when diagnostic criteria are met.

### `NHS-FAINT` — [Fainting](https://www.nhs.uk/symptoms/fainting/)
NHS (UK) health A-Z, 2024

- `NHS-FAINT.s1` (page) **Immediate action required** — Seek emergency help if someone who has fainted cannot be woken within one minute, has not recovered fully, has difficulty speaking or moving, has chest pain or palpitations, is not breathing, is seriously injured, has seizure-like jerking, or fainted during exercise or while lying down.
- `NHS-FAINT.s2` (page) **How to stop fainting** — When you feel faint, lie down (ideally with legs raised) or sit with the head lowered until the feeling passes.

### `NHS-PALPITATIONS` — [Heart palpitations](https://www.nhs.uk/symptoms/heart-palpitations/)
NHS (UK) health A-Z, 2024

- `NHS-PALPITATIONS.s1` (secondary) **Immediate action required** — Seek emergency care if palpitations come with chest pain or tightness, breathlessness, fainting or blackouts.
- `NHS-PALPITATIONS.s2` (secondary) **Things you can do** — Reducing caffeine, alcohol and smoking can help palpitations; keep a note of when they happen.

### `AAFP-2023-K` — [Potassium Disorders: Hypokalemia and Hyperkalemia](https://pubmed.ncbi.nlm.nih.gov/36689973/)
American Family Physician, 2023 · PMID 36689973

- `AAFP-2023-K.s1` (abstract) **Abstract; severe features of hypokalemia** — Hypokalemia at or below 2.5 mmol/L, ECG abnormalities or neuromuscular symptoms call for urgent treatment.

### `UKKA-2026-K` — [Management of Hyperkalaemia in Adults](https://guidelines.ukkidney.org/wp-content/uploads/2026/06/FINAL-VERSION-UKKA-CLINICAL-PRACTICE-GUIDELINE-MANAGEMENT-OF-HYPERKALAEMIA-IN-ADULTS-UPDATED-JULY-2026.pdf)
UK Kidney Association, 2026

- `UKKA-2026-K.s1` (page) **Guidelines 4.1 and 4.2 (Indication for assessment in hospital)** — Severe hyperkalemia detected in the community (serum potassium at least 6.5 mmol/L) calls for urgent hospital assessment. Acute illness may warrant hospital assessment at lower levels, particularly with acute kidney injury.

### `NHS-NA` — [Management of Hyponatraemia](https://aaamedicines.org.uk/guidelines/electrolyte-disturbances/management-of-hyponatraemia/)
NHS Ayrshire and Arran Medicines, 2026

- `NHS-NA.s1` (page) **Severity classification and management** — Sodium below 125 mmol/L requires urgent investigation according to symptoms; severe neurological symptoms constitute an emergency.

### `KDIGO-2024-CKD` — [KDIGO 2024 Clinical Practice Guideline for the Evaluation and Management of Chronic Kidney Disease](https://kdigo.org/wp-content/uploads/2024/03/KDIGO-2024-CKD-Guideline.pdf)
KDIGO, 2024

- `KDIGO-2024-CKD.s1` (page) **Practice Points 1.1.1.2 and 1.1.3.1 to 1.1.3.2** — Confirm incident abnormalities in eGFR in clinical context. One result does not establish chronicity and may reflect acute kidney injury or disease.

### `ACG-2017-LIVER` — [Evaluation of Abnormal Liver Chemistries](https://gi.org/guideline/evaluation-of-abnormal-liver-chemistries/)
American College of Gastroenterology, 2017

- `ACG-2017-LIVER.s1` (page) **Recommendation 1 (confirmation of abnormal liver chemistries)** — Confirm abnormal liver chemistry before pursuing its cause, using a repeat measurement or a clarifying test when appropriate.

### `WHO-HB-2024` — [Guideline on haemoglobin cutoffs to define anaemia](https://www.who.int/publications/i/item/9789240088542)
WHO, 2024

- `WHO-HB-2024.s1` (page) **Table 2 adults aged 15–65** — Adult nonpregnant women have an anaemia cutoff of 120 g/L and adult men 130 g/L; applicability depends on age and pregnancy status.
- `WHO-HB-2024.s2` (page) **Table 3, classification of anaemia severity** — Severe anaemia corresponds to haemoglobin below 80 g/L and moderate anaemia to 80–109 g/L in this population. This table classifies severity and gives no referral deadline.

### `NICE-CG141` — [Acute upper gastrointestinal bleeding in over 16s](https://www.nice.org.uk/guidance/cg141/resources/acute-upper-gastrointestinal-bleeding-in-over-16s-management-pdf-35109565796293)
NICE, 2012

- `NICE-CG141.s1` (page) **Recommendations 1.1.1 and 1.3.1** — Assess bleeding risk at presentation. Patients with severe acute upper gastrointestinal bleeding who are unstable need resuscitation followed immediately by endoscopy. Application to undifferentiated bleeding is indirect.

### `BSG-IRON-2021` — [British Society of Gastroenterology guidelines for management of iron deficiency anaemia in adults](https://pmc.ncbi.nlm.nih.gov/articles/PMC8515119/)
Gut, 2021

- `BSG-IRON-2021.s1` (page) **Definitions and diagnosis; serum markers of iron deficiency** — Ferritin below 30 micrograms/L generally indicates low iron stores. Low transferrin saturation indicates iron restriction; inflammation affects interpretation.

### `YUN-HYPERNA-2023` — [Evaluation and management of hypernatremia in adults: clinical perspectives](https://pmc.ncbi.nlm.nih.gov/articles/PMC10175862/)
Korean Journal of Internal Medicine, 2023

- `YUN-HYPERNA-2023.s1` (page) **Table 2, classification of hypernatremia by serum sodium concentration** — Severe hypernatremia is classified as serum sodium above 155 mmol/L (Table 2).

### `NREM-PARASOMNIA-2023` — [Diagnosis and Management of NREM Sleep Parasomnias in Children and Adults](https://pmc.ncbi.nlm.nih.gov/articles/PMC10093221/)
Diagnostics, 2023 · PMID 37046480

- `NREM-PARASOMNIA-2023.s1` (page) **Clinical features and video-polysomnography sections** — Confusional arousals are disorders of arousal from NREM sleep. Atypical or frequent episodes and suspected other sleep disorders can warrant specialist assessment and video-polysomnography.

### `SLEEP-PARALYSIS-2016` — [A clinician's guide to recurrent isolated sleep paralysis](https://pmc.ncbi.nlm.nih.gov/articles/PMC4958367/)
Neuropsychiatric Disease and Treatment, 2016 · PMID 27486325

- `SLEEP-PARALYSIS-2016.s1` (page) **Clinical presentation and assessment / differential diagnosis** — Sleep paralysis involves transient inability to move with preserved awareness at sleep onset or awakening; other sleep disorders, medication and substance effects should be considered before labeling it isolated.

