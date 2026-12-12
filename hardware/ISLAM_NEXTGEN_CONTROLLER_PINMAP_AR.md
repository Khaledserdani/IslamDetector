# خريطة منافذ وحدة التحكم — ISLAM NEXTGEN / NUCLEO-G474RE

التاريخ: 2026-11-14
الفرع: hardware/islam-nextgen-final-platform
الحالة: توزيع أولي للمنافذ من داتا شيت ST ودليل اللوحة؛ لا توصيل للقدرة قبل مخطط الحماية النهائي.

## 1. وحدة التحكم المرجعية

اللوحة المحددة: NUCLEO-G474RE، المتحكم STM32G474RE.
- HRTIM1 لتوليد توقيت TX بدقة عتادية.
- ADC1+ADC2 في regular simultaneous mode.
- DMA لنقل العينات.
- ST-LINK مدمج للبرمجة والتصحيح.
- وحدة Wi-Fi منفصلة على UART؛ لا نحمّل اتصال الهاتف توقيت النبضة.

المراجع:
- ST NUCLEO-G474RE: https://www.st.com/en/evaluation-tools/nucleo-g474re
- ST UM2505: https://www.st.com/resource/en/user_manual/dm00556337.pdf
- STM32G474 datasheet: https://www.st.com/resource/en/datasheet/stm32g474mb.pdf
- STM32G4 RM0440: https://www.st.com/resource/en/reference_manual/dm00355726.pdf

## 2. المنافذ المحجوزة

| الوظيفة | منفذ MCU | قناة/وظيفة بديلة | موصل اللوحة | الحالة |
|---|---|---|---|---|
| قياس إشارة الملف بعد AFE | PA0 | ADC1_IN1 | CN8-1 / Arduino A0 | مرشح أول |
| قياس مرجع/قناة مراقبة متزامنة | PA1 | ADC2_IN2 | CN8-2 / Arduino A1 | مرشح أول |
| خرج توقيت TX الأساسي | PA8 | HRTIM1_CHA1 (AF13) | CN9 pin 8 (D7) | مرشح أول |
| خرج تشغيل مفتاح مرجع bucking SWb | PA9 | HRTIM1_CHA2 (AF13) | Arduino D8 / CN5 pin 1 | تشغيل SWb متزامن مع TX-off |
| إيقاف عتادي سريع | PA12 | HRTIM1_FLT1 | Morpho CN10 pin 11 | مرشح أول |
| UART إلى وحدة Wi-Fi | PB10 | USART3_TX (AF7) | Morpho CN9 pin 7 | مرشح أول |
| UART من وحدة Wi-Fi | PB11 | USART3_RX (AF7) | Morpho CN10 pin 17 | مرشح أول |
| BOOT0 لتحديث STM32 عبر ESP32 | PB8 | BOOT0 | CN7 pin 7 / CN5 D15 | محجوز؛ لا يستخدم I²C1 |
| DAC1_CH2 للتحكم التفاضلي في AD8336 | PA5 | DAC1_OUT2 | CN5 pin 6 / Arduino D13 | مرشح أول |
| COMP2 لمراقبة recovery envelope | PA7 | COMP2_INP | CN5 pin 4 / Arduino D11 | مرشح أول |
| SPI1 | PA5/PA6/PA7 | SPI1 SCK/MISO/MOSI | — | غير متاح؛ الأرجل محجوزة للـDAC/COMP |


## 3. نقاط تدقيق

- PA0 وPA1 مدخلان سريعان من مجموعة ADCx_IN1..IN5، ويمكن ضبط ADC1 على IN1 وADC2 على IN2 مع أخذ عينتين متزامنتين. لا تستخدم PA4 كبديل سريع؛ PA4 هو ADC2_IN17 ويقع ضمن slow channels.
- PA8/PA9 يدعمان HRTIM1_CHA1/CHA2 وفق جدول alternate functions. نستخدم HRTIM كمصدر توقيت لا software GPIO toggling.
- PA12 يحمل HRTIM1_FLT1، ويجب أن يُستخدم كمسار حماية عتادي إذا ثبتت ملاءمة التوصيل؛ يمكن أن يأتي fault من comparator أو دائرة overcurrent مستقلة.
- PB10/PB11 يدعمان USART3، وهما منفصلان عن PA8/PA9 المخصصين للتوقيت.
- PB8 محجوز كخيار BOOT0 ولا يستخدم لـI²C في هذا التصميم؛ يمكن دراسة PB9 لوظيفة مستقلة بعد مراجعة التوصيلات.
- SPI يبقى احتياطياً، وليس مطلوباً في baseline إذا استخدمنا ADC الداخلي.

## 4. قيود لا تزال قبل المخطط النهائي

1. مراجعة كامل pinout والـsolder bridges للوحة MB1367 revision التي ستُشترى.
2. التأكد من أن موصلات Nucleo تأتي مركبة/ملحومة مسبقاً أو تحديد shield مصنعياً يركب دون لحام يدوي.
3. حساب مستويات منطق Gate Driver وWi-Fi UART والتغذية المشتركة.
4. اختيار مدخل fault الفعلي ومصدره (comparator/overcurrent) وتأكيد أن الاستجابة hardware fault تمنع نبضة TX في الزمن المطلوب.
5. اختيار القنوات الإضافية لمراقبة تيار TX وجهد البطارية وحرارة MOSFET بعد تثبيت دارة القياس.
6. منع أي اتصال مباشر بين منافذ MCU والملف أو drain MOSFET أو عقدة الجهد النبضي.

## 5. قرار أولي

هذه الخريطة تجعل وحدة التحكم قابلة للتوصيل إلى لوحة AFE/TX مصنعة مسبقاً عبر shield أو ضفيرة مقفلة، وتترك Wi-Fi منفصلاً. لا تُعد pinout نهائياً للـPCB قبل مراجعة ملفات التصنيع والسكيما الخاصة بإصدار NUCLEO-G474RE الذي سيُستخدم.


## 6. منافذ AFE بعد اعتماد time-domain bucking

بعد تحديث قرار الاستقبال، تضاف المنافذ التالية:
| الوظيفة | منفذ MCU | موصل اللوحة | الملاحظة |
|---|---|---|---|
| DAC1_CH1 للتحكم التفاضلي في AD8336 | PA4 / DAC1_OUT1 | Arduino A2 / CN8 pin 3 | عبر attenuator/RC إلى GPOS/GNEG |
| SPI clock للمقاومة الرقمية | PB13 / SPI2_SCK | CN10 pin 29 | MCP41HV51 |
| SPI data إلى المقاومة الرقمية | PB15 / SPI2_MOSI | CN10 pin 25 | MCP41HV51؛ لا يحتاج MISO |
| CS للمقاومة الرقمية | PB6 / GPIO | CN5 pin 3 / D10 | Chip select |
| ADC1 إشارة الفرق | PA0 / ADC1_IN1 | A0 / CN8 pin 1 | القناة الأساسية |
| ADC2 مراقبة bucking | PA1 / ADC2_IN2 | A1 / CN8 pin 2 | متزامنة مع ADC1 |

**تدقيق موصلات:** وفق جدول UM2505:
- PA12 على CN10 pin 11.
- PB10 على CN9 pin 7.
- PB11 على CN10 pin 17.
- PA8 على CN9 pin 8.
- PA9 على CN5 pin 1.
- PA5/PA6/PA7 على CN5 pins 6/5/4.
- PB6 على CN5 pin 3.
- PA4 على A2 / CN8 pin 3.

المصدر الرسمي:
https://www.st.com/resource/en/user_manual/dm00556337.pdf


## 7. التوزيع النهائي الأولي لمقارنات الحماية وواجهة AFE

بعد تدقيق مصفوفة الربط الداخلية في RM0440، يمكن استخدام المقارنات وDACs الداخلية دون استهلاك أرجل إضافية:
- **COMP1**: مدخل موجب PB1 يستقبل خرج مضخم قياس الشنت INA293A1 (مرشح gain20)، ومدخل سالب DAC3_CH1 الداخلي كعتبة تيار. لا يوصل طرف الشنت مباشرةً إلى COMP1 في مسار التصميم الجديد. خرج COMP1 يربط داخلياً بمدخل HRTIM Fault4. يمكن مراقبة PB1 عبر ADC3_IN1 في تحويل منفصل بعد إثبات عدم تأثير sample loading.
- **COMP2**: مدخل موجب PA7 لقياس envelope في مسار الاستقبال منخفض الكسب، ومدخل سالب DAC3_CH2 الداخلي كعتبة recovery. خرجه يربط بحدث HRTIM خارجي داخلياً.
- **DAC1_CH1 على PA4/A2**: ضبط سعة مرجع bucking.
- **DAC3_CH1 وDAC3_CH2**: عتبتا COMP1/COMP2 داخلياً، ولا تحتاجان أرجل GPIO.
- **SPI2** للمقاومة الرقمية MCP41HV51: PB13=SCK على CN10 pin 29، PB15=MOSI على CN10 pin 25، وPB6=CS على D10/CN5 pin3. لا يحتاج MCP41HV51 خط MISO.
- **PA12 / CN10 pin11**: مدخل زر إيقاف/Interlock خارجي مستقل، إضافة إلى مسار المقارن الداخلي.

هذا يترك PA3 حراً ولا يتعارض مع LPUART1/VCP المدمج على اللوحة. ويترك PA5/PA6/PA7 خارج SPI1؛ PA7 مستخدم الآن كمدخل COMP2 فقط.

المراجع:
- RM0440 Table 72: DAC outputs to COMP1/2; DAC3 internal.
- RM0440 Table 73: COMP1/2 pin inputs and DAC3 thresholds.
- RM0440 §11.3.9: comparator outputs can connect internally to HRTIM external events and fault inputs.
- UM2505 Table 16/17: PB1, PA7, PB13, PB15, PB6, PA12 connector mapping.
https://www.st.com/resource/en/reference_manual/dm00355726.pdf
https://www.st.com/resource/en/user_manual/dm00556337.pdf


## 8. BOOT0 وتحديث الهاتف

- PB8 / BOOT0 على CN7 pin 7 / CN5 D15 محجوز للتحكم في دخول ROM bootloader.
- NRST على CN6 pin 14 يتحكم به ESP32-S3 عبر ترانزستور open-drain.
- PB8 لا يستخدم كـI2C1_SCL في هذه النسخة؛ لا نشارك وظيفة Boot0 مع ناقل حساس.
- USART3 PB10/PB11 هو رابط التطبيق وجسر ROM bootloader.
- إذا استخدمنا jump-to-system-memory من التطبيق، تبقى دائرة PB8/NRST كمسار recovery احتياطي لتحديث أولي أو استرداد فشل.



## 9. تصحيح إلزامي لخريطة الموصلات بعد مراجعة UM2505 Rev.7

المراجعة الدقيقة لجدول موصلات NUCLEO-G474RE كشفت أخطاء ترقيم في النسخة السابقة. هذه هي الأرقام الصحيحة المعتمدة الآن:

| الإشارة | الموصل الصحيح |
|---|---|
| PA8 / HRTIM1_CHA1 / D7 | CN9 pin 8 |
| PA9 / HRTIM1_CHA2 / D8 | CN5 pin 1 |
| PA12 / HRTIM1_FLT1 (إن اختير) | CN10 pin 11 |
| PB10 / USART3_TX | CN9 pin 7 (D6) |
| PB11 / USART3_RX | CN10 pin 17 |
| PB8 / BOOT0 | CN7 pin 7، وله أيضاً موضع D15 على CN5 pin 10 |
| NRST | CN6 pin 14 |
| PB13 / SPI2_SCK | CN10 pin 29 |
| PB15 / SPI2_MOSI | CN10 pin 25 |
| PB6 / CS | CN5 pin 3 |
| PA4 / DAC1_OUT1 | CN8 A2 pin 3 |
| PA0 / ADC1 | CN8 A0 pin 1 |
| PA1 / ADC2 | CN8 A1 pin 2 |
| PB1 / COMP1 input | CN10 pin 23 |

**تصحيح وظيفة BOOT0:** دليل UM2505 Rev.7 يوضح أن BOOT0 غير موصول بوضع افتراضي إلى دائرة اختيار boot، وتُدار الوظيفة افتراضياً عبر option bytes. لا يكفي توصيل سلك إلى PB8 والقول إن ROM bootloader سيعمل. يجب أولاً ضبط option bytes بحيث يستخدم boot من PB8، والتحقق من jumper JP7 ومسار اللوحة. إذا تعذر ذلك، نستخدم jump-to-system-memory من التطبيق كمسار تحديث أساسي، مع ST-LINK recovery عند الفشل.

المصدر الرسمي: https://www.st.com/resource/en/user_manual/dm00556337-stm32g4-nucleo64-boards-mb1367-stmicroelectronics.pdf (UM2505 Rev.7، الصفحات 33–35).


## 10. تخصيص DAC1 لقناة تحكم VGA

بعد إضافة AD8336:
- PA4 / DAC1_OUT1 / Arduino A2 / CN8 pin3 = DAC control 1.
- PA5 / DAC1_OUT2 / Arduino D13 / CN5 pin6 = DAC control 2.
- يذهب الخرجان عبر resistor attenuators وRC إلى GPOS/GNEG ضمن0–0.6V وفق common-mode في داتا شيت AD8336.
- PA7 يبقى COMP2 envelope recovery.
- SPI2 PB13/PB15 وCS PB6 يبقى للمقاومة الرقمية MCP41HV51 الخاصة بـRvar.
- لذلك لا نستخدم SPI1 على PA5/PA6/PA7.

يجب التحقق من alternate function الخاص بـDAC1_OUT2 على نسخة STM32G474RE LQFP64 قبل PCB النهائي.


## 11. قنوات ADC إضافية للفحص الذاتي ومراقبة القدرة

بعد مراجعة Table 12 من STM32G474 datasheet وTable 15/موصلات Morpho في UM2505، يمكن تخصيص قنوات مراقبة لا تتعارض مع PA0/PA1 أو DAC/COMP/SPI:

| الوظيفة | رجل MCU | قناة ADC | موصل Nucleo | ملاحظة |
|---|---|---|---|---|
| تيار TX من shunt amplifier | PB1 | ADC3_IN1 | CN10 pin 23 | نفس الرجل COMP1_INP؛ قراءة مراقبة منفصلة، والحماية عبر COMP1 العتادي |
| جهد Drain/VDS عبر divider | PB0 | ADC1_IN15 | CN6 pin 34 أو CN8 A3 | لا اتصال مباشر بالـDrain |
| جهد البطارية | PC0 | ADC12_IN6 | CN7 pin 38 / CN8 A5 | SB36 يختار PC0 افتراضياً |
| +12V_AFE | PC1 | ADC12_IN7 | CN7 pin 36 / CN8 A4 | SB35 يختار PC1 افتراضياً؛ PB9 غير مستخدم |
| −12V_AFE بعد level-shift | PC2 | ADC12_IN8 | CN7 pin 35 | يجب تحويله إلى 0–3.3V |
| حرارة MOSFET/لوحة القدرة | PC3 | ADC12_IN9 | CN7 pin 37 | NTC divider |
| حرارة رأس البحث | PC4 | ADC2_IN5 | CN9 pin 2 / CN10 pin 33 | NTC داخل الرأس إذا أمكن |

### شروط التوصيل
- جميع قنوات المراقبة تمر عبر مقسمات/مضخمات مناسبة ومقاومات حماية؛ لا يوصل VDS أو rail سالب مباشرة إلى ADC.
- PB1 يستخدم لمقارنة COMP1 وللقراءة الرقمية من ADC1_IN12؛ يجب ألا يحمّل مسار الشنت أو يبطئ استجابة comparator.
- PC0/PC1 مرتبطان بجسور SB36/SB35 على لوحة Nucleo؛ تبقى إعدادات المصنع الافتراضية PC0 وPC1، ويجب التحقق منها قبل الاستخدام.
- هذه القنوات مخصصة للمراقبة البطيئة/الحرارية والقدرة؛ لا تزاحم زوج ADC1/ADC2 السريع PA0/PA1 الخاص بإشارة PI.
- PC4 يشارك موضع CN9 pin2 مع اختيار PA2/PC4؛ نستخدم PC4 كما في جدول الموصلات، ونتجنب USART1 على هذا الطرف.

المراجع:
- STM32G474 datasheet DS12288 Table 12: https://www.st.com/resource/en/datasheet/stm32g474re.pdf
- UM2505 Rev.7 Tables 14–17: https://www.st.com/resource/en/user_manual/dm00556337-stm32g4-nucleo64-boards-mb1367-stmicroelectronics.pdf


## 12. إخراج HRTIM إلى مفتاحي TMUX6219

بعد اعتماد TMUX6219 ثنائي التغذية، تثبت أرجل التحكم:
| الوظيفة | رجل MCU | خرج HRTIM | موصل Nucleo |
|---|---|---|---|
| TX MOSFET gate-driver input | PA8 | HRTIM1_CHA1 | CN9 pin 8 / D7 |
| SWb state select | PA9 | HRTIM1_CHA2 | CN5 pin 1 / D8 |
| High-gain signal/blank select | PA10 | HRTIM1_CHB1 | CN9 pin 3 / D2 |

- PA8 وPA9 وPA10 كلها HRTIM outputs مؤكدة في STM32G474 datasheet Table12.
- PA10/HRTIM1_CHB1 متاح على CN9 pin3، وليس مستخدماً في USART3.
- HRTIM master يزامن Timer A وTimer B؛ PA9 يحدد SWb event عند TX-off، وPA10 يبقي high-gain مفصولاً حتى COMP2 recovery event.
- منطق TMUX6219 يقبل 1.8V، لذا 3.3V HRTIM logic مناسب.
- تغذية مفاتيح TMUX6219 هي ±12V_AFE، ومساراتها التناظرية يجب أن تبقى ضمن rails. لا يمرر أي switch transient يتجاوز±12V دون clamp محسوب.

المراجع:
- STM32G474 datasheet Table12: https://www.st.com/resource/en/datasheet/stm32g474re.pdf
- UM2505 Rev.7 Table15: https://www.st.com/resource/en/user_manual/dm00556337-stm32g4-nucleo64-boards-mb1367-stmicroelectronics.pdf


## 13. أرجل التحكم الثابتة لـMCP41HV51

لا نستهلك GPIO إضافية:
- VL=3.3V، V+=+12V_AFE، V−=−12V_AFE، DGND=AGND.
- WLAT يربط DGND (منخفض) لأن تحديثات wiper ليست متزامنة مع zero-crossing.
- SHDN يربط VL عبر10kΩ (غير فعال).
- SDO غير موصول؛ نستخدم write-only SPI.
- POR code=0x7F يعطي قرابة49.8kΩ، ومع200kΩ ثابتة يحقق baseline Rvar≈249.8kΩ/τ≈25µs.
- SPI2: PB13=SCK، PB15=SDI، PB6=CS.

المصدر: MCP41HVX1 datasheet DS20005207C §§4.2–4.3 و6.1.


## 14. تمكين آمن لمفتاحي TMUX6219

نخصص PB7 كتمكين مشترك:
- PB7 / CN7 pin21 = AFE_SWITCH_EN إلى EN في شريحتي TMUX6219.
- مقاومة pull-down10kΩ إلىDGND تجعل المفتاحين disabled أثناء reset/boot.
- Firmware لا يرفع PB7 إلا بعد نجاح فحص +12V_AFE و−12V_AFE و3.3V.
- بعد التمكين، PA9/PA10 HRTIM outputs تتحكمان في SEL فقط.
- high-gain input يبقى منحازاً إلى AGND عبر مقاومة bias عندما يكون المفتاح disabled، ولا يترك floating.
- عند fault، يعيد Firmware PB7 إلى low، مع بقاء COMP1/HRTIM hardware fault هو مسار إيقاف TX الفوري.

هذا يمنع توصيل مفاتيح ±12V قبل استقرار rails ويجعل حالة الإقلاع آمنة افتراضياً.


## 15. إغلاق قطبية تمكين مفاتيح AFE
TMUX6219 EN فعّال HIGH وفق داتا شيت TI: LOW = جميع المسارات مفتوحة، HIGH = SEL يختار S1 أو S2. لذلك PB7 مع pull-down 10kΩ إلى DGND هو default-off المقصود؛ لا تعكس هذه القطبية في firmware أو schematic. افحص أن أي boot/debug strap أو pull-up على لوحة التحكم لا يرفع PB7 قبل استقرار ±AFE و3.3V.
المصدر: https://www.ti.com/lit/ds/symlink/tmux6219.pdf

## 16. بوابة إصدار PCB
الخريطة هنا baseline فقط. لا تُصدر PCB أو harness نهائي حتى يتم ERC/DRC على schematic KiCad، وتأكيد alternate functions وsolder bridges للوحة NUCLEO revision المشتراة، والتحقق من مسارات COMP1/COMP2/HRTIM والـfault polarity على pin-level.


## 12. تصحيح فصل إشارات PA1 وPB1 — 2026-12-09

- PA1 يبقى ADC2_IN2 لقناة RX الثانية المتزامنة مع PA0؛ لا يوصل إليه شنت التيار.
- PB1 هو COMP1_INP (INPSEL=1) ويستقبل خرج INA293A1 بعد تضخيم shunt؛ ويمكن قراءته كـADC3_IN1 لمراقبة التيار في تحويل منفصل بعد اختبار تأثير الـADC.
- COMP1_INM يبقى DAC3_CH1 داخلياً، وCOMP1 يذهب إلى HRTIM Fault4 داخلياً.
- ADC3 telemetry لا يُعد حماية؛ COMP1/HRTIM وحدهما مسار الإيقاف العتادي.


## 17. تحديث مدخل COMP1 بعد إضافة مضخم قياس الشنت — 2026-12-12

توزيع الإشارات المقترح للدراسة:
- shunt Kelvin differential pair على طرفي مقاومة القياس منخفضة الجانب → IN+ وIN− في INA293A1 الخارجي.
- INA293A1 OUT → **مقسّم أولي 10.0kΩ/12.1kΩ بدقة0.1% (مرشح تحليل DC فقط)** → PB1 / COMP1_INP، رجل25، CN10 pin23. قد تضاف مقاومة تحديد/clamp منخفض التسريب بعد تحليل transient؛ لا توصيل مباشر من خرج5V إلى COMP1.
- PB1 يبقى أيضاً ADC3_IN1 للـtelemetry المنفصلة؛ لا يبدأ ADC conversion أثناء نافذة trip إلا بعد إثبات أن حمل العينة لا يؤثر على COMP1.
- COMP1_INM = DAC3_CH1 الداخلي.
- COMP1 output → HRTIM Fault4 الداخلي، مع output OFF وfault latch.
- PA1 يبقى ADC2_IN2 لقناة RX المتزامنة؛ لا يوصل إلى shunt.

حزمة INA293A1 SOT-23-5 (نسخة A) حسب داتا شيت TI: OUT=pin1، GND=pin2، IN+=pin3، IN−=pin4، VS=pin5. يجب اختيار A1 تحديداً، لا افتراض أن ترتيب A/B متطابق. المقسّم10kΩ/12.1kΩ يعطي k≈0.5475؛ هو مرشح DC فقط، ويجب إثبات تأثير مقاومة Thévenin≈5.48kΩ على settling/ضوضاء COMP. قد يلزم clamp/series limiter إضافي بعد اختبار الارتفاعات العابرة وفقد التغذية.

لا يزال اختيار footprint، مسارات Kelvin، rail تغذية amplifier، وترتيب مقاومات/مرشحات الدخل غير نهائي حتى schematic وERC/DRC واختبار الاستجابة.


## 18. تقييد واجهة INA293A1 مع PB1/COMP1 — 2026-12-12

- مرشح تغذية INA293A1 الأول هو5V كي يطابق جهد التغذية في جدول TI electrical characteristics؛ لا تزال دقة offset عند common-mode≈0.1V بحاجة characterization.
- عند5A وshunt20mΩ وgain20 يكون OUT≈2.00V.
- PB1/COMP1_INP لا يقبل تجاوز VDDA؛ خرج INA293 يصل3.3V عند تيار≈8.25A في هذا المثال. يلزم input overrange protection مدروسة بين INA OUT وPB1 (series/current limit + clamp منخفض التسريب أو attenuator محسوب) تمنع injection إلى VDDA وتبقي fault سريعاً.
- لا تعتمد قيم أو footprint أو clamp network حتى KiCad schematic وERC/DRC وmeasurement.
