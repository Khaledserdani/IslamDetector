# ISLAM 2 — TX 5 A current-sense interface screening

Status: engineering screening only. No part, shunt, threshold network, or purchase is approved.

## Objective

Resolve the weak point in the previous STM32G474 internal DAC3/COMP1 proposal: the conservative DAC + COMP offset budget was about 13.03 mV before shunt, reference, routing, temperature, and noise errors. That is too large relative to a 25–100 mV shunt signal.

The protection path must remain hardware asynchronous. ADC, firmware polling, Wi-Fi, and Android are for telemetry/control only and must not be in the primary over-current shutdown path. A fault must remain latched until an explicit re-arm sequence.

## Candidate A — TI INA310A-Q1 (screening lead, not selected)

Official TI product page and datasheet:
- https://www.ti.com/product/INA310A-Q1
- https://www.ti.com/lit/ds/symlink/ina310a-q1.pdf

Published product-level characteristics:
- Operational common-mode range: -4 V to +110 V; survival range -20 V to +120 V.
- INA310A offset is gain-variant-specific: A1 (gain 20) ±150 µV; A2 (gain 50) ±80 µV; A3 (gain 100) ±50 µV; A4 (gain 200) ±30 µV; A5 (gain 500) ±20 µV at the datasheet's stated electrical-characteristic condition. Maximum offset drift over temperature must also be added for worst-case screening (0.5 µV/°C for A1–A3; 0.25 µV/°C for A4–A5). The ±20 µV figure is only A5, not the gain-20 A1 device.
- Gain choices include 20, 50, 100, 200, and 500 V/V.
- Integrated comparator with 0.6 V reference, typical 8 mV comparator hysteresis, open-drain output, and latching capability.
- TI describes 1 µs total propagation delay; the datasheet's small-signal comparator delay is conditioned on 20 mV overdrive. Treat 1 µs as a reference, not a guaranteed worst-case bound for this exact waveform.
- Supply range: 2.7 V to 20 V; VSSOP-8 package.

Important implementation detail: the comparator does not simply compare the raw shunt voltage. The INA310 output is attenuated by an external resistor divider into CMP_IN and compared with the internal 0.6 V reference. The divider loading, resistor tolerance, comparator input bias, gain error, and output swing must be included in the threshold error budget. The datasheet recommends a high total divider resistance (greater than 10 kΩ) to reduce loading, while noting that high values increase sensitivity to comparator input bias current.

### Illustrative 5 A scaling at gain = 20

These are ideal arithmetic examples only; they are not selected values or a completed threshold design.

| Rshunt | Vshunt at 5 A | Amplifier output at gain 20 | Ideal divider ratio CMP_IN/VOUT for 0.6 V |
|---:|---:|---:|---:|
| 10 mΩ | 50 mV | 1.00 V | 0.600 |
| 15 mΩ | 75 mV | 1.50 V | 0.400 |
| 20 mΩ | 100 mV | 2.00 V | 0.300 |

For a simple divider with R1 from VOUT to CMP_IN and R2 from CMP_IN to ground, the ideal ratio is R2/(R1+R2). Actual resistor values must be calculated with tolerances, loading, bias current, comparator threshold limits, and required trip-current window.

At 5 A, shunt instantaneous power is 0.25 W (10 mΩ), 0.375 W (15 mΩ), and 0.50 W (20 mΩ). A conservative constant-5-A upper-bound energy over 77.8 µs is 19.45 µJ, 29.18 µJ, and 38.90 µJ respectively. The actual pulse current is a ramp, so the true integral must use the simulated/measured current waveform.

The INA310A input-offset contribution alone, using ±20 µV, corresponds to ±2 mA at 10 mΩ, ±1.33 mA at 15 mΩ, or ±1 mA at 20 mΩ. This is not the total current-limit accuracy; gain error, reference threshold tolerance, divider tolerance, shunt tolerance/TCR, Kelvin routing, ground bounce, temperature, and delay overshoot remain.

## Candidate B — TI INA301-Q1 (secondary comparison)

Official page: https://www.ti.com/product/INA301-Q1

Published characteristics include 0–36 V common-mode range, low-side capability, 35 µV maximum offset for the A1 version, gain options 20/50/100, integrated comparator, open-drain output, latching mode, and total alert response time around 1 µs. Its narrower common-mode range and lower bandwidth than INA310A make it a secondary comparator for this application, not an automatic fallback.

## Candidate C — SG Micro SGM8191 (reference only; topology mismatch risk)

Official datasheet: https://www.sg-micro.com/rect/assets/490f96ff-cd24-414f-a5c7-4c64035a9d39/SGM8191.pdf

The datasheet describes a high-side current-sense amplifier with an internal 400 mV reference and comparator, latching output, 2 MHz bandwidth, and typical overall propagation delay around 1 µs. It is not promoted as a direct low-side replacement: its high-side topology, input operating conditions, and the separate comparator input must be checked carefully before any further use.

## Protection-path architecture to evaluate

1. Kelvin-connected low-inductance shunt in the MOSFET return path.
2. INA310A-Q1 amplifier/comparator powered from a clean regulated rail.
3. Comparator open-drain output routed to a verified STM32G474 HRTIM external fault/break input, with a hardware pull-up and polarity chosen so loss of power/wire fault is safe where practical.
4. HRTIM hardware fault action disables the TX gate immediately and latches the fault for the remainder of the pulse / until explicit re-arm.
5. Independent maximum-on-time hardware limit remains as a second protection.
6. ADC measures the shunt/amplifier output for logging only; it does not decide whether to turn the MOSFET off.
7. Verify comparator latch reset timing and power-up state before allowing any TX pulse.

This external-comparator-to-HRTIM route is a candidate architecture only. It must not be assumed to map to a particular STM32G474RE LQFP64 pin until the datasheet alternate-function table, HRTIM fault routing, board pin allocation, and reset behavior are audited together.

## Required closure work

- Extract the full INA310A-Q1 electrical-characteristics limits for offset, gain error, comparator threshold, comparator input bias, delay conditions, output sink current, and reset/latch timing over temperature.
- Build a worst-case trip-current interval for 10/15/20 mΩ and gain 20; include shunt tolerance and TCR, resistor tolerance, reference limits, input offset, gain error, comparator hysteresis, and PCB/Kelvin error.
- Calculate dynamic overshoot using the measured/simulated dI/dt and worst-case comparator + HRTIM + gate-driver + MOSFET turn-off delay. Do not treat the headline 1 µs as the entire shutdown path.
- Check INA310A common-mode behavior during the actual switching waveform, including negative source bounce and positive transients at the shunt.
- Verify HRTIM external fault pin routing and fault latch configuration for the exact STM32G474RE package.
- Add an INA310A behavioral/threshold-delay model to the TX SPICE deck, clearly marked as a behavioral approximation unless a vendor model is obtained.
- Run threshold tolerance and fault-injection sweeps before any schematic/BOM decision.
- Bench-validate with a current-limited supply, appropriate differential probes, and oscilloscope before connecting the real PI coil.

## Current decision

INA310A-Q1 is retained only as a current-sense/comparator candidate for threshold analysis. It is **not** approved as the sole primary TX cutoff element because its electrical-characteristics table does not provide a guaranteed maximum comparator propagation delay for the required operating conditions. No shunt value, resistor network, comparator, MOSFET, TVS, PCB, or BOM is approved. Project physical inventory remains zero.


## Datasheet correction and automated comparison lab — 2026-12-13

A review of TI datasheet SBOSAD3 Table 6-5 found that the maximum RTI offset depends on the gain variant. The earlier shorthand “±20 µV” must not be applied to the gain-20 A1 part. The automated lab now uses the correct A1–A5 values and adds the maximum published offset drift to bound the -40°C to +125°C range.

The lab script is:
`simulation/current_limit/compare_tx_current_limit.py`

It compares the legacy STM32G474 DAC3/COMP1 direct-shunt error baseline with all INA310A A1–A5 gain variants for 10/15/20 mΩ candidate shunts, screens output headroom at a 5 V supply, computes worst-case threshold bounds using the published 580–620 mV comparator threshold, and estimates first-order RL current rise during a 1 µs comparator reference plus illustrative downstream delays. Shunt tolerance ±1% and divider-ratio tolerance ±0.1% are explicit placeholders, not selected components.

The automated workflow writes CSV and Markdown outputs to the GitHub Actions summary. The script is analytical screening only; it is not a vendor macro-model or hardware safety qualification.


## تحديث قرار المقارن — 2026-12-13: مراجعة زمن الفصل

### 1. تصحيح حالة INA310A-Q1

توضح TI في وصف المنتج زمناً إجمالياً يقارب 1µs، لكن جدول الخصائص الكهربائية لا يضع حداً أقصى مضموناً لزمن المقارن يمكن استخدامه كـworst-case timing limit في ميزانية إطفاء TX. كما أن رقم propagation delay مشروط بـoverdrive محدد، ولا يغطي pull-up وHRTIM وdriver وMOSFET. لذلك:
- يبقى INA310A-Q1 مرشح قياس/عتبة ودراسة؛
- لا يعتمد كعنصر فصل وحيد حتى نحصل على ضمان vendor مكتوب بحد أقصى ينطبق على الشروط، أو نثبت حداً أقصى مؤهلاً بقياس موثق مع corners وهوامش أمان؛
- وضع latch وRESET والـopen-drain يجب أن يكونوا جزءاً من تحليل فشل التغذية/السلك والقطبية.

### 2. مقارنة المرشحات البديلة

| المرشح | ما هو منشور | ما الذي يمنع اعتماده |
|---|---|---|
| TI TLV3201 | VOS max ±4mV across −40°C to +125°C at VCM=VCC/2; tPD max 55ns at 20mV step overdrive and 15pF across operating temperature; hysteresis 1.2mV typical only | The INA296A2 REF pins can shift its output so the trip crossing is at VCC/2; however, reference accuracy, INA296 dynamic settling max, and a guaranteed comparator hysteresis maximum remain unresolved |
| ADI LTC6752 | tPD max بضع نانوثوانٍ حسب نسخة التغذية/الظروف | VOS يصل إلى عدة mV؛ قد يترجم إلى خطأ تيار كبير على shunt منخفض القيمة. السرعة وحدها لا تحسم |
| TI INA300 | current-sense comparator بمدى common-mode يبدأ من 0V، ويتيح 10/50/100µs response windows | نافذة 10µs كحد سريع اختياري لا تناسب مبدأ الحماية السريعة المطلوب لنبضة PI |
| TI INA293A1 | مضخم current-sense بدقة offset معروفة تحت شروط الداتا شيت، وعرض نطاق نموذجي مرتفع | لا توجد قيمة maximum propagation/settling تغلق زمن استجابة سلسلة الشنت إلى المقارن عند شكل موجة التطبيق |
| TI INA310A-Q1 | amplifier + comparator ومرجع 0.6V وlatch | لا يوجد maximum propagation delay مضمون في جدول الخصائص للشرط المطلوب؛ لذلك ليس وحده حماية مقبولة |

### 3. المعمارية الوظيفية المراد تقييمها

- Shunt Kelvin differential input.
- Front-end current-sense amplifier أو شبكة differential ذات common-mode مضبوط ومثبت.
- Comparator خارجي مستقل عن COMP الداخلي للـSTM32.
- Fault latch عتادي يهيمن على Gate Driver enable.
- Maximum-pulse one-shot مستقل عن Firmware.
- STM32 HRTIM للتوقيت، ويستقبل fault للّوغ/التشخيص فقط وليس بصفته العنصر الوحيد الذي يقطع التيار.
- Gate Driver default-off عند غياب الطاقة أو reset أو fault أو open-wire.

منطق السماح الوظيفي:

```
GATE_ENABLE = POWER_GOOD AND ARMED
              AND MAX_PULSE_WINDOW AND NOT_OVERCURRENT_FAULT
MOSFET_GATE = GATE_ENABLE AND HRTIM_PWM
```

لا تعتمد هذه المعمارية أي مكوّن بعد. فشل عنصر المؤقت أو فتح شبكة SET/ISET قد يؤثر في حد النبضة، لذلك يجب تحليل open/short وstuck-high قبل اعتماد أي one-shot.

### 4. بوابة اختيار المقارن

لا بد أن يحقق المرشح النهائي كل الشروط التالية معاً:
1. حد أقصى مضمون للـpropagation delay عند overdrive وcommon-mode ودرجة الحرارة وCload التي تمثل التطبيق.
2. حد offset/gain drift مضمون عبر مجال الحرارة، ويُحوّل إلى خطأ تيار باستخدام Rshunt والكسب الفعليين.
3. common-mode يطابق نقطة الشنت الفعلية، بما فيها السالب/الموجب transient وground bounce.
4. حالة output مع فقد تغذية العنصر أو انقطاع السلك تكون fail-safe.
5. latch clear لا يحدث تلقائياً بعد اختفاء fault.
6. زمن السلسلة الكاملة من crossing على الشنت إلى VGS الفعلي أقل من الحد المحسوب مع margin؛ ويتحقق من ذلك بموديل corners ثم اختبار bench.

### 5. المراجع الرسمية

- TI INA310A-Q1: https://www.ti.com/lit/ds/symlink/ina310a-q1.pdf
- TI INA300: https://www.ti.com/lit/ds/symlink/ina300.pdf
- TI TLV3201: https://www.ti.com/lit/ds/symlink/tlv3201.pdf
- TI INA293-Q1: https://www.ti.com/lit/ds/symlink/ina293-q1.pdf
- ADI LTC6752: https://www.analog.com/media/en/technical-documentation/data-sheets/6752fc.pdf

**الحالة:** لا يوجد comparator أو amplifier أو shunt أو trip setpoint معتمد للشراء. كل الأرقام في هذا الملف لأغراض المقارنة فقط، ولا تمنح تصريحاً بتشغيل TX.


## تحديث ترشيح جديد — INA296A2 مع مقارن خارجي (2026-12-13)

تمت إضافة الدراسة التفصيلية:
`hardware/ISLAM2_INA296A2_TLV320X_CURRENT_TRIP_SCREEN_REV_B_2026-12-13.md`

والحساب القابل لإعادة التشغيل:
- `simulation/current_limit/screen_ina296a_tlv320x.py`
- `simulation/current_limit/test_screen_ina296a_tlv320x.py`

### لماذا تغير تقييم TLV3201؟
يمكن استخدام مداخل REF1/REF2 في INA296A2 لتغيير baseline للخرج. في مثال 20mΩ وكسب20 وعتبة تحليلية4.60A، يكون خرج INA عند العتبة2.50V إذا كان REF1=REF2≈0.660V. وعليه يمكن وضع مدخلي TLV3201 عند VCC/2 في لحظة العتبة، وهي نفس نقطة common-mode التي يذكر عندها جدول TI أقصى offset ±4mV. هذا يعالج عدم تطابق شرط VCM السابق في المثال النظري، لكن لا يغلق شبكة المراجع أو ضوضاءها أو startup.

### تصحيح مهم من صورة جدول TI
جدول TLV3201 SBOS561C يضع 1.2mV للهسترة في عمود **TYP**، وليس MAX. لذلك لا يجوز استخدام 1.2mV كحد أقصى مضمون. زمن55ns MAX يخص صف درجة الحرارة من −40 إلى125°C، لكن test stimulus في الصفوف التفصيلية هو overdrive step قدره20mV وحمل15pF؛ لا ينطبق مباشرة على ramp بطيء قبل بلوغ overdrive.

### TLV3511 مقارنة ثانية
جدول TLV3511/TLV3512 SNOSDJ9B يعطي:
- offset max±6mV على −40 إلى125°C عند VCM=VS/2؛
- hysteresis max3.5mV على المجال الحراري نفسه؛
- POR يبقي الخرج منخفضاً حتى يبلغ مصدر التغذية عتبة POR الموجبة؛
- max propagation 7ns عند overdrive50mV وعند25°C فقط. صف 10mV لا يعطي max، ولا يوجد في الجدول حد أقصى للزمن عبر كامل المجال الحراري عند شروط مماثلة.

لذلك TLV3511 يعطي حالة بدء تشغيل موثقة وحداً أعلى للهسترة، لكن لا يغلق زمن المقارن الأسوأ عبر الحرارة.

### الحساب التحليلي الأولي
عند الشنت المرشح20mΩ وكسب INA296A2 يساوي20:
- الحساسية0.400V/A.
- مرجع INA النظري0.660V لكل REF pin لمركزة نقطة4.60A عند2.500V.
- الخرج النظري عند5A يساوي2.660V.
- عند5A يسقط الشنت100mV ويبدد0.5W لحظياً.
- طاقة ثابتة عليا لحالة5A على100µs تساوي50µJ؛ هذا لا يختار package أو pulse rating.
- المجموع الجزئي لحدود maximum المنشورة الداخلة في الحساب مع TLV3201 يقارب±12.496mA بعد استبعاد اللاخطية لأنها TYP وليست MAX. لا يشمل هسترة قصوى غير منشورة أو دقة مراجع 0.660V/2.500V أو tolerance/TCR للشنت أو response maximum للمضخم أو كامل سلسلة الإطفاء.

### النموذج الديناميكي
في RL reference التحليلي12V/171.42µH/0.3817Ω:
- زمن الوصول النظري إلى4.60A≈71.046µs؛
- ميل التيار عندها≈59.761mA/µs؛
- ميل جهد مدخل المقارن≈23.904mV/µs؛
- يستغرق الارتفاع النظري≈0.837µs لتطوير20mV overdrive.
- جمع0.837µs مع55ns (step condition) و1.5µs INA296 settling **typical** يعطي حوالى2.392µs كحساسية illustrative، وتياراً نموذجياً4.743A. لا يمثل bound ولا دليل safety.

**القرار:** تقدم INA296A2 إلى قائمة مرشحي front-end للدراسة التالية. TLV3201 وTLV3511 بديلان مفتوحان. لم يتم اختيار أي قطعة أو شبكة مرجع أو shunt أو threshold، وTX يظل معطلاً.


## تحديث 2026-12-13 — مقارن TI TLV3211/TLV3221 Rev C

تمت مراجعة الداتا شيت الرسمية SNOSDK9C، المحدثة في سبتمبر2026:
https://www.ti.com/lit/ds/symlink/tlv3211.pdf

هذا المرشح يضيف ميزتين مهمتين مقارنةً بـTLV3201:
1. هسترة maximum منشورة: 4mV عبر −40 إلى125°C عند VS=5V وVCM=VS/2. القيمة النموذجية1.8mV، ولا نستخدمها كحد أقصى.
2. Power-On Reset: الخرج LOW خلال فترة POR، حتى32µs بعد عبور جهد POR النموذجي1.65V؛ يمكن توظيفه كحالة inhibit في startup، بشرط التحقق من قطبية اللاتش والسحب الخارجي وسلوك فقد تغذية المقارن.

لكن يجب تصحيح صفحة المزايا المختصرة: ±1mV هي **typical**؛ جدول Electrical Characteristics يذكر ±6mV **maximum** عبر −40 إلى125°C عند VCM=VS/2. تستخدم الحسابات ±6mV.

### زمن المقارن — حد مشروط

جدول Switching Characteristics:
- tPHL max=50ns عند100mV overdrive على −40..125°C.
- tPLH max=50ns عند100mV overdrive على −40..125°C لخيار push-pull.
- عند20mV overdrive، الجدول يعطي56ns typical فقط ولا يذكر maximum.
- مواصفة50ns لا تبدأ من لحظة عبور الإشارة للعتبة؛ يلزم بلوغ100mV differential overdrive أولاً.

عند حساسية0.400V/A في نموذجنا، ميل دخل المقارن≈23.904mV/µs؛ لذلك يحتاج الارتفاع المثالي نحو4.183µs للوصول إلى100mV overdrive. في نموذج RL الحالي:
- التيار عند 100mV OD ثم50ns إضافية ≈4.852A (من عتبة4.60A الاسمية).
- مع إضافة حدود static الجزئية المتوفرة فقط (INA296A2 offset/gain≈2.496mA بعد استبعاد nonlinearity TYP، TLV3211 offset15mA، hysteresis window10mA) يصبح المثال المتأخر ≈4.879A.

هذه نتيجة حساسية وليست maximum system current. لا تشمل INA296 dynamic max غير المتوفر لنبضتنا، المرجعين الخارجيين، الشنت، اللاتش، permission gate، driver، MOSFET أو clamp. بالتالي لا توجد بعد ميزانية تيار/زمن كاملة.

### المقارنة العملية

| المقارن | offset max عبر الحرارة عند منتصف التغذية | hysteresis max عبر الحرارة | زمن max موثق | startup |
|---|---:|---:|---|---|
| TLV3201 | ±4mV | غير منشور (1.2mV typical) | 55ns عند شروط overdrive step و15pF | لا POR موثق |
| TLV3511 | ±6mV | 3.5mV | 7ns عند50mV OD و25°C فقط | POR low |
| TLV3211 | ±6mV | 4mV | 50ns عند100mV OD عبر−40..125°C | POR low |

لا يوجد فائز مطلق؛ TLV3211 يملك حد هسترة/startup جيداً ولكن شرط100mV OD يؤخر الإطفاء أثناء ramp. TLV3201 قد يصل إلى مقارنة أسرع عند overdrive منخفض، لكنه لا يغلق maximum hysteresis. TLV3511 حل وسط، لكن زمنه الأقصى غير مضمون عبر المجال الحراري.

**Disposition:** TLV3211/TLV3221 أصبحا ضمن قائمة بدائل المقارن. لا يوجد اختيار نهائي أو BOM أو موافقة تشغيل TX.


## تحديث إضافي — مقارنة A1 إلى A5 وتصحيح اللاخطية

تمت مراجعة صورة Table 6.5 من الداتا شيت الرسمية TI INA296x SBOSA04D Rev D. قيمة Non-Linearity Error = ±0.001% تظهر تحت عمود **TYP** وليست MAX؛ تم تصحيح نموذج Python ليستبعدها من مجموع worst-case ويعرضها كقيمة typical فقط. أي مجموع سابق أضافها كحد أقصى أصبح متجاوزاً.

أضيفت مقارنة موحدة بين INA296A1 إلى A5 مع حساسية خرج متساوية:
- REF1=REF2=0.500V (الحد الأدنى في مدى مرجع RVRR المنشور لنسخ A2–A5).
- comparator midpoint=2.500V.
- عتبة تحليلية4.60A.
- الحساسية الثابتة≈0.434783V/A.
- قيمة الشنت لكل نسخة تحسب حسابياً فقط: Rshunt = الحساسية / Gain.

| النسخة | الكسب | الشنت الحسابي | فقد الشنت عند5A | مجموع خطأ العتبة الجزئي من الحدود القصوى المتوفرة |
|---|---:|---:|---:|---:|
| A1 | 10 | 43.478mΩ | 1.087W | 25.036mA |
| A2 | 20 | 21.739mΩ | 0.543W | 25.416mA |
| A3 | 50 | 8.696mΩ | 0.217W | 26.441mA |
| A4 | 100 | 4.348mΩ | 0.109W | 29.605mA |
| A5 | 200 | 2.174mΩ | 0.054W | 33.634mA |

في المثال، A3 يخفض فقد الشنت المحسوب بنحو60% مقارنة بـA2 مع زيادة نحو1.025mA في مجموع الأخطاء القصوى الجزئية. لكنه لا يقلل زمن بناء100mV overdrive لأن الحساسية الخارجية ثابتة لكل الاختيارات: حوالي3.849µs في نموذج الملف الحالي. هذا يبين أن تقليل مقاومة الشنت عبر رفع الكسب يخفض التسخين لكنه يرفع حساسية خطأ offset عند مدخل المضخم.

قيمة خطأ العتبة الجزئي لا تتضمن reference accuracy/noise، shunt tolerance/TCR/temperature، transient recovery أو سلسلة latch/driver/MOSFET. هذه المقارنة ليست اعتماد تصميم.

**القرار:** نواصل مقارنة A2/A3 كحل وسط بين استهلاك الشنت وحساسية offset؛ لا اعتماد أو شراء، ولا تغيير setpoint أو تشغيل TX.
