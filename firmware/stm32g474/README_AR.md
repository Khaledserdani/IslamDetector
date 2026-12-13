# نواة التحكم الآمن PI — STM32G474

هذه نواة C مستقلة عن HAL لتنظيم حالات التشغيل، واختبار منطق الحماية على الحاسوب قبل ربطها بمتحكم فعلي.

## ما تنفذه
- منع TX قبل اجتياز self-test.
- اشتراط تعريف الرأس وصلاحية R/L والبطارية والجهود والحرارة وحالة AFE.
- تسلسل TX ثم flyback ثم recovery ثم sampling.
- منع فتح high-gain قبل اكتمال recovery.
- تثبيت أعطال hardware وعدم مسحها إلا بعد إقرار المستخدم وإعادة تسليح hardware وإعادة self-test.
- عند watchdog أثناء TX تنتقل الحالة إلى fault/flyback ولا يسمح ببدء نبضة أخرى.

## قفل الإنتاج الافتراضي — مهم
- `PI_SAFETY_TEST_ALLOW_TX_PROFILE` قيمته الافتراضية `0`. لذلك `pi_core_request_tx()` يرفض ملف التشغيل في أي بناء إنتاج لا يحدد هذا الخيار.
- لا يُسمح بتعريف `PI_SAFETY_TEST_ALLOW_TX_PROFILE=1` إلا في اختبار المضيف المعزول؛ هذا الخيار ليس تصريحاً لتشغيل MOSFET ولا يجوز وضعه في Firmware الإنتاج.
- اختبار `test_tx_locked_by_default.c` يُبنى دون هذا الخيار ويتأكد أن ملفاً يبدو معتمداً لا يستطيع تسليح TX في الإنتاج.
- اختبار `test_pi_safety_core.c` يُبنى مع الخيار فقط لاختبار انتقالات آلة الحالات، ثم يُفحص القفل الافتراضي بشكل مستقل.

## حدود مهمة
- هذه النواة ليست Firmware مكتملاً للوحة NUCLEO-G474RE، ولا تبرمج سجلات HRTIM أو COMP أو ADC أو DMA.
- `tx_arm_request` طلب برمجي داخلي فقط؛ لا يوصل مباشرة ببوابة MOSFET.
- يجب أن يبقى مسار COMP1 إلى HRTIM Fault4 وmaximum-on-time عتاديين مستقلين ويطفئان TX حتى لو تعطل البرنامج.
- يجب أن يكون Gate Driver معطلاً عتادياً افتراضياً بواسطة pull-down/enable-safe، وأن تبقى HRTIM outputs في OFF عند reset/brownout.
- يلزم hardware kill مستقل عن Wi‑Fi والهاتف، مع اختبار reset/brownout/fault injection قبل أي توصيل لملف TX.
- 5000mA سقف تصميم أولي موثق، وليس تيار تشغيل تم قياسه أو اعتماده.
- لا توصل هذه النواة بالقدرة قبل إكمال schematic وpin mapping وTX clamp/SOA/thermal وAFE recovery.

## اختبار المضيف
من جذر المستودع، يختبر وضع آلة الحالات:

```sh
gcc -std=c99 -Wall -Wextra -Werror -pedantic \
  -DPI_SAFETY_TEST_ALLOW_TX_PROFILE=1 \
  firmware/stm32g474/Core/Src/pi_safety_core.c \
  firmware/stm32g474/tests/host/test_pi_safety_core.c \
  -Ifirmware/stm32g474/Core/Inc -o /tmp/pi_safety_core_test
/tmp/pi_safety_core_test
```

ويختبر قفل الإنتاج دون أي تعريف تجريبي:

```sh
gcc -std=c99 -Wall -Wextra -Werror -pedantic \
  firmware/stm32g474/Core/Src/pi_safety_core.c \
  firmware/stm32g474/tests/host/test_tx_locked_by_default.c \
  -Ifirmware/stm32g474/Core/Inc -o /tmp/tx_locked_by_default_test
/tmp/tx_locked_by_default_test
```

نجاح اختبارات المضيف يثبت منطق C وانتقالاته فقط؛ لا يثبت HRTIM أو الحماية أو الأداء الكهربائي على لوحة فعلية.
