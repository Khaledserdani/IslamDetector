# بروتوكول القياس بين RP2040 وESP32-S3 — Rev A

**الحالة:** عقد بيانات v0.1؛ مرجع Python ومحلل C محمول، وESP-IDF UART task ومستقبل أوامر RP2040/ACK منفذة برمجياً وتُبنى على CI. لم ينفذ UART loopback أو اختبار اللوحتين فعلياً بعد.  
**التاريخ:** 2026-11-11

## 1. الهدف

فصل توقيت PI وجمع العينات عن Wi-Fi. ينفذ RP2040 دورة القياس ويرسل إطارات مكتملة إلى ESP32-S3. يتولى ESP32-S3 عرض الحالة وتخزينها وإرسالها للهاتف.

- RP2040: التوقيت، TX pulse، ADC capture، فحوص صلاحية العينة.
- ESP32-S3: Wi-Fi/WebServer، إدارة التطبيق، التخزين المؤقت، النقل للهاتف.
- لا يسمح لانقطاع Wi-Fi بتغيير توقيت القياس أو ترك بوابة MOSFET في حالة تشغيل.

## 2. النقل الفيزيائي

- UART TTL بجهد منطقي 3.3V بين اللوحتين، مع أرضي مشترك منخفض الضوضاء.
- السرعة الأولية: 921600 baud، 8 data bits، no parity، 1 stop bit.
- خطوط TX/RX قصيرة داخل العلبة، ولا تمر بمحاذاة Drain أو ملف TX.
- يختبر فقد البيانات وCRC تحت تشغيل Wi-Fi وإرسال حزم متواصلة.
- لا توصل UART إلى مستوى 5V.

## 3. صيغة إطار القياس الثنائي

كل الأعداد متعددة البايتات Little Endian. حجم الترويسة ثابت 31 بايت، ثم عينات 16-bit، ثم CRC16. إطار MEASUREMENT يمثل **Sweep مكتمل من نبضة TX واحدة**: العينات الثماني تؤخذ داخل اضمحلال النبضة نفسها عند التأخيرات المحددة في PROFILE_ID بعد هبوط TX. هذا يحافظ على ترابط القياسات زمنياً ومكانياً ولا يخلط منحنيات اضمحلال من نبضات متعاقبة.

| الإزاحة | الحجم | الحقل | الوصف |
|---:|---:|---|---|
| 0 | 2 | SYNC | ثابت 0x49 0x53 (ASCII: IS) |
| 2 | 1 | VERSION | إصدار البروتوكول، يبدأ بـ 1 |
| 3 | 1 | TYPE | نوع الرسالة؛ 0x10 = MEASUREMENT |
| 4 | 2 | LENGTH | طول المحتوى من VERSION حتى آخر عينة، دون SYNC وCRC |
| 6 | 4 | SEQUENCE | عداد متزايد لكل إطار |
| 10 | 4 | TIMESTAMP_US | وقت حافة هبوط TX المسجل بمقاطعة GPIO في RP2040، بالميكروثانية منذ بدء التشغيل؛ يتضمن تأخير خدمة المقاطعة ويجب معايرته بالراسم |
| 14 | 1 | PROFILE_ID | معرف جدول النوافذ |
| 15 | 2 | FLAGS | أعلام حالة القياس |
| 17 | 4 | PULSE_WIDTH_NS | عرض نبضة TX بالنانوثانية |
| 21 | 2 | PULSE_RATE_HZ | معدل النبضات |
| 23 | 2 | SUPPLY_MV | أقل جهد تغذية مسجل خلال نبضة TX/التقاطها بالملي فولت؛ 0xFFFF = غير متاح |
| 25 | 2 | TX_CURRENT_MA | أعلى تيار TX مسجل خلال النبضة بالملي أمبير؛ 0xFFFF = غير متاح |
| 27 | 2 | TEMP_CENTI_C | حرارة اللوحة × 100؛ 0x7FFF = غير متاح |
| 29 | 1 | VALID_MASK | bit i = 1 إذا كانت العينة i صالحة |
| 30 | 1 | SAMPLE_COUNT | عدد العينات المرفقة، 1..8؛ Sweep الكامل يحتوي 8 |
| 31 | 2×N | SAMPLES | أكواد ADC الخام 16-bit؛ تحفظ قيمة ADC دون تحويل مزيف إلى µV |
| آخر 2 | 2 | CRC16 | CRC-16/CCITT-FALSE، polynomial 0x1021، init 0xFFFF، xorout 0 |

CRC يحسب من VERSION حتى آخر عينة، ولا يشمل SYNC أو بايتي CRC. تحفظ عينات ADC كـraw 16-bit words دون تحويل؛ تفسيرها يعتمد على ADC_MODEL_ID وSAMPLE_FORMAT_ID في رسالة DEVICE_INFO. ADS8861 مثلاً يخرج two's-complement signed؛ ADS8860 يخرج straight-binary unipolar؛ ADS7054 يحمل14-bit داخل حاوية16-bit. لا يجوز تفسير كل عينات ADC على أنها unsigned أو signed من دون metadata.

### أعلام FLAGS المقترحة

- bit 0: RX_CLIPPED — خرج الاستقبال أو ADC تجاوز المجال.
- bit 1: RX_RECOVERING — لم تستعد الواجهة بعد من نبضة TX.
- bit 2: TX_CURRENT_LIMIT — تجاوز حد تيار الحماية.
- bit 3: SUPPLY_FAULT — خلل تغذية.
- bit 4: TEMP_WARNING — تحذير حراري.
- bit 5: CALIBRATION_VALID — معايرة المسار المرجعي صالحة.
- bit 6: PROFILE_VALID — معرف النوافذ يطابق الجدول النشط.
- bit 7: ADC_FAULT — فشل قراءة أو تزامن ADC.
- bit 8: SWEEP_COMPLETE — اكتملت النوافذ الثماني داخل نبضة TX الواحدة لهذا الإطار.
- بقية البتات محجوزة وتبقى صفراً في الإصدار 1.

## 4. جدول النوافذ

الملف الأولي يحمل 8 نقاط تأخير مرشحة: 8، 12، 16، 24، 36، 52، 72، 100 µs بعد هبوط TX. يلتقط RP2040 النقاط الثماني داخل اضمحلال نبضة TX واحدة بواسطة PIO مع DMA لتفريغ RX FIFO، ثم يرسل إطار Sweep واحداً يحتوي العينات بترتيب جدول PROFILE_ID. زمن الالتقاط المقدر ينتهي قرب 103µs بعد هبوط TX، قبل النبضة التالية عند PRF=100Hz أو حتى1kHz. يرسل RP2040 جدول الملف النشط عند HELLO/GET_INFO أو SET_PROFILE.

يجب أن تتضمن رسالة وصف الملف:
- عدد النوافذ.
- كل تأخير بوحدة ns أو µs مع وحدة ثابتة محددة في البروتوكول.
- عرض النبضة ومعدل التكرار المسموحين.
- نسخة جدول الملف أو CRC له.

لا يعتمد أول تأخير حتى يثبت بالراسم أن RX خرج من القص والتشبع وأصبح مستقراً. إذا كانت نافذة غير صالحة، يخفض VALID_MASK ولا يملأها بقيمة صفر تبدو كأنها قياس حقيقي.

## 5. رسائل التحكم

كل أمر من ESP32-S3 إلى RP2040 يمر بإطار مستقل مع نفس SYNC/VERSION/LENGTH/CRC. الأنواع الأولية:

| TYPE | الاسم | الوظيفة |
|---:|---|---|
| 0x01 | HELLO | طلب تعريف المتحكم وإصدار Firmware |
| 0x02 | GET_INFO | طلب حالة الجهاز وملف القياس النشط |
| 0x03 | START | بدء القياس باستخدام ملف آمن معتمد |
| 0x04 | STOP | إطفاء TX وإيقاف دورة القياس |
| 0x05 | SET_PROFILE | اختيار ملف من قائمة ملفات مسموحة فقط |
| 0x06 | SELF_TEST | فحص المسار المرجعي الداخلي عند توقف القياس |
| 0x80 | ACK | تأكيد الأمر أو رفضه مع سبب |
| 0x82 | DEVICE_INFO | معلومات ADC/المرجع/صيغة العينة/الملف النشط |

في Rev A، لا يقبل SET_PROFILE أرقاماً عشوائية لعرض النبضة أو تيارها أو معدلها. يختار فقط ملفاً معرفاً مسبقاً ومسموحاً في Firmware. لا يسمح بتعديل ملفات الإثارة أثناء نبضة قائمة؛ يطبق التغيير عند توقف القياس وبعد ACK.

### 5.1 رسالة DEVICE_INFO

يرد RP2040 على GET_INFO برسالة DEVICE_INFO (TYPE=0x82). بعد SYNC يكون الرأس المشترك VERSION(1)+TYPE(1)+LENGTH(2)، ثم payload ثابت17 بايت Little Endian، ثم CRC16؛ لذلك LENGTH=21 وإجمالي الإطار25 بايت:
| الحقل | الحجم | المعنى |
|---|---:|---|
| HW_REV | 1 | مراجعة لوحة القياس |
| FW_MAJOR/MINOR/PATCH | 3 | إصدار Firmware |
| ADC_MODEL_ID | 1 | 0x00 لا يوجد ADC مركب؛ 0x01 ADS8861؛ 0x02 ADS8860؛ 0x03 ADS7054؛ 0x04 AD7980 |
| SAMPLE_FORMAT_ID | 1 | 0x00 غير متاح عند ADC_NONE؛ 0x01 two's-complement؛ 0x02 unsigned straight-binary |
| ADC_RESOLUTION_BITS | 1 | 16 أو14؛ صفر فقط عند ADC_NONE |
| ADC_INPUT_MODE_ID | 1 | 0x00 غير متاح عند ADC_NONE؛ 0x01 differential؛ 0x02 single-ended؛ 0x03 pseudo-differential |
| ADC_VREF_UV | 4 | المرجع/القيمة المكافئة للمدى الكامل بالميكروفولت؛ 0=غير معروف/غير مقاس؛ إذا كانت غير صفرية يجب أن تقع ضمن مجال طراز ADC. في ADS7054 تحمل AVDD لأنها تحدد المدى الكامل ±AVDD |
| ACTIVE_PROFILE_ID | 1 | جدول التأخيرات النشط |
| PROFILE_CRC32 | 4 | CRC32/ISO-HDLC لجدول الملف |

مرجع Python ومحلل C يدعمان MEASUREMENT وDEVICE_INFO وأوامر التحكم وACK. أضيف parser تدريجي مشترك يقبل fragmented/concatenated/noisy command وACK frames، مع CRC وSYNC recovery. يفرض Firmware قائمة profile IDs المسموحة؛ encoder لا يثبت أن الأمر آمن.

يجب على ESP32-S3 طلب DEVICE_INFO عند الاتصال أو إعادة الاتصال، وحفظ هذه البيانات مع جلسة القياس. عند ADS8861، يحول التطبيق raw16 إلى signed int16 وفق SAMPLE_FORMAT_ID=0x01، مع الاحتفاظ بالـraw الأصلي. إذا تغير ADC_MODEL_ID أو SAMPLE_FORMAT_ID، لا تخلط البيانات مع جلسة قديمة. تركيبات metadata المقبولة: ADS8861=(two's-complement,16,differential)، ADS8860=(unsigned,16,single-ended)، ADS7054=(two's-complement,14,differential)، AD7980=(unsigned,16,pseudo-differential). في ADS7054 يحفظ Firmware كود14-bit right-justified داخل حاوية16-bit، وتكون البتات العليا صفراً؛ يطبق التطبيق sign-extension من bit13 وفق ADC_RESOLUTION_BITS=14.

### 5.1.1 تحقق ADC_VREF_UV حسب طراز المحول

القيمة صفر sentinel صريح لـ«غير معروف/غير مقاس» وتظل مقبولة مع ADC مركب؛ لا يجوز تحويل counts إلى وحدات فولت عندها. أما القيمة غير الصفرية فتُرفض إذا خرجت عن مجال التشغيل المرجعي للمحول:

| ADC_MODEL_ID | المجال المقبول غير الصفري | معنى الحقل |
|---|---:|---|
| ADS8861 | 2.5–5.0 V | REF الخارجي |
| ADS8860 | 2.5–5.0 V | REF الخارجي |
| ADS7054 | 1.65–3.6 V | AVDD، وهو مرجع المدى الكامل |
| AD7980 | 2.4–5.1 V | REF الخارجي |
| ADC_NONE | 0 فقط | لا يوجد ADC معروف/مركب |

مصادر الشركات المصنعة:
- [TI ADS8861 datasheet](https://www.ti.com/lit/ds/symlink/ads8861.pdf) و[TI ADS8860 datasheet](https://www.ti.com/lit/ds/symlink/ads8860.pdf): REF من 2.5 إلى 5.0V.
- [TI ADS7054 datasheet](https://www.ti.com/lit/ds/symlink/ads7054.pdf): AVDD من 1.65 إلى 3.6V، والمدى التفاضلي الكامل ±AVDD، والترميز two's-complement.
- [Analog Devices AD7980 datasheet](https://www.analog.com/media/en/technical-documentation/data-sheets/ad7980.pdf): REF من 2.4 إلى 5.1V.

تطبق حدود المرجع نفسها في C وPython؛ لذلك لا يكفي CRC صحيح إذا كانت قيمة المرجع خارج المجال. لا تمثل هذه الحدود قياساً للوحة أو اعتماداً لمرجع 4.096V بعينه.

### 5.2 ترميز أوامر ESP32-S3

الدالة rev_a_encode_command() تنشئ إطاراً كاملاً بنفس SYNC/VERSION/LENGTH/CRC16:
- HELLO وGET_INFO وSTART وSTOP وSELF_TEST: لا payload، LENGTH=4، والإطار8 بايت.
- SET_PROFILE: بايت واحد فقط لمعرف الملف، LENGTH=5، والإطار9 بايت.
- ترفض الدالة أنواع الأوامر غير المعروفة وأطوال payload غير المطابقة والسعة غير الكافية.
- لا تعتمد الدالة profile ID ولا تثبت أنه آمن؛ يجب أن يتحقق RP2040 من allowlist ثابتة قبل تنفيذ SET_PROFILE.
- مستقبل RP2040 الحالي يقبل HELLO/GET_INFO/START/STOP/SET_PROFILE/SELF_TEST عبر UART0؛ ويرد ACK بصيغة موحدة. GET_INFO يرسل ACK ثم DEVICE_INFO.
- في Firmware الاختبار الحالي: START مرفوض دائماً لأن مرحلة TX وقفل الأمان غير موجودين؛ STOP آمن ومتكرر؛ SET_PROFILE يقبل المعرف1 فقط؛ SELF_TEST غير مدعوم حتى تركيب ADC.

### 5.3 صيغة ACK v0.1
بعد SYNC والرأس المشترك، يحتوي ACK على payload ثابت من3 بايتات، لذلك LENGTH=7 وإجمالي الإطار11 بايت:
| الحقل | الحجم | المعنى |
|---|---:|---|
| COMMAND_TYPE | 1 | نوع الأمر الذي يرد عليه ACK |
| STATUS | 1 | 0=OK، 1=REJECTED، 2=BUSY، 3=UNSUPPORTED |
| REASON | 1 | 0=NONE؛ 1=TX_NOT_ARMED؛ 2=ADC_NOT_PRESENT؛ 3=PROFILE_UNKNOWN؛ 4=SELF_TEST_UNAVAILABLE؛ 5=COMMAND_UNSUPPORTED |

قاعدة التحقق: STATUS=OK يتطلب REASON=NONE؛ وكل حالة غير OK تتطلب سبباً غير صفري. لا يوجد command sequence في v0.1، لذلك يجب تسلسل الأوامر وعدم إرسال أوامر متزامنة متعددة قبل معالجة ACK السابق. CRC16 يحسب بالطريقة نفسها من VERSION إلى آخر payload.

### 5.4 ADC_NONE ومنع القياسات الوهمية

في MEASUREMENT، القيمة 0xFFFF في SUPPLY_MV تعني أن جهد التغذية غير متاح؛ لا تفسرها كجهد فعلي. يطابق ذلك sentinel التيار غير المتاح، بينما حرارة اللوحة تستخدم 0x7FFF. يجب أن يضع المرسل PROFILE_VALID (bit 6) فقط إذا كان PROFILE_ID وCRC الجدول مطابقين للملف النشط.
- ADC_MODEL_ID=0x00 يعني أن المتحكم متصل لكن لا يوجد ADC مركب/معروف. عندها يجب أن تكون SAMPLE_FORMAT_ID=0 وADC_RESOLUTION_BITS=0 وADC_INPUT_MODE_ID=0 وADC_VREF_UV=0.
- يقبل parser/session هذه DEVICE_INFO كتعريف صادق لحالة اللوحة، لكنه يرفض كل MEASUREMENT ويرفع عداد rejected_measurements_without_adc. لا ترسل metadata ADS8861 المرشحة قبل تركيب ADC وتهيئته وقياس مرجعه.
- PROFILE_CRC32 في هذا الإصدار هو CRC32/ISO-HDLC على ثمانية أعداد delay_ns، كل منها uint32 Little Endian. profile 1 = 8000/12000/16000/24000/36000/52000/72000/100000ns، وقيمته 0x71E6D9DD. هذه هوية جدول التوقيت البرمجي وليست توقيتاً مقاساً على اللوحة.

## 6. سلوك الأمان

1. حالة الإقلاع الافتراضية: TX_OFF، والبوابة منخفضة، وقياس PI متوقف.
2. إذا فشل CRC أو VERSION أو LENGTH، يهمل الإطار ولا ينفذ الأمر.
3. إذا توقف RP2040 أو لم يعد يرسل Heartbeat، يجب أن تعيد دارة العتاد نفسها بوابة MOSFET إلى OFF؛ لا يعتمد هذا الأمان على Wi-Fi أو التطبيق.
4. إذا تجاوز تيار TX أو حرارة اللوحة حدود الاختبار، يوقف القياس ويصدر FAULT.
5. STOP له أولوية على START وSET_PROFILE.
6. عند انقطاع ESP32-S3، يتوقف استقبال أوامر جديدة؛ سياسة استمرار القياس أو إيقافه تكون محددة مسبقاً، والأكثر أماناً في Rev A هو إيقاف TX بعد مهلة Heartbeat قصيرة.
7. لا تحفظ القراءة إذا كانت RX_CLIPPED أو RX_RECOVERING أو ADC_FAULT؛ يمكن حفظها في سجل تشخيص منفصل مع سبب عدم الصلاحية.

## 7. ميزانية النقل

مع 8 عينات × 2 بايت، وحجم إطار يقارب 49 بايت، وكل إطار يمثل Sweep من **نبضة TX واحدة**:
- عند 100 نبضة/ثانية: نحو 4.9 kB/s.
- عند 500 نبضة/ثانية: نحو 24.5 kB/s.
- عند 1000 نبضة/ثانية: نحو 49 kB/s.
- UART 921600 baud مع 8N1 يوفر نظرياً نحو 92.16 kB/s؛ عند 1kHz يشغل الإطار قرابة53% من السعة النظرية قبل أي رسائل إضافية. يجب قياس throughput الفعلي وفقد الإطارات تحت حمل Wi-Fi، وإضافة buffer كافٍ.

## 8. شروط قبول البروتوكول

- اختبار CRC مع إطارات صحيحة وتالفة.
- كشف الإطار المفقود أو المكرر عبر SEQUENCE.
- كشف انقطاع/التفاف TIMESTAMP وعدم تفسيره كزمن سالب.
- إثبات أن كل إطار Sweep يطابق PROFILE_ID الفعلي، ويحتوي النوافذ الثماني من نبضة واحدة بترتيب تأخيرات الملف؛ قياس التوقيتات الثماني على GP4/CONVST وDOUT قبل دمجها.
- قياس معدل النقل المستمر دون فقد في ظروف Wi-Fi القصوى.
- اختبار أن STOP وFAULT يطفئان TX حتى عند تعطل التطبيق.
- حفظ نسخة البروتوكول مع بيانات التجربة، حتى لا تختلط مجموعات البيانات عند تغييره.

### 8.1 محلل تدفق UART في المرجع البرمجي

أضيف إلى `tools/rev_a_protocol.py` محلل تدريجي `ProtocolStreamDecoder` (والاسم القديم `MeasurementStreamDecoder` محفوظ للتوافق) لمعالجة كل أنواع الإطارات في Rev A:
- MEASUREMENT وDEVICE_INFO وACK وأوامر HELLO/GET_INFO/START/STOP/SET_PROFILE/SELF_TEST.
- يقبل أجزاء الإطار حتى لو قُسمت بين عدة قراءات UART، ويعالج عدة إطارات متتابعة في buffer واحد.
- يتجاوز الضجيج قبل SYNC ويحافظ على بايت SYNC منفرد إذا وصل وحده في نهاية دفعة.
- يتحقق من VERSION وTYPE وطول الجسم قبل انتظار كامل الإطار، ثم يفحص CRC.
- عند تلف إطار يتقدم بايتاً واحداً ويبحث عن SYNC صالح لاحقاً بدلاً من إسقاط كامل buffer.
- يسجل عدد البايتات المهملة والإطارات المرفوضة للتشخيص.

يدعم المرجع أيضاً ADC_NONE كحالة صحيحة معلنة: sample format وinput mode غير متاحين، resolution=0 وVREF=0؛ ويرفض أي VREF غير صفري مع ADC_NONE. اختبارات الوحدة تغطي fragmentation وconcatenation والضجيج وفساد CRC واستعادة الإطار السليم التالي والأوامر وACK وADC_NONE. هذا مرجع برمجي ذهبي، ولا يمثل UART driver أو اتصالاً مادياً على ESP32.

### 8.2 محلل C محمول لجهة ESP32-S3

أضيف المكوّن `firmware/esp32_s3_bridge/components/rev_a_protocol/`، وهو C11 مستقل عن ESP-IDF ويمكن إدراجه كمكوّن ESP-IDF. واجهته `rev_a_parser_feed()` تستقبل أي أجزاء من UART وتصدر الإطارات الصحيحة عبر callback، مع:
- تحقق SYNC/VERSION/TYPE/LENGTH وCRC-16/CCITT-FALSE.
- تحليل MEASUREMENT المتغير من عينة إلى8 عينات مع فحص SAMPLE_COUNT وVALID_MASK وSWEEP_COMPLETE ومعدل النبض.
- تحليل DEVICE_INFO بطول ثابت25 بايت، والتحقق من توافق ADC_MODEL_ID وSAMPLE_FORMAT_ID وADC_RESOLUTION_BITS وADC_INPUT_MODE_ID.
- الاحتفاظ بكل عينة raw16، وتوفير `rev_a_interpret_sample()` لتفسيرها فقط عند تمرير metadata؛ ويعالج ADS7054 كـ14-bit right-justified مع sign extension.
- استعادة SYNC بعد الضجيج أو CRC تالف، ودعم fragmented وconcatenated frames دون تخصيص ذاكرة ديناميكي.

أضيف اختبار C مستقل `firmware/esp32_s3_bridge/tests/test_rev_a_protocol.c` يغطي متجه CRC المعروف، MEASUREMENT، DEVICE_INFO، رفض metadata غير المتسقة، signed16/signed14، fragmentation، الضجيج، تعدد الإطارات، واستعادة الإطار السليم بعد إطار تالف. يترجم CI هذا المكوّن مع `-Wall -Wextra -Werror -pedantic` ويشغل الاختبار.

**حدود الإثبات:** نجاح اختبار C على Linux لا يثبت تشغيل UART peripheral أو FreeRTOS على ESP32-S3. ما زال يلزم تنفيذ UART task مع RX ring buffer/overflow handling، إرسال GET_INFO/HELLO من ESP32، تخزين DEVICE_INFO قبل تفسير العينات، ثم Hardware UART loopback بين اللوحتين. لا توجد نتائج عتاد فعلية حتى الآن.


### 8.3 بوابة جلسة DEVICE_INFO قبل تفسير العينات

أضيفت طبقة C محمولة rev_a_session.c/.h فوق محلل الإطارات، لتطبيق شرط البروتوكول برمجياً بدلاً من تركه ملاحظة على مستدعي الدالة:

- تحتفظ كل جلسة UART ببنية rev_a_session_t مستقلة.
- لا تقبل MEASUREMENT للتحليل قبل وصول DEVICE_INFO صحيح؛ يزداد عداد الرفض وتعود الحالة REV_A_SESSION_WAITING_FOR_DEVICE_INFO.
- عند قبول DEVICE_INFO تحفظ هوية ADC وصيغة العينة والدقة ونمط الدخل وVREF ونسخة metadata generation.
- كل سجل مقبول يحمل نسخة metadata مع raw الكامل 16-bit. لا تفسر إلا البتات المحددة في VALID_MASK، وتبقى الكلمات الخام للنوافذ غير الصالحة محفوظة دون استبدالها بصفر.
- rev_a_session_invalidate_device_info() تبطل metadata عند UART overflow أو reconnect أو framing loss أو reset؛ بعدها يجب طلب DEVICE_INFO جديد قبل متابعة القياس.
- اختبارات C تغطي ADS8861 signed-16 وADS7054 right-justified signed-14، ورفض القياس قبل التعريف، وتغيير نوع ADC، وبقاء raw invalid window، وإبطال الجلسة.

**حدود الإثبات:** هذه طبقة جلسة محمولة ومختبرة على مضيف CI، وليست بعد ESP-IDF UART task أو FreeRTOS ring buffer أو GET_INFO فعلياً على ESP32-S3. لا يوجد UART loopback بين اللوحتين.


## 8.4 UART task على ESP32-S3

أضيف مكوّن ESP-IDF rev_a_uart_bridge:
- RX ring buffer وevent queue وFreeRTOS task.
- استقبال fragmented/concatenated/noisy frames عبر parser الحالي؛ تغذية parser بايتاً بايتاً تسمح بإبطال metadata فور اكتشاف frame rejection.
- DEVICE_INFO يفتح جلسة ADC، وMEASUREMENT لا يصل إلى queue إلا بعد metadata صالحة.
- HELLO وGET_INFO عند بدء التشغيل، وإعادة GET_INFO كل ثانية حتى وصول DEVICE_INFO.
- UART FIFO overflow وbuffer full وparity/frame/break errors تمسح RX/parser وتبطل DEVICE_INFO ثم تطلبه مجدداً.
- القياسات المقبولة تحفظ raw16 وADC metadata وinfo_generation. عند امتلاء queue تسقط العينة الجديدة مع عداد واضح ولا توقف UART task.

**ملاحظة تاريخية قبل تحديث 2026-11-15:** كانت جهة RP2040 لم تنفذ command receiver أو ACK/DEVICE_INFO transmitter بعد. تم لاحقاً تنفيذ استقبال الأوامر وإرسال ACK وDEVICE_INFO=ADC_NONE كما يوثق القسم9؛ وما زال اختبار end-to-end وWi-Fi/Android endpoint غير مكتملين.


## 8.5 تحقق تكامل ESP32 وتحديد فجوة جهة RP2040 — 2026-11-14

- اكتمل بناء ESP-IDF bridge على CI #1319 (run ID `43604013988`) مع الوظائف الثلاث الأخرى. هذا compile/link للبرنامج فقط، ولا يثبت إرسال GET_INFO فعلياً على UART.
- أضيفت على ESP32 UART task تستخدم UART driver وRX ring buffer وevent queue وFreeRTOS task، وتغذي parser/session وتطلب GET_INFO كل ثانية حتى DEVICE_INFO صالح.
- لا يرسل RP2040 حالياً DEVICE_INFO ولا ينفذ HELLO/GET_INFO أو START/STOP/SET_PROFILE. لذلك لا يوجد handshake أو قياس end-to-end.
- ACK (`TYPE=0x80`) مذكور كنوع في جدول البروتوكول، لكن payload (command echo/status/reason/sequence) لم يُحدد بعد. محلل ESP32 الحالي يقبل DEVICE_INFO وMEASUREMENT فقط؛ أي ACK قبل إضافة decoder سيُعامل كإطار مرفوض وقد يؤدي إلى إبطال DEVICE_INFO وطلبه مجدداً. **لا تضف ACK من RP2040 قبل تثبيت بنية payload واختبار parser على الطرفين.**
- DEVICE_INFO يجب أن يصف ADC المركب فعلياً. لا ترسل metadata ADS8861 إذا لم يكن ADC موجوداً ومهيأ؛ لا نستخدم هوية مرشحة كأنها حقيقة.
- اختبارات C وPython على CI تثبت منطق framing/session على المضيف. لا تثبت UART peripheral أو baud/throughput أو استعادة الأخطاء على اللوحتين.
- الخطوة التالية: تعريف ACK بدقة، ثم تنفيذ command receiver وDEVICE_INFO transmitter على RP2040، وإضافة اختبارات host مشتركة للـencoder/decoder قبل UART loopback منخفض الجهد.



## 8.6 نتيجة CI #1320 — 2026-11-14

اكتملت الوظائف الأربع في CI #1320 على commit `61ab603` بنجاح؛ شملت 45 اختبار Python، واختبار C الصارم للـparser/session، وبناء ESP-IDF، وبناء RP2040 مع UF2 verification. لا يغير ذلك حدود البروتوكول: RP2040 لم ينفذ بعد command receiver أو DEVICE_INFO transmitter، وACK payload غير معرف. لذلك لا يوجد handshake فعلي بين المتحكمين، ولا يجوز اعتبار القياسات متاحة قبل DEVICE_INFO صحيحة من العتاد الحقيقي.


## 9. تنفيذ مستقبل RP2040 وACK — 2026-11-15
- أضيف استقبال UART0 بسرعة921600/8N1 على GP0=TX وGP1=RX في firmware الاختباري؛ اختيار الأرجل مؤقت ويحتاج مطابقة لوحة RP2040-Zero الفعلية وقياس continuity قبل التوصيل.
- يستعمل RP2040 نفس rev_a_parser_feed() المشترك لاستقبال fragmented/noisy commands مع CRC16 وSYNC recovery.
- HELLO وGET_INFO وSTOP وSET_PROFILE(profile 1) لها ACK؛ GET_INFO يرسل DEVICE_INFO بعد ACK.
- DEVICE_INFO الحالي يعلن ADC_NONE بوضوح، لأن ADC غير مركب. لا توجد قياسات ترسل من هذا البرنامج. START مرفوض بسبب غياب مرحلة TX وقفل أمان عتادي، وSELF_TEST غير مدعوم دون ADC.
- CRC32 للجدول profile 1 معرف على ثمانية تأخيرات ns بصيغة uint32 little-endian ويساوي 0x71E6D9DD.
- هذه نقطة تكامل برمجية قابلة للبناء؛ لا تثبت UART loopback أو صحة GP0/GP1 أو وجود ADC أو أداء تناظري.

## 9.1 توحيد مرجع Python مع رسائل التحكم — 2026-11-15

- أضيفت `encode_command/decode_command` لأوامر HELLO وGET_INFO وSTART وSTOP وSET_PROFILE وSELF_TEST، مع فحص طول payload وCRC16.
- أضيفت `encode_ack/decode_ack` بحمولة ثابتة3 بايت: COMMAND_TYPE وSTATUS وREASON؛ ويُفرض أن OK يقترن بـNONE، وأن الرفض/الانشغال/عدم الدعم له سبب غير صفري.
- أصبح `ProtocolStreamDecoder` يقبل أوامر وACK بالإضافة إلى DEVICE_INFO وMEASUREMENT، ويحتفظ باسم `MeasurementStreamDecoder` كاسم توافق قديم.
- أضيفت ADC_NONE إلى جدول metadata المرجعي؛ يمنع تفسير أي sample عند عدم وجود ADC، ويشترط VREF=0.
- CI #1365 (run ID `43724254180`) اجتاز وظيفة `protocol-tests`: 50 اختبار Python ثم C parser/session build/test مع `-Wall -Wextra -Werror -pedantic`. كانت وظائف Android وESP32-S3 وRP2040 قيد التنفيذ وقت التوثيق؛ لا تسجل نجاح CI الكامل قبل اكتمالها.
- لا يثبت هذا اختبار UART loopback أو board-to-board أو وجود ADC مركب.


## 9.2 حالة التنفيذ بعد CI #1371 — 2026-11-15

- ACK v0.1 مثبت بحمولة 3 بايتات: `COMMAND_TYPE` و`STATUS` و`REASON`. يقبل parser تراكيب status/reason المتوافقة فقط؛ OK يتطلب NONE، وأي رفض/انشغال/عدم دعم يتطلب سبباً غير صفري.
- RP2040 يستقبل HELLO وGET_INFO وSTART وSTOP وSET_PROFILE وSELF_TEST على UART0/GP0/GP1 بسرعة921600/8N1 (الأرجل مؤقتة). يرد ACK؛ GET_INFO يرسل DEVICE_INFO بعده.
- DEVICE_INFO الحالي يعلن ADC_NONE مع SAMPLE_FORMAT_UNKNOWN وresolution=0 وinput=UNKNOWN وVREF=0. لذلك لا تقبل session أي MEASUREMENT حتى يعلن ADC مركباً وmetadata صحيحة.
- START مرفوض بسبب TX_NOT_ARMED؛ لا MOSFET ولا ملف ولا interlock عتادي في هذا firmware. STOP يوقف اختبار التوقيت المنطقي فقط.
- ESP32-S3 parser/session وUART task بُنيا على ESP-IDF release-v5.4. الجسر يرسل HELLO ثم GET_INFO ويعيد الطلب حتى وصول DEVICE_INFO، ويعالج ACK ويضع القياسات المقبولة في queue محدودة. UART bridge معطل افتراضياً وGPIO=-1.
- CI #1371 / run ID `43725575113`: 50 اختبار Python ناجح، واختبار C صارم ناجح، وبناء ESP32-S3 وRP2040 وAndroid ناجح. لا يثبت ذلك UART loopback أو الاتصال الفعلي بين اللوحتين.
- لا توجد بعد عينات MEASUREMENT من ADC حقيقي، ولا Wi-Fi/WebServer API. Android يتوقع `GET /status` و`POST /control`؛ الربط بين واجهة الهاتف والجسر لم ينفذ بعد.


## 9.3 تحقق CI #1379 وحدود مسار القياس — 2026-11-17

- CI #1379 / run ID `43884818868` نجح على HEAD `e68714446555172c92f67d81f8132ff66743cd38`؛ 50 اختبار Python نجحت، كما نجح بناء واختبار C parser/session مع التحذيرات الصارمة.
- اختبارات البروتوكول تغطي fragmented/concatenated/noisy/corrupt frames وSYNC recovery، أوامر HELLO/GET_INFO/START/STOP/SET_PROFILE/SELF_TEST، ACK status/reason، وDEVICE_INFO/ADC metadata.
- ESP32-S3 UART task يقبل ACK وDEVICE_INFO وMEASUREMENT عبر parser/session، ويبطل metadata ويعيد GET_INFO بعد أخطاء stream أو DEVICE_INFO غير صالح. قبول MEASUREMENT مشروط بـDEVICE_INFO صالحة وADC غير NONE؛ raw16 محفوظ مع interpreted values محكومة بالـmetadata وVALID_MASK.
- RP2040 يرسل ACK وDEVICE_INFO=ADC_NONE حالياً؛ لذلك لا يرسل MEASUREMENT حقيقية. لا توجد ADS8861 مركبة أو عينات ADC فعلية، ولا UART loopback على لوحتين.
- لا يُغيّر CI الناجح هذه الحدود: build host/compile ليس إثبات baud أو framing أو queue behavior على العتاد، ولا يثبت Wi-Fi أو Android endpoint.
- الخطوة التالية بعد loopback: تركيب ADC والمرجع والحماية المقاسة، ثم MEASUREMENT producer مع sequence/timestamp/profile/flags وraw16، واختبار round-trip عبر C/Python قبل تمريرها إلى Android.


## 9.5 مراجعة الحالة الفعلية — 2026-11-19

- جهة RP2040 تنفذ command receiver على UART0، وترد ACK على HELLO/GET_INFO/STOP/SET_PROFILE/START/SELF_TEST. START مرفوض بـTX_NOT_ARMED، وGET_INFO يرسل DEVICE_INFO=ADC_NONE؛ هذا سلوك firmware برمجي، وليس UART loopback على لوحة فعلية.
- جهة ESP32-S3 تحتوي C parser/session ومهمة UART تستقبل ACK وDEVICE_INFO وMEASUREMENT، وتبطل metadata وتطلب GET_INFO مجدداً بعد أخطاء stream. الجسر معطل افتراضياً وGPIO TX/RX غير معينين حتى مطابقة لوحة N16R8.
- PIO ADS8861 موجود في `ads8861_capture.pio` و`ads8861_capture.c`، مع GP8/GP9/GP10 وDMA وثماني نوافذ. لكنه معطل افتراضياً عبر `ENABLE_ADS8861_CAPTURE=0`؛ لا توجد لوحة ADC موصولة أو قياسات فعلية.
- لا يوجد حالياً MEASUREMENT producer يرسل sweep عبر UART؛ عند تفعيل المسار الاختباري، عينات RAW16 تُطبع عبر USB debug فقط. لا توجد سلسلة ADC→UART→ESP32→Wi-Fi→Android.
- يجب أن تبقى DEVICE_INFO=ADC_NONE حتى تركيب ADC فعلياً والتحقق من تغذيته ومرجعه ونمط دخله. لا تعلن ADS8861 أو VREF مرشحاً على أنه حقيقة مركبة.
- لا تخلط DD32 baseline مع نماذج Mono Spiral القديمة؛ لا تُستخدم قيم L/R/clamp المستخرجة من نموذج Mono Spiral لحسابات DD32.

## 9.4 نقطة تدقيق التكامل — 2026-11-18

- لم يتغير تنسيق UART binary v0.1 أو CRC16 أو بنية DEVICE_INFO في هذا التحديث.
- RP2040 الحالي يعلن ADC_NONE؛ لذلك لا يجوز إرسال أو قبول MEASUREMENT حقيقي حتى تركيب ADC وإعلان ADC_MODEL_ID وSAMPLE_FORMAT_ID وVREF والـinput mode المطابقة.
- ESP32 parser/session موجودان، لكن لا يوجد بعد end-to-end stream من ADC إلى UART ثم Wi-Fi/Android. لا تعتبر نجاح اختبارات decoder بديلاً عن اختبار اللوحتين.
- CI #1418 على `e44d5f7` انتهى بـstartup_failure قبل إنشاء أي Job؛ آخر تحقق كامل ناجح يظل CI #1379 على `e687144`، ولا يسجل هذا التحديث نجاحاً جديداً للبناء.


## 9.6 تدقيق محاذاة RAW16 لواجهة ADS8861 — 2026-11-19

- خرج ADS8861 متسلسل MSB-first؛ لذلك يجب أن يستخدم RP2040 PIO اتجاه IN shift-left مع autopush=16 حتى تبقى الكلمة الأصلية في ISR[15:0] دون عكس ترتيب البتات.
- صُحح الإعداد من shift-right إلى shift-left في ads8861_capture.c، وأضيف اختبار static guard بنمط 0xA55A. استخراج DMA الحالي capture_buffer[i] & 0xFFFF أصبح متوافقاً مع هذا الاتجاه.
- هذا يثبت اتساقاً برمجياً/حسابياً فقط؛ لا توجد قراءة ADC فعلية أو loopback أو قياس logic-analyzer حتى الآن. يبقى DEVICE_INFO=ADC_NONE وENABLE_ADS8861_CAPTURE=0 حتى تركيب ADC والتحقق منه.


## 9.7 ربط MEASUREMENT بهوية جدول التوقيت — 2026-11-19

- يجب أن يطابق MEASUREMENT.profile_id قيمة DEVICE_INFO.active_profile_id؛ اختلافهما يعني أن توقيتات النوافذ غير معروفة لهذه العينة، لذلك ترفضها جلسة ESP32-S3 بدلاً من تفسيرها بملف خاطئ.
- أضيفت نتيجة REV_A_SESSION_PROFILE_MISMATCH وعدّاد رفض، كما يحمل كل سجل مقبول profile_crc32 وinfo_generation إلى جانب ADC metadata.
- أضيف اختبار C يثبت رفض profile mismatch وقبول profile المطابق مع حفظ CRC. لا توجد نتيجة CI ناجحة لهذا التغيير حتى الآن، ولا يثبت الاختبار البرمجي اتصال اللوحتين.


## 9.8 مراجعة جلسة القياس ونتيجة CI — 2026-11-20

- HEAD الحالي d17a0f3d5077a29299b45e94c1b67f87a1b901d7 يتضمن رفض MEASUREMENT عندما لا يطابق profile_id قيمة DEVICE_INFO.active_profile_id، ويضيف profile_crc32 وinfo_generation إلى سجل القياس المقبول.
- CRC32 للـprofile 1 ما زال معرفاً في firmware الحالي على ثمانية تأخيرات ns بصيغة uint32 little-endian؛ القيمة الموثقة 0x71E6D9DD. لا تغيّر تفسير CRC أو نسخته دون تحديث الطرفين والاختبارات.
- RP2040 يعلن حالياً ADC_NONE وSAMPLE_UNKNOWN وresolution=0 وVREF=0. لا يوجد MEASUREMENT producer حقيقي من ADC؛ لذلك أي عينات فعلية تبقى غير متاحة.
- PIO ADS8861 موجود لكنه معطل افتراضياً بـENABLE_ADS8861_CAPTURE=0. تصحيح shift-left واختبار 0xA55A يثبتان اتساقاً برمجياً فقط، لا قياس DOUT/SCLK/CONVST على لوحة.
- CI #1802 و#1803 على HEAD أعلاه انتهيا بـstartup_failure. #1803 لم ينشئ أي Job أو artifact؛ لا يمكن استخراج job logs من تشغيل لم يبدأ jobs. لا يسجل نجاح build جديد.
- لا يبدأ UART loopback إلا بعد مراجعة pinout الفعلي والجهود المشتركة والأرضي و3.3V، وباختبار منخفض الجهد. لا تُوصل مرحلة TX أو ملف قدرة.


## 9.7 توثيق معامل اتجاه PIO بعد مراجعة Pico SDK — 2026-11-21

القيمة الأولى في `sm_config_set_in_shift(c, shift_right, autopush, push_threshold)` هي `shift_right`: **true تعني يميناً، وfalse تعني يساراً**. لذلك إعداد ADS8861 ذي DOUT من نوع MSB-first هو `sm_config_set_in_shift(&capture_config, false, true, 16u)`. بعد 16 بت تصبح الكلمة الأصلية في ISR[15:0] ويظل حفظ RAW16 دون تغيير. لا تفسر قيمة true على أنها shift-left.

تم تصحيح الكود واختبار التوقيت ليفرضا هذا التعاقد. التصحيح برمجي فقط؛ ADC capture ما زال معطلاً افتراضياً، وDEVICE_INFO يعلن ADC_NONE إلى حين تركيب ADC وإجراء loopback وقياس فعلي.

## 9.8 نتيجة CI #2090 وحدود جلسة القياس — 2026-11-24

- CI #2090 / run ID `45405060500` على HEAD `d86d35dcc786b631ad5ae6a94446474efc25dfde` نجح في `protocol-tests`، بما فيها بناء واختبار C parser/session بخيارات تحذير صارمة، كما نجح بناء RP2040 وESP32-S3.
- هذا يثبت اتساق parser/encoder/session على الاختبارات البرمجية، ولا يثبت نقل UART على لوحتين فعليتين.
- RP2040 ما زال يرسل ACK وDEVICE_INFO فقط عند الطلب؛ DEVICE_INFO يعلن `ADC_NONE` و`SAMPLE_UNKNOWN` وresolution=0 وVREF=0. لا يوجد MEASUREMENT producer من ADC.
- ESP32 يقبل DEVICE_INFO الصحيح ويغلق بوابة MEASUREMENT عند غياب ADC metadata أو اختلاف profile. جسر UART نفسه معطل افتراضياً ولا توجد أرجل ESP32 مثبتة.
- لا تُفسر أو تحفظ عينات ADC فعلية قبل تركيب ADC وإعلان `ADC_MODEL_ID` و`SAMPLE_FORMAT_ID` وresolution وinput mode وVREF المطابقة.
- الخطوة التالية: بعد تحديد أرجل اللوحتين، نفّذ UART loopback منخفض الجهد وتحقق من HELLO/ACK/GET_INFO/DEVICE_INFO وعدادات الأخطاء؛ ثم أضف MEASUREMENT producer خلف شرط تركيب ADC واختبارات C/Python مشتركة. لا تُنشئ بيانات قياس وهمية.



## 9.9 تحقق نطاق المرجع في DEVICE_INFO — 2026-11-24

- اكتُشف أن النسختين C وPython كانتا تتحققان من تطابق ADC_MODEL_ID/SAMPLE_FORMAT_ID/resolution/input mode، لكنهما تقبلان أي ADC_VREF_UV غير صفري، بما في ذلك قيم خارج الحدود الكهربائية للطراز.
- أضيف تحقق متطابق في C وPython: ADS8861/ADS8860=2.5–5.0V، ADS7054=AVDD 1.65–3.6V، AD7980=REF 2.4–5.1V. الصفر يظل sentinel للمرجع غير المعروف مع ADC مركب، بينما ADC_NONE يشترط الصفر.
- أضيفت اختبارات الحدود الدنيا/العليا، والقيم خارج المجال، وصفر المرجع، وCRC صحيح مع VREF غير صالح. هذا يمنع تفسيراً فيزيائياً خاطئاً للعينات ولا يثبت قياس VREF فعلياً.


## 9.10 نتائج التحقق المتزامن بعد CI #2092 — 2026-11-24

- نجحت 92 اختبارات Python في البروتوكول وبوابات السلامة والتوقيت وUF2؛ ونجح بناء C parser/session مع التحذيرات الصارمة.
- اختبارات VREF model-specific الجديدة اجتازت حدود ADS8861/ADS8860 وADS7054 وAD7980، بما في ذلك رفض القيم خارج المجال وصفر المرجع كـunknown sentinel.
- نجاح CI لا يعني أن DEVICE_INFO الحالي يعلن ADC فعلياً؛ RP2040 ما زال يعلن ADC_NONE، ولا يوجد MEASUREMENT producer أو UART loopback.


## 9.11 تحقق البروتوكول بعد CI #2093 — 2026-11-24

- CI #2093 / run ID `45409935952` نجح في `protocol-tests`: 92 اختبار Python، ثم بناء واختبار C parser/session مع `-Wall -Wextra -Werror -pedantic`.
- غطت النتيجة CRC وcommand/ACK وDEVICE_INFO وADC metadata gates وRAW16 preservation وsigned sample formats وSYNC recovery.
- طبقة C في ESP32 تقبل DEVICE_INFO بعد التحقق من طراز ADC وصيغة العينة والدقة ونمط الدخل وVREF؛ ثم لا تقبل MEASUREMENT إلا بعد هوية ADC صالحة وتطابق profile. هذه نتيجة اختبارات برمجية وليست UART loopback.
- RP2040 ما زال يرسل ACK وDEVICE_INFO فقط عند الطلب؛ DEVICE_INFO الفعلي في firmware يعلن ADC_NONE وSAMPLE_UNKNOWN وresolution=0 وVREF=0. لا يوجد ADC MEASUREMENT producer، ولا يجوز تحويل مخرجات الاختبار أو USB log إلى عينات قياس.
- ESP32 UART bridge مبني لكنه disabled افتراضياً؛ GPIO غير معينة، ولا يوجد loopback على اللوحتين.
- [CI #2093](https://github.com/Khaledserdani/IslamDetector/actions/runs/45409935952). القبول التالي: تثبيت pinout اللوحتين من المخططات الفعلية، ثم اختبار UART منخفض الجهد، وبعد تركيب ADC والحماية فقط يُفعّل مسار الالتقاط ويُختبر RAW16 ميدانياً.


## 9.12 تحقق البروتوكول وسياسة HTTP — CI #2100 — 2026-11-25

- نجح `protocol-tests` في CI #2100 / run ID `45629014852` على commit `b7d0515b0cb0cf193b642aa3af74e22e72741059`.
- نجحت 92 اختبارات Python، وبناء واختبار C protocol/session بخيارات `-Wall -Wextra -Werror -pedantic`، واختبار سياسة أوامر HTTP.
- هذا يثبت اختبارات parser/session وسياسة START/STOP/CALIBRATE على المضيف فقط. لا يثبت UART بين اللوحتين، أو DEVICE_INFO فعلياً من RP2040 بعد تركيب ADC، أو إرسال MEASUREMENT حقيقي.
- يظل RP2040 يعلن ADC_NONE ولا ينتج MEASUREMENT، وESP32 UART bridge معطل افتراضياً وGPIO غير معينة.
- [CI #2100](https://github.com/Khaledserdani/IslamDetector/actions/runs/45629014852)



## 9.13 تأكيد بروتوكول Rev A على رأس PR الحالي — CI #2103 — 2026-11-25

- نجح `protocol-tests` في CI #2103 / run ID `45630001149` على commit `342d4d439caa337ec6f00d6cfbf5b55d243f35d4`.
- اجتازت 92 اختبارات Python، وبناء/اختبار C parser/session، واختبار سياسة HTTP الآمنة.
- لا يزال هذا تحققاً برمجياً على المضيف؛ لا يثبت UART loopback أو DEVICE_INFO من لوحة فعلية أو MEASUREMENT من ADS8861.
- DEVICE_INFO في RP2040 ما زال ADC_NONE، ولا يوجد MEASUREMENT producer. لا تفسر أو تحفظ عينات حقيقية قبل تركيب ADC والتحقق من metadata والـVREF.
- [CI #2103](https://github.com/Khaledserdani/IslamDetector/actions/runs/45630001149)



## 9.14 ربط حالة UART وDEVICE_INFO بواجهة الهاتف — CI #2108 — 2026-11-25

- GET /status في ESP32-S3 يقرأ snapshot من rev_a_uart_bridge_get_status() ويعرض uart_running وdevice_info_valid وبيانات ADC المعلنة.
- لا تعرض هوية DEVICE_INFO على أنها صالحة إذا كان UART متوقفاً؛ ويظل adc_present=false عند ADC_NONE.
- measurement_available=false وtx_armed=false وقراءات القياس null حتى إضافة MEASUREMENT producer ومستهلك/تحليل فعلي واعتماد interlock.
- Android يعرض حالة RP2040/ADC لكنه لا يفتح زر البدء أو المعايرة اعتماداً على وجود DEVICE_INFO فقط.
- أضيفت اختبارات C لحالات UART disabled، وADC_NONE، وهوية ADC صحيحة مع غياب pipeline، وسعة JSON القصيرة.
- CI #2108 / 45636028184: 92 Python tests، C parser/session، HTTP status/policy tests، Android APK، RP2040 UF2، وESP32-S3 build/link نجحت.
- هذا تحقق برمجي فقط؛ لا UART loopback أو DEVICE_INFO فعلي من اللوحة أو ADC capture أو Wi-Fi/HTTP مادي.


## 14. تحقق البروتوكول على HEAD #2118 — 2026-11-27

- اجتازت وظيفة `protocol-tests` في CI #2118 عدد 94 اختبار Python، ثم strict compile/test لطبقتي C parser/session وسياسة HTTP.
- ESP32 bridge يرسل HELLO عند البدء، ويعيد GET_INFO كل ثانية تقريباً إلى أن تصل DEVICE_INFO صحيحة. يقبل ACK بشكل منفصل، ويتحقق من ADC metadata قبل إعلان الهوية.
- session لا يقبل MEASUREMENT إلا بعد DEVICE_INFO صالح، ومع ADC model غير ADC_NONE، وصحة شكل العينة، وتطابق profile_id. تُفسر raw16 وفق SAMPLE_FORMAT_ID وADC_RESOLUTION_BITS؛ ADS8861 يستخدم two's-complement.
- RP2040 firmware الحالي يرسل ACK ثم DEVICE_INFO عند GET_INFO، لكنه يعلن ADC_NONE وVREF=0. أمر START يظل مرفوضاً.
- لا يوجد حالياً MEASUREMENT producer من عينات ADS8861 فعلية؛ وجود encoder/parser وmeasurement queue لا يعني أن البيانات تُنتج أو تُرسل. PIO capture معطل افتراضياً.
- هذه نتائج اختبارات برمجية آلية، وليست UART loopback أو قياساً كهربائياً أو إثباتاً لصحة التوقيت على لوحة فعلية.

[CI #2118](https://github.com/Khaledserdani/IslamDetector/actions/runs/45845552509)

## 9.15 تحقق البروتوكول على CI #2123 — 2026-11-28

- نجحت 94 اختبارات Python على HEAD `255845a668a49bd4008d88e93c3b09f8591ba5a5`، ثم نجح بناء واختبار C parser/session وسياسة HTTP مع `-Wall -Wextra -Werror -pedantic`.
- الاختبارات تغطي CRC، fragmented/concatenated/noisy/corrupt stream recovery، HELLO/GET_INFO/ACK/DEVICE_INFO، قيود ADC metadata، حفظ RAW16، وتفسير signed formats.
- ADS7054 metadata الصحيحة هي differential input، 14-bit، two's-complement؛ حقل `ADC_VREF_UV` يحمل AVDD لأنه المرجع الداخلي للطراز، ضمن 1.65–3.6V. هذا متسق مع كود C/Python الحالي.
- ملاحظة مهمة: نجاح metadata validation لا يعني أن RP2040 يعلن ADS7054 أو ينتج عينات؛ Firmware الحالي ما زال يرسل DEVICE_INFO بقيمة ADC_NONE، ولا توجد MEASUREMENT producer. لا تُفسر أي عينة قبل تركيب ADC والتحقق من هوية الطراز والمرجع.
- واجهة ADS7054 التسلسلية ليست واجهة ADS8861؛ دعم metadata لا يعني أن PIO driver الحالي يدعمه.

[CI #2123](https://github.com/Khaledserdani/IslamDetector/actions/runs/46150043671)

## 9.16 نقل دفعات RAW16 إلى Android مع كشف الفجوات — 2026-12-10

أضيف مسار HTTP منفصل للعينات الخام لأن `GET /status` يعرض أحدث Sweep فقط ولا يصلح وحده لجمع كل Sweeps عند معدل أعلى من معدل polling:

- `GET /measurements?has_cursor=0|1&after_sequence=N&limit=16` يعيد صفحة مرتبة من الإطارات المقبولة بعد N.
- `limit` المسموح من 1 إلى 16؛ الافتراضي 16. كل صفحة تستخدم HTTP chunked response لتجنب تجميع JSON كبير داخل ذاكرة/مكدس الخادم.
- ESP32 يحتفظ بحلقة تاريخية من 256 `rev_a_session_measurement_t`؛ عند امتلائها يستبدل الأقدم ويزيد عداد overwrite.
- الرد يحتوي `after_sequence` و`latest_sequence` و`count` و`more_available` و`gap_detected` و`info_generation` ومصفوفة `measurements`.
- كل عنصر يحمل `raw_sequence` و`raw_timestamp_us` و`raw_info_generation` وprofile/CRC/flags/pulse metadata وsentinel fields للجهد/التيار/الحرارة و`raw_valid_mask` و`raw_samples[0..7]`.
- `gap_detected=true` إذا تم تجاوز تسلسل بعد المؤشر، أو إذا امتلأت الحلقة وتم استبدال عناصر قبل أول قراءة للعميل. هذا تنبيه فقد، وليس محاولة لإعادة بناء عينات مفقودة.
- الحلقة تُصفّر عند فقد/تجديد DEVICE_INFO، وكل عنصر يجب أن يطابق `info_generation` الحالي. Android يتحقق من الجيل بين /status والدفعات قبل حفظها.
- Android يطلب صفحات متتالية بحد أقصى 16 صفحة في دورة polling، ويخزن RAW16 في جدول مستقل `raw_sweeps` (SQLite schema v5) مع metadata والـsentinels. CSV يصدّر صفوف RAW منفصلة عن readings التحليلية.
- مؤشر Android لا يتقدم بعد فشل كتابة SQLite؛ ينتظر اكتمال كتابات الصفحة ويعيد الطلب انطلاقاً من آخر سجل محفوظ. رفض البيانات غير الصالحة لا يحوّلها إلى قراءة تحليلية.

**ميزانية الاحتفاظ (حسابية لا مقاسة):** 256 Sweep ÷ 100 Sweep/s = 2.56s تقريباً. مع polling كل 2s توجد مهلة اسمية 0.56s فقط للتأخر/إعادة الاتصال. إذا تجاوز المصدر 128Hz أو تأخر العميل أكثر من مدة الحلقة، يمكن أن تظهر `gap_detected=true`؛ يلزم حينها زيادة الحلقة أو استخدام stream أكثر مباشرة بعد قياس الذاكرة ومعدل البيانات.

**حدود مهمة:**
- /measurements ينقل البيانات الخام ولا يفعّل `measurement_available`.
- `signal` و`confidence` و`depth_cm` تبقى null، و`measurement_available=false`.
- لا ADC أو TX حقيقي في الوضع الافتراضي: DEVICE_INFO يظل ADC_NONE وبوابات capture/physical TX تظل مغلقة.
- هذا وصف لتنفيذ المصدر؛ لا يوجد CI ناجح على HEAD الذي أضافه حتى الآن، ولا اختبار UART/HTTP أو Android على لوحات فعلية.

### 9.16.1 صلاحية cursor مستقلة عن sequence — تصحيح 2026-12-10

قيمة sequence هي uint32 كاملة؛ لذلك الصفر قيمة صالحة (أول Sweep بعد التشغيل) ويظهر مجدداً بعد الالتفاف من UINT32_MAX إلى صفر. لا يجوز اعتبار after_sequence=0 وحده دليلاً على عدم وجود cursor.

- `has_cursor=0`: عميل جديد/لا سجل محفوظ؛ أرسل كل السجلات المحتفظ بها بما فيها sequence=0، وأعلن gap إذا سبق أن استبدلت الحلقة سجلات.
- `has_cursor=1&after_sequence=0`: الصفر مؤشر صالح بالفعل؛ أرسل فقط السجلات التي تأتي بعده وفق مقارنة modulo-uint32.
- HTTP يرفض has_cursor خارج {0,1}. Android يستعيد الصلاحية والقيمة وجيل DEVICE_INFO من SQLite.
- مفتاح عدم التكرار في SQLite هو (sequence, device_timestamp_us, device_info_generation) حتى لا تتصادم جلسات RP2040 بعد إعادة التشغيل.
- كشف الفجوة يشمل تجاوز أقدم سجل بعد المؤشر، overwrite قبل بدء العميل، وكذلك فجوات داخل الحلقة نفسها نتيجة إسقاط UART queue frame. المقارنة تستخدم نصف مدى uint32 لتكون wrap-aware.

### 9.16.2 معرّف جلسة ESP32 ومنع تصادم السجلات بعد إعادة التشغيل — 2026-12-10

لأن sequence وtimestamp وDEVICE_INFO generation قد تعود إلى قيم سابقة بعد إعادة تشغيل اللوحتين، أضيف `measurement_session_id` عشوائي 64-bit يُنشأ عند بدء جسر ESP32. يرسل كقيمة hex من 16 خانة في `/status` وفي رأس كل استجابة `/measurements`.

- Android يشترط أن يطابق session ID الموجود في كل صفحة قيمة `/status` قبل حفظ عناصرها.
- SQLite schema v5 يخزن `bridge_session_id` كنص hex، ويستخدم مفتاح عدم تكرار: `(bridge_session_id, device_info_generation, sequence, device_timestamp_us)`.
- عند ترقية السجلات الأقدم، يعطى القديم session ID صفرياً كهوية تاريخية، ولا يتصادم مع جلسة جديدة ذات معرف عشوائي.
- مؤشر الاستئناف يستعيد sequence وtimestamp وDEVICE_INFO generation وbridge session ID. أي تغير في الجلسة أو generation يبطل cursor القديم ويبدأ قراءة جديدة.
- نتيجة `insertWithOnConflict` السالبة لا تعتبر نجاحاً تلقائياً؛ يتحقق التطبيق من وجود السجل المطابق للمفتاح المركب، وإلا يتعامل مع ذلك كفشل تخزين ولا يتقدم cursor.

هذا يحسن idempotency وإعادة التشغيل برمجياً، لكنه لا يعوض عن اختبار انقطاع/إعادة تشغيل فعلي للوحتي ESP32 وRP2040 أو اختبار Android runtime.


## 14. Producer sequence epoch — rollover مقابل إعادة تشغيل RP2040

يبدأ عداد `raw_sequence` في Firmware RP2040 من الصفر بعد إعادة تشغيل المتحكم، بينما قد يبقى جسر ESP32 قيد التشغيل. لذلك لا يكفي استخدام المقارنة العددية العادية أو اعتبار كل رجوع في sequence خطأً.

قواعد v0.1 الحالية في session decoder:
1. الزيادة الموجبة ضمن حساب modulo 2^32 مقبولة؛ الانتقال `0xFFFFFFFF → 0` rollover طبيعي ولا يبطل الجلسة.
2. إعادة نفس sequence بالضبط ضمن جلسة المصدر نفسها تُرفض كـduplicate ولا تدخل history.
3. رجوع غير أمامي خارج مجال نصف العداد (modular delta ≥ 0x80000000) يُعامل كإعادة تشغيل للمصدر/producer epoch rollback: تبطل طبقة session هوية DEVICE_INFO، وتُمسح history، ويُطلب GET_INFO جديد قبل قبول أي MEASUREMENT.
4. قبول DEVICE_INFO جديد يبدأ producer sequence epoch جديداً ويعيد تهيئة last_sequence tracking. يزداد info_generation؛ تطبيق Android يكتشف ذلك ويعيد cursor إلى بداية epoch.
5. فقد عينات وسطية مع استمرار العداد الأمامي لا يبطل الهوية؛ يظهر كـsequence gap في history/HTTP batch بدلاً من تفسيره كإعادة تشغيل.

النتيجة البرمجية يجب أن تظل محافظة: لا تحفظ عينة بعد rollback حتى يعاد التحقق من DEVICE_INFO، ولا تحول RAW16 إلى depth أو classification. اختبارات C تغطي duplicate وnormal rollover وproducer rollback، لكن يلزم أيضاً اختبار reset حقيقي للوحة RP2040 وهي متصلة بجسر ESP32 ثم التحقق من GET_INFO/HTTP cursor/SQLite session migration.

**تنبيه:** sequence وحده لا يكشف إعادة تشغيل RP2040 إذا لم يُرسل أي Measurement بعد إعادة التشغيل. أثناء الالتقاط الفعلي ينبغي إضافة boot/session nonce من RP2040 إلى DEVICE_INFO في إصدار بروتوكول لاحق، أو اعتماد heartbeat/reconnect موثق، قبل اعتبار اكتشاف إعادة التشغيل شاملاً لكل حالات reset.
