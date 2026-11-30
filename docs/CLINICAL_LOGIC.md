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

## مسیرهای نمونه (همه‌ی پاسخ‌ها «نمی‌دانم» به‌جز سؤال اول)

- **aware**: هوشیاری در حمله → خطر قلبی → علت بیدار شدن → سن، بیماری و دارو/مواد
- **unsure**: هوشیاری در حمله → خطر قلبی → نشانه‌های تشنج → علت بیدار شدن → مدت حمله
- **lost**: هوشیاری در حمله
- **delayed_recovery**: هوشیاری در حمله → خطر قلبی → نشانه‌های تشنج → علت بیدار شدن → مدت حمله
- **ongoing_confusion**: هوشیاری در حمله

دروازه‌ی راهبرد در شروع: پنل آزمایش 0.124 bit؛ سؤال‌های جایگزین‌شونده: سن، بیماری و دارو/مواد 0.819، علت بیدار شدن 0.725، خطر قلبی 0.273، الگو و علائم حمله 0.315 ← **interview**

## فرضیه‌ها

| شناسه | نام | گروه | پیشین | شدت | منابع |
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

- بخش `state` (single): `lost` واقعاً بیهوش شدم یا شاهدی دید که پاسخ نمی‌دادم · `aware` هوشیار ماندم و بعد از حمله به حالت عادی برگشتم · `unsure` مطمئن نیستم / تنها بودم و کسی ندید · `delayed_recovery` پس از پایان حمله مدتی گیج ماندم، ولی اکنون به حالت عادی برگشته‌ام · `ongoing_confusion` هنوز گیجم یا هوشیاری‌ام به حالت عادی برنگشته است

### `awakening` — علت بیدار شدن

**سؤال:** چه چیزی در شروع حمله توجه شما را جلب کرد؟

**چرا:** پانیک شبانه از خواب غیر REM و بدون رؤیا رخ می‌دهد و از کابوس، آپنه‌ی خواب و بیداری ناشی از رؤیا متمایز است؛ شروع با برخاستن یا ادرار به سنکوپ وضعیتی/ موقعیتی و شروع با غلت زدن به BPPV اشاره دارد.

**منابع:** `CRASKE-2005.s2`, `NICE-CG109.s7`, `AASM-2017-OSA.s1`, `AAO-2017-BPPV.s1`

- بخش `trigger` (single): `nightmare` با کابوس یا خواب ترسناکی که یادم هست · `choking` با خفگی، نفس‌نفس زدن یا قطع نفس (یا خروپف شدید) · `sudden` بی‌دلیل و ناگهانی، بدون خواب دیدن · `positional` با غلت زدن یا بلند شدن از تخت (مثلاً برای دستشویی) · `unknown` نمی‌دانم

### `panic_features` — الگو و علائم حمله

**سؤال:** در حمله‌ای که احساس غش داشتید، آیا ترس به‌صورت موجی ناگهانی آمد که ظرف چند دقیقه به اوج رسید؟ در همان حمله کدام‌یک از نشانه‌های فهرست‌شده همراه احساس غش بود؟

**چرا:** حمله‌ی پانیک طبق DSM-5-TR موجی ناگهانی است که ظرف چند دقیقه به اوج می‌رسد و دست‌کم ۴ علامت از ۱۳ علامت دارد؛ «احساس غش» در شرح حال وجود دارد، پس دست‌کم ۳ علامت دیگر لازم است. درد قفسه سینه یا تنگی نفس هم برای ایمنی ثبت می‌شود.

**منابع:** `DSM5TR-PANIC.s1`, `AAFP-2022-ANXIETY.s2`

- بخش `onset` (single): `abrupt` بله، ناگهانی و ظرف چند دقیقه به اوج رسید · `gradual` نه، کم‌کم شروع شد یا طولانی شد · `unknown` یادم نیست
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
- بخش `worry` (single): `month_plus` بله، بیش از یک ماه است نگرانم/رفتارم عوض شده · `recent` بله، ولی فقط از همین هفته · `no_worry` نه، نگرانی خاصی ندارم · `unknown` نامشخص

### `dizziness_quality` — نوع سرگیجه

**سؤال:** اگر هنگام حمله احساس ناپایداری داشتید، چه حسی بود: چرخش اتاق، یا سبکی سر و سیاهی رفتن چشم مثل اینکه دارید غش می‌کنید، یا بیشتر عدم تعادل؟

**چرا:** سرگیجه‌ی چرخشی با غلت زدن به BPPV اشاره دارد؛ سبکی سر و سیاهی رفتن چشم (پرسنکوپ) مسیر ارزیابی سنکوپ/قلبی را حفظ می‌کند.

**منابع:** `AAO-2017-BPPV.s1`, `AAFP-2017-SYNCOPE.s1`

- بخش `quality` (single): `spinning` اتاق دور سرم می‌چرخید · `lightheaded` سبکی سر و سیاهی رفتن چشم · `unsteady` بیشتر عدم تعادل · `unknown` نمی‌توانم توضیح دهم

### `duration` — مدت حمله

**سؤال:** هر حمله تقریباً چقدر طول کشید تا کاملاً حالتان سر جایش بیاید؟

**چرا:** حملات پانیک معمولاً ظرف چند دقیقه اوج می‌گیرند و فروکش می‌کنند؛ رویدادهای چندثانیه‌ای و کلیشه‌ای بیشتر با تشنج یا آریتمی، و علائمی که تا خوردن غذا ادامه دارند با افت قند سازگارند.

**منابع:** `DSM5TR-PANIC.s1`, `TINUPER-2016-SHE.s1`, `ADA-2026-HYPO.s2`

- بخش `length` (single): `seconds` چند ثانیه تا یکی دو دقیقه · `minutes` حدود ۵ تا ۳۰ دقیقه · `long` بیش از یک ساعت یا تا وقتی چیزی خوردم · `unknown` یادم نیست

## فوریت (اولین قاعده‌ی برقرار)

| قاعده | سطح | شرط | منابع |
|---|---|---|---|
| `DISP-INCOMPLETE-RECOVERY` | همین حالا با اورژانس محلی تماس بگیرید | هرکدام: `awareness.state=ongoing_confusion`, `cardiac_risk.risk=current_danger` | `NHS-CONFUSION.s1`, `NICE-CG109.s8`, `NHS-FAINT.s1`, `NHS-PALPITATIONS.s1` |
| `DISP-LAB-CRITICAL` | ارزیابی فوری بیمارستانی برای اختلال شدید الکترولیت | هرکدام: `lab.potassium_critical`, `lab.sodium_critical` | `AAFP-2023-K.s1`, `UKKA-2026-K.s1`, `NHS-NA.s1`, `YUN-HYPERNA-2023.s1` |
| `DISP-EMERGENCY` | ارزیابی اورژانسی امروز (اورژانس بیمارستان) | هرکدام: `tloc_reported`, `cardiac_risk.risk=current_danger`, `cardiac_risk.risk=structural`, `risk_unsure_tloc_plus_cardiac_flag` | `ESC-2018-SYNCOPE.s1`, `NICE-CG109.s3`, `NHS-FAINT.s1` |
| `DISP-LAB-ABNORMAL` | بازبینی حضوری زودهنگام یافته آزمایشگاهی | هرکدام: `lab.potassium_abnormal`, `lab.sodium_abnormal` | `AAFP-2023-K.s1`, `UKKA-2026-K.s1`, `NHS-NA.s1`, `YUN-HYPERNA-2023.s1` |
| `DISP-RECOVERY-UNCERTAIN` | امروز برای ارزیابی حضوری اقدام کنید | هرکدام: `awareness.state=unsure`, `awareness.state=delayed_recovery` | `NICE-CG109.s8`, `NICE-CG109.s6` |
| `DISP-PROMPT` | ویزیت حضوری ظرف ۲۴ تا ۴۸ ساعت | هرکدام: `awareness.state=unsure`, `palpitation_first`, `cardiac_risk.risk=family_scd`, `cardiac_risk.risk=exertional`, `age_ge60`, `seizure_feature_present`, `chest_symptom_in_episode`, `background.conditions=insulin_su` | `ESC-2018-SYNCOPE.s1`, `NICE-CG109.s3`, `NICE-NG217.s1`, `AAFP-2022-ANXIETY.s2` |
| `DISP-LAB-UNSCREENED` | امروز برای بررسی حضوری تماس بگیرید | همه: `lab_route_selected` | `NICE-CG109.s8`, `NICE-CG109.s1`, `NICE-CG113.s1` |
| `DISP-CARDIAC-UNKNOWN` | امروز برای بررسی حضوری تماس بگیرید | همه: `cardiac_risk.risk=unknown` | `NICE-CG109.s1`, `NICE-CG109.s2`, `ESC-2018-SYNCOPE.s1` |
| `DISP-SOON` | ویزیت حضوری غیر اورژانسی ظرف چند روز (حداکثر یک هفته) | همیشه | `AAFP-2022-ANXIETY.s2`, `NICE-CG113.s1` |

## برنامه

| قاعده | گام | عنوان | شرط فعال شدن | منابع |
|---|---|---|---|---|
| `P1-ASSESS` | 1 | ارزیابی بالینی اولیه | همیشه | `NICE-CG109.s1`, `AAFP-2023-SYNCOPE.s1`, `AAFP-2017-SYNCOPE.s1` |
| `P1-ECG` | 1 | نوار قلب ۱۲ اشتقاقی | همیشه | `NICE-CG109.s2`, `AAFP-2022-ANXIETY.s2`, `NICE-CG113.s1` |
| `P1-GLUCOSE` | 1 | قند خون مویرگی | همه: `background.conditions=insulin_su` | `ADA-2026-HYPO.s1`, `ADA-2026-HYPO.s2` |
| `P2-CARDIO-URGENT` | 2 | ارجاع فوری قلب | هرکدام: `tloc_reported`, `cardiac_risk.risk=structural`, `risk_unsure_tloc_plus_cardiac_flag` | `NICE-CG109.s3`, `ESC-2018-SYNCOPE.s1`, `AAFP-2023-SYNCOPE.s3` |
| `P2-AMBULATORY-ECG` | 2 | پایش سرپایی ریتم | هرکدام: `palpitation_first`, `tloc_reported`, `awareness.state=unsure`, `cardiac_risk.risk=family_scd`, `cardiac_risk.risk=structural` | `NICE-CG109.s4`, `ESC-2018-SYNCOPE.s3` |
| `P2-SLEEP` | 2 | ارزیابی تخصصی خواب | همه: `awakening.trigger=choking` | `AASM-2017-OSA.s1`, `AASM-2017-OSA.s2`, `CRASKE-2005.s3`, `TERZAGHI-2014-NFLE.s1` |
| `P2-NEURO` | 2 | ارجاع سریع مغز و اعصاب | هرکدام: `seizure_feature_present` | `NICE-CG109.s6`, `NICE-NG217.s1`, `NICE-NG217.s2`, `NICE-NG217.s3` |
| `P2-NIGHTMARE` | 2 | بررسی کابوس و تروما | همه: `awakening.trigger=nightmare` | `CRASKE-2005.s2`, `AASM-2018-NIGHTMARE.s1`, `AASM-2018-NIGHTMARE.s2` |
| `P2-SUBSTANCE` | 2 | اصلاح عامل دارویی/مواد | هرکدام: `background.conditions=caffeine`, `background.conditions=alcohol_sedative`, `background.conditions=stimulants`, `background.conditions=new_medication` | `AAFP-2022-ANXIETY.s1`, `AAFP-2022-ANXIETY.s3`, `NHS-PALPITATIONS.s2` |
| `P2-THYROID` | 2 | آزمایش هدفمند تیروئید | هرکدام: `background.conditions=thyroid` | `AAFP-2022-ANXIETY.s1`, `AAFP-2022-ANXIETY.s3`, `MERCK-PANIC.s1` |
| `P2-ORTHOSTATIC` | 2 | مدیریت علت وضعیتی/موقعیتی | همه: `awakening.trigger=positional` · هیچ‌کدام: `dizziness_quality.quality=spinning` | `NICE-CG109.s7`, `ESC-2018-SYNCOPE.s2`, `AAFP-2023-SYNCOPE.s1` |
| `P2-BPPV` | 2 | بررسی BPPV | همه: `dizziness_quality.quality=spinning` | `AAO-2017-BPPV.s1` |
| `P2-PANIC` | 2 | مسیر پانیک (پس از ارزیابی طبی طبیعی) | هرکدام: `panic_pathway_active` | `NICE-CG113.s1`, `NICE-CG113.s3`, `NICE-CG113.s4`, `NICE-CG113.s5`, `CRASKE-2005.s4`, `AAFP-2022-ANXIETY.s4` |
| `P3-FOLLOWUP` | 3 | پیگیری | همیشه | `DSM5TR-PANIC.s2`, `NICE-CG113.s6`, `NHS-PALPITATIONS.s2` |

## اقدامات عمداً توصیه‌نشده

| قاعده | اقدام | مگر | منابع |
|---|---|---|---|
| `X-BROAD-LABS` | پنل آزمایش گسترده (CBC و دیفرانسیل، پروفایل آهن، آزمایش کبد و کلیه) بدون اندیکاسیون از شرح حال یا معاینه | هرکدام: `lab_route_selected` | `AAFP-2023-SYNCOPE.s2`, `AAFP-2017-SYNCOPE.s1`, `NICE-CG113.s1` |
| `X-NEUROIMAGING` | CT یا MRI مغز به‌صورت روتین | هرکدام: `seizure_feature_present` | `AAFP-2017-SYNCOPE.s1` |
| `X-EEG` | EEG روتین | هرکدام: `seizure_feature_present` | `NICE-CG109.s5`, `NICE-NG217.s3` |
| `X-TILT` | تست تیلت پیش از ارزیابی اولیه و پایش ریتم | — | `NICE-CG109.s5` |
| `X-ECHO-CAROTID` | اکوکاردیوگرافی یا داپلر کاروتید روتین بدون یافته‌ی قلبی | هرکدام: `cardiac_risk.risk=structural` | `AAFP-2023-SYNCOPE.s3` |
| `X-SLEEP-STUDY` | مطالعه‌ی خواب بدون علائم اختلال تنفسی خواب | هرکدام: `awakening.trigger=choking` | `AASM-2017-OSA.s1` |
| `X-BENZO` | بنزودیازپین یا آنتی‌هیستامین آرام‌بخش برای پانیک | — | `NICE-CG113.s5`, `AAFP-2022-ANXIETY.s4` |
| `X-ADMIT` | بستری برای حمله‌ی پانیک | هرکدام: `tloc_reported`, `awareness.state=ongoing_confusion`, `cardiac_risk.risk=structural`, `cardiac_risk.risk=current_danger`, `lab.potassium_critical`, `lab.sodium_critical` | `NICE-CG113.s1` |

## رجیستری شواهد

### `NHS-CONFUSION` — [Sudden confusion (delirium)](https://www.nhs.uk/symptoms/confusion/)
NHS, 2024

- `NHS-CONFUSION.s1` (page) **Immediate action required** — New sudden confusion warrants immediate emergency assessment. A person affected should not drive themselves.

### `NICE-CG109` — [Transient loss of consciousness ('blackouts') in over 16s](https://www.nice.org.uk/guidance/cg109/chapter/Recommendations)
NICE (UK) clinical guideline CG109, 2010

- `NICE-CG109.s1` (page) **Section 1.1 (initial assessment)** — Everyone with transient loss of consciousness (TLoC) needs an initial assessment: detailed account of the event (from a witness if possible), vital signs, cardiovascular and neurological examination and a 12-lead ECG.
- `NICE-CG109.s2` (page) **Section 1.1.2 (12-lead ECG)** — Treat these ECG findings as red flags: conduction abnormality (bundle branch block, any heart block), long or short QT, ST/T abnormalities, persistent inappropriate bradycardia, ventricular arrhythmia or ectopy, ventricular pre-excitation, paced rhythm.
- `NICE-CG109.s3` (page) **Rec 1.1.4.2 (refer within 24 hours)** — Refer for specialist cardiovascular assessment within 24 hours anyone with TLoC plus an ECG abnormality, heart failure, TLoC during exertion, family history of sudden cardiac death under 40 or an inherited cardiac condition, new or unexplained breathlessness, or a heart murmur.
- `NICE-CG109.s4` (page) **Section 1.3.2 (ambulatory ECG)** — Match ambulatory ECG to event frequency: Holter (up to 48 h) if several times a week, external event recorder if every 1-2 weeks, implantable recorder if less than once every 2 weeks.
- `NICE-CG109.s5` (page) **Section 1.3 (do-not recommendations)** — Do not routinely use EEG to investigate TLoC; do not offer a tilt test before ambulatory ECG.
- `NICE-CG109.s6` (page) **Section 1.1 (features suggesting epileptic seizure)** — Bitten tongue, head-turning to one side, unusual posturing, prolonged limb jerking, confusion after the event, prodromal deja vu/jamais vu, or unremembered witnessed abnormal behaviour suggest an epileptic seizure and warrant referral to an epilepsy specialist.
- `NICE-CG109.s7` (page) **Section 1.1 (situational syncope; postural hypotension)** — Situational syncope is diagnosed when events are consistently provoked by straining at micturition, cough or swallowing; suspect postural hypotension when symptoms follow standing and no alternative diagnosis is suggested.
- `NICE-CG109.s8` (page) **Recommendations 1.1.1.1–1.1.1.4 (event history, recovery and uncertainty)** — Document recovery and confusion after the event. Incomplete recovery requires assessment of urgency. When loss of consciousness remains uncertain, manage it as suspected transient loss of consciousness.

### `ESC-2018-SYNCOPE` — [2018 ESC Guidelines for the diagnosis and management of syncope](https://pubmed.ncbi.nlm.nih.gov/29562304/)
European Society of Cardiology (Eur Heart J 2018;39:1883-1948), 2018 · PMID 29562304

- `ESC-2018-SYNCOPE.s1` (secondary) **Table 5 (high-risk features at initial evaluation)** — Major high-risk features include syncope during exertion or when supine, sudden palpitation immediately followed by syncope, new chest discomfort or breathlessness, and structural heart disease; family history of sudden cardiac death at a young age is a minor high-risk feature.
- `ESC-2018-SYNCOPE.s2` (secondary) **Table 5 (low-risk features)** — Low-risk features include a typical reflex prodrome (light-headedness, warmth, sweating, nausea), triggers such as micturition, and symptoms on standing from lying or sitting.
- `ESC-2018-SYNCOPE.s3` (secondary) **Section 4 (ECG and ECG monitoring)** — Prolonged ECG monitoring (external or implantable) is indicated for recurrent unexplained events with clinical or ECG features suggesting arrhythmic syncope.

### `AAFP-2023-SYNCOPE` — [Syncope: Evaluation and Differential Diagnosis](https://www.aafp.org/pubs/afp/issues/2023/1100/syncope.html)
American Family Physician 2023;108(5):454-463, 2023 · PMID 37983697

- `AAFP-2023-SYNCOPE.s1` (page) **Abstract; initial evaluation** — Evaluation centres on history, physical examination including orthostatic blood pressure, and the ECG; further testing is for inconclusive cases with possible adverse outcomes.
- `AAFP-2023-SYNCOPE.s2` (page) **Laboratory tests** — Laboratory tests should be guided by history and examination (for example haemoglobin when bleeding is suspected) rather than ordered routinely.
- `AAFP-2023-SYNCOPE.s3` (page) **Further testing** — Prolonged ECG monitoring, stress testing and echocardiography are for patients at higher risk of cardiac syncope; testing otherwise has limited utility.

### `AAFP-2017-SYNCOPE` — [Syncope: Evaluation and Differential Diagnosis](https://www.aafp.org/pubs/afp/issues/2017/0301/p303.html)
American Family Physician 2017;95(5):303-312, 2017

- `AAFP-2017-SYNCOPE.s1` (page) **Abstract** — Patients with presyncope have prognoses similar to syncope and should undergo a similar evaluation; laboratory testing and neuroimaging have low yield and are ordered only if clinically indicated.

### `AAFP-2022-ANXIETY` — [Generalized Anxiety Disorder and Panic Disorder in Adults](https://www.aafp.org/pubs/afp/issues/2022/0800/generalized-anxiety-disorder-panic-disorder.html)
American Family Physician 2022;106(2):157-164, 2022 · PMID 35977134

- `AAFP-2022-ANXIETY.s1` (page) **Diagnosis (DSM-5-TR criteria table)** — Panic attacks must not be attributable to a substance or medication or to another medical condition such as hyperthyroidism.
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

### `AASM-2017-OSA` — [Clinical Practice Guideline for Diagnostic Testing for Adult Obstructive Sleep Apnea](https://pubmed.ncbi.nlm.nih.gov/28162150/)
Kapur VK et al. J Clin Sleep Med 2017;13(3):479-504 (AASM), 2017 · PMID 28162150

- `AASM-2017-OSA.s1` (secondary) **Good practice statement; Recommendation 1** — Diagnostic testing for OSA should be performed together with a comprehensive sleep evaluation; questionnaires and prediction tools should not be used to diagnose OSA without polysomnography or home sleep apnoea testing.
- `AASM-2017-OSA.s2` (secondary) **Recommendations 2-3** — Polysomnography, or a technically adequate home sleep apnoea test in uncomplicated adults with signs of moderate-severe OSA, is used to diagnose OSA.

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

### `TINUPER-2016-SHE` — [Definition and diagnostic criteria of sleep-related hypermotor epilepsy](https://pubmed.ncbi.nlm.nih.gov/27164717/)
Tinuper P et al. Neurology 2016;86(19):1834-1842, 2016 · PMID 27164717

- `TINUPER-2016-SHE.s1` (abstract) **Abstract** — Sleep-related hypermotor (nocturnal frontal lobe) epilepsy is uncommon and difficult to distinguish from parasomnias and psychogenic events; misdiagnosis has substantial consequences.

### `ADA-2026-HYPO` — [6. Glycemic Goals, Hypoglycemia, and Hyperglycemic Crises: Standards of Care in Diabetes-2026](https://pubmed.ncbi.nlm.nih.gov/41358894/)
American Diabetes Association. Diabetes Care 2026;49(Suppl 1):S132-S149, 2026 · PMID 41358894

- `ADA-2026-HYPO.s1` (secondary) **Hypoglycemia (risk and assessment)** — People treated with insulin or insulin secretagogues (sulfonylureas, meglitinides) are at risk of hypoglycaemia; glucose monitoring (BGM or CGM) and review of these medicines are used to detect and prevent it.
- `ADA-2026-HYPO.s2` (secondary) **Hypoglycemia (symptoms)** — Hypoglycaemia causes adrenergic symptoms such as shakiness, sweating, palpitations and anxiety, and neuroglycopenic symptoms up to loss of consciousness.

### `AAO-2017-BPPV` — [Clinical Practice Guideline: Benign Paroxysmal Positional Vertigo (Update)](https://pubmed.ncbi.nlm.nih.gov/28248609/)
Bhattacharyya N et al. Otolaryngol Head Neck Surg 2017;156(3 Suppl):S1-S47, 2017 · PMID 28248609

- `AAO-2017-BPPV.s1` (secondary) **Key action statements 1-4** — Diagnose posterior-canal BPPV with the Dix-Hallpike manoeuvre when vertigo is provoked by change in head position (e.g. rolling in bed), treat with canalith repositioning, and avoid routine imaging or vestibular testing when diagnostic criteria are met.

### `NHS-FAINT` — [Fainting](https://www.nhs.uk/symptoms/fainting/)
NHS (UK) health A-Z, 2024

- `NHS-FAINT.s1` (page) **Immediate action required** — Seek emergency help if someone who has fainted cannot be woken within one minute, has not recovered fully, has difficulty speaking or moving, has chest pain or palpitations, is not breathing, is seriously injured, has seizure-like jerking, or fainted during exercise or while lying down.
- `NHS-FAINT.s2` (secondary) **How to stop fainting** — When you feel faint, lie down (ideally with legs raised) or sit with the head lowered until the feeling passes.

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

### `WHO-HB-2024` — [Guideline on haemoglobin cutoffs to define anaemia](https://www.ncbi.nlm.nih.gov/books/NBK602183/table/fm-ch1.tab1/)
WHO, 2024

- `WHO-HB-2024.s1` (page) **Table 2 adults aged 15–65** — Adult nonpregnant women have an anaemia cutoff of 120 g/L and adult men 130 g/L; applicability depends on age and pregnancy status.

### `BSG-IRON-2021` — [British Society of Gastroenterology guidelines for management of iron deficiency anaemia in adults](https://pmc.ncbi.nlm.nih.gov/articles/PMC8515119/)
Gut, 2021

- `BSG-IRON-2021.s1` (page) **Definitions and diagnosis; serum markers of iron deficiency** — Ferritin below 30 micrograms/L generally indicates low iron stores. Low transferrin saturation indicates iron restriction; inflammation affects interpretation.

### `YUN-HYPERNA-2023` — [Evaluation and management of hypernatremia in adults: clinical perspectives](https://pmc.ncbi.nlm.nih.gov/articles/PMC10175862/)
Korean Journal of Internal Medicine, 2023

- `YUN-HYPERNA-2023.s1` (page) **Table 2, classification of hypernatremia by serum sodium concentration** — Severe hypernatremia is classified as serum sodium above 155 mmol/L (Table 2).

