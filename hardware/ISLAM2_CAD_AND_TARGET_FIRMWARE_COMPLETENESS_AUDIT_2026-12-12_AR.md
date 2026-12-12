# تدقيق اكتمال ملفات CAD وFirmware العتادي — ISLAM NEXTGEN

**التاريخ:** 12 ديسمبر 2026  
**رأس التدقيق:** `636e0d4530114deb2c73f2fe510952e5b98e2c6f`  
**الحالة:** جرد بنيوي للمستودع؛ ليس اختباراً كهربائياً ولا إثبات تصنيع.

## 1. نتيجة فحص المستودع

فُحص Git tree بصورة recursive على الرأس أعلاه:
- إجمالي الملفات/المداخل في الشجرة: 444.
- مداخل تحت hardware/firmware/tools: 95.
- ملفات CAD أصلية من KiCad: **صفر**.
- ملفات PCB layout (KiCad/Altium/Eagle/غيرها): **صفر**.
- ملفات Gerber/Excellon أو drill outputs: **صفر**.
- ملفات STM32CubeMX `.ioc`: **صفر**.
- ملف SPICE واحد فقط: `hardware/spice/ISLAM2_TX_CLAMP_1MM_FIRST_ORDER_TEMPLATE.cir`.
- لا يوجد مشروع KiCad فيه schematic أو PCB أو project file.

لذلك فإن أي وصف سابق لـschematic أوPCB بأنها موجودة أو مصنعة سيكون غير صحيح. توجد وثائق معمارية ومذكرات اختيار ونموذج transient أولي فقط.

## 2. حالة Firmware

### STM32G474
الملفات الموجودة:
- `firmware/stm32g474/Core/Inc/pi_safety_core.h`
- `firmware/stm32g474/Core/Src/pi_safety_core.c`
- `firmware/stm32g474/tests/host/test_pi_safety_core.c`
- `firmware/stm32g474/tests/host/test_tx_locked_by_default.c`

هذه نواة C محمولة لإدارة حالات التشغيل والـinterlocks المنطقية. لم يظهر في جرد الفرع:
- مشروع STM32CubeIDE/CMake كامل أو ملف `.ioc`.
- HAL/CMSIS startup/linker/build target لـSTM32G474RE.
- تهيئة سجلات HRTIM1 وCOMP1 وDAC3 وADC1/ADC2 وDMA.
- كود ربط خرج COMP1 إلى HRTIM Fault4.
- تعيين أرجل MCU الفعلي، safe GPIO states وgate driver output.
- اختبار board-level أو fault injection على NUCLEO/PCB.

**القرار:** لا توصف نواة C الحالية بأنها Firmware STM32 جاهز للتركيب. وظيفتها الآن منطق آمن قابل لاختبار المضيف فقط، وقفل الإنتاج الافتراضي يبقى فعالاً.

### ESP32-S3
يوجد مشروع ESP-IDF في `firmware/esp32s3` مع ملفات Wi-Fi API وواجهة السلامة واختبارات المضيف. هذا لا يكمل Firmware المتحكم STM32؛ يبقى ESP32 رابط Wi-Fi/تحديث/telemetry وليس مولد توقيت TX.

## 3. حالة CAD/SPICE

الموديل الوحيد الموجود:
`hardware/spice/ISLAM2_TX_CLAMP_1MM_FIRST_ORDER_TEMPLATE.cir`

عنوان الملف ومحتواه يوضحان أنه template تحليلي أولي، وليس نموذجاً مصنعياً مكتملاً؛ لا يمثل gate driver الحقيقي أو comparator/latch أو كل parasitics، ولا يعد نتيجة محاكاة أو اعتماد MOSFET/TVS.

لا توجد حتى الآن:
- schematic TX مع Kelvin sense وINA293A1 وCOMP1/HRTIM.
- schematic AFE كاملة بمسارات low-gain/high-gain/bucking/recovery.
- power tree/rails sequence/BMS/fuse/charger.
- schematic NUCLEO/ESP32/connector wiring.
- PCB أو BOM مولدة من CAD.
- ERC/DRC reports أو SPICE transient/thermal report مغلقة.

## 4. ترتيب العمل الإلزامي من هنا

1. **قفل واجهة الحماية أولاً:** تحديد footprint وحزمة INA293A1، شبكة Kelvin shunt، تغذية amplifier، DAC3 threshold conditioning، PB1/COMP1، fault polarity/latch وdefault-off.
2. **إنشاء مشروع KiCad حقيقي** بفصل hierarchy إلى:
   - 00_TOP_LEVEL_AND_CONNECTORS
   - 01_POWER_TREE_AND_PROTECTION
   - 02_TX_SWITCH_CLAMP_CURRENT_SENSE
   - 03_RX_LOW_GAIN_AND_RECOVERY
   - 04_RX_HIGH_GAIN_BUCKING_AND_ADC
   - 05_STM32G474_CONTROLLER
   - 06_ESP32S3_WIFI_AND_UPDATE
3. **إكمال رمز/footprint والتحقق من المصنعين:** لا نضيف part إلى BOM لمجرد توفر symbol. كل part يحتاج MPN وpackage وrating وdatasheet ورقم footprint موثوق.
4. **ERC أولي** بعد complete net naming/power flags/connector pinout، ثم مراجعة منفصلة قبل DRC.
5. **SPICE transient** للـTX مع نماذج MOSFET/driver/TVS/diode الفعلية والـparasitics، ثم thermal/SOA.
6. **Firmware STM32 target**: توليد مشروع HAL/LL قابل للبناء، وضبط COMP/DAC/HRTIM fault hardware أولاً بخرج TX معزول/disabled، ثم ADC/DMA/recovery. Host core يبقى fail-closed.
7. **بناء ومراجعة مستقلان**: firmware static checks + compile target، KiCad ERC/DRC، SPICE/thermal reports، ثم إصدار BOM/PCB بعد الموافقة الهندسية.

## 5. حالة الاعتماد

| البند | الحالة |
|---|---|
| المعمارية والقرارات البحثية | موثقة |
| نموذج هندسة الملف واختبارات Python | موجودة؛ تحليلات فقط |
| نموذج TX clamp SPICE | template أولي فقط |
| STM32 portable safety core | موجود ويجتاز host tests |
| STM32G474 target firmware | غير موجود/غير مكتمل |
| ESP32-S3 IDF project | موجود؛ منفصل عن توقيت TX |
| KiCad schematic | غير موجود |
| PCB/Gerber | غير موجود |
| BOM شراء نهائية | غير موجودة |
| قطع فعلية/مخزون | صفر |
| قياسات كهربائية/اختبارات ميدانية | لا توجد |

**القرار:** لا يصدر أمر شراء ولا يوصف المشروع بجهاز جاهز قبل إكمال مشروع CAD حقيقي وtarget firmware وERC/DRC وSPICE/SOA/thermal وقياسات limited-energy. لا نختلق ملفات CAD شكلية لرفع نسبة الاكتمال.


## 6. تدقيق واجهة INA293 إلى PB1 — إضافة12 ديسمبر 2026

- يجب تغذية INA293A1 مبدئياً من5V إذا أردنا مطابقة جهد التغذية في جدول خصائص offset/gain؛ common-mode والـsense voltage عند التطبيق مختلفان عن شروط الجدول ويحتاجان قياساً.
- PB1/COMP1_INP في STM32G474 يعمل ضمن مجال VDDA؛ خرج amplifier gain20 على shunt20mΩ يصل 2V عند5A لكنه قد يتجاوز3.3V بعد نحو8.25A.
- يلزم تصميم وحساب overrange protection قبل PB1؛ لا يوصل خرج5V push-pull amplifier مباشرة إلى COMP pin دون network input protection.
- يجب أن تختبر الواجهة المقترحة delay, clamp recovery, injection current, false/missed trips. لا تعتمد diode clamp مباشرة إلى rail قبل حساب injection/rail rise.
