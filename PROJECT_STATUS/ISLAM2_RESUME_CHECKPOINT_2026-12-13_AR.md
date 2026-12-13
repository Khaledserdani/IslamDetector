# إسلام 2 — نقطة استئناف محفوظة
تاريخ الحفظ: 2026-12-13
الغرض: عند فتح هذا الملف أو قول «واصل إسلام 2»، استأنف من الحالة التالية دون إعادة العمل أو خلطها بمشروع VIP X.

## آخر إنجاز موثق
- تمت إضافة مقارنة حسابية INA296A1 إلى A5 مع إعادة تحجيم الشنت لإبقاء حساسية الإشارة ثابتة.
- A3 (كسب 50) يعطي شنتاً حسابياً 8.696mΩ وفقداً حسابياً 0.217W عند 5A، مقابل A2 (كسب 20) بشنت 21.739mΩ وفقد 0.543W؛ انخفاض الفقد نحو 60%.
- مجموع خطأ العتبة الجزئي في النموذج: A2 نحو25.416mA وA3 نحو26.441mA. هذا ليس worst-case system bound ولا اعتماداً للقطع.
- تم تصحيح تصنيف INA296 nonlinearity ±0.001% إلى TYP وليس MAX واستبعاده من مجموع الأخطاء القصوى.
- TLV3211: مواصفة 50ns القصوى مشروطة بـ100mV overdrive؛ النموذج يبين نحو3.849µs لبناء هذا التجاوز. هذا لا يشمل كامل زمن INA/latch/driver/MOSFET.
- بقيت دقة المرجعين، الشنت/TCR/الحرارة/Kelvin/ESL، الاستجابة الديناميكية للمضخم، وزمن الإطفاء الكلي غير مغلقة.

## تحقق CI
- Commit الذي اختُبر: 2dbd934cb534f1af046e5b79e45ca4b08e84d124
- GitHub Actions run: 49159607657 — completed / success.
- PI regression: 31 tests passed.
- Current-trip candidate screen: SELF-TEST PASS.
- Focused current-trip tests: 10 tests passed.
- الاختبارات حسابية وبرمجية فقط؛ ليست تحققاً عتادياً.
- رابط التشغيل: https://github.com/Khaledserdani/IslamDetector/actions/runs/49159607657

## ملفات العمل الأساسية
- hardware/ISLAM2_INA296A2_TLV320X_CURRENT_TRIP_SCREEN_REV_B_2026-12-13.md
- hardware/ISLAM2_TX_CURRENT_SENSE_CANDIDATE_SCREENING_2026-12-13.md
- hardware/ISLAM2_ELECTRICAL_INTERFACE_CONTRACT_REGISTER_REV_A_2026-12-13.md
- simulation/current_limit/screen_ina296a_tlv320x.py
- simulation/current_limit/test_screen_ina296a_tlv320x.py

## حالة الدمج
- PR #10 مفتوح Draft وغير مدمج إلى main عند آخر تحقق.
- الفرع hardware/islam-nextgen-final-platform كان متقدماً بـ348 commit ومتأخراً بـ0 عن main عند آخر تحقق قبل ملف نقطة الاستئناف.
- لا تدمج PR #10 ولا تغيّر main دون موافقة صريحة.
- لا APK تنزيل/إصدار نهائي قبل اكتمال الدمج والتحقق وفق شرط المستخدم.

## قيود ثابتة لا تتغير
- المخزون الفعلي للقطع صفر؛ لا تصف أي قطعة بأنها مملوكة أو مشتراة.
- TX يبقى معطلاً افتراضياً. لا شراء، لا PCB/Gerber release، لا اختيار نهائي للشنت/المقارن/المراجع، ولا setpoint أو pulse width معتمد.
- لا تعتبر المحاكاة اختبار سلامة للعتاد.
- لا تخلط VIP X مع إسلام 2.
- لا تدّعِ العمل في الخلفية بين الرسائل.

## الخطوة التالية عند «واصل»
1. إكمال ميزانية worst-case لسلسلة TX-02 إلى TX-08 كمسار واحد: INA front-end → comparator → sticky fault latch → permission gate → driver → MOSFET VGS discharge.
2. لا تقبل إلا قيم guaranteed maximum أو measured maximum؛ أي unknown يمنع safety pass.
3. حسم مرجع 0.5V/2.5V accuracy, drift, tracking, noise, startup and fault behavior.
4. مقارنة A2/A3 بعد إدخال شنتات حقيقية متاحة ومواصفات TCR/pulse rating/Kelvin/ESL، دون شراء.
5. حساب طاقة النبضة والـclamp وMOSFET SOA من حدود الملف ومصدر الطاقة والطفيليات قبل اختيار عرض النبضة.
6. بعدها فقط إعداد مخطط كهربائي أصلي في EasyEDA Pro Online؛ الرسم الوظيفي Markdown ليس مخططاً كهربائياً أو PCB.
7. إبقاء TX disabled حتى إغلاق كل بوابات السلامة والاختبار العتادي.

## روابط مباشرة
- المستودع: https://github.com/Khaledserdani/IslamDetector
- الفرع: https://github.com/Khaledserdani/IslamDetector/tree/hardware/islam-nextgen-final-platform
- PR #10: https://github.com/Khaledserdani/IslamDetector/pull/10
- CI الناجح: https://github.com/Khaledserdani/IslamDetector/actions/runs/49159607657
