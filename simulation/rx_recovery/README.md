# ISLAM 2 — نموذج زمن تعافي RX

**الحالة:** نموذج حساسية حسابي أولي؛ ليس محاكاة SPICE للدارة، وليس قياساً على لوحة فعلية، ولا يحدد زمناً نهائياً لبدء أخذ العينات.

## لماذا أُنشئ هذا النموذج؟

يجب ألا تبدأ نافذة الاستقبال لمجرد انتهاء نبضة TX أو انتهاء مؤقت ثابت. يجب أن تمر السلسلة بهذه الشروط:

1. يهبط تيار الملف إلى مستوى متبقٍ مقبول.
2. يتوقف تضخيم أي أثر تشبع أو حمل زائد في مسار AFE.
3. تستقر شبكة الاستقبال/الحماية والتحويل إلى الكسب العالي.
4. يثبت أن خرج المضخم قادر على شحن مكثف أخذ العينات إلى دقة التحويل المطلوبة.
5. يبدأ ADC1 وADC2 معاً، ثم لا يُقبل إطار DMA قبل اكتمال التحويلين.

لا يوجد حتى الآن حد ميداني موثق للتيار المتبقي أو ضوضاء خط الأساس عند AFE. لذلك يفحص البرنامج عدة عتبات وتكاليف زمنية مفترضة بدلاً من اختيار رقم واحد.

## معادلة Flyback الأولية

يستخدم النموذج تياراً ابتدائياً 5A وملفاً مرجعياً:

- (L=171.42\,\mu H)
- (R_{coil}=0.3817\,\Omega)

ثم يفترض مقاومة تفريغ مكافئة ثابتة (R_{eq}):

[
I(t)=I_0e^{-t/\tau},\qquad
\tau=\frac{L}{R_{coil}+R_{eq}}
]

والوقت للوصول إلى جزء متبقٍ (f=I/I_0):

[
t_{residual}=\tau\ln\left(\frac{1}{f}\right)
]

المقاومات المكافئة 22Ω و47Ω و100Ω من نطاق الحساسية السابق لمشبك TX؛ **ليست مكونات مختارة**. هذا التقريب لا يمثل TVS غير الخطي أو انتقال المسار بين الدايود والمشبك، ولذلك لا يصلح لاعتماد دائرة الحماية أو شراء قطع.

### زمن هبوط التيار الناتج عن هذا التقريب

| مقاومة التفريغ المكافئة | إلى 1% (50mA) | إلى 0.1% (5mA) | إلى 0.01% (0.5mA) |
|---:|---:|---:|---:|
| 22Ω | 35.27µs | 52.91µs | 70.54µs |
| 47Ω | 16.66µs | 24.99µs | 33.32µs |
| 100Ω | 7.86µs | 11.80µs | 15.73µs |

القيم أعلاه لا تقول إن 5mA أو 0.5mA هو الحد الصحيح لدخول RX؛ إنها عتبات حساسية فقط. يجب استخراج حد فعلي من اقتران TX→RX، ومدى دخل AFE، وسعة/زمن استعادة المضخم والضوضاء المتبقية.

## مرحلة AFE

يمسح النموذج خمسة أزمنة افتراضية لاستعادة المضخم بعد الحمل الزائد: 0.1 و0.5 و1 و5 و10µs. نقطة 0.1µs مستوحاة من قيمة **نموذجية** أقل من 0.1µs في جدول OPA365 عند تغذية 5V وشرط (V_{IN}\times Gain>V_S). إنها ليست قيمة قصوى مضمونة ولا تجعل OPA365 اختياراً نهائياً.

كما يمسح زمن استقرار المسار التناظري وزمن استقرار الكسب العالي من 0.1 إلى 2µs. هذه قيم اختبار افتراضية؛ لم يتم ربطها بعد بمفتاح أو مرشح مختار أو نموذج مصنع. لا تُعامل كمواصفات للـCD4066B.

### تحذير حول CD4066B

تعرض صفحة TI مقاومة تشغيل نموذجية 125Ω عند تغذية 15V. هذه القيمة وحدها لا تكفي لتأهيله لمسار استقبال منخفض الإشارة عند 3.3V، ولا يجوز نقلها إلى ظروف أخرى أو اعتماد المفتاح دون حساب مقاومة التشغيل عند جهد الإشارة، والتسريب، والشحنة المحقونة، والتداخل، وزمن الاستقرار. لذلك لم يُثبّت CD4066B في هذا النموذج كمكون معتمد.

## توقيت ADC في التصميم الحالي

يعتمد هذا النموذج على ADC1/ADC2 الداخليين في STM32G474، لا على ADS7883 الخارجي الذي ظهر في ملفات المرشحات القديمة.

المراجع الرسمية لـST تذكر:
- تشغيل ADC حتى 60MHz، وحتى 52MHz في حالة استخدام عدة ADCs في single-ended mode.
- زمن أخذ العينات قابل للبرمجة من 2.5 إلى 640.5 دورة ADC.
- لقياس 12-bit، زمن SAR هو 12.5 دورة؛ ومع 12.5 دورة أخذ عينات يصبح الإجمالي 25 دورة.
- على 52MHz: أخذ العينات 0.24038µs، والتحويل 0.24038µs، والمجموع 0.48077µs لكل زوج متزامن.
- وضع regular simultaneous يتيح تزامن ADC1 master وADC2 slave؛ ويظل ADC3 مستقلاً. يمكن استخدام HRTIM لتوليد أحداث ADC trigger.

اختيرت 12.5 دورة لمرحلة أخذ العينات كنقطة نموذج محافظة مقارنة بالحد الأدنى 2.5 دورة، لكن صلاحيتها النهائية تعتمد على مقاومة مصدر AFE، وسرعة المضخم، وسعة دخل ADC، وVREF+/VDDA، وتخطيط اللوحة. لا يبرهن هذا الحساب وحده على دقة 12-bit.

التسلسل المستهدف مبدئياً:
- ADC1 وADC2: زوج RX متزامن عند trigger واحد.
- ADC3: قياس TX منفصل ومجدول بعيداً عن نافذة RX في النسخة الأولى، إلى أن يُراجع أثر تشغيل ADCs المتزامن على الدقة.
- DMA: لا تُقبل البيانات حتى اكتمال التحويلين؛ تفاصيل إعداد CDR/MDMA وDMA الفعلية ما زالت تحتاج Firmware طرفي واختباراً.

## نتائج المسح الحالية

المسح ينتج 720 حالة عبر:
- 3 مقاومات تفريغ مكافئة.
- 3 عتبات تيار متبقٍ.
- 5 افتراضات لاستعادة المضخم.
- 4 افتراضات لاستقرار المسار.
- 4 افتراضات لاستقرار الكسب العالي.

عند هذه الافتراضات، النطاقات الحسابية المتوقع إعادة إنتاجها في CI:

- انتهاء Flyback وفق التيار المتبقي: 7.86–70.54µs.
- اكتمال أول زوج ADC1/ADC2: 8.64–85.02µs من بداية نموذج التفريغ.
- اكتمال أربع نوافذ تحليل متتالية: 10.09–86.46µs.
- اكتمال خمس نوافذ مع نافذة تأكيد المستخدم: 10.57–86.95µs.

هذه الحدود ناتجة من جمع مراحل النموذج؛ لا تتضمن معالجة DSP أو زمن نقل الهاتف أو وقت انتظار المستخدم، ولا تُعتمد كـ firmware delay. كما تفترض أن النوافذ متتالية بأقصر فترة تحويل ممكنة، وهو ترتيب اختبار لا قرار نهائي بمواضع نوافذ PI.

## ما يجب إغلاقه قبل تحويل النموذج إلى توقيت فعلي

1. اختيار بنية Clamp/TVS الحقيقية واستخراج منحنى تيار-جهد وزمن ذيل flyback من نموذج المصنع، ثم استبدال (R_{eq}) المكافئة.
2. تحديد مسار حماية AFE بعد TX: مقسم/محدد، switch، مرشح، ومرحلة تضخيم؛ ثم إنشاء نموذج SPICE متصل بخرج TX.
3. تحديد شروط readiness قابلة للقياس: تيار متبقٍ، جهد خرج AFE، مقدار تغير خط الأساس، ضوضاء نافذة قصيرة، ومجال common-mode.
4. إدخال الاستعادة بعد التشبع من داتا شيت المكون المختار، أو قياسها على منصة محدودة الطاقة. لا تُعامل typical كـ maximum.
5. حساب (R_{source}) و(C_{ADC}) واختيار SMP لكل قناة، ثم التحقق من settling عند نصف LSB أو معيار أدق مع تحفيز أسوأ خطوة.
6. تثبيت HRTIM ADC trigger وADC1/2 dual regular simultaneous وDMA CDR وموعد ADC3، ثم اختبار تداخل القنوات والـoverrun.
7. إضافة timeout منفصل لكل حالة: flyback، AFE recovery، high-gain settling، وADC DMA؛ وأي timeout يبقى fail-closed.
8. إجراء fault-injection وقياس oscilloscope قبل السماح بتشغيل TX في firmware الإنتاجي.

## ملفات التشغيل

- `rx_recovery_budget.py`: محرك المعادلات وتوليد CSV.
- `test_rx_recovery_budget.py`: اختبارات المعادلات وعدد الحالات وترتيب النوافذ.
- `.github/workflows/islam2-rx-recovery-model.yml`: تشغيل الاختبارات والمسح على GitHub Actions.

## المراجع الرسمية

- TI OPA365 datasheet: https://www.ti.com/lit/ds/symlink/opa365.pdf
- TI CD4066B product page and datasheet: https://www.ti.com/product/CD4066B
- ST STM32G474RE datasheet: https://www.st.com/resource/en/datasheet/stm32g474re.pdf
- ST RM0440: https://www.st.com/resource/en/reference_manual/dm00355726.pdf
- ST AN5346 — STM32G4 ADC use tips: https://www.st.com/content/st_com/en/technical-documents/an5346-stm32g4-adc-use-tips-and-recommendations-stmicroelectronics.html

**الحالة الهندسية:** لا مكونات معتمدة، لا شراء، لا KiCad schematic/PCB، والمخزون الفعلي لا يزال صفراً. حماية TX في firmware الإنتاجي لا تزال مقفلة.


## CI result — 2026-12-13

GitHub Actions [run 49113399730](https://github.com/Khaledserdani/IslamDetector/actions/runs/49113399730) completed successfully:
- All 7 unit tests passed.
- All 720 conditional cases were generated and validated.
- Flyback decay range: 7.864–70.541µs.
- First ADC1/ADC2 pair complete: 8.645–85.022µs.
- Four analysis windows complete: 10.087–86.464µs.
- Five windows including user confirmation: 10.568–86.945µs.
- ADC pair period at the assumed 52MHz and 12.5+12.5 cycles: 0.480769µs.

Run source commit: `41679e90a93546ad056f274b48741fb706c69ddf`.

These numbers are reproducible model outputs, not measured or qualified device timing. The report keeps the analog recovery and flyback equivalent-resistance assumptions explicit.


## Switch charge-injection extension

A second independent model, `switch_charge_injection_budget.py`, screens the reset transient created when an analog switch changes state:
[
\Delta V=\frac{|Q_{inj}|}{C_{node}},\qquad
\tau=R_{source}C_{node},\qquad
t_{settle}=\tau\ln\left(\frac{\Delta V}{V_{halfLSB}}\right)
]
when the initial step exceeds half an LSB. Otherwise the calculated wait is zero.

The sweep uses vendor-typical anchors of 1pC / 36pF for TS5A3166-Q1 and 1.5pC / 17pF for TMUX1101; node resistance (100Ω–100kΩ), external node capacitance (100pF–10nF), and 1×/2×/5× charge stress are assumptions. At 3.3V, half an LSB for 12 bits is 0.4028mV.

This independent 72-case screen produces initial voltage steps of about 0.100–64.103mV and calculated settling times of 0–620.909µs. The long end occurs for a high-resistance, high-capacitance node; it is a warning about that assumed RC combination, not a prediction for the final board.

**Important:** this extension shows that the earlier 0.1–2µs RX-path-settling sensitivity values are only a provisional placeholder. Once the real switch location, output impedance, filter capacitance and amplifier drive are chosen, replace them with a single integrated analog model. Do not add the two model outputs blindly, because node capacitance/resistance may already be represented in the chosen path-settling term.

The model remains based on typical charge-injection values (not maximum limits), and its RC equation ignores switch signal-dependent charge injection, off-state feedthrough, amplifier loop stability, nonlinear clamp recovery and the ADC sampling capacitor's switched loading.


## Combined RX timing and switch-injection CI — run 49114007289

GitHub Actions [run 49114007289](https://github.com/Khaledserdani/IslamDetector/actions/runs/49114007289) succeeded:
- 14 Python unit tests passed.
- 720 conditional flyback / AFE / ADC timing cases passed.
- 72 switch charge-injection / RC settling cases passed.
- First RX pair timing envelope remained 8.645–85.022µs under the provisional AFE assumptions.
- The separate switch-injection model produced 0–620.909µs to half-LSB across its assumed R/C/charge-stress combinations.

The second range must not simply be added to the first: the eventual AFE topology determines whether any node resistance/capacitance is already represented in the original settling term. It is a warning that the provisional 0.1–2µs RX-path-settling scenario cannot be finalized before the switch location, source impedance and node capacitance are known.

Tested source commit: `4a94fdff277434a3f44c9a504dbe13112572e8b7`. A later hardware-screening documentation-only update does not change the tested model code.


## ADC source-impedance limit and new CI screen

ST DS12288 Rev 6 Table 67 identifies ADCx_IN1–ADCx_IN5 as fast channels. The current receive choices PA0/ADC1_IN1 and PA1/ADC2_IN2 are therefore both fast channels.

At 12-bit resolution, the 12.5-cycle fast-channel row gives (R_{AIN,max}=680\,\Omega) at the datasheet's 60MHz reference. At the model's 52MHz ADC clock, this sample phase is 0.240385µs (longer than the table's 0.208333µs). The 60MHz table value is used as a conservative first comparison. It is not a full external amplifier settling qualification.

A new model `adc_source_impedance_budget.py` screens 112 combinations across sampling-time choices, switch maximum RON and added series resistance. At 12.5 cycles:
- Published fast-channel (R_{AIN,max}): 680Ω.
- TS5A3166-Q1 max RON budget subtraction: 1.5Ω; remaining 678.5Ω for amplifier output impedance + series resistor + layout.
- TMUX1101 max RON budget subtraction: 9.8Ω; remaining 670.2Ω for the remaining source network.

Those remaining values are not target resistor values. The full source network must include the amplifier's effective output impedance, series resistance, switch RON, and interconnect, and must still charge the 5pF ADC sampling capacitor within the required accuracy. ST AN5346 explicitly requires knowing source impedance and buffer speed when choosing sample time.

The high source resistances in the separate switch charge-injection screen describe a possible high-impedance switch node **before a buffer**; they are not permitted directly at the ADC under the 12.5-cycle scenario. The final integrated AFE should isolate the high-Z charge-injection-sensitive node from the low-Z ADC driver.

Official evidence:
- DS12288 Rev 6 Table 67 identifies fast channels as ADCx_IN1–ADCx_IN5 and gives 12-bit fast-channel (R_{AIN,max}=680\,\Omega) at 12.5 cycles: https://www.st.com/resource/en/datasheet/stm32g474re.pdf
- ST AN5346 explains that higher source impedance requires longer sample time and that OPAMP slew/bandwidth affects sample acquisition: https://www.st.com/resource/en/application_note/an5346-generalpurpose-dma-gpdma-on-stm32-microcontrollers-stmicroelectronics.pdf

This source-impedance screen is a limit check, not an analog circuit simulation. It does not replace transient ADC acquisition analysis with the selected OPAMP, switch, external series resistor and PCB capacitance.


## ADC source-impedance audit — CI run 49114538942

The latest workflow added an independent 112-case screen against ST DS12288 Rev 6 Table 67:
- PA0/ADC1_IN1 and PA1/ADC2_IN2 are fast channels (ST defines ADCx_IN1–IN5 as fast).
- At 12-bit / 12.5 sample cycles, the published maximum external input resistance is 680Ω at the table's 60MHz reference.
- At the configured model clock of 52MHz, the sampling phase is 0.240385µs.
- Remaining budget after switch RON maximum: 678.5Ω for TS5A3166-Q1, 670.2Ω for TMUX1101, before amplifier output impedance, series resistor and layout.

CI [run 49114538942](https://github.com/Khaledserdani/IslamDetector/actions/runs/49114538942) passed:
- 21/21 unit tests.
- 720 flyback/AFE/ADC timing cases.
- 72 switch charge-injection/RC cases.
- 112 ADC fast-channel source-impedance cases.

The 680Ω constraint is a first-order source-impedance screen, not full transient settling proof. The actual amplifier, filter, protection network, and PCB must be included in the final acquisition analysis. High-impedance switch-node cases remain upstream of an ADC buffer, not direct ADC drive.


## Integrated TX-to-RX front-end model (new)

The new runner `run_integrated_rx_frontend_spice.py` extends the actual repository deck `hardware/spice/ISLAM2_TX_CLAMP_1MM_FIRST_ORDER_TEMPLATE.cir` with a single-coil receive path:

`TX coil differential` → `10kΩ series current limiter` → `1.65V ± 0.35V diode-pair clamp surrogate` → `receive isolation switch` → `AFE input capacitance + bias` → `first-order AFE bandwidth surrogate` → `two unity-gain buffer paths` → `ADC1/ADC2 sample switches + 5pF hold capacitors`.

The RX path is deliberately connected across the same coil used by TX (Mono-PI), not an invented second receive coil. ADC1 and ADC2 are sampled from a common buffered AFE node using equal trigger times and a 12.5-cycle sample pulse at 52MHz.

### Sensitivity dimensions

The runner executes 144 ngspice scenarios and records seven simultaneous ADC1/ADC2 sample pairs per scenario (1008 pairs total):
- Two switch candidates, with their screened max RON, typical ON/OFF capacitance and typical charge-injection values.
- Three external AFE-node capacitances: 100pF, 1nF and 10nF.
- Four switch-enable holdoffs after TX gate-off: 0, 2, 5 and 10µs.
- Three charge-injection stress multipliers: 1×, 2× and 5×.
- Both charge-injection polarities.

For each sample delay (0.5, 1, 2, 5, 10, 20, 50, 100, 200 and 500µs after switch enable), the script records ADC1/ADC2 held voltages, absolute baseline error from 1.65V, channel mismatch, protected-node voltage, clamp current, and TX peak current. A sample is marked baseline-ready only when both channels are within half an ideal 12-bit LSB (0.402832mV at 3.3V).

### Model elements and limitations

This is the first connection of the TX deck to RX protection, switch and ADC sampling; it is **not** a final circuit:
- The original TX switch and TVS stack remain generic ideal/behavioral placeholders.
- The 10kΩ receive series resistor and symmetric ±0.35V clamp with 1Ω dynamic resistance are design assumptions for screening; neither is approved.
- The switch uses a behavioral Ron/Roff model; ON/OFF capacitances are explicit lumped capacitors; charge injection is represented as a 20ns current pulse using typical datasheet anchors and 1×/2×/5× stress.
- The AFE is a passive first-order RC bandwidth surrogate followed by ideal unity-gain buffers; no OPA365 or other op-amp macromodel, overload recovery, input bias-current, slew-rate, noise, offset, output-current or stability behavior is represented.
- ADC1/ADC2 are behavioral sample switches and 5pF hold capacitors; this does not model the STM32G474 ADC internal switch exactly, the digital dual-ADC CDR/DMA implementation, reference noise, quantization, INL/DNL or silicon behavior.
- The model measures a zero-target baseline recovery event; it does not prove metal-target sensitivity, depth performance, soil response or detection range.
- The TX pulse remains a 77.8µs analytical template point, not a production pulse profile or a safety limiter.

### Safety interpretation

The 10kΩ and clamp assumptions limit current into the RX clamp in this behavioral deck; the simulated current/voltage are not evidence that a physical clamp or resistor can survive the energy or repetitive pulse rate. Clamp thermal dissipation, pulse ratings, voltage sharing, parasitics, fault states, AFE pin injection-current limits, startup and unpowered behavior remain open. Production TX must stay locked.

The 144-case run is valuable because it tests the *connected signal path* and checks whether the sampled baseline returns inside the half-LSB envelope under declared assumptions. It must not be merged numerically with the earlier separate 720-case or 72-case envelopes: those models contain overlapping source/capacitance effects and adding their worst cases could double-count them.

CI runs the integrated SPICE sweep after the analytical RX unit and source-impedance checks. Its results should be recorded here only after the exact commit succeeds.


### Extended recovery observation window

The first integrated run was a diagnostic screen over 0.5–50µs and returned 0/144 scenarios within half an LSB. That result was not classified as an AFE pass. To resolve the tail, the runner now samples out to 500µs and keeps the isolation switch enabled for the full measurement window. The transient stop time is extended to 650µs while retaining a 10ns maximum time step so the 20ns charge-injection pulse is still resolved.

The extended run reports, for each sample delay, the best and worst absolute ADC baseline error across all 144 scenarios and the count of scenarios within half an LSB. The first stable sample delay is recorded per scenario where one exists. This wider range is for characterizing the modelled RC tail, not a real device delay recommendation.


## Integrated TX-to-RX results — corrected clamp model and tail probes (CI run 49118454045)

The integrated runner now includes per-sample diagnostics for TX coil current, coil differential voltage, protected RX node, AFE switch node and AFE filter/buffer input. The RX clamp diode model's reverse saturation current was also corrected from an unrealistic 1mA to a 1pA behavioral assumption. This change did **not** materially improve the settling result, so the earlier long tail was not caused by that diode-leakage setting.

GitHub Actions [run 49118454045](https://github.com/Khaledserdani/IslamDetector/actions/runs/49118454045) on tested PR head `3160af40637d5a5a7309031d593ec4e13d961df5` passed:
- 28/28 Python unit tests.
- 720 standalone flyback/AFE/ADC sensitivity cases.
- 72 standalone switch charge-injection cases.
- 112 ADC input source-resistance cases.
- 144 integrated ngspice scenarios / 1440 single-pair sample observations.

### Key integrated model outputs

- TX template peak current: 4.8916A (idealized TX switch/clamp template only).
- RX clamp peak current: 16.026mA.
- Maximum protected-node excursion outside the nominal 1.30–2.00V clamp window: 22.187mV.
- ADC1/ADC2 mismatch: 0mV, but the model deliberately drives both ADC paths from the **same ideal buffered node**. This zero difference is therefore by construction; it is not evidence of real channel matching or silicon dual-mode performance.
- 12/144 scenarios had at least one sample within 0.5 LSB (0.402832mV), and every one of those first crossings occurred at 200µs after switch enable.
- No scenario was within 0.5 LSB at 500µs.

The worst absolute ADC baseline error across all scenarios at each post-switch sample point was:

| Delay | Worst baseline error | Scenarios within 0.5 LSB |
|---:|---:|---:|
| 0.5µs | 368.502mV | 0/144 |
| 1µs | 368.767mV | 0/144 |
| 2µs | 368.644mV | 0/144 |
| 5µs | 363.040mV | 0/144 |
| 10µs | 357.252mV | 0/144 |
| 20µs | 354.739mV | 0/144 |
| 50µs | 267.226mV | 0/144 |
| 100µs | 163.143mV | 0/144 |
| 200µs | 59.695mV | 12/144 |
| 500µs | 9.008mV | 0/144 |

At 500µs, the maximum measured absolute coil differential tail was about 60.11mV. The worst ADC baseline errors at that point by assumed external RX node capacitance were:
- 100pF: 9.008mV worst, 0/48 ready.
- 1nF: 1.775mV worst, 0/48 ready.
- 10nF: 3.051mV worst, 0/48 ready.

These outputs show the combined path does not yet provide a stable baseline in the selected diagnostic range. The 200µs crossing is a **single-point threshold crossing**, not proof that the level remains inside the threshold for the four analysis windows plus separate user-confirmation window. It may be a transient crossing rather than a stable recovery state.

### Correct interpretation and next model change

1. Do not turn 200µs into a firmware delay. It is only the first single-sample crossing in a subset of the model scenarios.
2. Extend the receive-window model to test four consecutive paired windows (and the fifth confirmation observation) at the actual planned cadence. Readiness must be sustained across the complete window, not satisfied by one sample.
3. Characterize the remaining coil tail from TX current and differential voltage at each window. The 60mV tail at 500µs indicates the TX/RX coil and clamp/de-energization behavior still dominate the early RX recovery envelope.
4. Revisit the physical clamp and damping path only after replacing the generic TX switch and TVS stack with qualified device models. Do not lower the TX current or change the clamp by assumption.
5. Keep the production TX lock in place until the actual hardware fault path, HRTIM shutdown, independent pulse cutoff and fault-injection results are implemented.

### Additional evidence limitation

The TX coil current / differential tail is reported from the generic Mono-PI deck (171.42µH, 0.3817Ω, generic TVS stack and ideal switch). The RX clamp, isolation switch, AFE bandwidth stage and buffers remain behavioural surrogates. The current run therefore validates that the test harness is connected and can reveal a long residual, but it does not validate the real clamp's dissipation, the real OPA365 recovery, real switch injection, real ADC settling, soil response or target sensitivity. No components are approved, no board exists, and inventory remains zero.


## Sustained four-window plus confirmation test (new model revision)

The sparse diagnostic grid can show a single instant when the ADC baseline crosses half an LSB, but that is not enough for the project requirement. The integrated runner now tests, at each of nine non-overlapping candidate start delays (0.5, 3, 6, 10, 20, 50, 100, 200 and 500µs), a sequence of five ADC1/ADC2 pairs:

1. Analysis window 1 at the candidate start delay.
2. Analysis windows 2–4 at the next three ADC-pair cadence points.
3. A fifth, separate confirmation observation.

The pair cadence is (25/52\text{ MHz}=0.480769\,\mu s), consisting of 12.5 sample cycles plus 12.5 SAR conversion cycles. Each individual sampling pulse remains 12.5 cycles (0.240385µs). The four-window condition passes only if **all four** automatic analysis pairs are within half an ideal 12-bit LSB of 1.65V. The five-window condition additionally requires the fifth confirmation pair to pass.

To avoid unrealistic double-loading, the first pair of each five-window group reuses the diagnostic pair at the same start time. Therefore every scenario has:
- 9 diagnostic sample pairs.
- 45 observations within nine groups of five windows.
- 36 additional physical sample pairs beyond the diagnostic grid (the first window of each group reuses its corresponding diagnostic pair).

Across 144 scenarios this is 1,296 diagnostic pairs, 6,480 window observations, and 5,184 incremental pairs beyond the diagnostic measurements. The CSV keeps diagnostic and window observations as separate records for analysis, even when they refer to the same first sample. The nine candidate start points are spaced by more than the 2.163µs five-window sequence span, so alternative candidate groups do not overlap and load the same ADC input at the same time.

This sustained-window test replaces the earlier single-crossing-only readiness interpretation. CI outputs separate counts for:
- scenarios with at least one single diagnostic sample within half LSB;
- candidate start points where all four analysis windows pass;
- candidate start points where all four analysis windows **and** the fifth confirmation pass.

No stable-window count is assumed in advance. Zero passes are a legitimate diagnostic result and must not be converted into a fixed delay or bypassed. The ADC1/ADC2 signal is still the same ideal buffered source in both channels; the model is checking cadence and baseline persistence, not two-channel matching.

The updated script and tests have been committed, but this section's run-specific readiness counts should only be added after the exact current head completes CI.


## Sustained-window CI result — run 49120886924

GitHub Actions [run 49120886924](https://github.com/Khaledserdani/IslamDetector/actions/runs/49120886924) passed on tested code head `3c2ec844f92e7e5db5c27a6322da9b837cca3aa0`:
- 28/28 Python unit tests.
- 720 standalone flyback/AFE/ADC timing cases.
- 72 standalone switch charge-injection cases.
- 112 STM32G474 fast-channel source-impedance cases.
- 144 integrated ngspice scenarios with 1,296 diagnostic sample pairs and 6,480 observations in five-window groups (5,184 incremental pairs beyond the reused diagnostic first pairs).

### Sustained readiness result

- Half-LSB threshold: 0.402832mV (3.3V, 12-bit ideal ADC, half LSB).
- Single-sample ready scenarios: 12/144.
- Four consecutive analysis-window ready start points: **0/1,296**.
- Five consecutive windows including confirmation ready start points: **0/1,296**.
- ADC pair cadence: 0.480769µs (25 cycles at the assumed 52MHz).
- TX model peak: 4.8916A, from the existing idealized TX switch/clamp reference template only.
- RX clamp peak current: 16.026mA in the generic behavioral clamp model.

The nine candidate start times were 0.5, 3, 6, 10, 20, 50, 100, 200 and 500µs, deliberately separated by more than the duration of a five-pair sequence so alternative candidate groups did not overlap. The diagnostic grid had 12/144 scenarios with one sample within half-LSB, but none of the 1,296 candidate groups maintained all four analysis samples within the threshold; none also met the fifth confirmation sample.

Thus the earlier isolated crossing at 200µs is **not** a usable RX-ready condition. The correct current decision is that RX recovery is not closed and no fixed recovery delay is approved. The next engineering improvement must address the underlying residual and baseline shift (coil damping/ring-down, protected input path, AFE reset/bias recovery and real amplifier behavior), then rerun the sustained four/five-window test.

### Interpretation boundaries

- The ADC1 and ADC2 paths share one ideal buffer source in this model, so 0mV channel mismatch is by construction and is not proof of actual dual ADC performance.
- The clamp, switch and AFE are behavioural surrogates, not vendor macromodels. The TX model keeps its generic ideal switch and TVS elements.
- The sweep covers only the stated nine start points and does not prove no later stable interval exists. A later start must still pass four and five consecutive windows before any firmware timing choice can be made.
- No physical hardware is in inventory; no bench measurement, STM32 dual-mode/DMA test, schematic/PCB/BOM or field detection test has been completed.
- Production TX remains locked. PR #45 remains draft and unmerged.


## Corrected four/five-window acceptance definition — 2026-12-17

**Important correction:** earlier integrated screens counted a window as ready only when its absolute ADC value returned to 1.65V within half an ideal LSB. That tests baseline restoration, not signal stability, and can incorrectly reject a valid non-zero target response. Those historical counts remain recorded above but are not the revised acceptance definition.

The revised evaluator keeps two measures separate:

1. **Baseline offset:** absolute distance from the 1.65V bias. Diagnostic only; a real target response may remain non-zero.
2. **Window stability:** each of the four automatic ADC1/ADC2 pairs must remain within 0.402832mV of the first pair. The fifth confirmation pair must meet the same drift condition.

A group is additionally rejected if any sampled channel falls outside the provisional 0.10–3.20V output-headroom band. This 100mV margin is a model assumption, not a TI or ST datasheet limit, and must be reviewed against the eventual amplifier, ADC range and measured board.

The first sample is the group reference. The model does not assume a target response must decay to the bias. ADC1/ADC2 still share one ideal buffered source, so channel matching and noise are not qualified. Regression tests cover a stable non-zero 2.1V/2.2V response, fifth-window-only drift, and near-rail rejection.

Earlier zero-ready results under the absolute 1.65V metric remain historical baseline-restoration observations; they do not determine the new drift criterion. No fixed firmware delay is approved until the revised model, vendor AFE model, physical waveforms and ADC acquisition tests are reconciled.
