# Firmware إسلام 2 — ESP32-S3
**الحالة:** هيكل Firmware أولي مع آلة حالات سلامة قابلة لاختبار المضيف. ليس Firmware تشغيل الكاشف النهائي.

## ما أُنشئ
- مشروع ESP-IDF مبدئي للهدف ESP32-S3.
- آلة حالات PI: SAFE_IDLE → ARMED → TX_ACTIVE → CLAMPING → RECOVERY → RX_SAMPLING → PROCESSING.
- قفل أعطال يمنع إعادة التسليح قبل تحقق شروط إعادة الضبط.
- فصل TX وتعطيل RX عند الخطأ، مع طلب clamp إذا كان تيار الملف قد يبقى.
- اختبار fail-closed: max_pulse_us=0 يمنع التسليح.
- لا توجد أرقام GPIO أو إعدادات قدرة افتراضية.

## ما لم يُنفذ بعد
- HAL فعلي للـGPIO/LEDC/RMT/ADC/DMA والمؤقتات العتادية.
- Driver وMOSFET وclamp ودارة تحويل الملف المشترك TX/RX.
- قياس تيار النبضة وجهد الملف وحرارة مرحلة القدرة.
- توقيت blanking/recovery ونوافذ ADC المحسوبة من نموذج transient.
- نقطة وصول Wi-Fi محلية وخادم HTTP بعقد `/status /surface /depth /reset /shutdown`؛ قراءات السطح والعمق تبقى invalid حتى تنفيذ ADC والمعايرة.
- watchdog وتحديث Firmware آمن مع rollback.
- pin map وBOM النهائيان.

## قفل السلامة الحالي
يبدأ app_main بقيمة حد نبضة تساوي صفراً عمداً، ولا يهيئ مخارج قدرة. لا تزل هذا القفل ولا تضف أرقام GPIO أو قيم نبضات تشغيلية قبل إغلاق حسابات القدرة والحماية ومراجعة الدارة.

## اختبارات المضيف
من جذر المستودع:
```sh
cc -std=c11 -Wall -Wextra -Werror firmware/esp32s3/main/islam2_pi_safety.c firmware/esp32s3/host_tests/test_pi_safety.c -o /tmp/islam2_pi_safety_test
/tmp/islam2_pi_safety_test
```
حد 150 µs في اختبار المضيف مثال لمنطق البرنامج فقط، وليس إعداداً صالحاً لتشغيل الملف.


## نتائج البناء الحالية
- Host safety FSM tests: PASS، 11 اختباراً، run `47688619858` (2026-12-06)، مع فحص RX الذي يشترط التيار الصفري وسلامة حساس التيار.
- ESP-IDF 5.3.1 ESP32-S3 build: SUCCESS، run `47688619869` (2026-12-06).
- هذه نتائج بناء واختبارات برمجية فقط؛ لا يوجد اختبار على لوحة فعلية أو دارة قدرة، وTX ما زال مقفلاً في `app_main`.


## واجهة Wi-Fi الحالية — برنامج فقط
- SSID الافتراضي: `ISLAM2-SETUP`
- كلمة المرور الافتراضية: `Islam2-Setup-2026` (غيّرها قبل الاستخدام الميداني).
- عنوان ESP32-S3: `192.168.4.1`
- المسارات: `GET /status`, `GET /surface`, `GET /depth`, `POST /reset`, `POST /shutdown`.
- `/surface` و`/depth` يعيدان `valid:false` عمداً؛ لا يوجد ADC أو ملف فعلي بعد.
- إعادة ضبط fault مرفوضة عن بُعد ما دامت interlocks غير متاحة. `/shutdown` يضع FSM في fault-safe software state ولا يقطع الطاقة الفيزيائية.
- تشغيل نقطة الوصول وخادم HTTP لا يفتح TX ولا يزيل قفل السلامة.
