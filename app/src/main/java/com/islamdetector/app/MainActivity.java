package com.islamdetector.app;

import android.app.Activity;
import android.os.Bundle;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.content.*;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteOpenHelper;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsetsController;
import android.widget.*;
import org.json.JSONObject;
import org.json.JSONArray;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class MainActivity extends Activity {
    private static final String PREFS = "islam_detector_settings";
    private static final String DEFAULT_HOST = "192.168.4.1";
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final ExecutorService network = Executors.newSingleThreadExecutor();
    // Keep SQLite reads/writes off the UI thread and serialize database access.
    private final ExecutorService storage = Executors.newSingleThreadExecutor();
    private final AtomicBoolean requestRunning = new AtomicBoolean(false);
    private final SimpleDateFormat timeFormat = new SimpleDateFormat("HH:mm:ss", Locale.getDefault());

    private EditText hostInput;
    private TextView connectionText, signalText, confidenceText, depthText, calibrationText, lastUpdateText, historyText;
    private Button connectButton, detectButton, calibrateButton;
    private boolean connected = false;
    private boolean detecting = false;
    private boolean txArmed = false;
    private boolean measurementAvailable = false;
    private boolean activityVisible = false;
    private volatile boolean destroyed = false;
    private volatile String activeHost = DEFAULT_HOST;
    private long lastSavedAt = 0;
    private volatile long lastQueuedRawSequence = 0L;
    private volatile long lastQueuedRawTimestamp = -1L;
    private volatile boolean rawCursorValid = false;
    private volatile long lastPersistedRawSequence = 0L;
    private volatile boolean lastPersistedRawCursorValid = false;
    private volatile long lastPersistedRawInfoGeneration = -1L;
    private volatile String lastPersistedRawBridgeSessionId = "";
    private volatile long lastPersistedRawTimestamp = -1L;
    private volatile boolean rawPersistenceBlocked = false;
    private volatile boolean rawSequenceGapDetected = false;
    private DetectorDb db;

    private final Runnable pollTask = new Runnable() {
        @Override public void run() {
            if (!activityVisible || !connected) return;
            fetchStatus();
            if (activityVisible && connected) handler.postDelayed(this, 2000);
        }
    };

    @Override protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().setStatusBarColor(Color.rgb(8, 16, 29));
        getWindow().setNavigationBarColor(Color.rgb(8, 16, 29));
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            WindowInsetsController controller = getWindow().getInsetsController();
            if (controller != null) {
                controller.setSystemBarsAppearance(0,
                        WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                                | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS);
            }
        } else {
            getWindow().getDecorView().setSystemUiVisibility(0);
        }
        db = new DetectorDb(this);
        restoreRawMeasurementCursor();
        buildScreen();
        loadSettings();
        activeHost = baseUrl();
        refreshHistory();
    }

    private void buildScreen() {
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setBackgroundColor(Color.rgb(8, 16, 29));
        // targetSdk 35 is edge-to-edge on Android 15; keep controls clear of system bars.
        scroll.setOnApplyWindowInsetsListener((view, insets) -> {
            view.setPadding(
                    insets.getSystemWindowInsetLeft(),
                    insets.getSystemWindowInsetTop(),
                    insets.getSystemWindowInsetRight(),
                    insets.getSystemWindowInsetBottom());
            return insets;
        });
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(18), dp(18), dp(18), dp(26));
        page.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        scroll.addView(page);

        TextView brand = text("ISLAM DETECTOR", 25, Color.WHITE, true);
        brand.setGravity(Gravity.CENTER);
        page.addView(brand, matchWrap());
        TextView subtitle = text("المستكشف الذكي • نظام الكشف النبضي PI", 14, Color.rgb(150, 174, 199), false);
        subtitle.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams subLp = matchWrap(); subLp.topMargin = dp(5);
        page.addView(subtitle, subLp);

        LinearLayout statusCard = card();
        connectionText = text("● غير متصل بالجهاز", 16, Color.rgb(255, 190, 90), true);
        statusCard.addView(connectionText, matchWrap());
        lastUpdateText = text("لم تصل أي قراءة بعد", 12, Color.LTGRAY, false);
        LinearLayout.LayoutParams upd = matchWrap(); upd.topMargin = dp(7);
        statusCard.addView(lastUpdateText, upd);
        addCard(page, statusCard);

        TextView connectionLabel = text("عنوان الجهاز عبر Wi‑Fi", 14, Color.WHITE, true);
        LinearLayout.LayoutParams labelLp = matchWrap(); labelLp.topMargin = dp(18);
        page.addView(connectionLabel, labelLp);
        LinearLayout connectionRow = new LinearLayout(this);
        connectionRow.setOrientation(LinearLayout.HORIZONTAL);
        hostInput = new EditText(this);
        hostInput.setSingleLine(true);
        hostInput.setTextColor(Color.WHITE);
        hostInput.setHintTextColor(Color.rgb(140,155,175));
        hostInput.setHint("مثال: 192.168.4.1");
        hostInput.setTextSize(15);
        hostInput.setPadding(dp(12), 0, dp(12), 0);
        hostInput.setInputType( android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_VARIATION_URI);
        hostInput.setBackground(round(Color.rgb(23, 37, 56), 12, Color.rgb(55,75,99)));
        LinearLayout.LayoutParams inputLp = new LinearLayout.LayoutParams(0, dp(50), 1);
        connectionRow.addView(hostInput, inputLp);
        connectButton = button("اتصال", Color.rgb(22, 125, 110));
        LinearLayout.LayoutParams connectLp = new LinearLayout.LayoutParams(dp(94), dp(50));
        connectLp.rightMargin = dp(8);
        connectionRow.addView(connectButton, connectLp);
        LinearLayout.LayoutParams rowLp = matchWrap(); rowLp.topMargin = dp(8);
        page.addView(connectionRow, rowLp);
        connectButton.setOnClickListener(v -> connectToDevice());

        TextView readingsTitle = text("قراءات الكشف", 18, Color.WHITE, true);
        LinearLayout.LayoutParams rt = matchWrap(); rt.topMargin = dp(22);
        page.addView(readingsTitle, rt);
        LinearLayout readings = new LinearLayout(this);
        readings.setOrientation(LinearLayout.HORIZONTAL);
        signalText = text("--", 27, Color.WHITE, true);
        confidenceText = text("--", 27, Color.WHITE, true);
        depthText = text("--", 27, Color.WHITE, true);
        addMetric(readings, "قوة الإشارة", signalText);
        addMetric(readings, "الثقة", confidenceText);
        addMetric(readings, "العمق", depthText);
        LinearLayout.LayoutParams metricLp = matchWrap(); metricLp.topMargin = dp(9);
        page.addView(readings, metricLp);

        LinearLayout calibrationCard = card();
        calibrationText = text("المعايرة: لم تبدأ بعد", 15, Color.rgb(130, 205, 190), true);
        calibrationCard.addView(calibrationText, matchWrap());
        LinearLayout.LayoutParams calLp = matchWrap(); calLp.topMargin = dp(12);
        page.addView(calibrationCard, calLp);

        detectButton = button("بدء الكشف", Color.rgb(20, 112, 91));
        LinearLayout.LayoutParams detectLp = matchWrap(); detectLp.height = dp(54); detectLp.topMargin = dp(16);
        page.addView(detectButton, detectLp);
        detectButton.setOnClickListener(v -> sendControl(detecting ? "stop" : "start"));
        detectButton.setEnabled(false);

        calibrateButton = button("معايرة التربة", Color.rgb(45, 75, 112));
        LinearLayout.LayoutParams calButtonLp = matchWrap(); calButtonLp.height = dp(50); calButtonLp.topMargin = dp(9);
        page.addView(calibrateButton, calButtonLp);
        calibrateButton.setEnabled(false);
        calibrateButton.setOnClickListener(v -> sendControl("calibrate"));

        TextView historyTitle = text("سجل القياسات المحفوظة", 18, Color.WHITE, true);
        LinearLayout.LayoutParams ht = matchWrap(); ht.topMargin = dp(24);
        page.addView(historyTitle, ht);
        LinearLayout historyCard = card();
        historyText = text("لا توجد قياسات محفوظة بعد", 13, Color.rgb(205, 216, 229), false);
        historyText.setGravity(Gravity.RIGHT);
        historyCard.addView(historyText, matchWrap());
        LinearLayout.LayoutParams hc = matchWrap(); hc.topMargin = dp(9);
        page.addView(historyCard, hc);

        Button export = button("تصدير سجل القياسات", Color.rgb(61, 76, 96));
        LinearLayout.LayoutParams ex = matchWrap(); ex.height = dp(48); ex.topMargin = dp(9);
        page.addView(export, ex);
        export.setOnClickListener(v -> exportHistory());

        TextView foot = text("البيانات محفوظة على الهاتف • لا يوجد اتصال حتى يشتغل ESP32", 11, Color.rgb(125, 145, 166), false);
        foot.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams fp = matchWrap(); fp.topMargin = dp(18);
        page.addView(foot, fp);

        setContentView(scroll);
    }

    private void addMetric(LinearLayout parent, String label, TextView value) {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setGravity(Gravity.CENTER);
        box.setPadding(dp(5), dp(14), dp(5), dp(14));
        box.setBackground(round(Color.rgb(20, 33, 51), 14, Color.rgb(42, 61, 83)));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, dp(100), 1);
        lp.leftMargin = dp(4); lp.rightMargin = dp(4);
        parent.addView(box, lp);
        box.addView(value, matchWrap());
        value.setGravity(Gravity.CENTER);
        TextView caption = text(label, 12, Color.rgb(157, 178, 199), false);
        caption.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams cp = matchWrap(); cp.topMargin = dp(5);
        box.addView(caption, cp);
    }

    private LinearLayout card() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(15), dp(14), dp(15), dp(14));
        box.setBackground(round(Color.rgb(17, 29, 46), 16, Color.rgb(43, 62, 83)));
        return box;
    }
    private void addCard(LinearLayout parent, LinearLayout child) {
        LinearLayout.LayoutParams lp = matchWrap(); lp.topMargin = dp(18);
        parent.addView(child, lp);
    }
    private TextView text(String value, int size, int color, boolean bold) {
        TextView t = new TextView(this); t.setText(value); t.setTextSize(size);
        t.setTextColor(color); if (bold) t.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        t.setFontFeatureSettings("kern"); return t;
    }
    private Button button(String label, int color) {
        Button b = new Button(this); b.setText(label); b.setTextColor(Color.WHITE);
        b.setAllCaps(false); b.setTextSize(15); b.setBackground(round(color, 13, color));
        return b;
    }
    private GradientDrawable round(int color, int radius, int stroke) {
        GradientDrawable d = new GradientDrawable(); d.setColor(color); d.setCornerRadius(dp(radius));
        d.setStroke(dp(1), stroke); return d;
    }
    private int dp(float n) { return (int)(n * getResources().getDisplayMetrics().density + 0.5f); }
    private LinearLayout.LayoutParams matchWrap() {
        return new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
    }

    private void loadSettings() {
        String host = getSharedPreferences(PREFS, MODE_PRIVATE).getString("host", DEFAULT_HOST);
        hostInput.setText(host);
    }
    private String baseUrl() {
        String host = hostInput.getText().toString().trim();
        if (host.isEmpty()) host = DEFAULT_HOST;
        if (!host.startsWith("http://") && !host.startsWith("https://")) host = "http://" + host;
        while (host.endsWith("/")) host = host.substring(0, host.length()-1);
        return host;
    }
    private void connectToDevice() {
        final String host = baseUrl();
        activeHost = host;
        getSharedPreferences(PREFS, MODE_PRIVATE).edit().putString("host", host).apply();
        connectButton.setEnabled(false); connectionText.setText("● جارٍ الاتصال...");
        network.execute(() -> {
            try {
                JSONObject data = requestJson(host + "/status", "GET", null);
                fetchRawMeasurementBatches(host, data);
                runOnUiThread(() -> {
                    if (destroyed) return;
                    connected = true; connectButton.setEnabled(true); connectButton.setText("تحديث");
                    connectionText.setText("● متصل بالجهاز");
                    connectionText.setTextColor(Color.rgb(91, 220, 167));
                    applyStatus(data);
                    handler.removeCallbacks(pollTask);
                    if (activityVisible) handler.post(pollTask);
                    toast("تم الاتصال بالجهاز");
                });
            } catch (Exception e) {
                runOnUiThread(() -> {
                    if (destroyed) return;
                    connected = false; detecting = false; txArmed = false; measurementAvailable = false;
                    connectButton.setEnabled(true);
                    connectionText.setText("● تعذّر الاتصال — تحقق من Wi‑Fi والعنوان");
                    connectionText.setTextColor(Color.rgb(255, 170, 110));
                    updateControlAvailability();
                    toast("لم نتمكن من قراءة /status");
                });
            }
        });
    }

    private void fetchStatus() {
        if (!requestRunning.compareAndSet(false, true)) return;
        final String host = activeHost;
        network.execute(() -> {
            try {
                JSONObject data = requestJson(host + "/status", "GET", null);
                fetchRawMeasurementBatches(host, data);
                runOnUiThread(() -> {
                    if (destroyed) return;
                    connected = true; connectionText.setText("● متصل بالجهاز");
                    connectionText.setTextColor(Color.rgb(91,220,167));
                    applyStatus(data);
                });
            } catch (Exception e) {
                runOnUiThread(() -> {
                    if (destroyed) return;
                    connected = false; detecting = false; txArmed = false; measurementAvailable = false;
                    connectionText.setText("● انقطع الاتصال بالجهاز");
                    connectionText.setTextColor(Color.rgb(255,170,110));
                    updateControlAvailability();
                });
            } finally { requestRunning.set(false); }
        });
    }

    private void fetchRawMeasurementBatches(String host, JSONObject status) {
        if (!flushStorageWrites()) return;
        if (rawPersistenceBlocked) {
            lastQueuedRawSequence = lastPersistedRawSequence;
            lastQueuedRawTimestamp = lastPersistedRawTimestamp;
            rawCursorValid = lastPersistedRawCursorValid;
            rawPersistenceBlocked = false;
        }
        final boolean infoValid = status.optBoolean("device_info_valid", false);
        final boolean adcPresent = status.optBoolean("adc_present", false);
        if (!infoValid || !adcPresent) return;

        final int adcModelId = status.optInt("adc_model_id", 0);
        final int sampleFormatId = status.optInt("sample_format_id", 0);
        final int resolutionBits = status.optInt("adc_resolution_bits", 0);
        final int inputModeId = status.optInt("adc_input_mode_id", 0);
        final long vrefUv = status.optLong("adc_vref_uv", 0L);
        final long deviceInfoGeneration = status.optLong("device_info_generation", 0L);
        final String bridgeSessionId = status.optString("measurement_session_id", "");
        final long newestSequence = status.optLong("raw_sequence", 0L);
        if (!bridgeSessionId.matches("[0-9a-fA-F]{16}")) return;

        if ((lastPersistedRawInfoGeneration >= 0L &&
                lastPersistedRawInfoGeneration != deviceInfoGeneration) ||
                (!lastPersistedRawBridgeSessionId.isEmpty() &&
                        !lastPersistedRawBridgeSessionId.equals(bridgeSessionId))) {
            rawCursorValid = false;
            lastQueuedRawSequence = 0L;
            lastQueuedRawTimestamp = -1L;
        }
        long cursor = rawCursorValid ? lastQueuedRawSequence : 0L;
        if (rawCursorValid && newestSequence < cursor &&
                cursor - newestSequence < 0x80000000L) {
            rawCursorValid = false;
            lastQueuedRawSequence = 0L;
            lastQueuedRawTimestamp = -1L;
            cursor = 0L;
        }

        for (int page = 0; page < 16; page++) {
            try {
                final boolean requestHadCursor = rawCursorValid;
                String url = host + "/measurements?has_cursor=" +
                        (requestHadCursor ? "1" : "0") +
                        "&after_sequence=" + cursor + "&limit=16";
                JSONObject batch = requestJson(url, "GET", null);
                if (batch.optBoolean("has_cursor", !requestHadCursor) != requestHadCursor ||
                        batch.optLong("info_generation", -1L) != deviceInfoGeneration ||
                        !bridgeSessionId.equals(batch.optString("measurement_session_id", ""))) break;
                JSONArray measurements = batch.optJSONArray("measurements");
                if (measurements == null || measurements.length() == 0) break;

                if (batch.optBoolean("gap_detected", false)) rawSequenceGapDetected = true;
                for (int i = 0; i < measurements.length(); i++) {
                    JSONObject item = measurements.getJSONObject(i);
                    if (item.optLong("raw_info_generation", -1L) != deviceInfoGeneration) continue;
                    item.put("adc_model_id", adcModelId);
                    item.put("sample_format_id", sampleFormatId);
                    item.put("adc_resolution_bits", resolutionBits);
                    item.put("adc_input_mode_id", inputModeId);
                    item.put("adc_vref_uv", vrefUv);
                    item.put("device_info_generation", deviceInfoGeneration);
                    item.put("measurement_session_id", bridgeSessionId);
                    long itemSequence = item.optLong("raw_sequence", -1L);
                    long itemTimestamp = item.optLong("raw_timestamp_us", -1L);
                    persistRawSweepIfAvailable(item, true, true);
                    if (!rawCursorValid || lastQueuedRawSequence != itemSequence ||
                            lastQueuedRawTimestamp != itemTimestamp) {
                        rawPersistenceBlocked = true;
                        break;
                    }
                    cursor = itemSequence;
                }
                if (!flushStorageWrites()) {
                    rawPersistenceBlocked = true;
                    break;
                }
                if (rawPersistenceBlocked) {
                    lastQueuedRawSequence = lastPersistedRawSequence;
                    lastQueuedRawTimestamp = lastPersistedRawTimestamp;
                    rawCursorValid = lastPersistedRawCursorValid;
                    break;
                }
                if (!batch.optBoolean("more_available", false)) break;
                if (rawCursorValid == requestHadCursor &&
                        cursor == batch.optLong("after_sequence", cursor)) break;
            } catch (Exception ignored) {
                break;
            }
        }
    }

    private boolean flushStorageWrites() {
        final CountDownLatch barrier = new CountDownLatch(1);
        try {
            storage.execute(barrier::countDown);
            return barrier.await(2500, TimeUnit.MILLISECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return false;
        } catch (RuntimeException e) {
            return false;
        }
    }

    private JSONObject requestJson(String address, String method, JSONObject body) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(address).openConnection();
        try {
            c.setRequestMethod(method); c.setConnectTimeout(2500); c.setReadTimeout(2500);
            c.setRequestProperty("Accept", "application/json");
            if (body != null) {
                c.setDoOutput(true); c.setRequestProperty("Content-Type", "application/json; charset=utf-8");
                try (OutputStream out = c.getOutputStream()) {
                    out.write(body.toString().getBytes(StandardCharsets.UTF_8));
                }
            }
            int code = c.getResponseCode();
            InputStream stream = code >= 200 && code < 300 ? c.getInputStream() : c.getErrorStream();
            String response;
            if (stream == null) {
                response = "{}";
            } else {
                try (InputStream in = stream) { response = readAll(in); }
            }
            if (code < 200 || code >= 300) throw new IOException("HTTP " + code + ": " + response);
            return new JSONObject(response);
        } finally {
            c.disconnect();
        }
    }
    private String readAll(InputStream in) throws Exception {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buffer = new byte[2048]; int n;
        while ((n = in.read(buffer)) != -1) out.write(buffer, 0, n);
        return out.toString("UTF-8");
    }

    private void applyStatus(JSONObject root) {
        JSONObject data = root.optJSONObject("data");
        if (data == null) data = root;
        txArmed = data.optBoolean("tx_armed", false);
        boolean uartRunning = data.optBoolean("uart_running", false);
        boolean deviceInfoValid = data.optBoolean("device_info_valid", false);
        boolean adcPresent = data.optBoolean("adc_present", false);
        int adcModelId = data.optInt("adc_model_id", 0);
        // Never expose or persist numeric readings unless the ADC identity and
        // a valid measurement pipeline are both explicitly confirmed.
        measurementAvailable = data.optBoolean("measurement_available", false)
                && deviceInfoValid && adcPresent;
        double signal = measurementAvailable
                ? number(data, "signal", "raw", "amplitude") : Double.NaN;
        double confidence = measurementAvailable
                ? number(data, "confidence", "confidence_percent") : Double.NaN;
        double depth = measurementAvailable
                ? number(data, "depth_cm", "depth") : Double.NaN;
        signalText.setText(Double.isNaN(signal) ? "--" : format(signal));
        confidenceText.setText(Double.isNaN(confidence) ? "--" : format(confidence) + "%");
        depthText.setText(Double.isNaN(depth) ? "--" : format(depth) + " سم");
        boolean calibrated = data.optBoolean("calibrated", false);
        double calibration = number(data, "calibration_percent", "calibration");
        if (!measurementAvailable) calibrationText.setText("المعايرة غير متاحة: لا توجد عينات ADC");
        else if (!Double.isNaN(calibration)) calibrationText.setText("معايرة التربة: " + format(calibration) + "%");
        else calibrationText.setText(calibrated ? "التربة مُعايرة" : "المعايرة: لم تؤكد بعد");
        String state = data.optString("state", data.optString("status", ""));
        if ("detecting".equalsIgnoreCase(state) || data.optBoolean("detecting", false)) {
            detecting = true; detectButton.setText("إيقاف الكشف");
        } else if ("stopped".equalsIgnoreCase(state) || "idle".equalsIgnoreCase(state)) {
            detecting = false; detectButton.setText("بدء الكشف");
        }
        updateControlAvailability();
        String rp2040State;
        if (deviceInfoValid) {
            rp2040State = adcPresent
                    ? "RP2040 متصل • ADC ID " + adcModelId
                    : "RP2040 متصل • لا يوجد ADC";
        } else if (uartRunning) {
            rp2040State = "UART مفعّل • ينتظر هوية RP2040";
        } else {
            rp2040State = "UART غير مفعّل";
        }
        String rawSweepState = data.optBoolean("raw_sweep_available", false)
                ? "\nSweep خام متاح عبر الجهاز؛ الحفظ المتسلسل يتم من واجهة /measurements" : "";
        String gapState = rawSequenceGapDetected
                ? "\nتحذير: اكتُشفت فجوة في تسلسل البيانات الخام" : "";
        lastUpdateText.setText("آخر تحديث: " + timeFormat.format(new Date()) +
                (data.has("device") ? " • " + data.optString("device") : "") +
                "\n" + rp2040State + rawSweepState + gapState);
        if (measurementAvailable && !Double.isNaN(signal)
                && System.currentTimeMillis() - lastSavedAt > 5000) {
            lastSavedAt = System.currentTimeMillis();
            final double savedSignal = signal;
            final double savedConfidence = confidence;
            final double savedDepth = depth;
            final int savedCalibrated = calibrated ? 1 : 0;
            storage.execute(() -> {
                try {
                    db.add(savedSignal, savedConfidence, savedDepth, savedCalibrated);
                    runOnUiThread(() -> {
                        if (!destroyed) refreshHistory();
                    });
                } catch (RuntimeException e) {
                    runOnUiThread(() -> {
                        if (!destroyed) toast("تعذر حفظ القياس في قاعدة البيانات");
                    });
                }
            });
        }
    }
    private String persistRawSweepIfAvailable(
            JSONObject data, boolean deviceInfoValid, boolean adcPresent) {
        if (!deviceInfoValid || !adcPresent ||
                !data.optBoolean("raw_sweep_available", false)) {
            return "";
        }
        JSONArray received = data.optJSONArray("raw_samples");
        int sampleCount = data.optInt("raw_sample_count", 0);
        int validMask = data.optInt("raw_valid_mask", 0);
        if (received == null || sampleCount < 1 || sampleCount > 8 ||
                received.length() != sampleCount ||
                validMask == 0 || (validMask & ~((1 << sampleCount) - 1)) != 0) {
            return "\nبيانات ADC الخام مرفوضة: تنسيق Sweep غير صالح";
        }

        JSONArray normalized = new JSONArray();
        try {
            for (int i = 0; i < sampleCount; i++) {
                int raw = received.getInt(i);
                if (raw < 0 || raw > 0xFFFF) {
                    return "\nبيانات ADC الخام مرفوضة: قيمة خارج RAW16";
                }
                normalized.put(raw);
            }
        } catch (Exception e) {
            return "\nبيانات ADC الخام مرفوضة: تعذر قراءة العينات";
        }

        final long sequence = data.optLong("raw_sequence", -1L);
        final long deviceTimestampUs = data.optLong("raw_timestamp_us", -1L);
        if (sequence < 0L || deviceTimestampUs < 0L) {
            return "\nبيانات ADC الخام مرفوضة: sequence/timestamp غير صالح";
        }
        final String bridgeSessionId = data.optString("measurement_session_id", "");
        if (!bridgeSessionId.matches("[0-9a-fA-F]{16}")) {
            return "\nبيانات ADC الخام مرفوضة: معرّف جلسة غير صالح";
        }
        if (rawCursorValid && sequence == lastQueuedRawSequence &&
                deviceTimestampUs == lastQueuedRawTimestamp) {
            return "\nآخر Sweep خام: " + sampleCount + " عينات (غير محللة)";
        }
        if (rawCursorValid && lastQueuedRawSequence > sequence &&
                lastQueuedRawSequence - sequence < 0x80000000L) {
            return "\nتم تجاهل Sweep أقدم من المؤشر الحالي";
        }

        lastQueuedRawSequence = sequence;
        lastQueuedRawTimestamp = deviceTimestampUs;
        rawCursorValid = true;
        final int adcModelId = data.optInt("adc_model_id", 0);
        final int sampleFormatId = data.optInt("sample_format_id", 0);
        final int resolutionBits = data.optInt("adc_resolution_bits", 0);
        final int inputModeId = data.optInt("adc_input_mode_id", 0);
        final long vrefUv = data.optLong("adc_vref_uv", 0L);
        final int profileId = data.optInt("raw_profile_id", 0);
        final long profileCrc32 = data.optLong("raw_profile_crc32", 0L);
        final int flags = data.optInt("raw_flags", 0);
        final long deviceInfoGeneration = data.optLong("device_info_generation", 0L);
        final int supplyMv = data.optInt("raw_supply_mv", 0xFFFF);
        final int txCurrentMa = data.optInt("raw_tx_current_ma", 0xFFFF);
        final int temperatureCentiC = data.optInt("raw_temp_centi_c", 0x7FFF);
        final long pulseWidthNs = data.optLong("raw_pulse_width_ns", 0L);
        final int pulseRateHz = data.optInt("raw_pulse_rate_hz", 0);
        final String rawSamplesJson = normalized.toString();

        storage.execute(() -> {
            try {
                db.addRawSweep(sequence, deviceTimestampUs, deviceInfoGeneration,
                        bridgeSessionId, adcModelId, sampleFormatId, resolutionBits, inputModeId, vrefUv,
                        profileId, profileCrc32, flags, pulseWidthNs, pulseRateHz,
                        supplyMv, txCurrentMa, temperatureCentiC,
                        validMask, sampleCount, rawSamplesJson);
                if (!rawPersistenceBlocked) {
                    lastPersistedRawSequence = sequence;
                    lastPersistedRawTimestamp = deviceTimestampUs;
                    lastPersistedRawCursorValid = true;
                    lastPersistedRawInfoGeneration = deviceInfoGeneration;
                    lastPersistedRawBridgeSessionId = bridgeSessionId;
                }
                runOnUiThread(() -> {
                    if (!destroyed) refreshHistory();
                });
            } catch (RuntimeException e) {
                rawPersistenceBlocked = true;
                lastQueuedRawSequence = lastPersistedRawSequence;
                lastQueuedRawTimestamp = lastPersistedRawTimestamp;
                rawCursorValid = lastPersistedRawCursorValid;
                runOnUiThread(() -> {
                    if (!destroyed) toast("تعذر حفظ عينات ADC الخام؛ سيعاد طلب البيانات من آخر سجل محفوظ");
                });
            }
        });
        return "\nآخر Sweep خام: " + sampleCount + " عينات (غير محللة)";
    }

    private void updateControlAvailability() {
        if (detectButton != null) {
            detectButton.setText(detecting ? "إيقاف الكشف" : (txArmed ? "بدء الكشف" : "الكشف غير متاح"));
            detectButton.setEnabled(connected && (detecting || txArmed));
        }
        if (calibrateButton != null) {
            calibrateButton.setEnabled(connected && measurementAvailable);
        }
    }

    private double number(JSONObject o, String... keys) {
        for (String key : keys) if (o.has(key) && !o.isNull(key)) {
            Object v = o.opt(key);
            if (v instanceof Number) return ((Number)v).doubleValue();
            try { return Double.parseDouble(String.valueOf(v)); } catch (Exception ignored) {}
        }
        return Double.NaN;
    }
    private String format(double n) {
        if (Double.isNaN(n) || Double.isInfinite(n)) return "--";
        return String.format(Locale.getDefault(), "%.1f", n);
    }

    private void sendControl(String command) {
        if (!connected) { toast("اتصل بالجهاز أولاً"); return; }
        if ("start".equals(command) && !txArmed) {
            toast("بدء الكشف غير متاح: حماية TX لم تعتمد بعد"); return;
        }
        if ("calibrate".equals(command) && !measurementAvailable) {
            toast("المعايرة غير متاحة: لا توجد عينات ADC"); return;
        }
        final String host = activeHost;
        detectButton.setEnabled(false); calibrateButton.setEnabled(false);
        network.execute(() -> {
            try {
                JSONObject body = new JSONObject(); body.put("command", command);
                requestJson(host + "/control", "POST", body);
                JSONObject status = requestJson(host + "/status", "GET", null);
                runOnUiThread(() -> {
                    if (destroyed) return;
                    applyStatus(status);
                    toast("تم تحديث حالة الجهاز");
                });
            } catch (Exception e) {
                runOnUiThread(() -> {
                    if (destroyed) return;
                    updateControlAvailability();
                    toast("الجهاز لم يقبل الأمر. تحقق من الاتصال وإصدار ESP32");
                });
            }
        });
    }

    private void restoreRawMeasurementCursor() {
        try (Cursor cursor = db.latestRawCursor()) {
            if (cursor.moveToFirst()) {
                lastQueuedRawSequence = cursor.getLong(0);
                lastQueuedRawTimestamp = cursor.getLong(1);
                lastPersistedRawSequence = lastQueuedRawSequence;
                lastPersistedRawTimestamp = lastQueuedRawTimestamp;
                lastPersistedRawInfoGeneration = cursor.getLong(2);
                lastPersistedRawBridgeSessionId = cursor.getString(3);
                lastPersistedRawCursorValid = true;
                rawCursorValid = true;
            }
        } catch (RuntimeException ignored) {
            // Keep the zero cursor on a new/older database; SQLiteOpenHelper
            // upgrades the schema before latestRawCursor() executes.
        }
    }

    private void refreshHistory() {
        if (historyText == null || destroyed) return;
        storage.execute(() -> {
            StringBuilder b = new StringBuilder();
            try (Cursor c = db.latest(8)) {
                if (c.moveToFirst()) {
                    do {
                        String date = new SimpleDateFormat("MM-dd HH:mm", Locale.getDefault())
                                .format(new Date(c.getLong(1)));
                        b.append(date).append("  |  إشارة ").append(format(c.getDouble(2)));
                        if (!c.isNull(3)) b.append("  |  ثقة ").append(format(c.getDouble(3))).append("%");
                        if (!c.isNull(4)) b.append("  |  عمق ").append(format(c.getDouble(4))).append(" سم");
                        b.append("\n");
                    } while (c.moveToNext());
                }
            } catch (RuntimeException e) {
                b.setLength(0);
            }

            int rawCount = 0;
            try {
                rawCount = db.rawSweepCount();
                if (rawCount > 0) {
                    b.append("بيانات ADC الخام المحفوظة: ").append(rawCount)
                            .append(" Sweep (أكواد خام غير مصنفة ولا تمثل عمقاً أو نوع معدن).\n");
                    try (Cursor raw = db.latestRaw(3)) {
                        while (raw.moveToNext()) {
                            b.append("RAW16 #").append(raw.getLong(0))
                                    .append(" • ").append(raw.getInt(1)).append(" عينات")
                                    .append(" • ADC ").append(raw.getInt(2)).append("\n");
                        }
                    }
                }
            } catch (RuntimeException ignored) { }

            final String rendered = b.length() == 0
                    ? "لا توجد قياسات أو عينات محفوظة بعد" : b.toString().trim();
            runOnUiThread(() -> {
                if (!destroyed && historyText != null) historyText.setText(rendered);
            });
        });
    }
    private void exportHistory() {
        storage.execute(() -> {
            final String csv;
            try {
                csv = db.exportCsv();
            } catch (RuntimeException e) {
                runOnUiThread(() -> {
                    if (!destroyed) toast("تعذر قراءة سجل القياسات");
                });
                return;
            }
            runOnUiThread(() -> {
                if (destroyed) return;
                if (csv.isEmpty()) { toast("السجل فارغ حالياً"); return; }
                Intent share = new Intent(Intent.ACTION_SEND); share.setType("text/csv");
                share.putExtra(Intent.EXTRA_SUBJECT, "سجل قياسات Islam Detector");
                share.putExtra(Intent.EXTRA_TEXT, csv);
                startActivity(Intent.createChooser(share, "تصدير سجل القياسات"));
            });
        });
    }
    private void toast(String message) {
        if (!destroyed) Toast.makeText(this, message, Toast.LENGTH_SHORT).show();
    }

    @Override protected void onResume() {
        super.onResume();
        activityVisible = true;
        if (connected) {
            handler.removeCallbacks(pollTask);
            handler.post(pollTask);
        }
    }

    @Override protected void onPause() {
        activityVisible = false;
        handler.removeCallbacks(pollTask);
        super.onPause();
    }

    @Override protected void onDestroy() {
        destroyed = true;
        activityVisible = false;
        handler.removeCallbacksAndMessages(null);
        network.shutdownNow();
        if (db != null) {
            final DetectorDb database = db;
            storage.execute(() -> database.close());
            storage.shutdown();
        }
        super.onDestroy();
    }

    private static class DetectorDb extends SQLiteOpenHelper {
        DetectorDb(Context c) { super(c, "islam_detector.db", null, 5); }

        private void createRawSweepTable(SQLiteDatabase db) {
            db.execSQL("CREATE TABLE IF NOT EXISTS raw_sweeps (" +
                    "id INTEGER PRIMARY KEY AUTOINCREMENT," +
                    "received_timestamp INTEGER NOT NULL," +
                    "sequence INTEGER NOT NULL," +
                    "device_timestamp_us INTEGER NOT NULL," +
                    "device_info_generation INTEGER NOT NULL DEFAULT 0," +
                    "bridge_session_id TEXT NOT NULL DEFAULT '0000000000000000'," +
                    "adc_model_id INTEGER NOT NULL," +
                    "sample_format_id INTEGER NOT NULL," +
                    "resolution_bits INTEGER NOT NULL," +
                    "input_mode_id INTEGER NOT NULL," +
                    "vref_uv INTEGER NOT NULL," +
                    "profile_id INTEGER NOT NULL," +
                    "profile_crc32 INTEGER NOT NULL," +
                    "flags INTEGER NOT NULL," +
                    "pulse_width_ns INTEGER NOT NULL," +
                    "pulse_rate_hz INTEGER NOT NULL," +
                    "supply_mv INTEGER NOT NULL DEFAULT 65535," +
                    "tx_current_ma INTEGER NOT NULL DEFAULT 65535," +
                    "temperature_centi_c INTEGER NOT NULL DEFAULT 32767," +
                    "valid_mask INTEGER NOT NULL," +
                    "sample_count INTEGER NOT NULL," +
                    "raw_samples TEXT NOT NULL," +
                    "UNIQUE(bridge_session_id, device_info_generation, sequence, device_timestamp_us))");
            db.execSQL("CREATE INDEX IF NOT EXISTS idx_raw_sweeps_time ON raw_sweeps(received_timestamp DESC)");
        }

        @Override public void onCreate(SQLiteDatabase db) {
            db.execSQL("CREATE TABLE readings (id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp INTEGER NOT NULL, signal REAL NOT NULL, confidence REAL, depth REAL, calibrated INTEGER NOT NULL)");
            db.execSQL("CREATE INDEX idx_readings_time ON readings(timestamp DESC)");
            createRawSweepTable(db);
        }

        @Override public void onUpgrade(SQLiteDatabase db, int oldVersion, int newVersion) {
            if (oldVersion < 2) {
                // Create the current schema for databases upgrading directly from v1.
                createRawSweepTable(db);
                return;
            }
            if (oldVersion < 3) {
                db.execSQL("ALTER TABLE raw_sweeps ADD COLUMN device_info_generation INTEGER NOT NULL DEFAULT 0");
                db.execSQL("ALTER TABLE raw_sweeps ADD COLUMN supply_mv INTEGER NOT NULL DEFAULT 65535");
                db.execSQL("ALTER TABLE raw_sweeps ADD COLUMN tx_current_ma INTEGER NOT NULL DEFAULT 65535");
                db.execSQL("ALTER TABLE raw_sweeps ADD COLUMN temperature_centi_c INTEGER NOT NULL DEFAULT 32767");
                oldVersion = 3;
            }
            if (oldVersion < 4) {
                // v4 separated producer info generation in the unique key.
                db.execSQL("DROP INDEX IF EXISTS idx_raw_sweeps_time");
                db.execSQL("ALTER TABLE raw_sweeps RENAME TO raw_sweeps_v3");
                createRawSweepTable(db);
                db.execSQL("INSERT INTO raw_sweeps (received_timestamp,sequence,device_timestamp_us," +
                        "device_info_generation,adc_model_id,sample_format_id,resolution_bits,input_mode_id," +
                        "vref_uv,profile_id,profile_crc32,flags,pulse_width_ns,pulse_rate_hz,supply_mv," +
                        "tx_current_ma,temperature_centi_c,valid_mask,sample_count,raw_samples) " +
                        "SELECT received_timestamp,sequence,device_timestamp_us,device_info_generation," +
                        "adc_model_id,sample_format_id,resolution_bits,input_mode_id,vref_uv,profile_id," +
                        "profile_crc32,flags,pulse_width_ns,pulse_rate_hz,supply_mv,tx_current_ma," +
                        "temperature_centi_c,valid_mask,sample_count,raw_samples FROM raw_sweeps_v3");
                db.execSQL("DROP TABLE raw_sweeps_v3");
                oldVersion = 4;
            }
            if (oldVersion < 5) {
                db.execSQL("DROP INDEX IF EXISTS idx_raw_sweeps_time");
                db.execSQL("ALTER TABLE raw_sweeps RENAME TO raw_sweeps_v4");
                createRawSweepTable(db);
                db.execSQL("INSERT INTO raw_sweeps (received_timestamp,sequence,device_timestamp_us," +
                        "device_info_generation,bridge_session_id,adc_model_id,sample_format_id," +
                        "resolution_bits,input_mode_id,vref_uv,profile_id,profile_crc32,flags," +
                        "pulse_width_ns,pulse_rate_hz,supply_mv,tx_current_ma,temperature_centi_c," +
                        "valid_mask,sample_count,raw_samples) " +
                        "SELECT received_timestamp,sequence,device_timestamp_us,device_info_generation," +
                        "'0000000000000000',adc_model_id,sample_format_id,resolution_bits,input_mode_id," +
                        "vref_uv,profile_id,profile_crc32,flags,pulse_width_ns,pulse_rate_hz,supply_mv," +
                        "tx_current_ma,temperature_centi_c,valid_mask,sample_count,raw_samples FROM raw_sweeps_v4");
                db.execSQL("DROP TABLE raw_sweeps_v4");
            }
        }

        void add(double signal, double confidence, double depth, int calibrated) {
            android.content.ContentValues v = new android.content.ContentValues();
            v.put("timestamp", System.currentTimeMillis()); v.put("signal", signal);
            if (!Double.isNaN(confidence)) v.put("confidence", confidence);
            if (!Double.isNaN(depth)) v.put("depth", depth);
            v.put("calibrated", calibrated); getWritableDatabase().insert("readings", null, v);
        }

        void addRawSweep(long sequence, long deviceTimestampUs, long deviceInfoGeneration,
                String bridgeSessionId, int adcModelId, int sampleFormatId, int resolutionBits,
                int inputModeId, long vrefUv,
                int profileId, long profileCrc32, int flags, long pulseWidthNs,
                int pulseRateHz, int supplyMv, int txCurrentMa, int temperatureCentiC,
                int validMask, int sampleCount, String rawSamplesJson) {
            android.content.ContentValues v = new android.content.ContentValues();
            v.put("received_timestamp", System.currentTimeMillis());
            v.put("sequence", sequence);
            v.put("device_timestamp_us", deviceTimestampUs);
            v.put("device_info_generation", deviceInfoGeneration);
            v.put("bridge_session_id", bridgeSessionId);
            v.put("adc_model_id", adcModelId);
            v.put("sample_format_id", sampleFormatId);
            v.put("resolution_bits", resolutionBits);
            v.put("input_mode_id", inputModeId);
            v.put("vref_uv", vrefUv);
            v.put("profile_id", profileId);
            v.put("profile_crc32", profileCrc32);
            v.put("flags", flags);
            v.put("pulse_width_ns", pulseWidthNs);
            v.put("pulse_rate_hz", pulseRateHz);
            v.put("supply_mv", supplyMv);
            v.put("tx_current_ma", txCurrentMa);
            v.put("temperature_centi_c", temperatureCentiC);
            v.put("valid_mask", validMask);
            v.put("sample_count", sampleCount);
            v.put("raw_samples", rawSamplesJson);
            long inserted = getWritableDatabase().insertWithOnConflict(
                    "raw_sweeps", null, v, SQLiteDatabase.CONFLICT_IGNORE);
            if (inserted < 0L && !rawSweepExists(
                    bridgeSessionId, deviceInfoGeneration, sequence, deviceTimestampUs)) {
                throw new IllegalStateException("SQLite did not persist raw sweep");
            }
        }

        private boolean rawSweepExists(String bridgeSessionId, long generation,
                long sequence, long deviceTimestampUs) {
            try (Cursor c = getReadableDatabase().rawQuery(
                    "SELECT 1 FROM raw_sweeps WHERE bridge_session_id=? " +
                    "AND device_info_generation=? AND sequence=? AND device_timestamp_us=? LIMIT 1",
                    new String[] { bridgeSessionId, Long.toString(generation),
                            Long.toString(sequence), Long.toString(deviceTimestampUs) })) {
                return c.moveToFirst();
            }
        }

        int rawSweepCount() {
            try (Cursor c = getReadableDatabase().rawQuery(
                    "SELECT COUNT(*) FROM raw_sweeps", null)) {
                return c.moveToFirst() ? c.getInt(0) : 0;
            }
        }

        Cursor latestRawCursor() {
            return getReadableDatabase().rawQuery(
                    "SELECT sequence,device_timestamp_us,device_info_generation,bridge_session_id FROM raw_sweeps " +
                    "ORDER BY received_timestamp DESC,id DESC LIMIT 1", null);
        }

        Cursor latestRaw(int limit) {
            return getReadableDatabase().rawQuery(
                    "SELECT sequence,sample_count,adc_model_id FROM raw_sweeps " +
                    "ORDER BY received_timestamp DESC LIMIT " + limit, null);
        }

        Cursor latest(int limit) {
            return getReadableDatabase().rawQuery(
                    "SELECT id,timestamp,signal,confidence,depth,calibrated " +
                    "FROM readings ORDER BY timestamp DESC LIMIT " + limit, null);
        }

        String exportCsv() {
            StringBuilder b = new StringBuilder();
            SQLiteDatabase database = getReadableDatabase();
            try (Cursor c = database.rawQuery(
                    "SELECT timestamp,signal,confidence,depth,calibrated " +
                    "FROM readings ORDER BY timestamp ASC", null)) {
                if (c.moveToFirst()) {
                    b.append("timestamp,signal,confidence_percent,depth_cm,calibrated\n");
                    do {
                        b.append(c.getLong(0)).append(',').append(c.getDouble(1)).append(',');
                        b.append(c.isNull(2) ? "" : c.getDouble(2)).append(',');
                        b.append(c.isNull(3) ? "" : c.getDouble(3)).append(',')
                                .append(c.getInt(4)).append('\n');
                    } while (c.moveToNext());
                }
            }
            try (Cursor c = database.rawQuery(
                    "SELECT received_timestamp,sequence,device_timestamp_us,device_info_generation," +
                    "bridge_session_id,adc_model_id,sample_format_id,resolution_bits,input_mode_id,vref_uv,profile_id," +
                    "profile_crc32,flags,pulse_width_ns,pulse_rate_hz,supply_mv,tx_current_ma,temperature_centi_c," +
                    "valid_mask,sample_count,raw_samples " +
                    "FROM raw_sweeps ORDER BY received_timestamp ASC", null)) {
                if (c.moveToFirst()) {
                    if (b.length() > 0) b.append('\n');
                    b.append("raw_received_timestamp,sequence,device_timestamp_us,device_info_generation," +
                            "bridge_session_id,adc_model_id,sample_format_id,resolution_bits,input_mode_id,vref_uv,profile_id," +
                            "profile_crc32,flags,pulse_width_ns,pulse_rate_hz,supply_mv,tx_current_ma,temperature_centi_c," +
                            "valid_mask,sample_count,raw_samples_json\n");
                    do {
                        for (int i = 0; i < 4; i++) {
                            if (i > 0) b.append(',');
                            b.append(c.getLong(i));
                        }
                        b.append(",\"").append(c.getString(4).replace("\"", "\"\"")).append("\"");
                        for (int i = 5; i < 20; i++) {
                            b.append(',').append(c.getLong(i));
                        }
                        String raw = c.getString(20).replace("\"", "\"\"");
                        b.append(",\"").append(raw).append("\"\n");
                    } while (c.moveToNext());
                }
            }
            return b.toString();
        }
    }
}
