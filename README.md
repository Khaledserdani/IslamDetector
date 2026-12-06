# Islam Detector — Android companion app

نسخة Android تجريبية للتواصل مع لوحة ESP32-S3 الخاصة بجهاز PI.

## الوظائف الموجودة
- واجهة عربية من اليمين إلى اليسار.
- حفظ القياسات محلياً في SQLite حتى بعد إغلاق التطبيق.
- قراءة حالة الجهاز دورياً عبر Wi-Fi من المسار `GET /status`.
- عرض الإشارة والثقة والعمق وحالة المعايرة عند إرسالها من المتحكم.
- إرسال أوامر التحكم وتصدير سجل القياسات بصيغة CSV.

## بروتوكول ESP32 المطلوب
اتصل الهاتف بنقطة Wi-Fi التي ينشئها ESP32، ثم افتح التطبيق. العنوان الافتراضي هو `192.168.4.1`.

### حالة الجهاز
`GET /status` يجب أن يعيد JSON، مثال:
```json
{
  "device": "Islam Detector",
  "state": "detecting",
  "signal": 128.4,
  "confidence": 72.0,
  "depth_cm": null,
  "calibrated": true,
  "calibration_percent": 100
}
```
الحقول الرقمية اختيارية؛ لا تعرض الواجهة قيمة غير مرسلة. يمكن وضع القيم داخل كائن `data`.

### أوامر التحكم
`POST /control` مع ترويسة `Content-Type: application/json`:
```json
{"command":"start"}
```
القيم المدعومة: `start`, `stop`, `calibrate`.
يرد ESP32 برمز HTTP من فئة 2xx وجسم JSON مثل:
```json
{"ok":true,"command":"start"}
```

## حدود النسخة الحالية
- التطبيق لا يعتبر قراءة الإشارة أو العمق حقيقة إلا إذا أرسلها ESP32 بعد تنفيذ دائرة القياس والمعالجة والتحقق الميداني.
- نسبة الثقة والعمق المعروضان مصدرهما المتحكم؛ التطبيق لا يخترع تصنيفاً للمعدن.
- لا يحتوي هذا المستودع بعد على Firmware نهائي للوحة ESP32، ولا يمكن تأكيد أداء الكشف دون اختبارات فعلية بالملف DD.

## البناء
يتطلب Java 17 وAndroid SDK وGradle 8.9. يشغّل GitHub Actions `clean assembleDebug` ثم يفحص سلامة APK وحجمه قبل رفعه.

## ملف إسلام الشامل ونقطة الاستكمال

عند استئناف المشروع، ابدأ بقراءة [ملف إسلام الشامل](ISLAM.md)؛ يحتوي المواصفات المرجعية، حالة التطبيق والجهاز، نتائج البناء، الإصلاحات وطلبات الدمج، ما لم يختبر بعد، وخطة العمل. كما توجد [نقطة حفظ المشروع وخطة الاستكمال](docs/PROJECT_CHECKPOINT_AR.md).


## ISLAM LAB — المختبر الهندسي المستقل

بدأ تأسيس تطبيق مختبر Android مستقل للمحاكاة والقياس والتحقق العلمي. راجع [دليل ISLAM LAB](lab/README_AR.md)، [المعمارية](docs/ISLAM_LAB_ARCHITECTURE_AR.md)، [عقد البيانات](docs/ISLAM_LAB_DATA_CONTRACT_AR.md)، و[خطة التحقق](docs/ISLAM_LAB_VALIDATION_PLAN_AR.md). وحدة التطبيق: `:lab`.

## هدف الجهاز النهائي — جاهز للتجميع ويواصل تطوير نفسه

الهدف المعتمد ليس انتظار الاختبارات الميدانية لإكمال التطوير؛ نكمل التصميم والدارة وFirmware والتطبيق ومحرك التحليل والمحاكاة والاختبارات وحزمة التجميع بالتوازي. راجع [خطة جهاز إسلام 2 المكتمل ذاتي التطوير](docs/ISLAM2_AUTONOMOUS_READY_DEVICE_PLAN_AR.md). الاختبارات الميدانية لاحقاً لتحسين المعايرة والدقة وليست شرطاً لبدء أو إكمال التصميم.

- تدقيق مقاومة النحاس لملف Mono Spiral ومقارنة أقطار 0.6/0.8/1.0 mm: [MONO_SPIRAL_DCR_RECONCILIATION_AR.md](docs/engineering/MONO_SPIRAL_DCR_RECONCILIATION_AR.md)
- المعمارية النشطة للملف المشترك TX/RX: [PI_SYSTEM_BLOCK_ARCHITECTURE_AR.md](docs/engineering/PI_SYSTEM_BLOCK_ARCHITECTURE_AR.md) — المراجعة B هي المرجع الحالي.

- هيكل Firmware ESP32-S3 الأولي وآلة حالات PI ذات القفل الآمن: [firmware/esp32s3/README_AR.md](firmware/esp32s3/README_AR.md). هذا الهيكل لا يقود دارة قدرة بعد.
