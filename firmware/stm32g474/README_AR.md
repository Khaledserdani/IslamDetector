# نواة التحكم الآمن PI — STM32G474

هذه أول نواة C مستقلة عن HAL لتنسيق حالات التشغيل، بحيث يمكن اختبار منطقها على الحاسوب قبل ربطها بمتحكم فعلي.

## ما تنفذه
- منع TX قبل اجتياز self-test.
- اشتراط تعريف الرأس وصلاحية R/L والبطارية والجهود والحرارة وحالة AFE.
- طلب تسليح نبضة واحدة بملف تشغيل معتمد.
- تسلسل TX ثم flyback ثم recovery ثم sampling.
- منع فتح high-gain قبل إشارة recovery.
- تثبيت أعطال hardware وعدم مسحها إلا بعد إقرار المستخدم وإعادة تسليح hardware وإعادة self-test.
- قفل آمن بعد watchdog reset.

## حدود مهمة
- هذه النواة ليست Firmware مكتملاً للوحة NUCLEO-G474RE ولا تتحكم وحدها في HRTIM أو COMP أو ADC أو DMA.
- tx_arm_request طلب برمجي فقط. يجب أن يبقى COMP1 إلى HRTIM Fault4 ومسار maximum-on-time في العتاد مستقلاً ويطفئ MOSFET حتى لو تعطل البرنامج.
- لا توجد قيم pulse width أو sample windows افتراضية؛ يجب أن يأتي ملف التشغيل المعتمد من تحقق هندسي، وأن يبرمج HRTIM بحد زمني مستقل.
- يجب أن يكون Gate Driver معطلاً عتادياً افتراضياً بواسطة pull-down/enable-safe، وأن تبقى HRTIM outputs في OFF عند reset/brownout. لا نعتمد على دالة C لإطفاء MOSFET إذا أعيد تشغيل المتحكم.
- يلزم مسار hardware kill مستقل عن Wi-Fi والهاتف، واختبار reset/brownout/fault injection قبل توصيل ملف TX.
- 5000mA سقف تصميم أولي موثق، وليس قيمة تشغيل تم قياسها أو اعتمادها.
- لا توصل هذه النواة بالقدرة قبل إكمال schematic وpin mapping وTX clamp/SOA/thermal وAFE recovery.

## اختبار المضيف
من جذر المستودع:
gcc -std=c99 -Wall -Wextra -Werror -pedantic firmware/stm32g474/Core/Src/pi_safety_core.c firmware/stm32g474/tests/host/test_pi_safety_core.c -Ifirmware/stm32g474/Core/Inc -o /tmp/pi_safety_core_test && /tmp/pi_safety_core_test

الاختبار يثبت انتقالات منطقية فقط؛ لا يثبت HRTIM أو الحماية أو الأداء الكهربائي على العتاد.
