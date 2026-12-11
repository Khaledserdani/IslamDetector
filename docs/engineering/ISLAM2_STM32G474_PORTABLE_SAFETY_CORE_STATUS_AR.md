# ISLAM 2 — STM32G474 portable safety-state core

**Status: software-only state-machine scaffold; not production firmware or a hardware safety implementation.**

## Role separation

- STM32G474RE is the selected candidate for deterministic PI timing, ADC/DMA, comparator and HRTIM fault handling.
- ESP32-S3 remains the Wi-Fi / HTTP bridge to Android.
- Android remains the user interface and local record store.

## Included software behavior

The portable C module models LOCKED → SELF_TEST → READY → TX_ARMED → TX_ACTIVE → FLYBACK → RX_RECOVERY → SAMPLING. It rechecks head, coil, supply, temperature, AFE and interlock status before recovery and before accepting a completed sample. A watchdog reset while TX_ACTIVE is recorded as FAULT_FLYBACK and must pass the flyback-complete transition before reaching FAULT_LATCHED. Production builds additionally compile with TX profile approval disabled by default (`PI_SAFETY_TEST_ALLOW_TX_PROFILE=0`); only the host FSM test explicitly enables the profile path to exercise its transitions. A production build rejects every TX profile even when its input says `approved=true`.

Host tests compile with strict C99 warnings and exercise the normal sequence, invalid profiles, over-current handling, changing input conditions, watchdog behavior and manual reset gates.

## Critical limits — not TX-ready

This module does not configure or drive GPIO, HRTIM, COMP1/DAC3, ADC/DMA, timer triggers, gate driver, MOSFET, current sensor, coil clamp, flyback path, power rails, head-ID, NTC, battery/rail monitors or physical interlocks. The input flags are software values, not sensor drivers; they must never be hard-coded true in production. The profile approval flag does not replace a hardware current-trip comparator or independently bounded HRTIM pulse output. The compile-time test override exists only to test the state machine; it is not a production configuration option and does not enable any physical output.

**TX must remain physically disabled** until the complete schematic, current-limit error budget, flyback/clamp transient and SOA/thermal checks are closed, and the hardware path is verified with fault injection on a real board. Host tests prove only this C state machine. No physical components are assumed to be owned or present.

## Host test

Run from repository root with strict C99 flags: `gcc -std=c99 -Wall -Wextra -Werror -pedantic firmware/stm32g474/Core/Src/pi_safety_core.c firmware/stm32g474/tests/host/test_pi_safety_core.c -Ifirmware/stm32g474/Core/Inc -o /tmp/pi_safety_core_test && /tmp/pi_safety_core_test`.


## خط الأساس المعماري الذي يجب الحفاظ عليه

- **NUCLEO-G474RE / STM32G474RE:** وحدة التوقيت الفعلي لـPI، ومشغلات HRTIM، ومراقبة COMP، وADC/DMA بعد تنفيذ HAL والتحقق.
- **ESP32-S3 N16R8:** جسر Wi-Fi وHTTP وUART بين المتحكم والهاتف؛ لا يتولى توقيت نبضة TX أو مسار القياس الدقيق.
- **Android ISLAM:** واجهة التشغيل، التخزين، التحليل المحلي والمساعد الذكي. لا يدخل الهاتف أو Wi-Fi في حلقة التحكم الزمنية.

رأس البحث الحالي هو ملف Mono-loop حلزوني مربع 350×350mm و13 لفة. سلك النحاس العاري 1.00mm هو المرشح الحسابي المفضل، لكن خطوة اللف النهائية والقطر الخارجي بعد المينا والخلوص لم تُحسم؛ لا تعتمد كمية سلك أو تصدر طلب شراء قبل إغلاقها.

يعتمد مسار RX البحثي الأساسي على low-gain monitor مستقل ومسار high-gain محمي مع time-domain bucking وطرح تفاضلي. ما زالت قيم AFE والـrails والـgyrator والكسب والحماية بحاجة إلى schematic ومحاكاة/تحقق؛ لا نعدها دائرة جاهزة.

## حالة حد التيار والقدرة

سقف 5A هو **حد تصميم أولي للمراجعة، وليس إعداد تشغيل معتمداً**. تدقيق DAC3/COMP1 الموجود في المستودع يبين أن توصيل الشنت مباشرة إلى COMP1 لا يحقق وحده ميزانية دقة كافية؛ خطأ DAC+COMP النظري المقدر قبل أخطاء الشنت والضوضاء يقارب 13.03mV. يجب إغلاق واجهة قياس/مقارنة التيار وحساباتها، مع مسار إيقاف عتادي مستقل عن ADC والبرنامج وWi-Fi، قبل اعتماد HRTIM أو MOSFET أو clamp أو نبضة فعلية.

## حالة النظام حالياً

- Firmware الموجود في `firmware/esp32s3` هو جسر API أولي؛ `hardware_ready=false`، وقراءات السطح والعمق invalid، وTX مقفل.
- إضافة STM32 في هذا المسار هي آلة حالات C قابلة لاختبار المضيف فقط. لا توجد حالياً طبقة HAL موصولة إلى GPIO/HRTIM/COMP/ADC/DMA ولا قياسات من لوحة فعلية.
- وحدات Android `:app`, `:lab`, `:agent` موجودة في `main`؛ محرك Qwen/LiteRT-LM المحلي وواجهة smoke inference موجودان في التطبيق، لكن هذا لا يثبت نجاح تشغيله على هاتف المستخدم.
- لا توجد قطع مشتراة أو ملف مصنوع أو PCB مجمعة حسب آخر حالة؛ المخزون الفعلي صفر.
- تم دمج آلة الحالات المحمولة على STM32 في `main` بعد نجاح CI المضيف (C99 strict). أضيف الآن قفل TX افتراضي وقت الترجمة واختبار منفصل يثبت رفض ملف TX حتى عندما يحمل `approved=true` في إعدادات الإنتاج. هذا لا يثبت HAL أو العتاد الفعلي.

## شروط إغلاق الجهاز الجاهز

1. مخطط KiCad كامل للطاقة وTX وRX/AFE وSTM32 وESP32 والموصلات، مع ERC/DRC.
2. إغلاق ميزانية current-trip worst-case، والـflyback/clamp والـMOSFET SOA والحرارة والـpower tree.
3. تنفيذ HAL فعلي مع HRTIM/COMP hardware fault وADC/DMA وwatchdog وقياسات الرأس والحرارة والبطارية.
4. اختبارات fault injection بقدرة محدودة على لوحة حقيقية، وإثبات أن fault يوقف TX وأن flyback مكتمل قبل فتح high-gain RX.
5. قياس L/R الفعلي للملف بعد تحديد قطر المينا والخطوة، ثم معايرة العمق على أهداف وتربة معروفة؛ لا تُحوّل المحاكاة إلى ادعاء عمق.
6. بناء APK موحد واختبار تثبيته وتشغيله على هاتف Android فعلي بعد اجتياز CI.

إلى أن تكتمل هذه البوابات، تبقى المنظومة منصة برمجية وهندسية قيد التطوير، وليست جهاز كشف مكتمل أو آمناً للتشغيل.


## قفل TX الافتراضي — تحديث 2026-12-11

- في ترجمة الإنتاج، `PI_SAFETY_TEST_ALLOW_TX_PROFILE` غير معرّف ولذلك قيمته الافتراضية `0`. ترفض `profile_safe()` كل ملف TX، وتثبت `test_tx_locked_by_default.c` ذلك حتى مع `approved=true`.
- اختبار انتقالات آلة الحالات فقط يترجم مع `-DPI_SAFETY_TEST_ALLOW_TX_PROFILE=1`، وهو مسار اختبار مضيف وليس ملف firmware للإنتاج.
- CI يشغّل الاختبارين: اختبار FSM مع بوابة الاختبار، واختبار قفل الإنتاج بلا أي تجاوز.
- حتى بعد إكمال HAL لاحقاً، لا يجوز فتح TX بالإعدادات وحدها؛ يجب أن يكون هناك تصميم حماية عتادية مستقلة ومراجعة إطلاق موثقة واختبارات fault-injection على لوحة حقيقية.
