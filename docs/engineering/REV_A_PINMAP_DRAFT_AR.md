> **حالة DD32 baseline:** هذه المسودة تتوافق مع تصور RX التفاضلي لـDD32، وهو baseline Rev A الحالي، لكنها لا تزال pin-level draft وليست مخطط تصنيع أو تعليمات توصيل أو BOM. أهداف اللف وDCR ليست قياسات، وحماية RX وT/R ومرجع ADC والاستعادة لم تُغلق. لا توصل ملف TX/RX أو MOSFET أو مصدر قدرة وفق هذه المسودة قبل القياس والمراجعة واختبار الحمل البديل.

**ملاحظة:** خريطة الأرجل المنطقية للوحة RP2040-Zero المرشحة موثقة بشكل مستقل في `REV_A_RP2040_ZERO_PINMAP_AR.md`. هذه الخريطة لا تثبت وجود اللوحة أو صحة continuity أو UART أو CONVST/SCLK/DOUT على عتاد فعلي.

# مخطط التوصيلات الأولي Rev A — ADS8861 + THS4521

**الحالة:** مسودة pin-level للمراجعة، ليست مخطط KiCad نهائياً ولا BOM شراء.  
**التاريخ:** 2026-11-11  
**المسار المرجعي:** RX DD تفاضلي → حماية/تخميد → THS4521 → RC تفاضلي → ADS8861 → RP2040-Zero → UART 3.3V → ESP32-S3.

## 1. سبب اختيار هذا المسار

ملف RX في بنية DD له طرفان، ولذلك نحتفظ بالإشارة تفاضلية حتى ADC بدلاً من تأريض أحد الطرفين مبكراً. ADS8861 هو16-bit SAR true-differential، وTHS4521 هو fully-differential amplifier. Figure72 في ورقة ADS8861 يعرض مسار differential input باستخدام THS4521 إلى ADS8861 (أربع مقاومات1kΩ، ومقاومتان10Ω، ومكثف10nF تفاضلي)؛ أما Figure73 فهو مثال single-ended. نعتمد Figure72 baseline للمحاكاة، لكن حماية/اقتران ملف DD وممانعته الفعلية لا تزال تحتاج قياساً وتصميماً منفصلاً.

## 2. ADS8861 — VSSOP-10 (DGS)

| الرجل | الاسم | الربط المبدئي |
|---:|---|---|
| 1 | REF | VREF_ADC_4V096 من سائق مرجع فعّال؛ مكثف C_BUF_FLT وفق تصميم السائق ملاصق إلى GND |
| 2 | AVDD | +3V3_ADC نظيفة؛ مكثف 1µF ملاصق |
| 3 | AINP | خرج THS4521 الموجب عبر RFLT+ |
| 4 | AINN | خرج THS4521 السالب عبر RFLT− |
| 5 | GND | أرضي مشترك منخفض الضوضاء، مع مسار رجوع قصير للـREF |
| 6 | CONVST | RP2040 PIO، يبدأ أخذ العينة والتحويل |
| 7 | DOUT | RP2040 PIO input، بيانات ADC |
| 8 | SCLK | RP2040 PIO output |
| 9 | DIN | يربط إلى DVDD (HIGH) لاختيار 3-Wire CS mode |
| 10 | DVDD | +3V3_DIG، مكثف 1µF ملاصق |

- مجال VREF التشغيلي: 2.5–5.0V؛ المرشح ADR4540B=4.096V.
- المدخل true-differential: AINP−AINN. يسمح common-mode من0 إلىVREF، ويبلغ full-scale ±VREF عند VCM=VREF/2. عند VREF=4.096V يصبح full-scale التفاضلي8.192Vpp وLSB النظري125µV؛ لا يساوي ذلك الدقة الفعلية بعد ضوضاء السلسلة.
- خرج البيانات two's-complement؛ لا تحول الأكواد إلى جهد داخل Firmware دون تطبيق معايرة ADC الفعلية.
- خرج raw يظل 16-bit little-endian في بروتوكول القياس؛ يجب إرسال ADC_MODEL_ID وSAMPLE_FORMAT_ID في GET_INFO.

## 3. THS4521 — SOIC-8 (D)

**تحذير كهربائي أساسي:** الحد الأقصى المطلق لفرق VIN+−VIN− هو1V؛ لا يوصل ملف RX مباشرة إلى المدخلين. يجب أن تحد شبكة الحماية التفاضلية transient إلى أقل من حد آمن محسوب، وأن تضبط common-mode ضمن مجال التشغيل المضمون (نحو0..3.5V عند5V عبر الحرارة). لا تستخدم Absolute Maximum كقيمة تشغيل.

| الرجل | الاسم | الربط المبدئي |
|---:|---|---|
| 1 | VIN− | مدخل شبكة RX التفاضلية المصممة/المحمية؛ لا توصل مباشرة بالملف دون شبكة feedback محسوبة |
| 2 | VOCM | VCM≈VREF/2≈2.048V؛ من مقسم مرجعي منخفض الممانعة أو buffer بعد مراجعة التحميل |
| 3 | VS+ | +5V_ANA، مع 100nF و1µF ملاصقين |
| 4 | VOUT+ | إلى AINP عبر RFLT+ |
| 5 | VOUT− | إلى AINN عبر RFLT− |
| 6 | VS− | AGND |
| 7 | PD | تمكين نشط HIGH؛ مقترح GPIO من RP2040 مع pull-down افتراضي لإبقاء المضخم مطفأ عند الإقلاع |
| 8 | VIN+ | مدخل شبكة RX التفاضلية المصممة/المحمية؛ لا توصل مباشرة بالملف دون شبكة feedback محسوبة |

المواصفات المرجعية: 145MHz عند AV=1، slew=490V/µs، ضوضاء دخل4.6nV/√Hz، تغذية أحادية2.5–5.5V.

**شبكة بدء المحاكاة من ADS8861 Figure72:** أربع مقاومات1kΩ في شبكة THS4521 المتوازنة (gain≈1 وZin التفاضلي≈2kΩ)، ثم10Ω على كل خرج و10nF C0G تفاضلياً بين AINP/AINM. هذه قيم مرجعية من TI وليست BOM نهائياً؛ يجب اختبار تأثيرها مع ممانعة ملف RX والحماية. مكثفا الاقتران التفاضلي1µF لكل خط مرشحان للدراسة فقط، مع high-pass تقريبي159Hz عند Zin≈2kΩ. عند تغذية5V يكون مجال common-mode للدخل تقريباً−0.2 إلى3.6V، وحدود الخرج تحت ظروف الداتا شيت تقارب0.2 إلى4.65V أو أكثر حسب الحمل. لذلك لا يكفي وصفه بأنه rail-to-rail؛ يجب إبقاء مدخليه ضمن المجال المضمون، وضمان أن VOUT+/VOUT− لا يتجاوزان مجال ADS8861 (0..VREF=4.096V)، مع حمايتهما من نبضة TX.

## 4. ADR4540B — SOIC-8

| الرجل | الاسم | الربط |
|---:|---|---|
| 1 | NIC | غير موصول |
| 2 | VIN | +5V_ANA نظيفة؛ لا تقل عن4.2V عند الرجل |
| 3 | NIC | غير موصول |
| 4 | GND | AGND |
| 5 | NIC | غير موصول |
| 6 | VOUT | VREF_RAW_4V096 إلى مرشح/سائق المرجع؛ لا يوصل مباشرة إلى REF_ADC |
| 7 | NIC | غير موصول |
| 8 | DNC | ممنوع التوصيل |

- الخرج4.096V، الدقة الابتدائية±0.02% للدرجة B/C/D، ومعامل الحرارة2ppm/°C للدرجة B.
- ضع مكثف دخل وخرج ADR4540B وفق ورقة بياناته (COUT≥0.1µF). لا تعتبره سائق REF النهائي. يجب أن يقود سائق فعّال VREF_ADC_4V096، مع C_BUF_FLT قرب ADS8861 حسب تصميم السائق ومحاكاة الحمل.
- لا تستخدم AD586JR المحلي مباشرة كمرجع ADS8861؛ مجال خرج J المضمون قد يصل5.020V ويتجاوز الحد الأعلى التشغيلي5.0V.

## 5. شبكة الخرج التفاضلية إلى ADC

- RFLT+ وRFLT− متماثلتان؛ TI تحدد RFLT≤22Ω لكل خط.
- CFLT تفاضلي C0G/NP0؛ TI تحدد CFLT>590pF. شبكة مرجعية مباشرة مع THS4521/ADS8861 تستخدم10Ω لكل خط و10nF تفاضلياً.
- هذه القيم نقطة بداية للمحاكاة فقط. يلزم فحص phase margin>40°، الاستقرار مع الحمل السعوي، settling إلى16-bit، الضوضاء والـdistortion. لا تعتبرها قيماً نهائية.
- لا توضع مكثفات/مسارات TX عالية التيار قرب AINP/AINN أو REF.

## 6. واجهة ADS8861 إلى RP2040-Zero

**تسلسل 3-Wire CS بدون Busy:**
- يتضمن PIO input synchronizer وتعليمات WAIT latency؛ لذلك marker-fall إلى CONVST-rise ليس صفراً. يجب قياس التأخير الفعلي بمحلل منطقي وإدخاله كـtiming offset قبل اعتماد نافذة العينة.
1. DIN مربوط إلى DVDD=HIGH.
2. CONVST rising يلتقط الإشارة ويبدأ التحويل.
3. يبقى CONVST HIGH حتى tconv-max=710ns.
4. CONVST falling يفتح DOUT ويظهر MSB؛ في Firmware الحالي يبدأ أول SCLK بعد120ns من الهبوط.
5. اقرأ16-bit MSB-first؛ PIO يلتقط DOUT على SCLK rising بعد مهلة صلاحية، مع SCLK≈8.929MHz (112ns period, 50% duty).
6. CONVST high=768ns (96 دورة PIO) ويتجاوز tconv-max=710ns. جدول النوافذ8/12/16/24/36/52/72/100µs من GP4 falling، ثماني عينات في نبضة واحدة.
7. أقصر فاصل بين CONVST rising هو4µs؛ بعد768ns تحويل يبقى نحو3.232µs اكتساب، أعلى من tACQ(min)=290ns.
8. DMA يفرغ RX FIFO ذي الأربعة عناصر إلى RAM؛ كلمة delay أولى محملة في OSR وثلاث كلمات تبقى في TX FIFO. لا يستخدم PIO FIFO join الذي يعطل TX.

**GPIO مبدئي غير نهائي على RP2040-Zero:**

| GPIO | وظيفة مقترحة | الحالة |
|---:|---|---|
| GP0 | UART0_TX إلى ESP32-S3_RX | مبدئي |
| GP1 | UART0_RX من ESP32-S3_TX | مبدئي |
| GP4 | TX_TEST: نبضة منطقية 3.3V / PWM | اختبار فقط؛ لا يتصل ببوابة MOSFET أو ملف البحث |
| GP5 | SAMPLE_MARKER timing test | اختبار حالياً فقط |
| GP6 | PIO_ECHO debug | اختبار فقط، غير مطلوب في المنتج |
| GP8 | ADC_CONVST | مقترح |
| GP9 | ADC_SCLK | مقترح |
| GP10 | ADC_DOUT | مقترح |
| GP11 | THS4521_PD enable | مقترح، default OFF |

**حافة أخذ العينة:** ورقة ADS8861 تحدد أن DOUT يتغير بعد حافة SCLK الهابطة (حتى13.4ns)، لذا تؤخذ العينة على الحافة الصاعدة التالية. في PIO الحالي، `in pins, 1 side 1` هي نقطة أخذ العينة عند رفع SCLK، ثم `jmp ... side 0` يخفضه. لا تغيّر ترتيب الحواف إلى أخذ العينة على falling؛ ذلك يخالف توقيت TI.

البرنامج الحالي يشغّل GP4/GP5/GP6 فقط في اختبار المنطق. مسار ADS8861 على GP8/GP9/GP10 مدمج في البناء لكنه معطل افتراضياً (ENABLE_ADS8861_CAPTURE=0) ولا يقود أي مرحلة قدرة.

DIN لا يحتاج GPIO لأنه مربوط إلى DVDD. يجب إضافة مقاومات حالة آمنة على CONVST وTX_GATE حتى لا تظهر نبضة عند Reset. هذه الخريطة تحتاج مراجعة pin mux وتوزيع PIO على اللوحة الفعلية قبل تثبيتها.

## 7. شبكات التغذية والأرضي

| الشبكة | الوظيفة | المتطلب |
|---|---|---|
| +12V_TX | طاقة ملف الإرسال | مصدر مستقل محدود التيار؛ لا توصل إلى ADC أو RX |
| +5V_ANA | THS4521 وADR4540B | نظيفة، مفصولة عن تيار TX، وVIN المرجع≥4.2V |
| +3V3_ADC | AVDD ADS8861 | منظمة ومفلترة محلياً |
| +3V3_DIG | DVDD وRP2040/منطق UART | منطق3.3V، لا إشارات5V |
| VREF_RAW_4V096 | مرجع خام من ADR4540B | يذهب إلى مرشح وسائق المرجع؛ لا يغذي REF مباشرة |
| VREF_ADC_4V096 | خرج سائق المرجع | يغذي ADS8861 REF؛ مكثف buffer قرب ADC |
| VCM_2V048 | common-mode THS4521 | مشتق/مخزّن من المرجع بعد التحقق من التحميل والضوضاء |
| AGND/DGND | مرجع الإشارة والرقمي | نقطة أرضي مشتركة/مستمرة، مع مسارات رجوع TX منفصلة؛ لا تقطع plane تحت ADC |

### تنبيه عند استبدال ADC بـADS7054

لا تستبدل ADS8861 بـADS7054 على نفس التوصيلات أو Firmware:
- ADS7054 لا يستخدم REF منفصلاً؛ AVDD=3.3V هو المرجع، فلا يربط ADR4540B=4.096V إليه.
- يحتاج CS falling لبدء العينة، و18 SCLK falling edges في كل frame، و24 clock offset calibration عند بدء التشغيل.
- واجهته ليست CONVST/SCLK/DOUT الخاصة بـADS8861، لذلك يحتاج PIO driver مستقل.
- يحتاج VCM≈AVDD/2±0.1V، ومدخل تفاضلي ضمن مجال ±AVDD.
المصدر: https://www.ti.com/lit/ds/symlink/ads7054.pdf

## 8. ما لا يزال مفتوحاً قبل KiCad النهائي

1. قياس DCR وL وطور RX/TX الفعلي، وتوثيق اتجاه اللفات والقطبية.
2. قياس جهد RX والـcommon-mode والـclip-release بعد نبضة TX.
3. تصميم حماية RX المتماثلة (clamp/series/damping) وفق الارتداد المقاس؛ لا توجد قيم معتمدة.
4. اختيار gain وfeedback resistors لـTHS4521 حسب أقصى إشارة RX وأصغر إشارة مطلوبة.
5. محاكاة THS4521 + شبكة RFLT/CFLT + نموذج ADS8861، وإثبات phase margin وsettling 16-bit.
6. تصميم ومحاكاة سائق المرجع (ADR4540B + filter + buffer/composite candidate)، وتثبيت VREF_ADC وVOCM ومكثفاتها.
7. مراجعة pin mux وPIO وUART مع RP2040-Zero وESP32-S3 الفعليين.
8. بعد ذلك فقط: مخطط KiCad، ERC/DRC، PCB، BOM، Gerbers/Drill وملفات PCBA.

**تحذير:** هذه مسودة توصيلات منخفضة الجهد للقياس فقط. لا تربط ملف البحث أو MOSFET بمرحلة TX قبل إكمال حساب الطاقة والجهد العكسي وحماية RX واختبارها بأجهزة قياس مناسبة.


## 9.0.1 قيود وحدة ESP32-S3-N16R8 قبل اختيار UART GPIO

> **تحديد مشروط للجزء:** إذا كانت الوحدة المقصودة هي `ESP32-S3-WROOM-1-N16R8` (أو WROOM-1U-N16R8)، فإن ورقة Espressif الرسمية v1.8 تسجل 16MB Quad-SPI Flash و8MB Octal-SPI PSRAM. هذا التحديد لا يثبت أن لوحة التطوير الفعلية تستخدم هذه الوحدة؛ يجب قراءة الاسم الكامل على الدرع/اللوحة ومراجعة schematic الخاص بمراجعة اللوحة قبل اعتماد pin map. ورقة المقارنة الرسمية تحدد مدى الحرارة المحيطة لـN16R8 بـ −40 إلى +65°C؛ يجب أن يبقى حد حرارة المنتج/الصندوق ضمن هذا النطاق، ولا نفترض تحمل +85°C ما لم يثبت variant مختلف أو شروط ECC/خفض سعة PSRAM المعتمدة في الداتا شيت.

قيود يجب تطبيقها عند مراجعة أي مخطط لوحة مبني على WROOM-1-N16R8:

| GPIO | القيد الوظيفي للوحدة/الشريحة | قرار Rev A الحالي |
|---|---|---|
| GPIO33–GPIO37 | مجال واجهة Octal-SPI المرتبط بذاكرة PSRAM في إصدار R8؛ لا تستخدمه لوظائف UART أو GPIO عامة. وتذكر ورقة WROOM-1 أن GPIO35/36/37 غير متاحة للاستخدام الخارجي في وحدات Octal-PSRAM. | مستبعدة من قائمة UART |
| GPIO0 وGPIO3 وGPIO45 وGPIO46 | أرجل strap/boot أو إعدادات بدء التشغيل (GPIO3 له وظيفة اختيار مصدر JTAG، وGPIO45 يتحكم في VDD_SPI، وGPIO0/GPIO46 في boot/ROM configuration). قد تؤثر أي مقاومة أو peripheral خارجية في الإقلاع. | تجنّبها لـUART في Rev A |
| GPIO19 وGPIO20 | USB_D− وUSB_D+، وتستخدمان مع USB OTG أو USB Serial/JTAG. | لا تستخدمهما إذا كانت USB مطلوبة على اللوحة؛ تحقق من مسار اللوحة |
| GPIO43 وGPIO44 | U0TXD وU0RXD، وهما UART0 الافتراضيان. قد يكونان موصولين بجسر USB-to-UART أو console على لوحة التطوير. | يظلان محجوزين للـconsole في التصميم الحالي |
| GPIO47 وGPIO48 | وظائف GPIO مع وظائف تفاضلية/طرفية أخرى؛ جهد GPIO48 قد يختلف في بعض نسخ R16V وليس N16R8 المعتاد. | لا تعتمد دون تأكيد part number والـboard schematic |

المراجع الرسمية:
- [ESP32-S3-WROOM-1 / WROOM-1U Datasheet v1.8](https://documentation.espressif.com/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf): جدول variant في الصفحة المطبوعة 3، Pin Definitions في الصفحتين 11–12، Boot Configurations في الصفحة 13.
- [ESP32-S3 Hardware Design Guidelines — Flash/PSRAM mapping](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html): يوضح أن GPIO33–GPIO37 ترتبط بذاكرة Octal-PSRAM في إصدارات R8/R16V.

**قرار هذه المسودة:** لا نختار زوجاً بديلاً بالحدس. يبقى `CONFIG_REV_A_UART_TX_GPIO=-1` و`CONFIG_REV_A_UART_RX_GPIO=-1` و`CONFIG_REV_A_UART_ENABLE=n` حتى تحديد لوحة التطوير ورقم مراجعتها وفتح مخططها الرسمي. بعد ذلك تُراجع الأرجل الخارجة فعلياً، والـUSB-UART bridge، ومفاتيح الإقلاع، وأي مكونات موصولة على اللوحة، ثم continuity والـ3.3V UART loopback وهي مفصولة عن TX/ADC.

## 9. أرجل UART على ESP32-S3 — غير محسومة

- GP0/GP1 على RP2040-Zero مبدئيان لـUART0 TX/RX كما في الجدول أعلاه.
- GPIO TX/RX على لوحة ESP32-S3-N16R8 لم تُعتمد بعد؛ رقم الشريحة وحده لا يحدد أرجل لوحة التطوير المتاحة أو المتصلة بمكونات أخرى.
- لا تستخدم GPIO43/44 أو أي زوج شائع افتراضياً قبل مطابقة مخطط لوحة التطوير الفعلية.
- يمرر UART driver أرقام GPIO كإعدادات عند التهيئة، ولا يثبتها التصميم حتى مراجعة pinout/الشكل المادي للوحة.
- الإشارات 3.3V TTL فقط مع أرضي مشترك؛ لا توصل أي خط 5V.


## 10.1 UART على ESP32-S3

- UART1 افتراضياً أو UART2 اختيارياً؛ UART0 يبقى للـconsole.
- لا توجد GPIOs ثابتة. Kconfig TX/RX default=-1 والجسر disabled.
- لا يُفعّل إلا بعد مراجعة مخطط لوحة التطوير الفعلية.
- 3.3V TTL فقط، TX/RX متقاطعان وGND مشترك؛ لا توصيل 5V.
- CI build لا يثبت pin mux أو الاتصال؛ يلزم loopback منخفض الجهد ثم اختبار RP2040/ESP32.
- التفاصيل: REV_A_ESP32_UART_INTEGRATION_AR.md.


## 11. حالة تثبيت الأرجل والتحقق — 2026-11-14

- بناء ESP-IDF على CI #1319 نجح، لكن UART bridge يبقى disabled افتراضياً، وTX/RX GPIO=-1؛ لا توجد أرجل ESP32-S3 مثبتة.
- UART1 هو الطرف الافتراضي في الكود، وUART0 يبقى للـconsole. رقم UART لا يحدد GPIO؛ لا بد من مطابقة مخطط لوحة ESP32-S3-N16R8 الفعلية قبل التفعيل.
- GP0/GP1 على RP2040-Zero ما زالا اقتراح UART0 أولياً فقط، وليس توصيلاً مختبراً.
- GP4/GP5/GP6 في UF2 الحالي مخارج/علامات منطقية للاختبار فقط. لا توصل GP4 ببوابة MOSFET أو ملف.
- GP8/GP9/GP10 هي أرجل واجهة ADS8861 المقترحة في الكود (CONVST/SCLK/DOUT)، لكن `ENABLE_ADS8861_CAPTURE=0` ولا يوجد ADC loopback أو قياس توقيت فعلي.
- لا يُثبت pin-level النهائي قبل تحديد نسخة اللوحة، والتحقق من تعارضات الأرجل، ثم اختبار continuity و3.3V UART loopback.
- CI #1319 يثبت بناء البرامج فقط. لا يثبت صحة pin mux أو مستوى الجهد عند الأرجل أو سلامة التوصيل.



## 11.1 نتيجة البناء لا تعني قبول pin-level — 2026-11-14

- CI #1320 بنى Firmware RP2040 وESP32-S3 بنجاح؛ UF2 اجتاز فحص البنية وFamily ID.
- هذا لا يثبت pin mux أو timing jitter أو voltage levels على اللوحات.
- UART bridge يبقى disabled، وGPIO TX/RX على ESP32 غير معينين. GP0/GP1 على RP2040 اقتراح فقط.
- ADC capture يبقى معطلاً افتراضياً؛ لا توجد قراءة فعلية من ADS8861.
- لا يتحول هذا الملف إلى مخطط نهائي قبل تأكيد طراز اللوحتين ومخططاتهما، ثم قياس continuity وUART loopback وCONVST/SCLK/DOUT على الطاولة.



## 12. UART protocol prototype — 2026-11-15
- Firmware RP2040 يهيئ UART0: GP0=TX وGP1=RX بسرعة921600/8N1. هذه أرجل مرشحة للوحة RP2040-Zero وليست pin map نهائية؛ طابق مخطط نسخة اللوحة وقس الاستمرارية قبل التوصيل.
- ESP32-S3 TX/RX ما زالت غير محددة، والجسر disabled افتراضياً حتى اعتماد مخطط لوحة N16R8 الفعلية.
- لا توجد أرجل ADS8861 موصولة؛ GP8/GP9/GP10 تظل مقترحة فقط، وADC capture disabled.
- DEVICE_INFO يعلن ADC_NONE في firmware الحالي؛ لا تفسر أي raw sample على أنها قراءة ADC.


## 13. تحديث UART والهوية — 2026-11-15

- RP2040 firmware يهيئ UART0 بسرعة921600/8N1 على GP0=TX وGP1=RX، ويستقبل HELLO وGET_INFO وSTOP وSET_PROFILE؛ هذه الأرجل مؤقتة وتحتاج مراجعة مخطط RP2040-Zero وقياس continuity قبل التوصيل.
- GET_INFO يرسل ACK ثم DEVICE_INFO يعلن ADC_NONE. START مرفوض، وSELF_TEST غير مدعوم؛ لا توجد عينات ADC ترسل حالياً.
- ESP32-S3 UART bridge يبقى disabled افتراضياً، وGPIO TX/RX غير معينة. لا تستخدم أي أرجل ESP32 بالتخمين.
- CI #1362 بنى RP2040 ورفع UF2 صالح البنية، لكن هذا UF2 اختبار منطقي فقط ولا يثبت UART أو PIO/ADC أو pin mux على لوحة فعلية.
- CI #1365 اجتاز protocol-tests فقط حتى وقت هذا التحديث؛ لا تعتمد UF2 جديداً لهذا HEAD قبل اكتمال وظيفة RP2040-firmware والتحقق ورفع artifact.
- لا توصل GP4 ببوابة MOSFET أو ملف، ولا توصل ADC قبل استكمال الحماية والتغذية والقياسات.


## 14. الحالة الفعلية للأرجل بعد CI #1371 — 2026-11-15

- RP2040 UART0: GP0=TX وGP1=RX عند921600/8N1 في البرنامج؛ تعيين مؤقت لا يعتمد للتوصيل قبل التحقق من نسخة RP2040-Zero ومخططها وقياس continuity.
- ESP32-S3: UART1 افتراضي في Kconfig، لكن TX GPIO وRX GPIO كلاهما=-1، و`CONFIG_REV_A_UART_ENABLE` افتراضياً n. لا تفعّل الجسر قبل إثبات أرجل اللوحة؛ UART0 محفوظ للـconsole.
- مسار ADS8861 في الكود فقط: GP8=CONVST وGP9=SCLK وGP10=DOUT، وDIN يربط DVDD لاختيار 3-wire CS. لا توجد لوحة ADC مركبة أو توصيل فعلي.
- GP4=TX_TEST يظل خرجاً منطقياً 3.3V لاختبار التوقيت؛ GP5=SAMPLE_MARKER وGP6=PIO_ECHO. لا توصل GP4 ببوابة MOSFET أو الملف أو 12V.
- CI #1371 يثبت compilation/PIO assembly وUF2 structure/family ID، ولا يثبت pin mux أو مستويات الجهد أو التوقيت أو سلامة الأسلاك على لوحة فعلية.
- هذا الملف يبقى مسودة غير صالحة للتوصيل أو الشراء حتى حسم بنية الملف ونسخ اللوحات وإجراء القياسات الفيزيائية.


## 15. مطابقة تعريف لوحة RP2040-Zero في Pico SDK 2.3.1 — 2026-11-16

- راجعت تعريف اللوحة الرسمي في `raspberrypi/pico-sdk` tag `2.3.1`: الملف `src/boards/include/boards/waveshare_rp2040_zero.h` موجود ويعرّف `WAVESHARE_RP2040_ZERO`.
- تعريف SDK يحدد UART0 الافتراضي: TX=GP0 وRX=GP1؛ وهذا يطابق اختيار Firmware الحالي، لكنه لا يغني عن قراءة رقم مراجعة اللوحة الفعلية وقياس continuity قبل التوصيل.
- تعريف SDK يضع SPI1 SCK الافتراضي على GP10؛ وGP10 مرشح DOUT للـADS8861 في خريطة Rev A. لا يوجد SPI1 مستخدم حالياً، لكن يجب إبقاء هذا التعارض المحتمل ظاهراً عند أي توسع لاحق وعدم حجز GP10 لوظيفتين.
- عُدّل CI ليبني باستخدام `PICO_BOARD=waveshare_rp2040_zero` بدلاً من `pico` حتى يطابق تعريف اللوحة المرشحة. لا يعني ذلك أن اللوحة الفعلية تم التعرف عليها أو اختبارها.
- المرجع الرسمي: https://github.com/raspberrypi/pico-sdk/blob/2.3.1/src/boards/include/boards/waveshare_rp2040_zero.h

**الحالة:** مطابقة تعريف SDK موثقة؛ pin-level الفيزيائي لا يزال مسودة حتى فحص اللوحة وقياس الاستمرارية.


## 16. نتيجة بناء Waveshare RP2040-Zero — CI #1379 — 2026-11-17

- CI #1379 / run ID `43884818868` بنى firmware باستخدام `PICO_BOARD=waveshare_rp2040_zero` ونجح في UF2 verification.
- Artifact ID `14233363411`: UF2 خام 76,288 بايت، 149 كتلة، payload=38,144 بايت، Family ID `0xE48BFF56`، المجال `0x10000000..0x10009500`، SHA-256 `cda631c9f3fc6c19a0efa059232707fe703cd42ac6767f61e513e303bc851770`. هذا فحص بنيوي للصورة فقط، وليس flash أو قياس أرجل.
- GP0/GP1 UART0 الافتراضيان في تعريف SDK يظلان اقتراحاً يحتاج قياس continuity على مراجعة RP2040-Zero الفعلية. GP10 هو SPI1 SCK الافتراضي وDOUT المرشح للـADS8861؛ لا تستخدم SPI1 ما دام GP10 محجوزاً له.
- GP8/GP9/GP10 (CONVST/SCLK/DOUT) في PIO code؛ ADC capture disabled افتراضياً. GP4/GP5/GP6 اختبار منطقي فقط.
- ESP32-S3 UART1 محدد كمنفذ مرشح، لكن TX GPIO/RX GPIO كلاهما غير معينين افتراضياً، والجسر disabled. لا تختَر أرجل N16R8 من اسم الشريحة وحده.
- لا يتحول هذا الملف إلى pin map نهائي قبل مطابقة نسخ اللوحات، continuity، 3.3V loopback، ثم قياس CONVST/SCLK/DOUT فعلياً.


## 12. تحديث سلامة المخطط — 2026-11-18

- DD32 هو baseline Rev A الحالي، وهذا المخطط يطابق تصور RX التفاضلي له على مستوى الدراسة فقط؛ لا يزال pin-level غير معتمد للتوصيل أو التصنيع.
- جميع GP0/GP1 وGP8/GP9/GP10 وGP11 تظل اقتراحات firmware/bench وليست pin map منتج معتمدة. أرجل ESP32-S3 TX/RX تبقى غير معينة وKconfig disabled حتى مطابقة مخطط لوحة التطوير الفعلية وقياس continuity.
- `ENABLE_ADS8861_CAPTURE=0` وDEVICE_INFO=ADC_NONE؛ لا ADC capture ولا TX. لا توصل GP4 إلى MOSFET أو ملف، ولا توصل ملف RX مباشرة إلى THS4521.
- لا يصدر KiCad أو BOM قابل للتجميع من هذه الوثيقة قبل اختيار طوبولوجيا الملف، وإعادة تصميم AFE والحماية، وقياس transient وclip-release.


## 13. حالة Pin Map الفعلية — 2026-11-20

- لا يوجد pin map تصنيع معتمد حتى الآن.
- RP2040-Zero: GP0/GP1 UART0 وGP4/GP5/GP6 لا تزال تعيينات اختبار/bench مؤقتة. GP8/GP9/GP10 تخص مسار ADS8861 المرشح، لكن capture معطل افتراضياً ولم يثبت على لوحة.
- ESP32-S3-N16R8: UART TX/RX غير معينتين في firmware؛ إعداد الجسر disabled وGPIO=-1 حتى مطابقة مخطط نسخة اللوحة الفعلية.
- لا تعتمد أسماء GPIO وحدها كدليل على إتاحة الرجل أو عدم تعارضها مع flash/PSRAM/USB/strap أو peripheral أخرى.
- بوابة الاعتماد: تحديد رقم/نسخة اللوحة، مراجعة schematic الرسمي، continuity وهي غير موصولة بالطاقة، ثم UART loopback 3.3V وقياس CONVST/SCLK/DOUT بمحلل منطقي. لا توصيل MOSFET أو ملف بحث خلال هذه الاختبارات.
- CI #1803 على HEAD d17a0f3d انتهى بـstartup_failure قبل إنشاء Jobs؛ لا يوجد UF2/APK artifact جديد.

## 14. تحقق البناء الحالي لا يعتمد pin map — 2026-11-24

- CI #2090 / run ID `45405060500` نجح وبُني UF2 Artifact ID `14925870857` من HEAD `d86d35dcc786b631ad5ae6a94446474efc25dfde`.
- نجاح البناء لا يثبت أي رجل كهربائياً: GP0/GP1 على RP2040 تظل UART0 مرشحة، وGP4/GP5/GP6 منطق اختبار فقط، وGP8/GP9/GP10 لمسار ADS8861 المقترح والمعطل.
- ESP32-S3 UART bridge معطل افتراضياً، وTX/RX GPIO=-1؛ لا تختَر الأرجل من اسم الشريحة أو من رقم شائع.
- لم يحدث continuity أو loopback أو قياس logic-analyzer على لوحة فعلية. لا ADC capture ولا MOSFET/ملف بحث.
- PR #6 مغلق وغير مدمج؛ PR #7 مفتوح Draft. لا merge أو rebase تلقائي.
- بوابة القبول التالية: تحديد رقم ومراجعة لوحة ESP32-S3، مطابقة schematic الرسمي، فحص continuity واللوحات مفصولة عن الطاقة، ثم UART loopback 3.3V مع GND مشترك ودون ربط VCC.



## 15. نتيجة UF2 بعد CI #2092 — 2026-11-24

- UF2 الخام من HEAD `c747171f0dfb4016ca85ab28a6d8b93a0d7170a4` اجتاز `verify_uf2.py`: 150 blocks، 38400 payload bytes، family ID `0xE48BFF56)، والنطاق `0x10000000..0x10009600`.
- SHA-256: `da3ef48c76530fc45bde9450efd0eeaf4957996155f765d853b459d6eec6d1f4`; Artifact ID `14927930174`.
- هذا UF2 خاص باختبار التوقيت المنطقي؛ لا يقود MOSFET ولا يقرأ ADS8861. لم يُفلش أو يختبر على لوحة فعلية، ولا يثبت pin map.
- لا تزال أرجل ESP32-S3 TX/RX غير معينة وUART bridge معطلاً افتراضياً؛ يلزم تحديد مراجعة اللوحة ومخططها قبل تثبيت pin-level wiring.


## 16. نتيجة UF2 بعد CI #2093 — 2026-11-24

- CI #2093 / run ID `45409935952` بنى `waveshare_rp2040_zero` بنجاح ورفع UF2 Artifact ID `14926828507`.
- `verify_uf2.py` أكد 150 blocks و38400 payload bytes وFamily ID `0xE48BFF56` والعناوين `0x10000000..0x10009600`. SHA-256 للملف الخام: `da3ef48c76530fc45bde9450efd0eeaf4957996155f765d853b459d6eec6d1f4`.
- هذا UF2 اختبار توقيت منطقي فقط؛ لا يثبت pin mux أو الجهد أو التوقيت على اللوحة ولا يشغّل MOSFET ولا يقرأ ADS8861.
- GP0/GP1 UART0 على RP2040 مرشحان وفق تعريف SDK لكنهما يحتاجان continuity على نسخة اللوحة الفعلية. GP4/GP5/GP6 منطق اختبار. GP8/GP9/GP10 واجهة ADS8861 المقترحة وما زالت capture disabled.
- ESP32-S3 UART bridge معطل وTX/RX GPIO=-1. لا تثبت أي رجل قبل رقم/مراجعة لوحة التطوير ومخططها وفحص التعارضات.
- لا flash أو UART loopback أو ADC capture فعلي حتى الآن.
[CI #2093](https://github.com/Khaledserdani/IslamDetector/actions/runs/45409935952)


## 17. تحقق pin map بعد CI #2108 — 2026-11-25

- CI #2108 / run ID 45636028184 نجح في بناء Android وRP2040 وESP32-S3 واختبارات البروتوكول؛ UF2 اجتاز فحص البنية وFamily ID.
- لا يثبت هذا التشغيل أي GPIO على اللوحات. ESP32-S3 UART TX/RX ما زالت -1 والجسر معطل افتراضياً. GP0/GP1 على RP2040 تبقى UART0 مرشحة، وGP8/GP9/GP10 لمسار ADS8861 المقترح والمعطل، وGP4/GP5/GP6 اختبار منطق فقط.
- UART وSoftAP معطلان افتراضياً. لا continuity أو loopback أو قياس logic-analyzer على لوحة فعلية حتى الآن.
- PR #7 مفتوح Draft؛ PR #6 مغلق وغير مدمج. لا merge أو rebase.
- بوابة التوصيل التالية: تحديد رقم ومراجعة لوحة ESP32-S3-N16R8 الفعلية ومخططها الرسمي، ثم فحص continuity والجهود والـGPIO conflicts والـ3.3V UART loopback واللوحات مفصولة عن أي مرحلة TX.


## 18. إعادة تحقق برمجية بعد CI #2116 — 2026-11-26

- CI #2116 / run ID `45841379735` نجح في بناء RP2040 UF2 والتحقق من بنيته، وبناء ESP32-S3 مع فحص `esptool image_info`، وبناء Android APK، و94 اختباراً للـprotocol/timing/safety.
- هذه النتيجة **لا تغيّر اعتماد الأرجل**: لا يزال ESP32 UART TX/RX غير معينين (`GPIO=-1`) وUART/SoftAP معطلين افتراضياً. RP2040 GP0/GP1 مرشحان للـUART فقط؛ GP4/GP5/GP6 إشارات اختبار منطقية؛ GP8/GP9/GP10 مسار ADS8861 مقترح فقط.
- `ENABLE_ADS8861_CAPTURE=0` وDEVICE_INFO=`ADC_NONE`. لا ADC capture أو MEASUREMENT حقيقي، ولا UART loopback أو flash أو قياس logic-analyzer على لوحة فعلية.
- UF2 artifact ID `15129730255` هو timing-test فقط؛ ESP32 artifact ID `15128456766` موسوم BUILD-ONLY-NOT-FOR-FLASH. نجاح CI لا يثبت pin mux أو الجهد أو continuity أو صحة التوصيل.
- PR #6 مغلق وغير مدمج وفق GitHub؛ PR #7 مفتوح Draft. لا merge أو rebase.
- بوابة التوصيل ما زالت: تحديد رقم ومراجعة لوحة ESP32-S3 الفعلية، مراجعة schematic الرسمي، continuity واللوحات مفصولة عن الطاقة، ثم UART loopback آمن 3.3V قبل تثبيت pin map.
- [CI #2116](https://github.com/Khaledserdani/IslamDetector/actions/runs/45841379735)


## 19. حالة pin map بعد CI #2118 — 2026-11-27

- RP2040-Zero وفق تعريف Waveshare SDK: GP0/GP1 مرشحا UART0 (TX/RX)، GP4=TX_TEST logic-only، GP5=SAMPLE_MARKER، GP6=PIO_ECHO، وGP8/GP9/GP10 مرشحات CONVST/SCLK/DOUT لـADS8861. هذه خريطة firmware/bench وليست اعتماد توصيل منتج.
- ESP32-S3-N16R8: UART1 مرشح، لكن GPIO TX/RX غير معينة (`-1`) وKconfig UART disabled افتراضياً. لا تثبت GPIO من اسم الشريحة أو أرقام شائعة؛ يلزم رقم ومراجعة لوحة التطوير ومخططها الرسمي.
- CI #2118 بنى RP2040 UF2 وESP32-S3 image بنجاح، لكنه لا يثبت pin mux أو continuity أو مستويات الجهد أو loopback.
- اختبار التوصيل اللاحق (بعد تحديد اللوحة فقط): افصل كل التغذيات، طابق أسماء الأرجل مع schematic، افحص continuity بين header والـGPIO، ثم اختبر TX/RX متقاطعين مع GND مشترك وإشارات 3.3V TTL فقط. لا تربط VBUS/5V بين اللوحتين، ولا تربط 3V3 rail معاً، ولا توصل GP4 أو أي GPIO ببوابة MOSFET أو ملف البحث.
- قبل UART: تحقق من عدم تعارض GPIO مع flash/PSRAM/USB/strap/peripherals على لوحة ESP32-S3 المحددة. ابدأ loopback منخفض الجهد ومحدود التيار، ثم HELLO/ACK وGET_INFO/DEVICE_INFO. سجّل waveform وbaud framing قبل اعتماد pin map.
- لم تُجرَ continuity أو loopback أو flash أو قياسات logic-analyzer بعد؛ لا توجد أرجل ESP32 معتمدة حتى الآن.

## 20. حالة Pin Map بعد CI #2123 — 2026-11-29

- CI #2123 بنى RP2040 وESP32-S3 وAndroid بنجاح، لكنه لا يثبت أي GPIO أو مستوى جهد أو اتصال فعلي.
- RP2040-Zero في firmware الحالي: GP0/GP1 مرشحا UART0؛ GP4=TX_TEST وGP5=SAMPLE_MARKER وGP6=PIO_ECHO لاختبار المنطق فقط؛ GP8/GP9/GP10 مرشحات CONVST/SCLK/DOUT لمسار ADS8861. لا يوجد continuity أو loopback أو قياس logic-analyzer.
- ESP32-S3: UART1 مرشح، لكن TX/RX GPIO=-1 وKconfig UART disabled؛ Wi-Fi SoftAP disabled افتراضياً. لا تعتمد GPIO قبل معرفة رقم/مراجعة لوحة التطوير ومخططها الرسمي.
- ADS7054 لا يستخدم CONVST مثل ADS8861؛ واجهته CS/SCLK/SDO ويحتاج تسلسلاً وpin assignment مستقلين. لا تعِد تسمية GP8 أو GP10 أو تثبيت أي رجل له قبل تصميم driver منفصل ومراجعة التوقيت.
- لا توصل GP4 ببوابة MOSFET أو ملف البحث، ولا توصل 5V إلى GPIO. نجاح UF2 build ليس إذناً بالتوصيل أو التشغيل.

[CI #2123](https://github.com/Khaledserdani/IslamDetector/actions/runs/46150043671)
