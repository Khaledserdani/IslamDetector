# تقرير جاهزية التصنيع — Islam Detector V2 Rev A
**التاريخ:** 2026-12-10  
**المستودع:** Khaledserdani/IslamDetector  
**فرع العمل:** hardware/rev-a-measurement-design  
**المسار الحاكم:** DD32 TX/RX منفصلان  
**حالة الإصدار:** NOT READY FOR FABRICATION

## 1. الحكم التنفيذي

المشروع لم يصل بعد إلى حزمة تصنيع قابلة للتجميع. يوجد أساس برمجي قابل للبناء واختبارات بروتوكول، لكن لا توجد ملفات KiCad أو PCB أو Gerber/Drill أو BOM تصنيع نهائي أو PCBA أو دليل تجميع معتمد. كما لا توجد قياسات فعلية للملفات أو transient أو استعادة RX ولا اختبار لوحتين فعليتين.

DD32 ببنية TX/RX منفصلين هو baseline Rev A الحالي. Mono Spiral PI 35×35cm/13 لفة/0.60mm/ملف مشترك T/R بديل مستقل للمقارنة فقط. لا تُنقل حسابات أو قيم طاقة/حماية بين الطوبولوجيتين.

## 2. حالة GitHub

- HEAD الحالي بعد تحديثات هذه الجولة: 96247e6e7a9cc3139600d6e9dcf9881d190df42d. CI لم يظهر على هذا SHA بعد؛ آخر نجاح كامل هو #2151 على SHA 782731a.
- PR #6: مغلق وغير مدمج منذ 2026-11-11؛ لا يُعاد فتحه أو دمجه تلقائياً.
- PR #7: مفتوح Draft؛ يظل Draft ولا يتم دمجه.
- مقارنة الفرع مع main بعد التحديثات: 795 commit ahead و34 behind حسب GitHub. لا rebase/merge على main دون مراجعة منفصلة للفروقات.

## 3. بناء CI المثبت قبل تغييرات 2026-12-10

تشغيل PR السابق على HEAD 782731a: [Run ID 47343800978 / CI #2151](https://github.com/Khaledserdani/IslamDetector/actions/runs/47343800978) اكتمل بنجاح في الوظائف الأربع:
- Protocol tests.
- Android APK build.
- RP2040 timing-test firmware وUF2 verification.
- ESP32-S3 ESP-IDF build/image validation.

Artifacts لهذا التشغيل:
- RP2040 Timing-Test UF2 ZIP: 15844793511، 31,350 bytes.
- Android APK ZIP: 15846093682، 21,820 bytes.
- ESP32-S3 BUILD-ONLY ZIP: 15846647477، 118,869 bytes.

هذه artifacts تاريخية للرأس السابق. UF2 الحالي برنامج توقيت منطقي فقط، وليس ADC/TX field firmware. حزمة ESP32-S3 موسومة BUILD-ONLY-NOT-FOR-FLASH. لم تُثبت بعد نتيجة CI لتغييرات هذا التقرير.

## 4. التنفيذ البرمجي بعد تغييرات هذه الجولة

### RP2040
- يوجد Measurement Producer منفصل واختبارات host C.
- PIO ADS8861 موجود في المصدر، لكنه معطل افتراضياً.
- بوابات التفعيل: ENABLE_ADS8861_CAPTURE=0 وADS8861_HARDWARE_VALIDATED=0 وREV_A_PHYSICAL_TX_VALIDATED=0.
- DEVICE_INFO الافتراضي يعلن ADC_NONE، وأوامر START مرفوضة حتى وجود interlock عتادي مثبت.
- لا توصيل MOSFET إلى GP4. GP4/GP5/GP6 مخرجات/علامات منطقية للاختبار فقط.

### ESP32-S3
- UART parser/session وDEVICE_INFO موجودة.
- أضيف مستهلك FreeRTOS لطابور MEASUREMENT؛ يتحقق من info_generation قبل قبول snapshot، ويمسح آخر sweep عند فقد/تجديد DEVICE_INFO.
- أصبح /status يرسل آخر raw sweep مع sequence/timestamp/profile/flags/valid_mask/sample_count/raw_samples والهوية والمرجع.
- measurement_available يبقى false، وsignal/confidence/depth تبقى null حتى تنفذ خوارزمية وتحكم بيانات صحيحة.
- UART وSoftAP معطلان افتراضياً، وTX/RX GPIO غير محددة لأن نوع/مراجعة لوحة ESP32 الفعلية ومخططها غير معتمدين.
- **قيد throughput:** /status يعرض أحدث Sweep فقط. Polling الهاتف كل ثانيتين لا يكفي لحفظ كل Sweeps إذا كان معدل القياس 100Hz. يلزم endpoint batch/cursor أو stream موثوق مع كشف الفجوات قبل تفعيل الالتقاط المستمر.

### Android
- بوابة العرض تمنع القيم التفسيرية قبل تأكيد measurement_available وDEVICE_INFO صالح وADC حاضر.
- أضيف جدول SQLite منفصل raw_sweeps (DB version 2) لحفظ raw16 وADC metadata وprofile وvalid mask ووقت الجهاز.
- CSV يضم صفوف readings التحليلية (إن وجدت) وقسماً مستقلاً للـraw sweeps. لا تُعرض العينة الخام كعمق أو نوع معدن.
- لا يوجد اختبار تثبيت أو Wi-Fi end-to-end على هاتف ولوحة فعلية.

## 5. تصنيف الأدلة

| العنصر | الحالة | ما الذي تثبته الأدلة |
|---|---|---|
| UART protocol parser/CRC | موثق ومختبر برمجياً | اختبارات C/Python؛ لا تثبت الأسلاك أو peripheral |
| Measurement producer | مختبر host C | round-trip والترميز؛ لا يثبت ADC أو UART فعلي |
| RP2040 timing/PIO | محسوب ومبني | التوقيت النظري ونجاح build؛ لم يُقَس بالـlogic analyzer |
| ADS8861 | مرشح غير مركب | لا توجد عينات ADC حقيقية أو مرجع مثبت |
| ESP32 UART | تنفيذ برمجي مشروط | لا GPIO معتمدة ولا loopback مادي |
| Wi-Fi/HTTP/Android | بناء ومصدر | لا SoftAP أو هاتف end-to-end مُختبر |
| DD32 geometry | أهداف تصميمية | TX 25m/0.60mm/20 turns وRX 35m/0.40mm/30 turns ليست قياسات |
| DCR | تقدير حسابي | TX 1.52–1.75Ω وRX 4.80–5.93Ω عند 20°C مشروطة بطول/قطر/طوبولوجيا اللفات |
| L/Q/coupling/polarity | مفتوح | لم يُقَس |
| RX protection/clip-release | مفتوح | لا values approved ولا transient measured |
| TX MOSFET/clamp/interlock | مرشحات فقط | لا اختيار نهائي ولا اختبار حمل بديل موثق |
| KiCad/PCB/BOM/Gerbers/PCBA | غير موجود | لا manufacturing package |
| Field detection/depth/classification | غير مختبر | لا نتائج ميدانية |

## 6. خطة إغلاق القياسات المادية — آمنة ومنخفضة المخاطر

لا توجد قطع إلكترونية مؤكدة في المخزون وفق آخر تأكيد؛ المخزون صفر. عند توافر الملف وأدوات القياس، تُجرى الخطوات بالترتيب التالي:

1. **فحص بصري واستمرارية:** الملف مفصول بالكامل عن أي دائرة؛ سجل هندسة اللف، بدايات ونهايات اللفات، العزل، موصلات الأطراف ودرجة الحرارة.
2. **DCR:** قياس 4-wire/Kelvin إن توفر، وإلا سجل مقاومة الأسلاك/المجسات وصححها. قس كل مسار منفصلاً مع درجة الحرارة، ولا تقارن مساراً واحداً بتوصيل متسلسل/متوازٍ مختلف.
3. **L/Q:** استخدم LCR meter عند 1kHz و10kHz، وأضف ترددات أخرى إذا كانت الأداة مناسبة؛ سجل fixture والكابل واتجاه الملف. لا تخلط inductance عند ترددات مختلفة.
4. **القطبية والاقتران:** مصدر إشارة منخفض الجهد ومعزول على TX، وقياس تفاضلي مناسب على RX؛ لا توصل مرحلة TX أو جهد قدرة لهذا الاختبار.
5. **اختبار التوقيت الرقمي:** بعد الحصول على لوحتي RP2040 وESP32 الدقيقتين ومخططاتهما، اختبر continuity أولاً ثم UART loopback بمستوى 3.3V، وتحقق من عدم مشاركة UART مع console.
6. **اختبار ADC:** تحقق من التغذية وVREF وVCM/المجال المشترك وتوصيلات DOUT/CONVST/SCLK قبل تركيب/تفعيل PIO. ابدأ بمصدر اختبار معلوم وآمن، ثم سجل أكواد ADC الخام.
7. **TX منخفض الطاقة لاحقاً فقط:** لا توصل ملف DD32 إلى MOSFET قبل قياس L/DCR وحساب الطاقة والـclamp وVDS/SOA/الحرارة، ومراجعة hardware one-shot/comparator/fault latch واختبار الحمل البديل. استخدم مجس تفاضلي مناسب لعقدة drain؛ لا تربط مشبك أرضي راسم عادي بعقدة تبديل عائمة.
8. **RX recovery:** بعد اعتماد شبكة الحماية والاختبار منخفض الطاقة، سجل RX transient وcommon-mode ووقت خروج clamp/blanking وعودة FDA والمرشح وADC إلى المجال الخطي. لا تعتمد نافذة 8µs دون قياس.

يحظر استخدام الجانب الأولي لأي دائرة متصلة بشبكة 220V وغير معزولة. لا تُجرى مشتريات أو معاملات تلقائياً.

## 7. المخرجات المطلوبة قبل إعلان الجاهزية

1. تثبيت رقم ومراجعة لوحة ESP32-S3 الفعلية مع schematic/pinout رسمي، واعتماد UART GPIO.
2. إكمال consumer/batch stream مع كشف sequence gaps وintegration tests.
3. اختبار UART وSoftAP/HTTP وAndroid end-to-end.
4. قياس DD32 DCR/L/Q والقطبية والاقتران، وإيداع سجل القياس مع الأداة والظروف.
5. قياس RX transient/clip-release وإثبات settling/phase margin/noise بعد اختيار AFE.
6. اعتماد ADC/reference/driver/power rails بناءً على الداتا شيت والمحاكاة والقياسات.
7. إكمال KiCad schematic وPCB، ثم ERC/DRC بلا أخطاء حرجة، وإصدار BOM بالرقم الكامل والحزمة والمورد والبديل الموثق.
8. إصدار Gerber/Drill/assembly drawings/PCBA files، واختبار تصنيع/تجميع، ثم تعليمات تشغيل وفحص.
9. إصدار تقرير اختبار قبول يميز documented/calculated/measured/field-proven.

## 8. قرار هذه الجولة

لا تُعلن جاهزية التصنيع. تغييرات software/docs الحالية يجب أن تجتاز CI أولاً. لا تفتح بوابات ADC أو TX ولا تفلش build-only image. تبقى جميع القطع مرشحة وغير موجودة في المخزون المؤكد.


## 9. تحديث بعد استكمال Batch RAW16 — HEAD c6a30386

### ما أضيف برمجياً
- ESP32 consumer task أصبح يفرغ MEASUREMENT queue ويحتفظ بالـhistory في ring buffer بحد 256 سجل، مع session ID عشوائي على تشغيل bridge وDEVICE_INFO generation guard.
- Endpoint /measurements يدعم has_cursor وafter_sequence وحد limit=16، ويرجع more_available وgap_detected وlatest_sequence وsession identity، ويحتفظ بكل raw16 metadata دون تحويلها لقياسات مشتقة.
- HTTP يتأكد من sample_count بين 1 و8 قبل إرسال أول chunk؛ query parsing يرفض overflow عبر errno/ERANGE.
- Android يجلب الصفحات بالتتابع، يوقف على تغيير bridge session أو info_generation، يسجل فقد sequence، ويستخدم SQLite schema v5 session-aware uniqueness؛ توجد migration regression tests للـv1-v5 وتصدير CSV للـraw sweeps.
- تم إزالة حفظ أحدث Sweep من /status داخل applyStatus؛ كل الحفظ يمر عبر ordered batch cursor لتجنب القفز فوق صفحات وسيطة.

### نتيجة الاختبارات والبناء
- أضيفت اختبارات C للتاريخ الدائري وwrap/gap/overwrite، واختبارات Python لمصدر Android/HTTP/DB migrations.
- لم يظهر بعد أي GitHub Actions run على HEAD c6a303. لذلك لا يمكن تأكيد نجاح compile C/ESP-IDF أو build Android أو RP2040 UF2 لهذه التغييرات. GitHub connector في هذه الجلسة يوفر قراءة Actions وإعادة تشغيل jobs قديمة، ولا يعرض إجراء workflow_dispatch؛ إعادة تشغيل #2151 ستختبر SHA قديم فقط ولا تصلح كدليل على HEAD الحالي.
- آخر CI #2151 (Run ID 47343800978) نجح 4/4 على SHA 782731a بتاريخ 2026-12-04. Artifacts القديمة لا تخص النسخة الحالية.

### الحالة الهندسية والتصنيعية
- DD32 يبقى baseline؛ Mono Spiral بديل مقارنة فقط.
- /measurements history محدودة 256 Sweep؛ overflow يعلن gap لكنه لا يستعيد البيانات المتجاوزة. يجب قياس throughput/drop rate فعلياً.
- لا توجد لوحة ESP32 محددة بموديل/مراجعة وschematic موثوق، ولا GPIO معتمدة أو UART loopback.
- لا ADC حقيقي ولا تفعيل capture ولا قياسات DD32 DCR/L/Q/polarity/coupling/RX transient/clip-release.
- لا ملفات KiCad/PCB/Gerber/Drill أو BOM نهائي أو PCBA/assembly instructions. لا توجد قطع مؤكدة بالمخزون.
- جميع بوابات ADC/TX باقية مغلقة؛ لا تشغيل TX ولا شراء قطع.
- **الحكم: NOT READY FOR FABRICATION.**


## 10. ESP32-S3 N16R8 Pin Review وقيود GPIO — 2026-12-10

راجعت ورقة Espressif الرسمية ESP32-S3-WROOM-1/WROOM-1U Datasheet v1.8 (2026-03-02). إذا ثبت أن الوحدة المركبة هي WROOM-1-N16R8 أو WROOM-1U-N16R8، فالvariant يستخدم 16MB QSPI Flash و8MB Octal-PSRAM، ودرجة الحرارة المحيطة المعلنة -40..+65°C. لا يزال موديل/revision لوحة التطوير غير معروف، لذا هذا تحقق مشروط على مستوى module وليس تثبيتاً للوحة.

قيود GPIO المدرجة في مسودة Pin Map:
- GPIO33–GPIO37 غير متاحة لأغراض Rev A على R8 بسبب Octal-PSRAM mapping.
- GPIO0/3/45/46 لها وظائف strap/boot/VDD_SPI/JTAG ويجب تجنبها في UART.
- GPIO19/20 هي USB D−/D+ ولا تستخدم إذا كان USB مطلوباً على اللوحة.
- GPIO43/44 هي UART0 الافتراضية، وتبقيان محفوظتين للـconsole حتى مراجعة schematic.
- GPIO ما زالت غير مختارة؛ Kconfig UART disabled وTX/RX=-1. لا يمكن اختيار زوج صالح قبل تحديد لوحة التطوير ومراجعة schematic وتعارضات USB-UART/boot/LED.

المصادر الفنية مدرجة داخل REV_A_PINMAP_DRAFT_AR.md: وثيقة Espressif v1.8 وHardware Design Guidelines الرسمية.

## 11. تقليل مدة interrupt critical section في history

أضيفت s_history_mutex منفصلة عن s_status_mux. الوصول إلى measurement history الآن يستخدم lock order موحد: history mutex ثم status critical. عمليات reset/push/copy للـ256-entry ring أصبحت خارج status critical، بينما تظل تحديثات status snapshots قصيرة. تمت المحافظة على info_generation guard.
أضيف source tests تتأكد من أن rev_a_measurement_history_push وcopy_after يقعان بعد portEXIT_CRITICAL.

هذه مراجعة مصدر وتغيير تصميم concurrent؛ لم يُقَس lock latency على ESP32 ولم يُبنَ HEAD الجديد في CI بعد. يجب فحص CI وسجل وظائف ESP-IDF بعد أول تشغيل على الرأس الحالي، ثم اختبار UART/batch throughput وsequence gaps على العتاد قبل اعتماد معدل acquisition.

**حالة CI:** لا يوجد تشغيل ظاهر على HEAD 96247e6 بعد تحديثات اليوم. لا تنسب CI #2151 أو artifacts التابعة له إلى الرأس الحالي.


## 12. Producer sequence reset وatomic HTTP batch session — HEAD 246561e وما بعده

- أضيفت atomic `measurement_session_id_out` مع history copy snapshot؛ HTTP يقارنها بهوية bridge الحالية ويرفض 409 إذا اختلفت، ما يمنع سباق restart أثناء إعداد الصفحة.
- أضيف producer sequence tracking في protocol session: modular forward sequence يقبل rollover الطبيعي؛ duplicate يرفض؛ backwards reset يبطل DEVICE_INFO، يمسح history ويطلب GET_INFO جديداً.
- أضيفت counters لـduplicate_measurements وmeasurement_sequence_resets، مع اختبارات C لـUINT32 rollover/duplicate/backward reset واختبارات source contract.
- هناك حد بروتوكولي باقي: إذا أعيد تشغيل RP2040 ولم تصل أي MEASUREMENT لاحقة، لا يكتشف ESP32 reset فوراً. الحل المستقبلي boot nonce ضمن DEVICE_INFO أو heartbeat متفق عليه في إصدار protocol جديد.
- **لا CI على HEAD الحالي**، ولا build/test نتيجة بعد هذه التغييرات. محاولة git clone في بيئة التنفيذ فشلت لعدم حل github.com، وواجهة GitHub المتاحة هنا للقراءة/تحديث الملفات لا تعرض workflow_dispatch. Workflow في المستودع active ويحتوي workflow_dispatch، لكن لم أشغّله من هذه الجلسة.
- لا اختبار عتادي: لا UART loopback، لا RP2040 reset فعلي، لا قياس PIO/ADC، لا DCR/L/Q/اقتران أو RX transient/clip-release.
- لا KiCad/PCB/BOM/Gerber/PCBA/assembly؛ الحالة لا تزال NOT READY FOR FABRICATION.
