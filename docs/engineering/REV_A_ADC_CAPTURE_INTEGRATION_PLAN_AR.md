# Rev A — خطة إغلاق تكامل ADS8861 مع RP2040 والبروتوكول

**الحالة:** مراجعة مصدر وخطة تكامل؛ لا تمثل اختباراً مادياً أو اعتماد توصيل.  
**التاريخ:** 2026-12-01  
**الفرع:** `hardware/rev-a-measurement-design`  
**النطاق:** DD32 Rev A فقط.

## 1. ما هو موجود فعلياً في المصدر

تمت مراجعة الملفات:
- `firmware/rp2040_timing_test/pio/ads8861_capture.pio`
- `firmware/rp2040_timing_test/src/ads8861_capture.c`
- `firmware/rp2040_timing_test/src/ads8861_capture.h`
- `firmware/rp2040_timing_test/src/main.c`
- `docs/engineering/ADS8861_PIO_TIMING_AUDIT_AR.md`
- `docs/engineering/REV_A_RP2040_ZERO_PINMAP_AR.md`

المسار البرمجي الحالي يحدد:
- GP4: حافة TX_TEST المنطقية، وليست خرج قيادة MOSFET.
- GP8: ADS8861 CONVST.
- GP9: ADS8861 SCLK.
- GP10: ADS8861 DOUT.
- DIN مربوط HIGH لاختيار 3-wire CS mode.
- RP2040 يعمل عند 125MHz؛ PIO divider=1.
- DMA ينقل ثماني كلمات 32-bit من RX FIFO، ثم يستخرج البرنامج أقل 16 بت من كل كلمة.
- GP0/GP1 UART0 عند 921600، لكن تعيينهما للربط مع ESP32-S3 لا يزال مؤقتاً إلى حين تحديد لوحة ESP32-S3 الفعلية.

## 2. إعادة تدقيق كلمات تأخير PIO

تستخدم `OUT X,12` مع shift-right، لذلك يستهلك PIO الحقل الأقل 12 بت أولاً، ثم الحقل الأعلى 12 بت. تقسيم الكلمات إلى حقليها يعطي:

| الكلمة | الحقل الأول (low 12) | الحقل الثاني (next 12) |
|---|---:|---:|
| 0x000A23E3 | 0x3E3 = 995 | 0x0A2 = 162 |
| 0x002960A2 | 0x0A2 = 162 | 0x296 = 662 |
| 0x0067E48A | 0x48A = 1162 | 0x67E = 1662 |
| 0x00C5A872 | 0x872 = 2162 | 0xC5A = 3162 |

إذن ترتيب الحقول متوافق مع قيم العدادات المسجلة في تدقيق التوقيت. لا يلزم تعديل كلمات التأخير بناءً على هذا الفحص الساكن وحده.

## 3. ميزانية التوقيت الرقمية الحالية

عند 125MHz، دورة PIO = 8ns:
- CONVST HIGH = 96 دورة = 768ns.
- الحد الأقصى للتحويل ADS8861 في وضع 3-wire هو 710ns؛ الهامش الحسابي 58ns.
- انتظار MSB بعد هبوط CONVST = 15 دورة = 120ns.
- SCLK = 7 دورات HIGH + 7 LOW = 112ns، أي نحو 8.929MHz.
- قراءة 16 بت = 224 دورة = 1.792µs.
- أقرب فاصل بين عينتي CONVST هو 4µs؛ تبقى ميزانية اكتساب اسمية بعد هبوط CONVST تقارب 3.232µs، أكبر من tACQ الأدنى 290ns.

هذه أرقام مستنتجة من تعليمات PIO وورقة ADS8861، وليست قياسات على أرجل لوحة فعلية. أول نافذة 8µs تحتاج معايرة offset وقياس jitter، كما أن توفر زمن الاكتساب لا يثبت استقرار AFE إلى 16-bit.

## 4. عوائق التكامل المكتشفة

1. `ENABLE_ADS8861_CAPTURE` في `main.c` مضبوط على 0 افتراضياً.
2. `protocol_send_device_info()` يعلن `ADC_NONE` وحقول دقة/مرجع صفرية دائماً.
3. بروتوكول MEASUREMENT نفسه موجود ومحدد في `docs/engineering/REV_A_DATA_PROTOCOL_AR.md`، كما أن encoder/parser/session في C ومرجع Python يدعمونه. لكن RP2040 لا ينتج هذا الإطار حالياً؛ عند تفعيل الالتقاط تُطبع العينات بصيغة `ADS8861_SWEEP_RAW16` على console فقط.
4. أمر START مرفوض عمداً بسبب `TX_NOT_ARMED`؛ لا يجوز تغيير هذا الرفض قبل إغلاق interlock عتادي مستقل.
5. UART على RP2040 محدد برمجياً، لكن GPIO الخاصة بجهة ESP32-S3 معطلة افتراضياً حتى مطابقة لوحة التطوير الفعلية.
6. لا توجد قراءة فعلية من ADS8861 ولا loopback ولا تسجيل logic-analyzer أو قياس settling/clip-release.

**نتيجة مهمة:** تفعيل PIO وحده لا يجعل الجهاز يرسل قياسات حقيقية إلى التطبيق. يلزم تعريف صيغة القياس وإضافة producer واختبارات parser/session قبل إعلان ADC على أنه متاح.

## 5. مراحل التنفيذ المقفلة

### المرحلة A — اختبار رقمي دون TX قدرة
- مراجعة PCB/module الفعلي لـADS8861 ومطابقة pin 1 والحزمة قبل التوصيل.
- توفير AVDD وDVDD ضمن المجال المسموح، ومرجع REF صالح وسائق مرجع مناسب؛ لا تستخدم خرج RP2040 3V3 كمرجع ADC.
- تثبيت DIN=HIGH، وربط GND وفق مخطط الاختبار، وترك GP4 منطقياً فقط.
- إدخال جهد تفاضلي ثابت ومنخفض وآمن إلى AINP/AINN ضمن common-mode والمدى التشغيلي.
- تسجيل CONVST/SCLK/DOUT مع GP4 على محلل منطقي/راسم، والتحقق من 16 بت MSB-first، ثم فحص أكواد الصفر والإشارة الموجبة والسالبة.
- تنفيذ التقاط 10,000 sweep على الأقل، وتسجيل متوسط وتشتت وأقصى jitter لكل نافذة.

### المرحلة B — بروتوكول البيانات
- استخدام عقد MEASUREMENT v1 الموجود دون اختراع صيغة جديدة: 8 عينات raw16، PROFILE_ID، VALID_MASK، FLAGS، SEQUENCE، TIMESTAMP، وCRC16.
- إبقاء `DEVICE_INFO=ADC_NONE` إلى أن ينجح اختبار ADC المادي، ولا يعلن ADS8861 لمجرد تفعيل macro.
- إضافة producer غير حاجب في RP2040 يحول DMA sweep إلى `rev_a_measurement_t` ثم يستخدم encoder الموجود ويرسل الإطار عبر UART؛ تحديد سياسة فقد/تراكم الإطارات وعدم حجب التوقيت.
- إضافة اختبارات Python/C للترميز، فك الترميز، ترتيب العينات، signed two's-complement، CRC، sequence gaps، ورفض payload غير الصحيح.
- إضافة اختبار تكامل بين RP2040 parser وESP32-S3 UART session، ثم ربط GET /status وواجهة Android.

### المرحلة C — RX التناظري والاستعادة
- قياس ملف RX الحقيقي: التوصيل الفعلي لللفات، DCR، L، Q، القطبية والاقتران.
- تركيب الحماية المتماثلة وAFE والمرجع والمرشح بعد مراجعة المخطط.
- قياس transient عند مدخلي THS4521 وخروجه ومدخلي ADC.
- إثبات الاستعادة إلى المجال الخطي قبل أول نافذة، ثم settling إلى الدقة المطلوبة عند كل نافذة.
- لا يعتمد 8µs كنافذة كشف صالحة حتى اجتياز هذا الاختبار.

### المرحلة D — TX
- يبقى GP4 خرج اختبار منطقي فقط.
- لا توصل MOSFET أو الملف أو مصدر TX إلى GP4.
- لا يُرفع رفض START قبل وجود one-shot عتادي مستقل، comparator تيار سريع، fault latch، repetition guard، Power-Good/UVLO، watchdog عتادي، Gate pulldown واختبار fault injection.
- تُختبر مرحلة القدرة أولاً بحمل بديل محدود التيار مع قياس VGS/VDS والتيار والحرارة والارتداد؛ ثم فقط تُراجع إمكانية ربط DD32.

## 6. تحديث تنفيذ مسار الإرسال البرمجي — 2026-12-01

أُضيف مسار producer مشروط في `main.c`، ثم فُصل تكوين إطار MEASUREMENT في وحدة C مستقلة قابلة للاختبار على المضيف: `src/rev_a_measurement_producer.c/.h`. الدالة `rev_a_measurement_encode_sweep()` تنسخ ثماني كلمات raw16 كما هي، وتضع sequence وtimestamp وprofile وpulse metadata، وPROFILE_VALID/SWEEP_COMPLETE وVALID_MASK، وتستخدم sentinels للجهد والتيار والحرارة غير المقاسة. لا تحول العينات إلى signed أو volts داخل RP2040؛ تفسيرها يظل معتمداً على DEVICE_INFO.

**حواجز التفعيل بقيت مغلقة عمداً:** `ENABLE_ADS8861_CAPTURE=0` و`ADS8861_HARDWARE_VALIDATED=0` و`REV_A_PHYSICAL_TX_VALIDATED=0`. لذلك لا يرسل firmware قياسات فعلية، ولا يعلن ADC على أنه مركب. كما لا يسمح هذا التعديل بتشغيل TX؛ أمر START ما زال مرفوضاً. timestamp البرمجي هو وقت خدمة مقاطعة GPIO وليس قياساً زمنياً دقيقاً حتى تتم معايرته بالراسم.

لم يظهر CI أو status check مرتبط بهذه commits حتى وقت التحديث. لا تدّعِ نجاح بناء أو اختبار لهذا التعديل قبل تشغيل CI.

## 7. معيار إغلاق هذه الحزمة

لا تعتبر حزمة ADS8861/RP2040 مغلقة إلا بعد وجود:
- pin map مطابق للوحة المادية والموصل الفعلي.
- مخطط تغذية/مرجع/AFE وحماية RX تمت مراجعته.
- قياسات موجات وتوقيت فعلية، وملف بيانات خام قابل لإعادة التحليل.
- producer وبروتوكول MEASUREMENT واختبارات ناجحة.
- تحقق UART بين اللوحتين، ثم استلام التطبيق لبيانات ADC الخام.
- سجل مستقل لقياسات الملف وclip-release وsettling.

**الحالة عند إنشاء هذه المذكرة:** التوقيت الرقمي متسق حسابياً، وكود الالتقاط موجود ومبني سابقاً في CI وفق سجل المشروع، لكنه معطل افتراضياً ولم يثبت على عتاد ADC. لا يوجد قياس تناظري أو اتصال لوحتين أو بث MEASUREMENT فعلي. لا شراء أو تشغيل TX عالي الطاقة بناءً على هذه المذكرة.


## 6.1 اختبار producer بمعزل عن عتاد ADC — 2026-12-01

- أضيف `firmware/esp32_s3_bridge/tests/test_rev_a_measurement_producer.c` ليبني ويختبر نفس وحدة producer المستخدمة في RP2040، مع strict C11 flags: `-Wall -Wextra -Werror -pedantic`.
- يغطي الاختبار round-trip عبر `rev_a_decode_measurement()`، CRC، ترتيب الثماني كلمات raw16 بما فيها `0x8000` و`0xFFFF`، flags، metadata، sentinels، وعدم استهلاك sequence عند فشل السعة أو المدخلات.
- أضيفت الوحدة إلى CMake الخاص بـRP2040 وإلى وظيفة CI كمكوّن portable. هذا يجعل كود بناء الإطار يُترجم ويُختبر حتى مع بقاء capture معطلاً.
- CI #2137 السابق نجح 4/4 على الرأس السابق، وشغّل 95 اختبار Python وفحوص C وUF2 وAndroid وESP32. لكنه سبق فصل producer؛ لذلك لا يُحسب نجاحاً لاختبار الوحدة الجديدة. تشغيل CI الناتج عن هذه التغييرات هو الذي سيحسمها.
- بوابات العتاد بقيت مغلقة: `ENABLE_ADS8861_CAPTURE=0` و`ADS8861_HARDWARE_VALIDATED=0` و`REV_A_PHYSICAL_TX_VALIDATED=0`. لا تنتج هذه الاختبارات قياسات ولا تسمح بتشغيل TX.
- timestamp المرسل يظل وقت خدمة GPIO ISR وليس لحظة الحافة المعايرة. كما أن إرسال UART في مسار القياس ما زال blocking؛ يلزم قياس زمنه وإثبات عدم فقد sweep قبل اعتماد producer النهائي.


## 6.2 بوابة عرض وتخزين القياسات في Android — 2026-12-02

- راجعنا MainActivity.java مقابل عقد DEVICE_INFO وMEASUREMENT. كان التطبيق يقرأ حقول signal/confidence/depth ويعرضها أو يخزن الإشارة إذا ظهرت رقمياً، حتى لو كانت measurement_available=false أو لم تُقبل هوية ADC.
- شددنا البوابة: لا تصبح measurementAvailable فعالة إلا باجتماع measurement_available=true وdevice_info_valid=true وadc_present=true. عند غياب أي شرط، تعرض القيم الرقمية -- ولا تدخل SQLite.
- أضيف اختبار regression ثابت في tools/test_rev_a_safety_gates.py لمنع إزالة هذه الشروط مستقبلاً.
- هذا دفاع عن سلامة البيانات، وليس تنفيذاً لمسار القياس. HTTP policy الحالي يرسل signal/confidence/depth=null وmeasurement_available=false حتى اكتمال مستهلك MEASUREMENT؛ لذلك لا تظهر قراءات أو تحفظ قبل وصول بيانات صالحة.
- فحص Manifest أكد أن INTERNET وACCESS_NETWORK_STATE هما الصلاحيتان المطلوبتان وأن usesCleartextTraffic=true موجود لدعم HTTP المحلي إلى 192.168.4.1. لم نغير الصلاحيات.
