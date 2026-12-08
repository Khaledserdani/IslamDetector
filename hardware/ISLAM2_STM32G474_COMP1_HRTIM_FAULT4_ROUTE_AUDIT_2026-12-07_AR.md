# إسلام 2 — تدقيق المسار العتادي COMP1 → HRTIM Fault4 على STM32G474RE

التاريخ: 2026-12-07  
المرجع: STM32G474RE LQFP64، RM0440 Rev 9، DS12288 Rev 6.  
الحالة: مسار داخلي موثق؛ لا Firmware أو قياس على لوحة حتى الآن.

## 1. نتيجة التدقيق الحاسمة

المسار المقترح ليس افتراضاً عاماً؛ وثائق ST تؤكد:
- COMP1 يمكنه استقبال إشارة القياس على COMP1_INP.
- COMP1_INM يمكن ربطه داخلياً بـ DAC3_CH1.
- خرج COMP1 متاح كمصدر داخلي لقناة HRTIM Fault4.
- لذلك لا نحتاج إخراج COMP1 إلى رجل GPIO ثم إعادته إلى HRTIM؛ المسار داخلي داخل المتحكم.

## 2. الأرجل/المصادر المرشحة في LQFP64

| الوظيفة | الاختيار | رجل الحزمة |
|---|---|---:|
| COMP1_INP | PA1 (INPSEL=0) | 13 |
| بديل COMP1_INP | PB1 (INPSEL=1) | 25 |
| COMP1_INM threshold | DAC3_CH1 داخلياً (INMSEL=100) | لا يحتاج GPIO |
| مصدر HRTIM Fault4 | COMP1 (FLTxSRC=01 لقناة Fault4) | داخلي |

PA1 يظهر أيضاً كـ ADC12_IN2 في جدول الأرجل؛ يمكن دراسة أخذ قراءة تيار ADC بالتوازي، لكن لا نعتبر هذا التزامناً أو مشاركةً مضمونة قبل اختبار إعداد ADC. PB1 مشغول في خريطة ADC3 المقترحة كـ ADC3_IN1، لذلك PA1 هو المرشح الأنظف لتجنب ازدحام قناة ADC3.

**لا يزال اختيار PA1 مرشح pinout، وليس قفلاً نهائياً للوحة.** يجب تدقيق شبكة الشنت/المرشح، مجال جهد الإدخال، وموارد ADC المتبقية في المخطط الكامل.

## 3. قطبية مسار الإيقاف

- COMP1 غير معكوس: عندما يصبح COMP1_INP أعلى من COMP1_INM، ينتقل الخرج إلى الحالة الفعالة.
- عند توصيل shunt sense إلى PA1 وعتبة DAC3_CH1 إلى COMP1_INM، تكون المقارنة المنطقية: (V_{shunt}>V_{trip}).
- يختار HRTIM Fault4 كمصدر COMP1، ويضبط fault active-high.
- يبرمج خرج HRTIM الخاص بـTX على الحالة الآمنة OFF عند Fault4.
- يبقى fault latched في خرج HRTIM إلى أن يعيد البرنامج تسليح الخرج صراحةً؛ إذا بقي مصدر fault فعالاً فلا يسمح بإعادة التفعيل.

يجب التحقق من ترتيب البتات الفعلي في HRTIM_FLTINR2/FLT4، ومن fault response في Timer A الذي سيولد TX، قبل كتابة Firmware.

## 4. قيد مهم: offset والهسترة

داتا شيت DS12288 Rev 6، جدول COMP characteristics:
- مجال COMP input: من 0V إلى VDDA.
- خطأ offset comparator عبر مجال الحرارة/التغذية: Min −9mV، Max +3mV.
- HYST=000 يعطي 0mV.
- HYST=001: 4mV حد أدنى، 9mV نموذجي، 16mV حد أقصى.

عند حد 5A:
- 10mΩ يعطي 50mV؛ خطأ offset −9mV يعادل 0.9A (18% من حد 5A).
- 20mΩ يعطي 100mV؛ خطأ −9mV يعادل 0.45A (9% من حد 5A).

إذن لا نعتمد 10mΩ مباشرةً مع COMP1 على أنها دقة 5A. وحتى 20mΩ يحتاج budget كامل يشمل offset DAC، tolerance الشنت، النحاس/الحرارة، والضوضاء. الخيار الأول للمراجعة هو HYST=000؛ لأن أقل درجة هسترة غير صفرية قد تصل 16mV، وهي كبيرة مقارنة بإشارة الشنت.

إذا لم تحقق دقة الحماية المطلوبة، ندرس تكبير إشارة الشنت بمرحلة current-sense amplifier قبل COMP1 أو استخدام comparator خارجي منخفض offset. لا نحسم هذا قبل دراسة الضوضاء وزمن الاستجابة.

## 5. زمن الاستجابة والـblanking

تذكر DS12288 أن propagation delay يبلغ Typical 16.7ns وMax 31ns عند VDDA≥2.7V، لكن هذا الشرط يقيس خطوة 200mV مع overdrive 100mV؛ لا يجوز إسقاط 31ns مباشرة على إشارة شنت 50–100mV قرب العتبة. يلزم اختبار actual overdrive والـslew rate.

- يبدأ تشغيل COMP قبل أول نبضة TX ويُترك زمن startup؛ الداتا شيت تحدد حتى 5µs للوصول إلى مواصفة زمن الانتشار.
- لا نستخدم HRTIM digital fault filter في خط الحماية الأولي إذا كان يضيف تأخيراً؛ FLT4F=0000 هو مسار غير مفلتر/غير متزامن حسب RM0440.
- لا نفعّل comparator blanking في النسخة الأولى. إن ظهرت false trips، يُدرس blanking قصير ومحدد من مصدر timer، ولا يجوز أن يغطي جزءاً مؤثراً من ramp التيار.
- hysteresis والـlayout والـKelvin routing أفضل من إخفاء fault حقيقي بفلتر طويل.

## 6. تسلسل التشغيل المقترح

1. إبقاء HRTIM TX output في حالة OFF.
2. إعداد DAC3_CH1 إلى عتبة آمنة أولية والتحقق من استقراره.
3. إعداد COMP1 input selection والقطبية والهسترة، ثم تمكين COMP1 والانتظار لزمن startup.
4. إعداد HRTIM Fault4 source=COMP1 والقطبية والاستجابة الآمنة، ثم تفعيل قفل إعداد COMP بعد التحقق النهائي إذا كانت سياسة السلامة تتطلب ذلك.
5. تسليح TX لمرة واحدة فقط.
6. إذا تجاوز Vshunt العتبة: COMP1 يفعّل Fault4 ويوقف HRTIM TX hardware.
7. يسجل Firmware سبب fault، ويمنع إعادة النبضة حتى اكتمال flyback وفحص حالة الخطأ وإعادة تسليح صريحة.

## 7. ما لم يغلق

- لم نحدد قيمة shunt أو DAC code النهائية.
- لم نثبت دقة DAC3_CH1 عند نقطة التشغيل أو درجة الحرارة.
- لم نحسب تأثير offset/shunt tolerance/ground bounce في worst-case.
- لم نحدد HRTIM Timer A output registers أو pin output النهائي.
- لم نكتب Firmware أو نجرب fault injection على NUCLEO/PCB.
- لا توجد قطع فعلية أو قياسات؛ المخزون صفر.

## 8. مراجع ST الرسمية

1. RM0440 Rev 9، §24.3.2، Table 199/200: COMP1 input assignment، و§24.3.4–24.3.6: lock/hysteresis/blanking.  
https://www.st.com/resource/en/reference_manual/dm00355726-stm32g4-series-advanced-arm-based-32-bit-mcus-stmicroelectronics.pdf
2. RM0440 Rev 9، Table 228: HRTIM fault inputs؛ Fault4 source الداخلي COMP1، و§27.3.17 fault protection.  
https://www.st.com/resource/en/reference_manual/dm00355726-stm32g4-series-advanced-arm-based-32-bit-mcus-stmicroelectronics.pdf
3. DS12288 Rev 6، Table 12: LQFP64 pin definition، Table 79: COMP electrical characteristics.  
https://www.st.com/resource/en/datasheet/stm32g474re.pdf

**القرار:** المسار COMP1 → HRTIM Fault4 صالح بنيوياً على STM32G474RE. لكن دقة حد 5A لا تزال غير مغلقة بسبب offset comparator الكبير نسبياً أمام إشارة الشنت؛ لا نصدر schematic أو BOM قبل حل هذه النقطة وقياس زمن الإطفاء الفعلي.
