# إسلام 2 — مراجعة دقة حد تيار TX والمقارن الخارجي

**التاريخ:** 12 ديسمبر 2026  
**الفرع:** `hardware/islam-nextgen-final-platform`  
**الحالة:** تدقيق هندسي ومرشح للمقارنة فقط؛ لا اختيار نهائي ولا شراء ولا اعتماد تشغيل.

## 1. خلاصة القرار

يبقى المسار الداخلي الموثق `COMP1 → HRTIM Fault4` على STM32G474RE هو خط الأساس المعماري؛ لأنه يوقف خرج HRTIM عتادياً دون المرور بالـADC أو البرنامج. لكن **دقة حد 5A لم تُغلق**، ولا يجوز اعتبار إعداد DAC الحالي أو قيمة shunt افتراضية حداً مضموناً.

قورِن مرشح خارجي **TI TLV3201**، لكن شرط common-mode في ضمان offset لا يطابق عقدة shunt منخفضة الجهد. ثم ظهر مرشح أوضح: **INA293A1 ×20 قبل COMP1 الداخلي**؛ فهو يحافظ على مسار COMP1→HRTIM Fault4 ويخفض خطأ COMP1 المكافئ نظرياً بعد تكبير الإشارة. أصبح INA293A1 مسار الدراسة الأول، وTLV3201 احتياطياً فقط. لا يعتمد أي منهما للشراء.

## 2. ما تقوله ورقة STM32G474

وفق DS12288 Rev.6، جدول COMP characteristics:

- مجال دخل COMP: من 0 إلى VDDA.
- خطأ إزاحة المقارن: من −9mV إلى +3mV عبر مجال التغذية والحرارة.
- `HYST[2:0]=000` يعطي 0mV هسترة.
- `HYST[2:0]=001` يعطي 4mV كحد أدنى، و9mV نموذجياً، وقد يصل إلى16mV.

عند 5A تكون الإشارات النظرية:

| Shunt | إشارة shunt عند 5A | مكافئ خطأ −9mV | نسبة الخطأ من 5A |
|---:|---:|---:|---:|
| 10mΩ | 50mV | 0.90A | 18% |
| 15mΩ | 75mV | 0.60A | 12% |
| 20mΩ | 100mV | 0.45A | 9% |
| 30mΩ | 150mV | 0.30A | 6% |
| 50mΩ | 250mV | 0.18A | 3.6% |

هذه أرقام تحويل offset إلى مكافئ تيار فقط؛ لا تتضمن خطأ DAC/reference أو تفاوت الشنت أو تغير حرارته أو هبوط أرضي Kelvin أو الضوضاء أو overshoot. وفرق الإزاحة غير متماثل؛ الرقم المعروض يستخدم أكبر مقدار مطلق منشور (9mV)، ولا يحدد وحده هل trip الفعلي أعلى أم أدنى من القيمة الاسمية.

الهسترة الداخلية `HYST=001` ليست حلاً آمناً تلقائياً: 16mV عند 20mΩ تكافئ 0.8A. اختيار `HYST=000` يزيل هذه الهسترة المضافة، لكنه يترك ضرورة إثبات مناعة الضوضاء وعدم حدوث chatter على اللوحة الفعلية.

## 3. مرشح المقارن الخارجي TLV3201

ورقة TI ‏SBOS561C Rev.C (May 2024) تذكر:

- Input offset: 1mV نموذجي، 3mV أقصى عند 25°C، و4mV أقصى عبر −40 إلى +125°C **عند شرط VCM = VCC/2**.
- Propagation delay: حتى50ns عند overdrive=20mV وCL=15pF في شروط الجدول، و55ns كحد عبر مجال الحرارة.
- مدى common-mode يمتد 200mV خارج كل rail.
- الهسترة المنشورة 1.2mV قيمة نموذجية؛ لا نعاملها كحد مضمون من دون تحقق.
- الخرج Push-Pull، والتغذية المسموحة 2.7–5.5V.

التحويل الحسابي النظري لإزاحة 4mV فقط:

| Shunt | مكافئ خطأ 4mV | النسبة من 5A |
|---:|---:|---:|
| 10mΩ | 0.40A | 8% |
| 20mΩ | 0.20A | 4% |
| 30mΩ | 0.133A | 2.7% |
| 50mΩ | 0.08A | 1.6% |

**قيد مهم:** ضمان 4mV عبر الحرارة مرتبط بشرط common-mode يساوي نصف التغذية. إشارة shunt منخفضة الجانب تكون قريبة من الأرض، لذلك لا يجوز نقل رقم 4mV إلى هذا التصميم كأنه ضمان فعلي. يجب إما تصميم انحياز common-mode مناسب لكلا المدخلين مع المحافظة على فرق القياس، أو الحصول على ضمان/قياس للإزاحة عند common-mode الفعلي. كما يجب التحقق من قيمة الإزاحة عند جهد التغذية الذي سيستخدم فعلاً، لا الاستقراء من جدول 2.7V أو 5V وحده.

زمن 55ns هو زمن المقارن في ظروف اختبار محددة، وليس زمن إيقاف MOSFET كاملاً؛ يجب قياس المسار من عبور العتبة حتى هبوط VGS، متضمناً الشبكة والـlatch والـlogic والـgate driver والـlayout.

## 4. خسارة الشنت في نبضة مرجعية

عند 5A ولمدة حسابية 77.8µs، تكون طاقة I²R التقريبية:

| Shunt | الفقد اللحظي عند 5A | طاقة النبضة |
|---:|---:|---:|
| 10mΩ | 0.25W | 19.45µJ |
| 20mΩ | 0.50W | 38.90µJ |
| 30mΩ | 0.75W | 58.35µJ |
| 50mΩ | 1.25W | 97.25µJ |

مدة 77.8µs هنا مرجع حسابي مأخوذ من نموذج RL الأولي لملف 1.00mm وخطوة 1.30mm؛ **ليست عرض نبضة TX معتمداً**. الجدول يفترض 5A ثابتة طوال المدة (نبضة مستطيلة)، ولذلك هو تقدير محافظ مقارنة بتيار ramp يبدأ من الصفر، وليس طاقة النبضة الفعلية. اختيار الشنت يحتاج أيضاً مراجعة pulse rating، معامل الحرارة، قيمة TCR، inductance، Kelvin footprint، معدل التكرار، وارتفاع الحرارة.

أضيفت حاسبة صغيرة واختبارات وحدات لهذه التحويلات:
- `tools/current_trip_error_budget.py`
- `tools/test_current_trip_error_budget.py`

هذه الاختبارات تحمي الحسابات من الانحراف البرمجي، ولا تثبت أداء comparator أو الشنت على لوحة حقيقية.

## 5. حدود التوصيل والحماية

1. لا يمر مسار overcurrent عبر Android أو Wi‑Fi أو polling أو ADC interrupt. يجب أن يوقف HRTIM/الـhardware gate path النبضة مباشرة.
2. المسار الحالي COMP1 إلى HRTIM Fault4 داخلي؛ لا يحتاج GPIO وسيظل خط الأساس إلى أن يثبت بديل خارجي أفضل.
3. إذا اختبرنا TLV3201، يجب إثبات مدخل HRTIM fault خارجي مستقل، وعدم الاستيلاء على PA12 الموثق كـinterlock/stop دون إعادة تدقيق pin map والتوصيل.
4. يجب أن تظل حالة Gate Driver OFF عند reset أو brownout أو فقد تغذية المقارن أو انقطاع سلك الإحساس. خرج TLV3201 الـPush-Pull لا يوفر وحده ضمان default-off عند فقد التغذية.
5. يجب ألا يستطيع fault أن يمسح نفسه عند هبوط التيار؛ يلزم latch مستقل وإعادة تسليح صريحة بعد flyback وself-test.
6. لا نستخدم hysteresis أو blanking لإخفاء تجاوز حقيقي. أي blanking يحتاج زمناً محدوداً ومثبتاً أمام أسرع ramp متوقع.

## 6. اختبارات الإغلاق المطلوبة قبل اعتماد 5A

- إكمال ميزانية worst-case تشمل comparator offset عند common-mode الحقيقي، DAC/reference error، tolerance/TCR للشنت، Kelvin/ground shift، الضوضاء، وpropagation delay.
- مقارنة COMP1 الداخلي وTLV3201 على لوحة اختبار محدودة الطاقة، عند التغذية والحرارة والـcommon-mode والـoverdrive الفعلية.
- حقن ramp بطيء وسريع وقياس تيار العتبة الفعلي وovershoot.
- قياس الزمن من عبور عتبة shunt إلى توقف VGS، ثم تحقق عدم إعادة فتح MOSFET حتى إزالة fault وإعادة التسليح.
- اختبار reset وbrownout وفقد تغذية comparator وقطع سلك shunt وفتح/قصر مدخلاته.
- اختبار ضوضاء بوابة MOSFET وعدم وجود false trip أو missed trip.
- إثبات HRTIM fault source/ polarity / latch registers وpin mapping على نسخة NUCLEO المحددة، ثم على PCB الفعلية.

## 7. حالة التنفيذ والعتاد

- أُضيفت اختبارات حسابية منفصلة، وأُدرجت في مسار PI regression عند تغيّر ملفاتها.
- مسار STM32 الحالي ما زال portable C safety core؛ لم يُربط بعد بسجلات HAL لـHRTIM/COMP/ADC/DMA.
- لا توجد لوحة STM32 أو ESP32 أو PCB أو ملف مصنوع في المخزون؛ المخزون الفعلي صفر حسب سجل المشروع.
- لا توجد قياسات فعلية للتيار أو VGS/VDS أو حرارة الشنت أو زمن إطفاء MOSFET.
- لا توجد BOM نهائية ولا إذن شراء.

**القرار السابق قبل تحديث Section 9:** لا اختيار نهائي للمقارن أو الشنت؛ يبقى TX مقفلاً افتراضياً. بعد إضافة Section 9، INA293A1→COMP1 هو مرشح الدراسة الأول، وليس اعتماد شراء أو تشغيل.

## 8. المراجع

1. STMicroelectronics, STM32G474 DS12288 Rev.6, Table 79 — COMP characteristics:  
   https://www.st.com/resource/en/datasheet/stm32g474re.pdf
2. Texas Instruments, TLV3201/TLV3202 SBOS561C Rev.C (May 2024), electrical characteristics and switching characteristics:  
   https://www.ti.com/lit/ds/symlink/tlv3201.pdf
3. مسار COMP1 إلى HRTIM Fault4 والتخصيص الحالي للأرجل:  
   `hardware/ISLAM2_STM32G474_COMP1_HRTIM_FAULT4_ROUTE_AUDIT_2026-12-07_AR.md`
4. بنية قياس تيار TX السابقة:  
   `hardware/ISLAM2_TX_CURRENT_SENSE_ARCHITECTURE_2026-12-07_AR.md`



## 9. مرشح محدث: INA293A1 ×20 قبل COMP1 الداخلي

بعد تدقيق ورقة TI ‏INA293، ظهر مسار يحتفظ بالقطع العتادي الداخلي COMP1 → HRTIM Fault4، لكنه يرفع إشارة الشنت قبل المقارنة:

```
Kelvin shunt 20mΩ
   → INA293A1 (gain 20V/V)
   → PB1 / COMP1_INP
DAC3_CH1 internal
   → COMP1_INM
COMP1
   → HRTIM Fault4
   → hardware TX OFF
```

### 9.1 لماذا هذا أفضل من التوصيل المباشر؟

ورقة TI ‏INA293 SBOS470B Rev.B تذكر:
- INA293A1 كسبه 20V/V.
- الإزاحة المدخلة للنسخة x1: ±30µV typical و±150µV maximum في شروط جدول الخصائص عند 25°C.
- انحراف الإزاحة: ±0.5µV/°C maximum للنسخة x1 عبر مجال الحرارة.
- خطأ الكسب ±0.15% maximum، وانحراف كسب ±10ppm/°C maximum.
- مجال common-mode التشغيلي −4V إلى +110V.
- عرض النطاق 1300kHz للنسخة x1 عند V_SENSE=200mV وC_LOAD=5pF؛ هذه نقطة جدول وليست ضمان زمن إطفاء للتيار النبضي عند 100mV.
- مجال التغذية 2.7–20V، وحد المجال التفاضلي الموصى به V_SENSE ≤ V_S/G.

مرجع TI:
https://www.ti.com/lit/ds/symlink/ina293.pdf

### 9.2 نقطة تشغيل تحليلية

عند:
- تيار مرجعي 5A.
- شنت 20mΩ.
- كسب INA293A1 = 20V/V.

نحصل على:
- V_SHUNT = 5A × 20mΩ = 100mV.
- V_OUT ≈ 2.00V.
- إذا كانت تغذية INA293 هي 3.3V، فإن حد V_S/G = 165mV؛ لذلك 100mV داخل مجال الإدخال التفاضلي الموصى به عند هذه النقطة.
- PB1 هو مدخل COMP1_INP المختار في تدقيق الرجل؛ وتبقى PA1 منفصلة لقناة ADC2_IN2 المتزامنة للـRX.
- DAC3_CH1 هو مرجع COMP1_INM الداخلي، وخرج COMP1 يبقى موصولاً داخلياً إلى HRTIM Fault4.

هذا لا يبرر تجاوز 5A؛ يجب أن يوقف HRTIM TX قبل اقتراب المضخم من حد V_S/G، مع مراعاة زمن الاستجابة والـovershoot.

### 9.3 ميزانية أخطاء ثابتة — تحليل حساسية محافظ

استخدمت الحاسبة القيم التالية، وبعضها فرضية لا اختيار قطع:
- شنت اسمي 20mΩ، tolerance مفترض 1%، وTCR مفترض 50ppm/°C.
- تغير حرارة مفترض 100°C.
- INA293A1: offset=150µV عند 25°C، drift=0.5µV/°C، gain error=0.15%، gain drift=10ppm/°C.
- COMP1 offset budget=9mV.
- DAC3 15MSPS TUE=±5LSB عند VREF+=3.3V، مع LSB=3.3/4096V.

| مصدر الخطأ | مكافئ الخطأ عند 5A |
|---|---:|
| INA293A1 offset + 100°C drift | 10.00mA |
| INA293A1 gain error + 100°C drift | 12.50mA |
| COMP1 offset 9mV بعد قسمة الكسب 20 | 22.50mA |
| DAC3 TUE ±5LSB عند 3.3V | 10.07mA |
| شنت tolerance افتراضي 1% | 50.00mA |
| شنت TCR افتراضي 50ppm/°C × 100°C | 25.00mA |
| **المجموع المحافظ الثابت** | **130.07mA** |

مع فرض شنت أدق 0.5% (من دون تغيير أي فرض آخر) ينخفض المجموع إلى 105.07mA. ومع شنت 0.1% وTCR=15ppm/°C في حساسية حسابية منفصلة يصبح المجموع قرابة67.57mA. لا تعتبر أي من درجات الشنت هذه اختيار شراء قبل التحقق من pulse rating وinductance وTCR والـKelvin construction.

تحت فرض 1% و50ppm/°C، يكون سقف إعداد DAC الاسمي الحسابي نحو 4.870A فقط قبل إضافة أخطاء زمن الإطفاء والـovershoot. **لا نبرمج هذا الرقم كقيمة تشغيل الآن** لأن ميزانية الاستجابة الديناميكية لم تُغلق.

### 9.4 لماذا لا نضيف TLV3201 مباشرة؟

INA293 يرفع الإشارة إلى قرابة2V عند نقطة 5A؛ ولذلك يمكن استعمال COMP1 الداخلي مباشرة والحفاظ على Fault4 الداخلي دون إضافة comparator خارجي. مرشح TLV3201 يبقى خياراً احتياطياً فقط إذا أثبت القياس أن COMP1 الداخلي لا يفي بالميزانية بعد تكبير الإشارة. لا نعتمد TLV3201 للشراء.

### 9.5 قيود لم تدخل في ميزانية 130mA

- bandwidth/step response الفعلي لـINA293 عند 100mV sense وفي التغذية والحرارة المختارتين.
- CMRR والضوضاء العابرة عند حافة TX والـground bounce وتوزيع Kelvin.
- تأثير ADC3_IN1 إذا تمت قراءة PB1 للـtelemetry على عقدة COMP1؛ يجب إثبات أن أخذ العينة لا يزعزع المقارنة، أو فصل telemetry بمقاومة/عازل/قناة أخرى.
- DAC3 dynamic code spike؛ لا يعدل كود DAC أثناء TX، ويجب الانتظار حتى استقرار العتبة قبل تسليح HRTIM.
- COMP1 propagation delay قرب العتبة عند overdrive الفعلي؛ أرقام الداتا شيت عند 100mV overdrive لا تمثل عبوراً بطيئاً.
- تأخير HRTIM fault propagation وgate-driver turn-off وfall time لـVGS.
- transient overshoot من مقاومة ومحاثة الشنت والأسلاك، وشكل ramp الحقيقي للملف.
- pulse rating وTCR self-heating وتفاوت الشنت عند درجة حرارة التشغيل.

### 9.6 اختبارات الإغلاق

1. قياس INA293 output مقابل shunt current عند 0–5A، عند 3.3V وعند نقاط الحرارة المطلوبة.
2. اختبار ramp بطيء وسريع، وقياس عبور DAC trip وCOMP1 output وHRTIM shutdown وVGS على محور زمني واحد.
3. قياس trip current وovershoot على الأقل عند أقل L وأعلى جهد بطارية وأقل R للملف.
4. حقن open/short في Kelvin sense، فقد تغذية INA293، brownout، reset، وwatchdog؛ يجب أن تبقى بوابة MOSFET OFF أو تنتقل إلى fault latch.
5. اختبار COMP1/HRTIM Fault4 باستخدام مدخل المقارن الحقيقي على نسخة STM32G474RE المختارة، وليس محاكاة C فقط.
6. إثبات أن تحديث DAC يحدث وTX غير مسلح وأن settling انتهى قبل أول نبضة.
7. إذا استخدم PB1 أيضاً في ADC3، اختبر أثر acquisition time والـsample capacitor؛ لا تفعّل ADC loading أثناء لحظة الحماية دون قياس.

### 9.7 القرار المحدث

- **المرشح الأول للدراسة الآن:** INA293A1 gain20 → COMP1 → HRTIM Fault4، مع DAC3_CH1 كعتبة.
- **Shunt 20mΩ:** نقطة حسابية مناسبة لإشارة 100mV وخرج2V، وليست قيمة شراء أو قدرة نبضية معتمدة.
- **لا شراء:** لا INA293A1 ولا shunt ولا NUCLEO أو MOSFET؛ المخزون الفعلي صفر.
- **لا تشغيل TX:** يبقى قفل الإنتاج الافتراضي كما هو.
- لا يصدر schematic/BOM قبل تأكيد DAC/COMP pin path، dynamic trip, hardware latch, gate off time, shunt pulse thermal rating، وtest plan.

مراجع البيانات:
1. TI INA293 SBOS470B Rev.B, Tables 6.3–6.5: https://www.ti.com/lit/ds/symlink/ina293.pdf
2. ST STM32G474 DS12288 Rev.6, Table 77 (DAC 15MSPS accuracy): https://www.st.com/resource/en/datasheet/stm32g474re.pdf
3. ST STM32G474 DS12288 Rev.6, Table 79 (COMP characteristics): https://www.st.com/resource/en/datasheet/stm32g474re.pdf
4. خريطة PB1/COMP1/ADC3 وخط Fault4: `hardware/ISLAM2_STM32G474_COMP1_HRTIM_FAULT4_ROUTE_AUDIT_2026-12-07_AR.md`

