# عقد واجهة Android ↔ ESP32-S3 — ISLAM 2

**الحالة:** عقد برمجي مطلوب للتنفيذ، وليس دليلاً على وجود خادم Wi‑Fi في Firmware الحالي.

## القواعد العامة
- العنوان الافتراضي في التطبيق: `http://192.168.4.1`، ويمكن تغييره من واجهة الهاتف.
- جميع الردود JSON بترميز UTF-8، ويُفضّل أن تستخدم `Content-Type: application/json`.
- لا تُرسل بيانات GPS أو صور أو إحداثيات الهاتف.
- لا يُسمح لأي endpoint بتجاوز قفل TX أو تفعيل مرحلة القدرة. يبدأ Firmware الحالي في SAFE_IDLE مع TX مقفلاً.
- القيم غير المتاحة تُعاد `null` مع `valid:false`؛ لا تُنشأ قراءة أو ثقة أو قيمة عمق وهمية.

## المسارات

| الطريقة | المسار | الوظيفة |
|---|---|---|
| GET | `/status` | حالة الاتصال والسلامة وآخر قراءة متاحة |
| GET | `/surface` | آخر عينة سطحية/إشارة RX إن كانت صالحة |
| GET | `/depth` | العمق المتوقع المعاير إن كان متاحاً |
| POST | `/reset` | طلب إعادة FSM إلى الحالة الآمنة؛ لا يتجاوز interlocks |
| POST | `/shutdown` | إيقاف برمجي آمن؛ لا يعني قطع الطاقة الفيزيائية |

## نماذج الردود

### GET /status
```json
{
  "ok": true,
  "device": "ISLAM2-ESP32S3",
  "state": "SAFE_IDLE",
  "hardware_ready": false,
  "tx_locked": true,
  "data": {
    "surface_signal": null,
    "confidence_percent": null,
    "predicted_depth_cm": null,
    "calibrated": false
  }
}
```

### GET /surface
```json
{
  "ok": true,
  "valid": false,
  "reason": "NO_HARDWARE_DATA",
  "data": {
    "surface_signal": null,
    "confidence_percent": null
  }
}
```

### GET /depth
```json
{
  "ok": true,
  "valid": false,
  "reason": "NO_CALIBRATED_DEPTH",
  "data": {
    "predicted_depth_cm": null,
    "confidence_percent": null
  }
}
```

### POST /reset وPOST /shutdown
يقبلان جسم JSON فارغاً `{}`. يعيد الخادم `ok` و`state`، أو HTTP 409 عندما تمنع interlocks الانتقال. `/shutdown` يعني تعطيل التشغيل برمجياً فقط؛ لا يُدّعى أنه يفصل مصدر الطاقة.

## الفصل بين العمقين
- `predicted_depth_cm` قراءة تقديرية من الجهاز وتُخزّن في عمود `depth` التاريخي.
- `actual_depth_cm` قيمة يدخلها المستخدم بعد الحفر وتُخزّن منفصلة في الهاتف.
- لا يجوز استبدال العمق الفعلي بالعمق المتوقع أو استخدام قيمة متوقعة على أنها قياس حقيقي.

## المهلات والخصوصية
- مهلة الاتصال والقراءة في Android: 2500 ms.
- تحديث الحالة الدورية: كل ثانيتين.
- سجل القياسات محلي في SQLite؛ التصدير CSV يضم العمق المتوقع والفعلي في عمودين منفصلين.
- لا يوجد تسجيل موقع أو صور أو بيانات تعريف شخصية.

## الحالة التنفيذية الحالية — حسب مصدر الكود

### المنفذ برمجياً
- main.c يهيّئ آلة حالات السلامة في وضع fail-closed ويستدعي islam2_wifi_api_start.
- islam2_wifi_api.c يهيّئ نقطة وصول Wi-Fi محلية ويشغّل خادم HTTP على المنفذ 80.
- المسارات الخمسة مسجلة فعلياً: GET /status, GET /surface, GET /depth, POST /reset, POST /shutdown.
- تطبيق Android يستخدم GET لقراءات الحالة والسطح والعمق، وPOST مع جسم JSON فارغ لأوامر reset وshutdown.
- إعدادات AP الافتراضية في Kconfig: SSID هو ISLAM2-SETUP وكلمة المرور Islam2-Setup-2026. هذه كلمة مرور تطوير افتراضية مشتركة، ويجب تغييرها إلى كلمة مرور قوية وفريدة قبل أي استخدام ميداني.

### ما يزال غير منفذ في العتاد
- لا يوجد GPIO/LEDC/RMT فعلي لقيادة TX، ولا ADC/DMA لالتقاط RX، ولا قياس تيار أو حرارة أو جهد للمرحلة.
- يبدأ البرنامج بـ max_pulse_us=0؛ لذلك يبقى TX مقفلاً ولا يمكن تسليح مرحلة القدرة.
- /surface و/depth يعيدان valid:false والقيم null عمداً؛ لا توجد قراءة ميدانية أو معايرة عمق.
- /reset لا يزيل fault عن بُعد عند غياب interlocks؛ ويعيد HTTP 409 في هذه الحالة.
- /shutdown يضع FSM في حالة fault-safe برمجية فقط، ولا يفصل التغذية الفيزيائية.

### حدود التحقق
- مراجعة الملفات تثبت وجود تنفيذ نقطة الوصول والمسارات وتطابق طرق HTTP مع Android.
- اختبارات المضيف تغطي آلة حالات السلامة، وبناء ESP-IDF السابق يغطي ترجمة firmware؛ لكنها لا تثبت تشغيل Wi-Fi أو HTTP أو ADC على لوحة فعلية.
- يلزم اختبار الاتصال على ESP32-S3 فعلي، ثم تنفيذ HAL وADC والمعايرة واختبار interlocks قبل اعتبار الجهاز جاهزاً للعمل.
