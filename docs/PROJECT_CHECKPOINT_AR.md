# نقطة حفظ المشروع — Islam Detector

> **تصحيح حاكم لنقطة الاستكمال — 2026-12-10:** baseline Rev A النشط هو DD32 ببنية TX/RX منفصلين وRX تفاضلي مرشح للدراسة. Mono Spiral 35×35cm/13 لفة/0.60mm/ملف مشترك T/R بديل مستقل للمقارنة فقط؛ أي وصف أدناه يقول إن Mono Spiral هو المسار النشط يعد ملاحظة تاريخية متجاوزة. المخزون الفعلي صفر قطع. لا توجد قياسات ملف فعلية أو توصيل/اختبار مادي. نجاح CI لا يثبت تشغيل العتاد.


آخر تحديث: 2026-12-10  
المستودع: `Khaledserdani/IslamDetector`  
الفرع الأساسي: `main`  
فرع التطوير الهندسي: `hardware/rev-a-measurement-design`  
طلب المراجعة: [PR #7 — استكمال مراجعة Rev A](https://github.com/Khaledserdani/IslamDetector/pull/7)  
اسم الحزمة: `com.islamdetector.app`  
اسم التطبيق: `Islam Detector`  
نسخة Android المسجلة: `0.2.0`

> هذه نقطة استكمال موثقة. نجاح بناء التطبيق أو Firmware لا يعني اكتمال الجهاز الإلكتروني أو ثبوت الكشف أو العمق.

## 1. حالة GitHub الحالية

- الفرع: `hardware/rev-a-measurement-design`.
- HEAD عند آخر تحقق: `57f5560d73d5b2ffd5e9cb2675cd6c686e65c452`.
- PR #6 مغلق وغير مدمج؛ PR #7 مفتوح كمسودة Draft ويتتبع الفرع الحالي. لا دمج ولا تعديل على `main`.
- أحدث تشغيلين على HEAD هما #2080 (push، ID `45027441731`) و#2081 (pull_request، ID `45027445855`)؛ كلاهما `startup_failure` مع jobs=0 وcheck_runs=0 وartifacts=0. لا توجد سجلات خطوات أو إثبات بناء حديث، وتكررت النتيجة بعد commit توثيق فقط.
- آخر بناء كامل ناجح: CI #1379 / ID `43884818868` على commit `e68714446555172c92f67d81f8132ff66743cd38` بتاريخ 2026-11-16؛ نجحت وظائف protocol-tests وESP32 bridge وAndroid وRP2040. Artifacts موجودة تاريخياً: APK ID `14234745892` وUF2 ID `14233363411`. لا تخص HEAD الحالي.
- تشغيل runner-smoke رقم #1 / ID `44316204045` نجح في 2026-11-18، لكنه لم ينتج Artifact ولم يختبر build المشروع الكامل.
- آخر 100 تشغيل مرجعة للفرع انتهت بـ`startup_failure` قبل إنشاء Jobs. لا نعيد كتابة workflow بالتخمين؛ سبب العطل غير محسوم.

## 2. تطبيق Android

إعدادات البناء المسجلة:
- Java 17، Gradle 8.9.
- compileSdk 35، minSdk 23، targetSdk 35.
- versionCode 2، versionName 0.2.0.
- package/applicationId: `com.islamdetector.app`.

الوظائف الموثقة في التطبيق:
- واجهة عربية RTL.
- اتصال Wi-Fi مع ESP32 على العنوان الافتراضي `192.168.4.1`.
- طلب `GET /status` دورياً وعرض القيم التي يرسلها المتحكم فقط.
- إرسال أوامر `POST /control`: start / stop / calibrate.
- حفظ القياسات في SQLite وعرض السجل وتصديره CSV.

الحدود:
- لا يثبت CI تشغيل APK على هاتف المستخدم.
- لم يثبت بعد اتصال التطبيق بلوحة ESP32-S3 حقيقية.
- لا يستنتج التطبيق نوع المعدن أو العمق من تلقاء نفسه.
- لا يوجد Firmware ESP32 نهائي مدمج ومختبر بعد.

## 3. معمارية القياس Rev A

التقسيم المرشح:
- ESP32-S3-N16R8: Wi-Fi وWebServer وإدارة الهاتف والتخزين.
- RP2040-Zero: مرشح لمحرك التوقيت والاكتساب باستخدام PWM/PIO/DMA.
- DD32 هو baseline الحالي لـRev A ببنية TX/RX منفصلين وRX تفاضلي. ADS8861 مرشح 16-bit/1MSPS لمسار RX التفاضلي لهذا baseline، وليس اختياراً نهائياً للتصنيع.
- THS4521: مضخم تفاضلي مرشح لمسار RX التفاضلي.
- ADR4540B: مرجع DC خام مرشح؛ لا يكفي وحده كسائق REF للـADC ويحتاج سائقاً فعالاً.
- ADS8860 وADS7054 وبدائل أخرى تبقى للمقارنة إذا تغيرت هندسة RX أو أثبت التوفر/القياس أنها أفضل.

**DD32 هو baseline Rev A الحالي، وليس مواصفة تصنيع نهائية.** لا يوجد اختيار ADC أو مضخم أو حماية نهائي للمنتج حتى الآن؛ وأي بديل للملف يحتاج مقارنة وقياساً قبل تغيير baseline.

## 4. Firmware التوقيت الحالي

المسار:
- `firmware/rp2040_timing_test/`
- GP4: نبضة TX_TEST منطقية 3.3V، عرضها 20µs، بمعدل 100Hz.
- GP5/GP6: علامات اختبار/تشخيص.
- PIO اختياري لقراءة ADS8861: GP8=CONVST، GP9=SCLK، GP10=DOUT.
- النوافذ المرشحة: 8/12/16/24/36/52/72/100µs بعد هبوط GP4.
- الاستراتيجية الحالية: ثماني عينات داخل اضمحلال نبضة TX واحدة، وليس عينة واحدة عبر ثماني نبضات.
- SCLK المحسوب نحو8.929MHz بنسبة تشغيل50%، وCONVST HIGH=768ns، وأول SCLK بعد120ns من هبوط CONVST.
- `ENABLE_ADS8861_CAPTURE=0`؛ مسار ADC مدمج في البناء لكنه معطل افتراضياً حتى تركيب ADC والحماية والتغذية.

**تحذير:** GP4 خرج منطق 3.3V للاختبار فقط. ممنوع توصيله ببوابة MOSFET أو ملف أو دائرة 12V.

## 5. بروتوكول البيانات

الوثيقة:
- `docs/engineering/REV_A_DATA_PROTOCOL_AR.md`

الإطار الحالي:
- إطار MEASUREMENT واحد لكل نبضة TX، ويحتوي حتى 8 عينات 16-bit من النوافذ الزمنية داخل النبضة نفسها.
- حجم الإطار الكامل عند 8 عينات يقارب49 بايت.
- UART TTL 3.3V، السرعة المقترحة 921600 baud، 8N1.
- عند 1000 نبضة/ثانية ينتج تقريباً49kB/s قبل رسائل التحكم، أي نحو53% من السعة النظرية لـ921600 baud.
- CRC16، sequence، timestamp، valid mask، وDEVICE_INFO لتحديد نموذج ADC وصيغة العينة.

هذا عقد بيانات ومرجع Python؛ لم يثبت بعد UART Hardware Loopback أو تكامل Firmware RP2040 مع ESP32-S3.

## 6. حالة ملف البحث — DD32 baseline الحالي

**DD32 هو baseline الهندسي الحالي لـRev A** ببنية TX/RX منفصلين وRX تفاضلي. أهداف اللف:
- TX: 25m، سلك مينا 0.60mm، 20 لفة.
- RX: 35m، سلك مينا 0.40mm، 30 لفة.
- DCR المحسوبة لمسار نحاسي واحد عند20°C: TX≈1.52–1.75Ω وRX≈4.80–5.93Ω.

هذه أهداف تصميم وتقديرات حسابية، وليست قياسات أو مواصفات شراء/تصنيع نهائية. طوبولوجيا توصيل اللفات وقياس L/DCR الفعلي يحسمان النموذج المقبول.

Mono Spiral يبقى دراسة بديلة مستقلة محفوظة، ولا تُنقل قيم L/R/clamp/الطاقة منه إلى DD32. يمكن مقارنة بدائل أخرى إذا ظهرت قياسات أو محاكاة موثوقة، لكن DD32 يبقى baseline الحالي حتى يثبت بديل أفضل بالاختبار.

## 7. الوثائق الهندسية الحالية

- `ISLAM.md`: دستور إسلام وسجل المشروع الشامل.
- `docs/engineering/REV_A_ARCHITECTURE_AR.md`: معمارية Rev A والحسابات المشروطة.
- `docs/engineering/REV_A_ANALOG_FRONT_END_AR.md`: واجهة RX التناظرية المرشحة.
- `docs/engineering/REV_A_DATA_PROTOCOL_AR.md`: UART والبيانات وCRC.
- `docs/engineering/REV_A_BENCH_TEST_PLAN_AR.md`: خطة الاختبار الآمن على الطاولة.
- `docs/engineering/REV_A_PINMAP_DRAFT_AR.md`: خريطة أرجل أولية غير نهائية.
- `docs/engineering/COIL_TOPOLOGY_STUDY_AR.md`: مقارنة هندسات ملف البحث، مخاطر إلغاء الهدف في RX التفاضلي، وتعويض Time-Domain Bucking.
- `docs/engineering/COIL_TOPOLOGY_COMPARISON_TEMPLATE.csv`: قالب تسجيل التجارب المقارنة بين هندسات الملفات.
- `docs/engineering/ADS8861_PIO_TIMING_AUDIT_AR.md`: تدقيق حسابي لتوقيت PIO/ADS8861 وجدول النوافذ.
- `docs/engineering/RX_RECOVERY_BUDGET_AR.md`: ميزانية استعادة RX بعد TX وخيارات blanking وخطة القياس.
- `docs/engineering/REV_A_MEASUREMENT_LOG_TEMPLATE.csv`: قالب تسجيل القياسات.
- `firmware/rp2040_timing_test/`: برنامج اختبار التوقيت وPIO.

## 8. ما لم يثبت بعد

- لا توجد قياسات فعلية لملف بحث مختار؛ لم يُحسم الملف.
- لا يوجد اختبار timing jitter فعلي على RP2040-Zero براسم/محلل منطقي.
- لا يوجد اختبار Hardware للـADS8861 أو THS4521 أو مرجع ADC.
- لا توجد قيم حماية RX أو gain أو damping نهائية.
- لا يوجد مخطط KiCad أو PCB/PCBA نهائي.
- لا يوجد اختبار قدرة TX بملف بحث؛ لا تبدأ مرحلة القدرة قبل حساب الارتداد والطاقة والحماية.
- لا يوجد اتصال UART مثبت بين RP2040 وESP32-S3.
- لا يوجد اتصال مثبت بين التطبيق واللوحة الحقيقية.
- لا يوجد قياس ميداني موثق لعمق أو تصنيف أو دقة.

## 9. خطوات الاستكمال بالترتيب

1. تدقيق PIO/ADS8861 مقابل ورقة TI ومراجعة توقيت GP4→CONVST→SCLK→DOUT.
2. اختبار RP2040-Zero رقمياً دون أي مرحلة قدرة، وتسجيل jitter والنوافذ الفعلية.
3. اختبار واجهة RX/ADC منخفضة الإشارة دون TX، مع VREF وsettling والضوضاء.
4. إكمال مقارنة هندسات الملف وتحديد المرشح الأفضل بالقياس، لا بالافتراض.
5. إعادة تصميم حماية RX والتضخيم والمرجع حسب الملف الفائز.
6. حساب مرحلة TX والطاقة والارتداد واختبارها بحمل بديل محدود التيار.
7. اختبار TX/RX المتكامل ثم UART مع ESP32-S3.
8. ربط التطبيق بالقياسات الحقيقية، ثم الاختبارات الميدانية والتربة وقاعدة بيانات التعلم.
9. بعد اجتياز بوابات الاختبار فقط: KiCad وBOM وPCB/PCBA والنسخة الإنتاجية.

## 10. قاعدة السلامة والتوثيق

- لا توصل GP4 ببوابة MOSFET أو ملف البحث.
- لا توصل 12V إلى RX أو ADC أو RP2040.
- لا تختبر مرحلة TX دون مزود محدود التيار ومسبار مناسب لقياس عقد الجهد العابرة.
- لا تستخدم مشبك أرضي راسم عادي على عقدة تبديل عائمة.
- كل قيمة تصنف: من ورقة بيانات، محسوبة، مقاسة على الطاولة، أو مثبتة ميدانياً.
- لا تعلن نجاح اختبار أو عمق أو دقة دون سجل قابل للتحقق.
- لا تدمج PR #7 ولا تعتمد شراء نهائي قبل مراجعة العتاد والاختبارات الفيزيائية.


## 11. تحديث متابعة 2026-11-11 — CI #211 وتدقيق PWM marker

- اكتمل GitHub Actions run #211 (ID: `43076181689`) على commit `7fe4f2d86a4a24c2cc360522a847f70048d0d9a1` بنجاح في الوظائف الثلاث: `protocol-tests` و`rp2040-firmware` و`android-app`.
- نتيجة البناء تثبت نجاح الاختبارات وبناء ملفات APK وUF2 فقط؛ لا تثبت تشغيلها على الهاتف أو لوحة RP2040 أو دائرة القياس.
- أضيف اختبار حسابي في `tools/test_rev_a_timing.py` لحراسة علاقة GP5 sample marker بحافة هبوط GP4: نبضة GP4 الاسمية20µs، ثم GP5 يهبط عند28/32/36/44/56/72/92/120µs من بداية الفترة، أي بعد8/12/16/24/36/52/72/100µs من هبوط GP4.
- قيم PWM المحسوبة عند125MHz ومقسم20 هي175/200/225/275/350/450/575/750 tick؛ فترة PWM=62500 tick. هذه حسابات من الكود وليست قياسات على الأرجل.
- commit الاختبار الجديد: `4a8418e3356ebfe623d7d6bbb9622b3ad94940d1`. اكتمل CI #212 بنجاح في الوظائف الثلاث.
- لا تزال `ENABLE_ADS8861_CAPTURE=0`، ولا يوجد قياس jitter أو settling أو Hardware Loopback على لوحة فعلية.


## 12. متابعة هندسية إضافية — دقة سائق مرجع ADC

أضيف إلى `docs/engineering/REV_A_ANALOG_FRONT_END_AR.md` تنبيه حسابي: THS4281 منشور له settling إلى0.01% خلال150ns لخطوة2V؛ هذا يعادل200µV، بينما نصف LSB النظري لـADS8861 عند VREF=4.096V يساوي31.25µV. لا يثبت الرقم المنشور وحده أن سائق المرجع المركب يستقر إلى نصف LSB. يجب محاكاة OPA333+THS4281 مع شبكة REF الفعلية وقياس droop/settling عند التحويل. قيم0.2Ω و10µF ما زالت baseline من TI وليست BOM معتمدة مع ADR4540B.
المصدر: TI THS4281 وADS8861: https://www.ti.com/product/THS4281 وhttps://www.ti.com/product/ADS8861


## 13. إغلاق متابعة CI #212 — 2026-11-11

تم التحقق من jobs التشغيل #212 (ID: `43076666839`) على commit `4a8418e3356ebfe623d7d6bbb9622b3ad94940d1`: 
- `protocol-tests`: completed / success.
- `android-app`: completed / success، بما يشمل بناء APK والتحقق منه ورفعه كـartifact.
- `rp2040-firmware`: completed / success، بما يشمل بناء UF2 والتحقق منه ورفعه كـartifact.
النتيجة: جميع الوظائف الثلاث ناجحة. لا يعني ذلك أن APK ثُبّت على هاتف أو أن UF2 فُلح على لوحة فعلية.
رابط التشغيل: https://github.com/Khaledserdani/IslamDetector/actions/runs/43076666839


## 14. تدقيق PWM marker بعد CI #212

وجدت مراجعة RP2040 PWM أن CC مزدوج التخزين، وأن الكتابة أثناء التشغيل تُفعّل عند الالتفاف التالي. لذلك كان تسلسل ISR السابق يكرر نافذة profile 0 دورة إضافية عند بدء التشغيل. عولج ذلك في `firmware/rp2040_timing_test/src/main.c` بفصل active/queued profile وحجز profile 1 بعد تمكين PWM وقبل أول التفاف. أضيف اختبار `test_pwm_compare_pipeline_is_primed_without_startup_duplicate` في `tools/test_rev_a_timing.py` لمحاكاة تسلسل 0..7 دون التكرار البدئي. commit الإصلاح والاختبار: `2a5231d3c637d8e5e623afac47669b341ac72223` و`5cea3844f7a77c6b47087b0f6d2778e765cd4ed7`. اكتمل CI #218 بنجاح في الوظائف الثلاث؛ راجع القسم 15 أدناه.


## 15. إغلاق CI #218 — 2026-11-11

تم التحقق من GitHub Actions run #218 (ID: `43077128517`) على commit `6d6e2bf7af9d7a99d944c56d850574de5eb3db16`، وجميع الوظائف مكتملة وناجحة:
- `protocol-tests`: completed / success.
- `rp2040-firmware`: completed / success؛ نجح تثبيت ARM toolchain، وبناء Firmware، والتحقق من UF2 ورفعه.
- `android-app`: completed / success؛ نجح بناء APK والتحقق منه ورفعه.

Artifacts المنشورة وغير منتهية الصلاحية وقت التحقق:
- `IslamDetector-Original-APK` — ID `13881397828`، الحجم 18,729 bytes.
- `IslamDetector-RevA-RP2040-Timing-Test-UF2` — ID `13881663503`، الحجم 27,606 bytes.

رابط التشغيل: https://github.com/Khaledserdani/IslamDetector/actions/runs/43077128517

هذا نجاح بناء واختبارات CI فقط؛ لا يثبت تثبيت APK على هاتف أو تفليش UF2 على لوحة فعلية أو صحة التوقيت الكهربائي. لا تزال قياسات GP4/GP5 وCONVST/SCLK/DOUT وjitter وHardware Loopback مطلوبة. تبقى `ENABLE_ADS8861_CAPTURE=0`، وPR #7 مفتوحاً كمسودة Draft وغير مدمج.


## 16. ميزانية استعادة RX بعد TX

أضيفت `docs/engineering/RX_RECOVERY_BUDGET_AR.md` لتفصل زمن استعادة السلسلة كاملة: اضمحلال TX، الحماية/clamp، أي blanking switch، recovery المضخم، شبكة R/C وVOCM، ثم مدخل ADC وVREF. النتيجة الأساسية: نافذة 8µs اسمية وليست معتمدة حتى يثبت القياس أن جميع العقد عادت إلى المجال الخطي قبل العينة.

تدقيق الداتا شيت: THS4521 يذكر 80ns typical عند overdrive=±0.5V فقط؛ لا يجوز تعميمه على transient ملف PI. ADS8861 يذكر overvoltage recovery إلى16-bit بقيمة290ns، لكن ذلك لا يحمي المدخل من تجاوز operating/absolute maximum ولا يصف استعادة AFE السابقة. مجال التشغيل لكل AIN هو −0.1V إلى VREF+0.1V، والحد المطلق −0.3V إلى VREF+0.3V.

تم توثيق خيارات blanking (series/shunt/after-amplifier/PD) ومخاطرها، وخطة اختبار تدريجية من دون TX إلى محاكاة transient ثم حمل وهمي، دون اعتماد أي TVS أو switch أو قيم R/C قبل القياس. لا تزال `ENABLE_ADS8861_CAPTURE=0`.

مراجع المصنع: https://www.ti.com/lit/ds/symlink/ths4521.pdf وhttps://www.ti.com/lit/ds/symlink/ads8861.pdf.


## 17. موازنة SCLK في واجهة ADS8861
تم تعديل تعليمات PIO من HIGH=6/LOW=7 دورات إلى HIGH=7/LOW=7 دورات عند125MHz: 56ns لكل مستوى، 112ns للفترة، 8.929MHz بنسبة تشغيل50%. هذا يوسّع هامش مستوى SCLK العالي فوق الحد الأدنى 45%، مع بقاءه ضمن تردد ADS8861 المسموح. زادت قراءة16-bit من208 إلى224 دورة (1.792µs)، وخُفضت delay-loop counts بعد أول نافذة بمقدار16 دورة حتى تبقى النوافذ الاسمية 8/12/16/24/36/52/72/100µs كما هي. كلمات التأخير الجديدة في `ads8861_capture.c`، واختبارات Python محدثة. CI #231 على commit `726f04da8889dda43d63515dc2b7ddbf41fbe9a9` قيد التنفيذ؛ لا يعتمد التعديل حتى ينجح. لا توجد قياسات فعلية على الأرجل بعد.


## 18. قيد حماية THS4521
تم توثيق حد Absolute Maximum لفرق VIN+−VIN− في THS4521 وهو1V فقط، مع حدود common-mode والخرج المنشورة عند تغذية5V. هذا تصنيف حد أقصى وليس هدف تشغيل. لذلك يمنع توصيل ملف RX مباشرة بالمضخم؛ يجب حساب شبكة حماية/تخميد تفاضلية من transient وممانعة الملف قبل تثبيت أي قيم. أضيف التحذير إلى `REV_A_ANALOG_FRONT_END_AR.md` و`REV_A_PINMAP_DRAFT_AR.md` و`RX_RECOVERY_BUDGET_AR.md`.


## 19. ميزانية المجال الديناميكي والكسب
أضيفت `docs/engineering/AFE_DYNAMIC_RANGE_BUDGET_AR.md`: عند VREF=4.096V يكون LSB التفاضلي النظري125µV، وSNR ADS8861 النموذجي96.5dB يعادل تقريباً43.3µVrms عند full-scale sine (استنتاج تقريبي لا ضمان لقياس PI). في THS4521 حد VIN+−VIN− المطلق1V، ومجال common-mode المضمون عند5V يقارب0..3.5V، وحد الخرج عند حمل1kΩ يقارب0.2..4.65V. مع VOCM=2.048V ينتج حد تفاضلي تقريبي3.696V peak في شروط الحمل المذكورة. لذلك لا نثبت Gain/RF/RG قبل قياس أكبر transient وأصغر إشارة مفيدة والضوضاء الكلية. لا يزال ADC capture معطلاً افتراضياً.


## 20. توسيع سجل مقارنة هندسات الملف
تم توسيع `COIL_TOPOLOGY_COMPARISON_TEMPLATE.csv` بإضافة موضع الهدف X/Y ومنطقته بالنسبة للفصوص، ومقاييس transient وclip-release وأول نافذة خطية وضوضاء كل من RX-A وRX-B، إضافة إلى SNR للمجموع والفرق. هذا يسجل مناطق إلغاء الهدف وعدم التماثل في هندسات RX المزدوجة بدلاً من الاكتفاء بقيمة RX واحدة.


## نقطة التوقف — 2026-11-11
بناءً على طلب المستخدم، تم حفظ الحالة الكاملة في `ISLAM.md` وإيقاف العمل الهندسي مؤقتاً للنقاش. الفرع `hardware/rev-a-measurement-design`، PR #7 Draft وغير مدمج، والرأس قبل هذا التحديث `56da984e59924b84591c0add3361635b2bec83ff`. CI #233 و#236 و#237 و#240 و#241 و#242 ناجحة؛ CI #243 على الرأس المذكور كان قيد التنفيذ: protocol-tests ناجح وRP2040/Android قيد التنفيذ. لا تسجل نجاح #243 حتى إعادة فحصه. جميع قرارات هندسات الملف غير نهائية، DD32 مرجع فقط. SCLK=8.929MHz متوازن 50%، قراءة ADS8861 1.792µs، النوافذ الاسمية 8/12/16/24/36/52/72/100µs؛ الحسابات لم تقاس على العتاد. THS4521 فرق VIN± المطلق1V، لا توصيل مباشر للملف. Gain/RF/RG غير معتمدة. `ENABLE_ADS8861_CAPTURE=0`. لا دمج PR ولا شراء أو تشغيل عتاد قبل النقاش والاستئناف الصريح. عند الاستئناف افحص PR وCI #243 أولاً.


## 22. متابعة إصلاح إعادة تسليح الالتقاط — 2026-11-14

- HEAD: `f9d4f12722a47490630f657fad402af1b4f21405` على `hardware/rev-a-measurement-design`.
- أصلحنا تجاهل فشل `capture_arm_next_sweep()`: enum يوضح حالة عدم الجاهزية/نجاح sweep/فشل إعادة التسليح، وmain يوقف مولد التوقيت عند الفشل. commits: `9561d7f2d33136b7ccc059b4a4f231b394f5c14e`, `8f1166952c7a10bc85db847d2da0c59941333eeb`, `f9d4f12722a47490630f657fad402af1b4f21405`.
- CI run `43612891196` اكتمل Success في الوظائف الأربع (protocol-tests, rp2040-firmware, esp32-s3-bridge, android-app). APK artifact `14121305728`، وUF2 artifact `14120822394`، صلاحية حتى 2026-12-14.
- حد الإثبات: CI build/host tests فقط. `ENABLE_ADS8861_CAPTURE=0`؛ لا UART producer ولا MEASUREMENT serializer ولا RP2040 command receiver/DEVICE_INFO transmitter؛ لا handshake أو loopback أو تطبيق مرتبط بقياس حقيقي. لا تُعلن ADS8861/VREF كعتاد موجود قبل تركيبه.
- PR #7 Open Draft وغير مدمج، و`main` لم يتغير.
- التالي: بناء واختبار encoder/serializer على RP2040 مقابل golden vectors، ثم command receiver وDEVICE_INFO صادق، وبعدها loopback منخفض الجهد عند تثبيت pinout. لا ACK قبل تعريف payload.


## 23. متابعة Rev A — 2026-11-22

- PR #6 مغلق وغير مدمج، وPR #7 مفتوح Draft؛ لا دمج.
- على HEAD `57f5560d73d5b2ffd5e9cb2675cd6c686e65c452` فشل تشغيل push #2080 وpull_request #2081 بـ`startup_failure` قبل إنشاء Jobs؛ لا توجد logs أو Artifacts حديثة.
- آخر بناء كامل ناجح يظل CI #1379 على commit `e687144` بتاريخ 2026-11-16، مع APK وUF2 Artifacts موجودة لذلك commit فقط.
- مراجعة Android النصية لم تكشف خطأ compile مؤكداً؛ لم نغيّر الكود دون build.
- ESP32 parser/session وDEVICE_INFO موجودة برمجياً، لكن UART bridge معطل وGPIO غير معينة، ولا يوجد Wi-Fi/WebServer بعد.
- RP2040 PIO ADS8861 driver موجود لكنه معطل افتراضياً، وDEVICE_INFO=ADC_NONE، ولا يوجد MEASUREMENT producer أو UART loopback.
- DD32 هو baseline الحالي؛ مواصفات TX/RX وDCR المذكورة أهداف/حسابات وليست قياسات.
- لا قياس مادي أو شراء أو توصيل TX عالي الطاقة. وصف PR #7 حُدث ليوضح أن DD32 هو baseline الحالي وأن سجل Mono Spiral في 2026-11-18 تاريخي/بديل. الخطوة التالية: معالجة عائق Actions ثم استعادة CI حديث ناجح، وبعده MEASUREMENT producer وUART loopback منخفض الجهد.

## 24. نقطة تحقق محدثة — 2026-11-29

- رأس الكود الذي اجتاز التحقق الكامل: `255845a668a49bd4008d88e93c3b09f8591ba5a5`.
- CI #2123 / run ID `46150043671` نجح في الوظائف الأربع: protocol-tests (94 Python tests + C parser/session + HTTP policy)، RP2040 UF2، Android APK، ESP32-S3 ESP-IDF v5.4.
- Artifacts: UF2 ID `15265063219` (30,262 bytes؛ 150 blocks؛ Family ID `0xE48BFF56`)، APK ID `15266005347` (21,736 bytes)، ESP32-S3 build-only ID `15265925702` (118,796 bytes). ESP32 BIN=189,936 bytes، 6 segments، checksum/validation hash valid.
- PR #6 مغلق وغير مدمج وفق GitHub؛ PR #7 مفتوح Draft وغير مدمج. لا إعادة فتح أو دمج أو rebase.
- مراجعة Android/Manifest/Gradle/SQLite/CSV لم تكشف خطأ مصدر مؤكداً. لا تثبيت على هاتف ولا اتصال Wi-Fi مع لوحة.
- ADS7054 fallback لا يشارك PIO driver ADS8861؛ يلزم CS/SCLK/SDO driver مستقل، AVDD reference، common-mode AVDD/2، وpower-up offset calibration.
- العتاد لم يتغير: ADS8861 capture disabled، DEVICE_INFO=ADC_NONE، لا MEASUREMENT producer، UART/SoftAP disabled وESP32 GPIO غير مثبتة. لا قياس DD32 أو حماية RX/TX نهائية أو KiCad/BOM/PCB/PCBA.
- تحديثات هذا اليوم توثيقية فقط بعد CI #2123؛ تزامن PR شغّل CI #2126 بسبب aggregate PR diff، ونجحت الوظائف الأربع. Artifacts: APK `15312327234`، UF2 `15312492982`، ESP32 build-only `15312019545`. لا توجد تغييرات Firmware أو Android.


## 25. متابعة يوم 2026-11-30 — CI #2127

- HEAD الذي فُحص: `d96507cce2bb4e00e3523e1bbae6d767211c01fe` على `hardware/rev-a-measurement-design`.
- [CI #2127 / run ID `46267319165`](https://github.com/Khaledserdani/IslamDetector/actions/runs/46267319165) نجح في الوظائف الأربع: 94 اختبار Python، C parser/session وHTTP policy، RP2040 UF2، Android APK، وESP32-S3 ESP-IDF v5.4.
- Artifacts: UF2 `15311759162` (30,262 bytes؛ 150 blocks؛ Family ID `0xE48BFF56`)، APK `15311873940` (21,734 bytes)، ESP32-S3 BUILD-ONLY `15311779286` (118,791 bytes). تفاصيل SHA-256 وحدود كل ملف في `docs/engineering/REV_A_CHECKPOINT_2026-11-30_CI2127_AR.md`.
- Android source/Manifest/Gradle راجعت؛ لم يظهر خطأ مصدر مؤكد. ظهر تحذير API deprecated فقط. لا تثبيت هاتف أو اختبار Wi-Fi end-to-end.
- ESP32 UART/SoftAP ما زالا disabled افتراضياً وGPIO=-1؛ RP2040 يعلن ADC_NONE؛ `ENABLE_ADS8861_CAPTURE=0`؛ لا MEASUREMENT producer ولا loopback أو قياس عتاد.
- DD32 يبقى baseline، لكن DCR/L/Q/القطبية/الاقتران وRX transient/clip-release لم تُقَس. لا KiCad/BOM/PCB/PCBA نهائي ولا تشغيل TX عالي الطاقة.
- GitHub: PR #6 مغلق وغير مدمج مع بقاء Draft flag؛ PR #7 مفتوح Draft وغير مدمج. مقارنة الفرع مع main: 644 ahead و6 behind. لا إعادة فتح أو merge أو rebase تلقائي.
- الخطوة التالية: تثبيت طراز ومراجعة لوحة ESP32-S3 ومخططها الرسمي، ثم continuity وUART loopback منخفض الجهد؛ بالتوازي قياس DD32 الفعلي قبل اعتماد AFE والحماية.

[التقرير التفصيلي](engineering/REV_A_CHECKPOINT_2026-11-30_CI2127_AR.md)


## 26. متابعة 2026-12-01 — CI #2137 وفصل Measurement Producer

- الرأس السابق قبل هذا التعديل: `4dc404d13fb376535bc7459e9b1ad4684cae4f16`.
- [CI #2137 / run ID `46583371975`](https://github.com/Khaledserdani/IslamDetector/actions/runs/46583371975) نجح في الوظائف الأربع. وظيفة البروتوكول شغّلت 95 اختبار Python، واختبارات C parser/session وHTTP policy؛ RP2040 بنى UF2 صالحاً (156 كتلة، 39,936 بايت payload، Family ID `0xE48BFF56`, SHA-256 `6f2d51ceb07f0fe8f50b91d9507920bdebf1ea3c98f6f9298c8537354398b49c`). Android `BUILD SUCCESSFUL` وAPK صالح؛ ESP32-S3 image checksum valid، لكن artifact موسوم BUILD-ONLY-NOT-FOR-FLASH.
- Artifacts: RP2040 UF2 ID `15456241314` (31,349 bytes)، Android APK ID `15455766880` (21,736 bytes)، ESP32-S3 build-only ID `15455891768` (118,855 bytes).
- في هذا التشغيل ظهر producer مشروط داخل `main.c`، لكن macros الثلاثة بقيت صفراً؛ لذلك لا يُنتج MEASUREMENT فعلي ولا يعلن ADC. CI #2137 بنى المسار الافتراضي فقط ولم يختبر helper producer المنفصل الذي أضيف بعده.
- التغيير الحالي فصل تكوين الإطار في `rev_a_measurement_producer.c/.h` وأضاف C host test للـround-trip، raw16، sentinels، CRC، sequence failure semantics. أضيفت الوحدة إلى CMake وإلى CI؛ ينتظر هذا الرأس تشغيل CI جديداً.
- مراجعة Android: `MainActivity.java` يستخدم طلبات HTTP بمهلة connect/read 2500ms ويفصل الاتصال في `finally`، ويعزل SQLite/CSV عن خيط الواجهة. Manifest يطلب INTERNET وACCESS_NETWORK_STATE فقط؛ لا تثبيت أو Wi-Fi end-to-end.
- الحالة المادية لم تتغير: RP2040 capture disabled وDEVICE_INFO=ADC_NONE؛ ESP32 UART/SoftAP disabled وGPIO=-1؛ لا loopback أو flash أو قياسات DD32 أو RX transient/clip-release. لا KiCad/BOM تصنيع نهائي أو تشغيل TX.
- PR #6 مغلق وغير مدمج وفق GitHub (Draft flag باقٍ). PR #7 مفتوح Draft وغير مدمج. لم يُفتح #6 ولم يدمج أي PR ولم يُعدل main.
- العائق التالي: تثبيت طراز/مراجعة لوحة ESP32-S3 ومخططها الرسمي قبل تحديد UART GPIO، ثم loopback 3.3V منخفض الجهد؛ بالتوازي قياس DD32. بعد نجاح CI الجديد، راجع اختبار producer ووقت إرسال UART blocking قبل أي تفعيل.

[CI #2137](https://github.com/Khaledserdani/IslamDetector/actions/runs/46583371975)


## متابعة 2026-12-02 — CI #2144 وتحصين بوابة Android

- الرأس الذي فُحص قبل هذا التحديث: a0dea7271d7cfb4273db245333ff3ea59ee1e65d، والفرع hardware/rev-a-measurement-design.
- CI #2144 / run ID 46660780249 اكتمل بنجاح 4/4:
  - Protocol: 95 اختبار Python، واختبارات C للـparser/session وMeasurement Producer وHTTP policy.
  - RP2040: build ناجح وUF2 صالح: 156 كتلة، 39,936 بايت payload، Family ID 0xE48BFF56، SHA-256 3657b353802ae3f68e78a4918ddf149d86421486a7f016b40d5d2589be2e4a77.
  - Android: BUILD SUCCESSFUL، APK artifact ID 15493589465 بحجم 21,733 بايت.
  - ESP32-S3: build/image validation ناجح؛ artifact ID 15493269555 هو BUILD-ONLY وليس ملفاً للتفليش.
- UF2 artifact ID 15495510062، ملف ZIP مرفوع بحجم 31,350 بايت؛ تحقق UF2 من السجل أعلاه. هذا Firmware اختبار توقيت منطقي وليس ADC/TX.
- مراجعة Android وجدت فجوة سلامة: كان ممكناً عرض/حفظ حقل signal رقمي حتى مع عدم تأكيد ADC. عُدلت البوابة لتتطلب معاً measurement_available وdevice_info_valid وadc_present، وإلا تعرض القيم -- ولا تحفظها SQLite. أضيف regression test.
- Manifest يحتوي فعلاً على INTERNET وACCESS_NETWORK_STATE وusesCleartextTraffic=true؛ لم نضف صلاحيات جديدة. بقي تحذير deprecated API غير حاجب للبناء.
- الحالة المادية لم تتغير: ENABLE_ADS8861_CAPTURE=0 وDEVICE_INFO=ADC_NONE في firmware الافتراضي؛ UART وSoftAP disabled، وESP32 GPIO=-1. لا flash أو loopback أو ADC/coil measurements.
- PR #6 مغلق وغير مدمج وفق GitHub، مع بقاء Draft flag؛ لم يُفتح أو يُدمج. PR #7 مفتوح Draft وغير مدمج. الفرع متباعد 671 ahead و6 behind عن main؛ لا rebase ولا merge.
- الخطوة التالية: مراجعة CI الناتج عن بوابة Android الجديدة، ثم تثبيت موديل/مراجعة لوحة ESP32-S3 ومخططها الرسمي قبل اختيار UART GPIO؛ بالتوازي قياس DD32 فعلياً. لا شراء ولا تشغيل TX.


### تصحيح اختبار CI #2145

- CI #2145 كشف خطأً في تعبير regex داخل اختبار source-contract الجديد: تم تهريب النقطة والأقواس مرتين، لذلك فشل الاختبار نفسه رغم أن شرط Java موجود كما هو مقصود.
- راجعنا سجل الوظيفة protocol-tests وتأكدنا أن الفشل محصور في assertion الاختبار؛ لم يكن خطأ Java أو Firmware. استبدلنا regex المعقد بتحققين نصيين مباشرين من شرط measurement_available وشرطي device_info_valid/adc_present.
- وظائف RP2040 وESP32-S3 وAndroid في #2145 كانت لا تزال قيد التنفيذ عند الفحص؛ لن ننسب لها نجاحاً أو فشلاً قبل اكتمالها. CI الجديد بعد التصحيح هو المرجع التالي.


### تصحيح المخزون الفعلي — 2026-12-02
- المستخدم أكد في 2026-12-01 أن المخزون الفعلي للمشروع صفر قطع إلكترونية؛ لا ESP32-S3-N16R8 ولا RP2040-Zero ولا Power Bank أو USB-C مثبتة الملكية حالياً.
- أسماء القطع في التصميم هي مرشحات مطلوبة وليست قطعاً مشتراة. يجب أن يعكس BOM الكمية المطلوبة كاملة ولا يخصم قطعاً غير موجودة.


## 27. متابعة 2026-12-10 — توحيد DD32 وسد فجوة نقل القياسات الخام

- **HEAD الحالي بعد التحديثات:** 4f6f4478b0e7e0597d0a924b79c8a7809f901cde على hardware/rev-a-measurement-design.
- **طلبات الدمج:** PR #6 مغلق وغير مدمج (Draft flag قد يبقى ظاهراً)؛ PR #7 مفتوح Draft. لا دمج ولا تعديل لـmain ولا rebase.
- **CI السابق المثبت على HEAD السابق:** [Run ID 47343800978 / CI #2151](https://github.com/Khaledserdani/IslamDetector/actions/runs/47343800978) نجح في Android وProtocol وRP2040 وESP32-S3. UF2 artifact 15844793511 هو Timing-Test فقط؛ Android APK 15846093682؛ ESP32 artifact 15846647477 build-only. هذه النتائج لا تخص التغييرات الحالية بعد.
- **تصحيح الوثائق:** أزيل تعارض Mono Spiral في REV_A_PURCHASE_PLAN_AR.md وCOIL_TOPOLOGY_STUDY_AR.md؛ DD32 الآن baseline موحد، وMono Spiral بديل. صُححت حدود AFE وRX recovery وTX draft.
- **ربط القياسات الخام برمجياً:** أضيف مستهلك FreeRTOS لطابور MEASUREMENT في ESP32، مع إبطال آخر Sweep عند تغير/فقد DEVICE_INFO والتحقق من info_generation. أضيفت حقول HTTP لآخر Sweep خام فقط، مع إبقاء measurement_available=false وsignal/confidence/depth null.
- **Android:** تمت إضافة SQLite raw_sweeps منفصلة عن readings التحليلية، مع حفظ ADC identity/format/resolution/input/VREF/profile/flags/valid_mask/sample_count/RAW16، وتصديرها في CSV. لا يتم تحويل raw words إلى عمق أو نوع معدن.
- **اختبارات الانحدار:** أضيفت اختبارات source-contract لقرار DD32 ولمستهلك الطابور ومسار raw-only.
- **ما لم يثبت:** لا CI على HEAD الحالي بعد؛ لا compile فعلي لهذا التعديل حتى اكتمال Actions. لا يوجد اختبار UART loopback أو SoftAP أو اتصال هاتف فعلي. لا توجد قياسات ADC/coil أو قياسات DCR/L/Q أو clip-release.
- **قيد مهم:** واجهة /status تعرض أحدث Sweep فقط؛ مع معدل PI عالٍ قد لا تكون polling كل ثانيتين كافية لحفظ كل sweeps. يجب قبل اعتماد acquisition stream إضافة endpoint batch/cursor أو قناة streaming مع اختبار عدم فقد الإطارات.
- **العتاد:** ENABLE_ADS8861_CAPTURE=0, ADS8861_HARDWARE_VALIDATED=0, REV_A_PHYSICAL_TX_VALIDATED=0؛ UART/SoftAP غير مفعّلين افتراضياً وESP32 GPIO غير معينة. المخزون صفر.
- **التصنيع:** لم يظهر أي ملف KiCad أو Gerber/Drill أو BOM أو PCBA/assembly في شجرة المستودع عند HEAD قبل هذه التغييرات. لا توجد حزمة تصنيع.
- **الخطوة التالية:** إكمال CI وإصلاح ما يكشفه؛ ثم إضافة نقل batch لا يفقد الإطارات وتوسيعه باختبارات؛ بعدها تعيين لوحة ESP32 الدقيقة وGPIO، اختبار UART/PIO منخفض الجهد، قياس DD32، اعتماد AFE/حماية/قدرة، ثم KiCad وBOM والتصنيع.


## 28. متابعة 2026-12-10 — Batch RAW16 وSQLite v5 والتحقق من فجوات البيانات

- **HEAD الحالي:** c6a30386b2c19207750ad7a4d1f4268c57287453 على hardware/rev-a-measurement-design.
- **الفرع مقارنة بـmain:** 795 commits ahead و34 behind حسب GitHub. لا merge/rebase ولا تعديل main؛ يلزم تحليل فرق منفصل قبل أي مزامنة.
- **PR #6:** مغلق وغير مدمج؛ Draft flag ما زال ظاهراً في metadata. **PR #7:** مفتوح Draft وغير مدمج. لم يُعد فتح #6 ولم يُدمج أي PR.
- **CI:** أحدث تشغيل ناجح يمكن ربطه هو CI #2151 / run ID 47343800978 على SHA 782731a بتاريخ 2026-12-04، وليس على HEAD الحالي. لا يظهر تشغيل GitHub Actions أحدث على SHA الحالي c6a303. لذلك تعديلات البرمجيات الحديثة غير مبنية/غير مختبرة بواسطة CI بعد. لا ننسب Artifacts #2151 إلى الرأس الحالي.
- **ESP32:** أضيف Measurement Consumer مستقل لطابور FreeRTOS، مع مقارنة info_generation وإبطال history عند تغيير/فقد DEVICE_INFO. أضيف history ring بحد أقصى 256 Sweep وكشف sequence gaps/overwrites، وAPI copy-after-cursor.
- **HTTP:** /measurements endpoint يستخدم has_cursor/after_sequence/limit بحد أقصى 16 Sweep في الصفحة، ويرجع bridge session ID وinfo_generation وgap_detected وmore_available وRAW16 metadata. تم إصلاح ترتيب التحقق من sample_count ليحدث قبل بدء chunked response، وإضافة errno/ERANGE للتحقق من overflow في query parsing.
- **Android:** fetchRawMeasurementBatches يجلب الصفحات على الترتيب، مع session/generation guard وsequence-gap warning. SQLite raw_sweeps schema v5 يحفظ session ID وinfo generation وADC metadata وRAW16، مع migration tests للإصدارات 1–5، وتصدير CSV.
- **تصحيح عدم القفز على العينات:** أزيل حفظ آخر Sweep من /status داخل applyStatus؛ الحفظ يتم من batch cursor فقط حتى لا يقفز المؤشر فوق عينات بينية عند وجود صفحات أخرى. توجد regression guard لهذا السلوك.
- **الاختبارات المضافة:** bounded measurement history/sequence wrap/gaps، HTTP batch schema/limits/session, Android cursor/migrations، وsource contracts لقرار DD32 وسلامة العرض.
- **غير مثبت:** لا CI على SHA الحالي؛ لا build Android/ESP-IDF/RP2040 بعد التغييرات الحالية. لا UART loopback/SoftAP/HTTP end-to-end على لوحات فعلية. لا ADC capture أو DD32 DCR/L/Q/قطبية/اقتران أو RX transient/clip-release.
- **قيد throughput:** history محدودة بـ256 Sweep؛ عند تجاوزها يعلن gap_detected. لا يضمن هذا استرجاع البيانات التي تجاوزت السعة. يجب اختبار المعدل والـpoll interval/timeout على العتاد قبل تفعيل acquisition.
- **التصنيع:** لا ملفات KiCad/PCB/Gerber/Drill/BOM نهائي/PCBA/assembly. المخزون المؤكد صفر. لا TX عالي الطاقة.
- **الخطوة التالية:** الحصول على تشغيل CI لنفس SHA وإصلاحه؛ ثم تنفيذ اختبار end-to-end صناعي عبر UART/HTTP وقياس throughput/drop rate. بعدها تثبيت موديلات اللوحات وGPIO، قياس DD32، اعتماد AFE/TX protection، ثم KiCad وBOM وحزمة التصنيع.


## 29. متابعة 2026-12-10 — قيود ESP32-S3 N16R8 وتحسين قفل تاريخ القياسات

- **HEAD بعد هذه الجولة:** 96247e6e7a9cc3139600d6e9dcf9881d190df42d على hardware/rev-a-measurement-design.
- **GitHub:** PR #6 مغلق وغير مدمج، وPR #7 مفتوح Draft. الفرع 801 commits ahead و34 behind main. لا merge/rebase ولا تعديل main.
- **CI:** لم يظهر تشغيل جديد على HEAD 96247e6. آخر نجاح قابل للتحقق #2151 / run 47343800978 على SHA 782731a بتاريخ 2026-12-04. لا ننسب نتيجته أو Artifacts إلى HEAD الجديد. التعديلات الجديدة لا تزال بحاجة إلى CI.
- **مرجع وحدة ESP32:** راجعت ورقة Espressif الرسمية ESP32-S3-WROOM-1/WROOM-1U Datasheet v1.8 (2026-03-02). إذا كانت الوحدة الفعلية هي WROOM-1-N16R8/WROOM-1U-N16R8، فالمواصفة 16MB QSPI Flash و8MB Octal-PSRAM، ومدى الحرارة المحيطة المعلن -40..+65°C. لا يثبت ذلك أن لوحة التطوير الفعلية تستخدم هذه الوحدة أو أن schematic اللوحة مطابق.
- **قيود GPIO المضافة:** GPIO33–GPIO37 تُعامل كغير متاحة في R8 Octal-PSRAM؛ GPIO0/3/45/46 strap/boot؛ GPIO19/20 USB D-/D+؛ GPIO43/44 UART0 console. لم يُختَر زوج UART. TX/RX GPIO تبقيان -1 وUART disabled حتى تعريف لوحة التطوير ورقم مراجعتها وschematic الرسمي.
- **تحسين history lock:** أضيفت Semaphore mutex مخصصة لـmeasurement history. أُخرج reset/push/copy لسجل 256 Sweep من interrupt-masking critical section، مع lock order موحد (history mutex ثم status critical) وحفظ info_generation guard. أضيفت source regression tests تثبت أن history push/copy خارج status critical section.
- **اختبارات الانحدار الجديدة:** N16R8 GPIO exclusions ودرجة الحرارة، UART unassigned defaults، measurement history mutex/order، HTTP query overflow، validation قبل chunking، Android batch-only ordered persistence.
- **ما لم يثبت:** لا CI على HEAD الحالي، ولا UART loopback أو SoftAP/HTTP/Android end-to-end، ولا قياس lock latency الفعلي. لا ADC capture أو قياسات DD32 أو RX transient/clip-release.
- **العتاد:** المخزون صفر؛ ESP32 board variant/revision لا تزال غير معروفة، وRP2040-Zero/ADC غير مركبة. بوابات ADC/TX مغلقة.
- **التصنيع:** لا KiCad/PCB/ERC/DRC/Gerbers/Drill/BOM/PCBA/assembly pack. الحالة NOT READY FOR FABRICATION.
- **الخطوة التالية:** الحصول على CI على هذا HEAD والتحقق من all jobs؛ ثم قياس UART/batch throughput/sequence gaps وcritical timing على boards محددة، وتثبيت pinout، ثم DD32 measurements وAFE/TX protection، ثم KiCad وباقي حزمة التصنيع.


## 30. متابعة 2026-12-10 — Producer epoch / sequence reset recovery

- **HEAD وقت التحديث:** 246561eda59b6d58ee73ae7b382b74fe6169e241 على فرع Rev A؛ الفرع 824 ahead و34 behind main. لا rebase/merge.
- **PR #6:** مغلق غير مدمج، مع Draft flag في metadata. **PR #7:** مفتوح Draft؛ لا دمج.
- **CI:** لا يوجد تشغيل حديث على SHA 246561e. آخر CI #2151 / run 47343800978 ناجح 4/4 على SHA 782731a بتاريخ 2026-12-04 فقط. التعديلات اللاحقة لم تُبنَ بعد.
- **تصحيح race بين session وHTTP:** أضيف measurement_session_id_out إلى API نسخ history، وتُعاد هوية الجلسة والصفحة من نفس history mutex snapshot؛ يقارن HTTP هذه الهوية مع bridge status بعد النسخ ويرفض 409 إذا حدث restart بين النسخ والإرسال. هذا يمنع نسب صفحة قديمة إلى bridge session جديدة.
- **RP2040 producer reset:** session decoder يتتبع last_measurement_sequence؛ يقبل rollover modulo 2^32، ويرفض duplicate، ويعامل backwards jump كـsequence reset: يبطل DEVICE_INFO، يمسح history، ويرسل طلب GET_INFO جديداً. أضيفت counters لـduplicate_measurements وmeasurement_sequence_resets واختبارات C للـrollover/duplicate/reset.
- **توثيق البروتوكول:** أضيفت قواعد producer epoch في REV_A_DATA_PROTOCOL_AR.md ودليل تكامل UART، مع توضيح أن reset لا يُكتشف قبل وصول قياس لاحق؛ يلزم boot nonce/heartbeat ببروتوكول تالٍ لتغطية حالة توقف الإرسال بالكامل.
- **Concurrency:** history mutex تبقى صالحة طوال عمر التطبيق حتى لا يحصل HTTP reader على mutex محذوفة أثناء stop/restart. reset/push/copy للسجل خارج status critical، مع ترتيب قفل ثابت.
- **التحقق:** اختبارات C/Python/source guards أضيفت، لكن لم تُنفذ محلياً لأن البيئة الحالية لا تستطيع الوصول إلى github.com عبر git clone، ولم يظهر CI على SHA الحالي. هذا يعني لا compile/CI evidence جديد حتى الآن.
- **العتاد:** لم يُختبر RP2040 reset متصلاً بـESP32، ولا UART/SoftAP/HTTP على لوحات حقيقية، ولا ADS8861 أو DD32 coil. لا يوجد DCR/L/Q/قطبية/اقتران أو RX transient/clip-release.
- **التصنيع:** لا KiCad/PCB/ERC/DRC/Gerber/Drill/BOM/PCBA/assembly. الحالة NOT READY FOR FABRICATION.
- **الخطوة التالية:** الحصول على CI على HEAD الحالي؛ ثم اختبار producer reset/rollover وbatch cursor وHTTP session race وSQLite persistence؛ ثم hardware board identification/UART/PIO/ADC، وبعدها DD32 measurement وAFE/TX safety والحزمة التصنيعية.


## 31. متابعة 2026-12-10 — سجل قياس DD32 قابل للتعبئة

- أضيف `docs/engineering/REV_A_DD32_MEASUREMENT_RECORD_TEMPLATE_AR.md`: نموذج قياس فارغ منظم لهندسة اللفات، درجة الحرارة، DCR Kelvin، L/Q بالتردد، إعدادات الأداة، القطبية، mutual coupling، ثم RX transient/clip-release كمرحلة لاحقة محظورة قبل اعتماد الحماية.
- أضيف رابط النموذج إلى `REV_A_BENCH_TEST_PLAN_AR.md` حتى تُحفظ النتائج الفعلية مع الأداة والظروف والـwaveform، ولا تختلط بالأهداف الحسابية.
- لا توجد قراءات في النموذج؛ كل الخانات تبدأ NOT MEASURED. لم يُضف DCR أو L/Q افتراضي.
- آخر CI المتاح لا يزال #2151 على SHA 782731a؛ ليس على الرؤوس الأحدث. لا build evidence جديد.
- الخطوة التالية: استكمال مراجعة source/test، ثم الحصول على CI حديث، وبعد توفر الملف وأجهزة القياس ملء السجل فعلياً قبل اعتماد AFE/TX.


## متابعة Rev A — 2026-12-20 — إعادة تحقق GitHub وCI على HEAD

- أُعيد حل مرجع الفرع مباشرة من GitHub: HEAD هو `111069b70cbbaad4df994959b51240acf4740cb1`، وآخر commit بتاريخ 2026-12-17 بعنوان `test(protocol): restore valid ADS8860 reference before session test`. تغييره البرمجي سطر واحد يعيد VREF صالحاً للاختبار بعد حالات الرفض السلبية في `test_rev_a_protocol.c`.
- مقارنة `main...hardware/rev-a-measurement-design`: الحالة diverged، الفرع 842 commits ahead و44 behind؛ لا merge أو rebase أو تعديل main.
- PR #6 مغلق منذ 2026-11-11 16:54:39 UTC، غير مدمج، وDraft flag ظاهر في metadata. PR #7 مفتوح Draft، آخر تحديث 2026-12-17؛ لم يتغير أي منهما.
- CI #2310 / run ID `50062939725` اكتمل success على SHA المطابق تماماً `111069b...` بتاريخ 2026-12-17. الوظائف الأربع نجحت: android-app، protocol-tests، rp2040-firmware، esp32-s3-bridge. لا توجد وظائف فاشلة في هذا التشغيل.
- protocol-tests: 107 اختبار Python نجحت؛ C protocol/session وmeasurement producer وbounded history نجحت. يتضمن مصدر الاختبار تغطية migration schema v1-v5 على SQLite host mirror؛ هذا ليس اختبار ترقية على Android runtime فعلي.
- RP2040: build ناجح؛ UF2 تحقق من 156 blocks و39,936 payload bytes وFamily ID `0xE48BFF56`، العنوان `0x10000000..0x10009C00`، SHA-256 `36021b122d4b2bf36fd088c25cf1d6a5311dcb1352201eec3dd11c2f3c8d60e6`. Artifact ID `17121995715` وحجم ZIP المرفوع 31,350 bytes. هو Timing-Test فقط، لا Firmware قياس ميداني.
- Android: Gradle BUILD SUCCESSFUL وAPK ZIP verification ناجح؛ SHA-256 للـAPK `262c93ea1ebab369ffce750285e6370fa41ea985c36e6a78a56cb9d25f51dfbc`. Artifact ID `17121144523` وحجم 30,336 bytes. ملاحظة deprecated API غير حاجبة.
- ESP32-S3: ESP-IDF v5.4 build ناجح وesptool تحقق من صورة esp32s3 (6 segments، checksum/hash valid). Artifact ID `17122075614` وحجم 118,919 bytes، SHA-256 `bce30e7fe8805b753ff54b8e4757b6cbc55b9ff81436c3953ca69701a21a04eb`. الحزمة موسومة BUILD-ONLY؛ لا تسجلها كملف تفليش/تشغيل ميداني.
- بوابات الأمان بقيت مغلقة في المصدر: `ENABLE_ADS8861_CAPTURE=0`, `ADS8861_HARDWARE_VALIDATED=0`, `REV_A_PHYSICAL_TX_VALIDATED=0`. DEVICE_INFO الافتراضي ADC_NONE وSTART يرفض TX_NOT_ARMED. ESP32 UART/SoftAP معطلان افتراضياً وGPIO TX/RX=-1.
- مراجعة PIO الساكنة تؤكد أن تسلسل CONVST/SCLK في المصدر متوافق حسابياً مع تعليقات 125MHz؛ لا يوجد قياس logic-analyzer أو jitter فعلي، ولا اعتماد acquisition timing.
- Android يحفظ RAW16 وmetadata عبر batch cursor وsession/generation guards؛ القيم التفسيرية signal/confidence/depth لا تُتاح قبل صلاحية القياس. اختبارات migration v1-v5 هي host SQLite mirror/source-contract، وليست إثباتاً لترقية DB على جهاز Android فعلي.
- لم تظهر حزمة تصنيع قابلة للتجميع: لا schematic/PCB KiCad مع ERC/DRC، ولا BOM نهائي برقم مصنع/حزمة/قدرة، ولا Gerber/Drill/PCBA أو assembly/acceptance pack. لا توجد قياسات DD32 DCR/L/Q/قطبية/اقتران أو RX transient/clip-release؛ المخزون صفر ولوحة ESP32 الدقيقة غير محددة.
- الحالة تبقى **NOT READY FOR FABRICATION**. لا تفعيل ADC/TX ولا اختيار GPIO ولا توصيل 220V أو مرحلة TX. الخطوة التالية: تحديد لوحة ESP32 ومراجعة مخططها، ثم continuity وUART loopback منخفض الجهد؛ بالتوازي تنفيذ سجل DD32 بقياسات موثقة، وبعدها اعتماد AFE/protection/TX ثم KiCad وBOM وGerber/PCBA واختبارات قبول.

[CI #2310 / run 50062939725](https://github.com/Khaledserdani/IslamDetector/actions/runs/50062939725)
