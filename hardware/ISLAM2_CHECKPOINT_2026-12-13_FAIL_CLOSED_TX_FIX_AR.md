# نقطة استئناف إسلام 2 — إصلاح طلب إطفاء TX واختبارات المضيف

**التاريخ:** 13 ديسمبر 2026  
**المستودع:** `Khaledserdani/IslamDetector`  
**فرع العمل:** `hardware/islam-nextgen-final-platform`  
**PR:** #10 — Draft، غير مدمج في `main`.

## التغيير المنفذ

تم تدقيق انتقالات نواة السلامة في `firmware/stm32g474/Core/Src/pi_safety_core.c` واكتشاف مسارين يعلنان حالة عطل دون ضمان رفع طلب الإطفاء البرمجي:

1. `pi_core_tx_stopped()` عند وصول عطل عتادي مثل over-current.
2. `pi_core_watchdog_reset()` عند إعادة تشغيل Watchdog، خصوصاً إذا وقع أثناء TX.

الإصلاح:
- رفع `tx_force_off_request=true` في كلا المسارين.
- تصفير `tx_max_on_us` عند Watchdog لمنع بقاء حد نبضة قديم.
- إبقاء طلب الإطفاء مفعلاً خلال حالة fault/flyback حتى ينجح مسار إقرار العطل وإعادة التسليح.
- لا يمسح طلب الإطفاء إلا مسار `pi_core_clear_fault()` بعد تحقق شروطه.

أضيفت اختبارات تؤكد:
- طلب الإطفاء بعد عطل over-current.
- استمرار الطلب بعد انتهاء flyback ودخول fault-latched.
- عدم مسح الطلب قبل إقرار المستخدم وإعادة تسليح العتاد.
- مسح الطلب فقط بعد قبول مسار clear-fault.
- طلب الإطفاء عند Watchdog في حالة الخمول وأثناء TX، مع تصفير مهلة TX.

## تحسين قابلية الاختبار

أضيف:
`firmware/stm32g474/tests/host/run_host_tests.sh`

ويشغل اختباري النواة والقفل الإنتاجي بخيارات:
`-std=c99 -Wall -Wextra -Werror -pedantic`

تم تحديث `.github/workflows/islam-stm32-core-tests.yml` لاستخدام نفس السكربت، لتجنب اختلاف أمر CI عن أمر الاختبار القابل لإعادة التشغيل محلياً.

## التحقق

- CI للـSTM32 portable safety core نجح على commit `3f4cc7c55fb06b577ca05945bf9aff2c16bde7c5`، run [49129323099](https://github.com/Khaledserdani/IslamDetector/actions/runs/49129323099).
- CI للـSTM32 portable safety core نجح مجدداً بعد إضافة سكربت الاختبار وتحديث workflow على commit `f80d1b53bd294f631e5c5da5ea672abfa4b9aa32`، run [49129498455](https://github.com/Khaledserdani/IslamDetector/actions/runs/49129498455).
- PI model checks نجحت على commit نفسه، run [49129498471](https://github.com/Khaledserdani/IslamDetector/actions/runs/49129498471).

هذه النتائج تثبت اختبارات C المحمولة على GitHub runner فقط؛ لا تثبت تشغيل HRTIM/COMP أو إطفاء بوابة MOSFET على لوحة فعلية.

## ما لا يزال يمنع إعلان 100%

1. نموذج RX المتكامل السابق لم يحقق بعد أربع نوافذ تحليل متتالية صالحة؛ نتيجة 0/1296 تبقى مانعاً حقيقياً ولا يجوز تجاوزها بتغيير العتبة فقط.
2. لا يوجد مشروع STM32G474 target firmware قابل للبناء يربط HRTIM/COMP/DAC/ADC/DMA؛ الموجود نواة C محمولة.
3. لا يوجد مشروع KiCad فعلي مكتمل للدائرة النهائية، ولا PCB/DRC/Gerber.
4. لا توجد BOM نهائية معتمدة؛ كل المكونات ما زالت مرشحة وغير مشتراة.
5. المخزون الفعلي صفر؛ لا يوجد جهاز أو قياسات bench/field.

## حوكمة العمل

- يبقى PR #10 Draft وغير مدمج في `main` حتى اكتمال مراجعة البوابات الهندسية.
- لا يتم تجاوز قفل TX الإنتاجي.
- لا يُسمح بتحويل نتائج SPICE أو اختبارات المضيف إلى ادعاء قياس عتادي.
- لا شراء ولا تشغيل قدرة قبل إغلاق schematic وSOA/thermal وfault-injection ومراجعة مستقلة.
