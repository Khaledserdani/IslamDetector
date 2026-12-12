# إغلاق التصميم الهندسي قبل إصدار أمر الشراء — ISLAM NEXTGEN

> **تحديث 2026-12-09:** سطر الملف 0.60mm/1.20mm أدناه مرجع تاريخي وليس مواصفة شراء حالية. تمت ترقية 1.00mm إلى مرشح حسابي مفضل، وخطوة اللف مفتوحة حتى تثبيت قطر المينا والخلوص. المرجع الملزم: `hardware/ISLAM_NEXTGEN_COIL_1MM_INTEGRATION_DECISION_AR.md`. لا تُصدر BOM للملف قبل إغلاق هذه البوابة.

التاريخ: 2026-11-14
الفرع: `hardware/islam-nextgen-final-platform`
الحالة: **إغلاق مراجعة التصميم وتثبيت خط الأساس؛ إصدار الشراء النهائي محجوب هندسياً.**

هذه الوثيقة تحسم ما ثبت وما لا يجوز ادعاء إغلاقه. لا تعني وجود جهاز أو PCB مختبرة.

## 1. قرارات التصميم المقفلة

| البند | القرار المثبت |
|---|---|
| رأس البحث | رأس واحد فقط، حلزوني مربع مسطح 350×350mm، 13 لفة |
| سلك الرأس | نحاس عارٍ 1.00mm؛ Cable Star تنشر Dmax حتى1.094mm Grade2؛ خطوة1.50mm مرشح المتابعة المفضل وفق حد خلوص0.25mm؛ لا شراء قبل تأكيد grade/دفعة/MOQ |
| مرجع الحساب | قيم 175.8µH/1.064Ω تخص 0.60mm فقط؛ مرشح 1.00mm يحتاج حسابات الخطوة المختارة وقياساً فعلياً |
| المعالج الحرج للتوقيت | STM32G474RE على NUCLEO-G474RE |
| اتصال الهاتف | ESP32-S3 N16R8 عبر UART/Wi-Fi؛ لا يحدد توقيت النبض |
| توقيت TX | HRTIM، لا software delay ولا Android/Wi-Fi |
| الحماية | COMP1/HRTIM hardware fault إلزامي؛ البرنامج ليس حماية التيار النهائية |
| الاستقبال | Mono-loop مع فصل high-gain أثناء TX/flyback؛ لا نعتمد bifilar |
| مفتاح AFE | TMUX6219 ×2 كاختيار وظيفي مرشح، مع مراجعة pin-level قبل PCB |
| وضع الرأس | لا رأس DD ولا رأس ثانٍ في هذه النسخة |

## 2. نتائج حساب الملف المعتمدة كمرجع نظري (مرجع 0.60mm تاريخي؛ راجع حسابات 1.00mm الأحدث)

عند 12V، L=175.8µH، R=1.064Ω:
- بلوغ 5A نظرياً ≈96.8µs.
- بلوغ 6A نظرياً ≈125.5µs.
- الطاقة المغناطيسية عند5A ≈2.20mJ.
- الطاقة المغناطيسية عند6A ≈3.16mJ.

**حد التصميم:** 5A هو نقطة ضبط/حماية أولية قصوى للنسخة الأولى، وليس تصريحاً بأن الدارة جاهزة. لا يعتمد 6A. لا يعتمد 300µs. يجب أن يوقف COMP1 نبضة TX عتادياً عند حد التيار، مع maximum-on-time مستقل كحماية ثانية.

لا يثبت تردد نبض نهائي قبل إثبات حرارة MOSFET ومسار clamp والملف. لا نضع 1kHz كقيمة شراء أو تشغيل مضمونة.

## 3. إغلاق مرحلة TX — قرار عدم اعتماد المرشحات الحالية

- طوبولوجيا low-side MOSFET مع flyback network عبر الملف هي بنية البحث الحالية.
- IRFP264PBF يبقى مرشحاً فقط؛ لا يصدر اعتماد شراء حتى يتم transient parasitic analysis وإثبات VDS peak ضمن هامش آمن وSOA وحرارة التشغيل.
- TC4420CPA يبقى مرشح gate driver؛ لا تثبت Rgate/Vdrive قبل اختيار MOSFET النهائي وتحليل Qg وسرعة الحافة.
- 3×1.5KE39CA + 47Ω + STTH112U هي فرضية نموذج فقط. لا تعتمد سلسلة TVS قبل حساب تفاوت VBR وتقاسم الجهد والحرارة المتكررة.
- لا يستخدم MOSFET avalanche كمسار flyback اعتيادي.
- direct shunt-to-COMP1 connection غير معتمد بسبب خطأ COMP1؛ المسار المفضل للدراسة الآن shunt Kelvin 20mΩ (قيمة حسابية فقط) → INA293A1 gain20 → PB1/COMP1_INP؛ DAC3_CH1 → COMP1_INM؛ COMP1 → HRTIM Fault4. لا shunt أو INA293 أو DAC threshold معتمد للشراء.
- يجب أن يتضمن ملف التصميم transient parasitics: Lstray، Coss، سعة الكابل والملف، ومقاومة/محاثة الموصلات. نموذج RL/TVS الخطي الحالي ليس SPICE ولا قياساً.

**حالة TX: مغلق قرارياً (لا شراء)، غير مغلق كهربائياً.**

## 4. إغلاق AFE — تثبيت الوظائف ومنع تشبع الاستقبال

- مسار low-gain محمي يبقى للمراقبة أثناء TX/flyback.
- مسار high-gain يبقى مفصولاً حتى يؤكد COMP2/HRTIM recovery أن الجهد ضمن المجال الآمن.
- بعد التعافي، يفتح المسار العالي ثم يبدأ bucking/الطرح التفاضلي والعينات المتزامنة.
- TMUX6219 هو SPDT واحد لكل شريحة؛ EN فعّال بمستوى HIGH، وLOW يفصل S1 وS2. لذلك PB7 مع pull-down 10kΩ يبقي المفتاحين OFF أثناء reset إذا كانت قطبية التوصيل كما في الداتا شيت.
- إشارات TMUX6219 يجب أن تبقى بين VSS وVDD؛ لا يمرر أي switch عقدة flyback أو Drain.
- AD8336 يقبل تغذية ±3V إلى±12V، لكن عند تغذية أعلى من ±10V ينخفض حد حرارة التشغيل إلى +85°C. لذلك لا يعتمد TEN8-1222 ±12V كـrail مباشر. يجب اختيار rail AFE بعد حساب الحمل والتبديد؛ ±5V خيار تصميم مفضل للدراسة، لا قيمة BOM مثبتة بعد.
- لا تعتمد قيم الكسب أو clamp أو مقاومة السلسلة أو VDCb أو Rvar النهائية قبل نموذج إشارة زمني كامل وheadroom/settling/noise analysis.
- لا تعتمد OPA1612/AD8336/MCP41HV51 كقائمة شراء حتى يتأكد أن كل مرحلة تعمل ضمن common-mode/output swing والضجيج والـsettling الفعلي.

**حالة AFE: مغلق وظيفياً، غير مغلق على مستوى schematic/values.**

## 5. إغلاق التغذية

- بطارية 4S LiFePO4 وBMS 10A/15A كانت فرضية، وليست اختياراً نهائياً.
- لا يعتمد BMS أو fuse قبل حساب تيار البطارية الفعلي، تيار الإقلاع، peak current، أسلاك القدرة، تيار القصر، ووقت التشغيل.
- لا يعتمد محول ±12V AFE؛ rail AD8336 يحتاج إعادة تقييم حراري.
- يلزم فصل قدرة TX عن تغذية AFE/MCU، مع تنظيم ومرشحات وقياس undervoltage/overvoltage/temperature.
- يجب تحديد كل rails، currents، startup sequence، shutdown discharge، reverse polarity، fuse coordination، وconnector ratings في power tree قبل اختيار أرقام القطع.

**حالة التغذية: غير مغلقة؛ لا شراء بطارية/BMS/DC-DC/fuse بعد.**

## 6. إغلاق خريطة المنافذ

تظل خريطة NUCLEO-G474RE مرجعاً مبدئياً، لكن لا تصبح pinout PCB نهائياً حتى:
1. تدقيق جميع alternate functions على STM32G474RE package المحدد.
2. تدقيق solder bridges والموصلات على NUCLEO revision التي ستشترى.
3. تأكيد مسار COMP1 إلى HRTIM fault ومسار COMP2 recovery/event في إعداد HRTIM الفعلي.
4. تأكيد قياس الشنت لا يحمّل PB1 ولا يضعف comparator.
5. تدقيق active polarity لكل EN/FAULT/RESET وdefault states عند reset/brownout.

## 7. بوابة إصدار BOM النهائية

لا يمكن تسمية القائمة «نهائية للشراء» قبل إرفاق جميع الآتي في PR:
- schematic كاملة قابلة للتحرير (KiCad) لكل من power, TX, RX/AFE, MCU, ESP32, connectors.
- ERC بلا أخطاء غير مبررة، وDRC بلا أخطاء تصنيع.
- transient/SOA/thermal report للـTX والـclamp.
- AFE headroom/noise/settling report مع حالات saturation/recovery.
- power budget وbattery/BMS/fuse/connector calculations.
- BOM من KiCad تشمل Manufacturer Part Number, package, rating, quantity, approved source، وبديل واحد مطابق عند الحاجة.
- مراجعة pinout والموصلات والـtest points وطرق الاختبار الذاتي.
- مراجعة مستقلة للمخطط قبل إصدار Gerbers أو أمر الشراء.

## 8. ما تم التحقق منه آلياً

على commit `b9058902f3ee12df8dbe194ab29f9662a6cefd67` نجحت:
- PI model checks: https://github.com/Khaledserdani/IslamDetector/actions/runs/43593134927
- Android app CI: https://github.com/Khaledserdani/IslamDetector/actions/runs/43593134983

هذا لا يعادل محاكاة SPICE، ولا قياساً على PCB، ولا اختباراً ميدانياً.

## 9. أمر التنفيذ

الوثائق الحالية تعتبر **خط أساس هندسي مجمداً** وليست إذناً بالشراء. الخطوة التالية في المشروع هي إنشاء schematic KiCad كاملة على هذا الخط، وتشغيل ERC/DRC والمحاكاة والتحقق الحراري، ثم توليد BOM واحدة. لا يُطلب من المستخدم شراء أجزاء مرشحة أو لحام SMD يدوياً.


## 10. تحديث بوابة TX والحماية — 2026-12-12

### 10.1 خط قياس تيار TX المفضل للدراسة

التوصيل المباشر للشنت إلى COMP1 لم يعد المسار المفضل؛ إزاحة COMP1 عبر الحرارة كبيرة نسبة إلى إشارة الشنت. المسار الذي تتم دراسته الآن مع الحفاظ على Fault4 الداخلي هو:

```
Kelvin shunt (20mΩ candidate)
   → INA293A1 (gain 20 V/V)
   → Rtop 10.0kΩ / Rbottom 12.1kΩ (0.1% DC divider candidate)
   → PB1 / COMP1_INP
   [transient clamp / series limiting still TBD]
DAC3_CH1 internal
   → COMP1_INM
COMP1
   → HRTIM Fault4
   → hardware TX OFF + latched fault
```

- عند 5A مع20mΩ تكون إشارة الشنت100mV، والخرج الاسمي للمضخم قرابة2.00V.
- PB1 هو مدخل COMP1_INP؛ PA1 يبقى ADC2_IN2 للقناة المتزامنة للـRX.
- ADC3_IN1 على PB1 يبقى telemetry منفصلة فقط بعد اختبار أن sample acquisition لا يحمّل عقدة COMP1 أو يؤثر في زمن الحماية.
- DAC3_CH1 يثبت قبل تسليح TX؛ يمنع تحديث threshold أثناء النبضة، ويشترط settling قبل arm.
- COMP1 HYST=000 يبقى خيار baseline للدراسة؛ لا تضاف هسترة 16mV أو blanking غير محسوب.

### 10.2 ميزانية الخطأ الثابتة المرجعية

في نموذج حساسية حسابي مشروط يفترض: INA293A1 offset ±150µV max وdrift ±0.5µV/°C max عند شروط جدول TI (V_S=5V، V_CM=48V، V_SENSE=25mV) + drift عبر100°C، gain error0.15% + drift10ppm/°C عبر100°C، COMP1 offset9mV، DAC3 TUE ±5LSB عند3.3V، شنت tolerance1% وTCR50ppm/°C عبر100°C. قيم INA293 offset في جدول TI مشروطة بـV_S=5V وV_CM=48V وV_SENSE=25mV، ولا تضمن وحدها offset عند common-mode الشنت المنخفض.

| مصدر الخطأ | مكافئ التيار |
|---|---:|
| INA293A1 offset + drift | 10.00mA |
| INA293A1 gain error + drift | 12.50mA |
| COMP1 offset بعد كسب20 | 22.50mA |
| DAC3 TUE ±5LSB | 10.07mA |
| shunt tolerance المفترض1% | 50.00mA |
| shunt TCR المفترض50ppm/°C ×100°C | 25.00mA |
| **المجموع الحسابي الشرطي قبل المقسّم** | **130.07mA** |

هذا تحليل حساسية حسابي مشروط: قيم offset من جدول TI عند V_S=5V وV_CM=48V وV_SENSE=25mV، وهي ليست شروط low-side المقترحة (V_CM≈0.1V وV_SENSE≈100mV). لذلك لا يعد ضمان trip current عند نقطة التشغيل. يعطي سقفاً حسابياً تقريبياً قبل المقسّم≈4.870A؛ وقد تم تجاوزه بحساب واجهة المقسّم في البند10.7 (الميزانية≈161.51mA، nominal estimate≈4.8385A قبل dynamic overshoot). لا يبرمج أي من الرقمين كقيمة تشغيل قبل القياس.

### 10.3 حساسية زمن الإطفاء

للملف المرشح 1.00mm/13 turns/350mm/1.50mm pitch، يستخدم النموذج L≈163.528µH وR≈0.37898Ω عند20°C. عند12V و5A يكون ميل التيار قرب نقطة القطع≈61.79mA/µs. لذلك تأخير المسار الكامل المفترض 0.25/0.50/1.0/2.0µs يضيف نظرياً≈15.45/30.90/61.79/123.59mA.

هذه أرقام حساسية وليست latency منشوراً أو مقاساً لـINA293/COMP1/HRTIM/gate-driver. يلزم قياس متزامن لإشارة الشنت وOUT المضخم وCOMP1/Fault وVGS والتيار الفعلي قبل اختيار trip code.

### 10.4 شروط إغلاق الحماية

1. مراجعة ورقة INA293A1 للـpinout والـcommon-mode والـVS/G وحدود V_SENSE والتغذية؛ offset table يختبر عند VCM=48V وVSENSE=25mV وVS=5V، فلا يعتبر ضماناً عند نقطة low-side VCM≈0.1V وVSENSE≈100mV. لا تستبدل نسخة A1 بغيرها دون إعادة تدقيق.
2. اختيار شنت pulse-rated low-inductance مع Kelvin، tolerance وTCR وthermal impedance موثقة؛ 20mΩ مرشح تحليل فقط.
3. فحص مقسّم DC المرشح10.0kΩ/12.1kΩ بدقة0.1% (k≈0.5475) من حيث settling/thermal/noise؛ ثم تصميم/حسم clamp أو series transient limiting بين INA293 OUT وPB1، وتحقيق عدم injection إلى VDDA أو رفع rail. خرج5V amplifier لا يوصل مباشرة إلى COMP input3.3V.
4. إثبات settling/DAC threshold قبل arm وعدم تغيره أثناء TX.
5. قياس response/overshoot للمسار الكامل عند أسوأ حالة L/R/VBAT والحرارة.
6. fault injection لفقد تغذية INA293، open/short sense، reset/brownout، COMP1 trip، HRTIM latch، والـgate driver.
7. إثبات أن VGS يصل OFF قبل تجاوز حد التيار الآمن، وعدم إعادة فتحه حتى flyback completion وإعادة تسليح صريحة.
8. قياس أثر ADC3 sample loading إن استخدم PB1 للـtelemetry؛ وإلا يفصل هذا القياس أو ينقل إلى مسار معزول.
8. إبقاء production TX lock default-off؛ لا يُفتح إلا بعد اعتماد الملف الكهربائي كاملاً واختبار العتاد.

**الحالة:** INA293A1→COMP1→HRTIM Fault4 هو مسار الدراسة الأول، وليس مخططاً أو حماية معتمدة. لم تُشترَ قطع، ولم تُجرَ قياسات عتادية، ولا توجد قيمة DAC/نبضة/تردد تشغيل نهائية.

## 11. تحديث خطوة الملف وتوريده — 2026-12-12

- سلك1.00mm bare copper من Cable Star: Dmax المنشور1.062mm Grade1 و1.094mm Grade2.
- حد الخلوص في نموذج المشروع0.25mm: pitch1.30mm مرفوضة عند Grade2؛ pitch1.40mm تمر حسابياً بهامش0.056mm؛ pitch1.50mm تمر بهامش0.156mm.
- pitch1.50mm هو مرشح المتابعة الأول حالياً، وليس مواصفة تصنيع نهائية.
- طول النحاس الحسابي للـ13 turns عند هذه الخطوة≈17.264m قبل المخارج؛ عينة20m للاستفسار فقط.
- لا توجد إجابة مورد أو سعر أو MOQ أو مخزون أو شراء. المخزون الفعلي صفر.
- يجب تحديث L/R وإعادة حساب TX/flyback بعد اعتماد القطر الخارجي النهائي والدرجة والحرارة وlead length.

## 12. حالة إصدار البرامج المساندة

على فرع العتاد:
- PI regression وصلت إلى **31 اختباراً ناجحاً** في CI، تشمل هندسة الملف وخلوص Grade2 وميزانية current-sense/INA293A1 وحساسية ramp overshoot.
- STM32 host safety tests نجحت مع اختبار مستقل يثبت أن production TX يبقى مقفلاً افتراضياً.
- Android module build نجح في التشغيل السابق على الرأس a938c416؛ ويعاد CI مع تغير الفرع، لكن ذلك لا يعني اختبار APK على هاتف فعلي.
- FREE AGENT GitHub integration checks نجحت على الرأس b2137d4؛ التشغيل الأحدث قيد التحقق.
- لا تعادل هذه النتائج قياسات على PCB أو HRTIM أو MOSFET أو coil.

**قرار بوابة الإصدار:** تظل BOM وPCB وGerbers محجوبة إلى أن تُغلق schematic، ERC/DRC، transient/SOA/thermal، AFE recovery، power tree، وديناميكية current-trip بقياسات على عتاد محدود الطاقة.


## 13. جرد CAD وFirmware المستهدف — 2026-12-12

أضيف التدقيق البنيوي `hardware/ISLAM2_CAD_AND_TARGET_FIRMWARE_COMPLETENESS_AUDIT_2026-12-12_AR.md` بعد فحص شجرة Git كاملة:
- ملفات KiCad schematic/PCB: صفر.
- ملفات Gerber/Excellon: صفر.
- STM32CubeMX .ioc أو مشروع STM32G474 target build: غير موجود.
- `pi_safety_core.c` نواة منطق portable C لا تهيئ HRTIM/COMP/DAC/ADC/DMA ولا تقود MOSFET.
- ESP32-S3 IDF project موجود لكنه ليس بديلاً عن Firmware STM32 لتوقيت النبضة.
- ملف SPICE واحد فقط وهو template أولي لا يمثل كل gate/fault/parasitics.

**بوابة إضافية:** لا يصدر BOM أو PCB ولا يُرفع وصف المشروع إلى «جهاز جاهز» قبل إنشاء مشروع KiCad حقيقي متعدد الصفحات، وربط firmware المستهدف بالـperipherals الفعلية، ثم ERC/DRC وSPICE/SOA/thermal وقياسات limited-energy.


### 10.5 قيد مواصفات INA293 وحماية PB1 من overrange

حد offset ±150µV وdrift ±0.5µV/°C لنسخة INA293x1 منشور في جدول TI تحت شروط اختبار V_S=5V وV_CM=48V وV_SENSE=25mV. التصميم المقترح يستخدم V_CM≈0.1V وV_SENSE≈100mV عند5A. هذه القيم ضمن مجال التشغيل الموصى به، لكنها ليست نقطة الاختبار نفسها؛ لذا ميزانية130mA شرطية حتى القياس عند common-mode الفعلي.

التجربة الأولى تقترح تغذية INA293A1 من5V لمطابقة جهد التغذية في جدول الخصائص. خرج gain20 عند5A و20mΩ≈2.00V؛ ومدخل COMP1 في STM32G474 محصور في0..VDDA. يصل خرج INA إلى3.3V عند نحو8.25A حسابياً؛ لذلك يجب تصميم input overrange interface (series current limiting + clamp/attenuator محسوب) قبل PB1، مع اختبار تأثيره في زمن القطع. لا توصل خرج 5V amplifier إلى PB1 مباشرة من دون حماية overrange موثقة.


### 10.6 زمن الاستجابة المنشور ليس latency مضموناً عند نقطة عملنا

داتا شيت INA293 SBOS470B Table6-5:
- BW=1300kHz للنسخة x1 عند C_LOAD=5pF وV_SENSE=200mV؛ القيمة typical وليست حد min/max.
- settling time لخطوة خرج4V±0.1V: 10µs إلى0.5%، و5µs إلى1%، و1µs إلى5%.
- هذه شروط خطوة ومجال sense مختلفان عن ramp الملف الحالي؛ لا نستخدمها كزمن trip مباشر.
- نقطة العمل المقترحة V_SENSE=100mV عند5A؛ يلزم قياس output ramp والـdelay من shunt crossing إلى VGS-OFF على المنضدة.


### 10.7 واجهة مقسّم PB1 — تحديث حسابي

مرشح المقسّم الأولي Rtop=10.0kΩ وRbottom=12.1kΩ كلاهما0.1%:
- k=0.547511.
- PB1≈1.095V عند تيار5A.
- PB1≈2.874V عند خرج INA مفترض5.25V DC؛ هامش إلى3.3V≈0.426V.
- worst-case ratio tolerance≈0.0905% وفق فرضية resistors0.1%.
- Thévenin≈5.48kΩ؛ تأثيره على COMP acquisition/settling لم يقس بعد.
- بعد المقسّم تصبح أخطاء COMP offset≈41.10mA، DAC3 TUE≈18.39mA، divider ratio≈4.53mA؛ والمجموع الحسابي الشرطي≈161.51mA وفق فرضيات INA/shunt السابقة.
- هذا يحد DC output فقط؛ لا يثبت الحماية من ringing أو transient أو فقد التغذية. تبقى clamp/series limiting وfault injection مفتوحة.

المرجع البرمجي: `tools/current_trip_error_budget.py` واختباراته؛ CI وصل إلى31 test ناجحاً على الرأس السابق لهذا التحديث. لا تعد هذه النتيجة اعتماداً للواجهة.
