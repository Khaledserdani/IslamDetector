package com.islamfreeagent.app;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.app.AlertDialog;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.os.Build;
import android.text.InputType;
import android.text.InputFilter;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import org.json.JSONObject;
import org.json.JSONArray;

import java.io.File;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MainActivity extends Activity {
    private static final int REQUEST_IMPORT_MODEL = 7104;
    private static final int BG = Color.rgb(8, 16, 29);
    private static final int PANEL = Color.rgb(19, 33, 51);
    private static final int MUTED = Color.rgb(157, 177, 199);
    private static final int GREEN = Color.rgb(34, 145, 116);
    private AgentTaskStore store;
    private LinearLayout taskList;
    private TextView countText;
    private EditText dcVoltageInput;
    private EditText dcResistorsInput;
    private TextView dcResultText;
    private EditText circuitSpecInput;
    private TextView circuitResultText;
    private AgentGroundMapView groundMapView;
    private TextView aiStatusText;
    private TextView aiReplyText;
    private EditText aiPromptInput;
    private Button aiSendButton;
    private OnDeviceAiEngine localAi;
    private String activeExecutionTaskId = null;
    private final ExecutorService modelExecutor = Executors.newSingleThreadExecutor();
    private final ExecutorService networkExecutor = Executors.newSingleThreadExecutor();

    /** WorkManager normally initializes through AndroidX Startup; initialize explicitly as a safe fallback. */
    private static synchronized androidx.work.WorkManager workManager(Context context) {
        try {
            return androidx.work.WorkManager.getInstance(context);
        } catch (IllegalStateException notInitialized) {
            try {
                androidx.work.WorkManager.initialize(
                        context.getApplicationContext(),
                        new androidx.work.Configuration.Builder().build());
            } catch (IllegalStateException initializationRace) {
                // Another startup path may have initialized it between getInstance and initialize.
            }
            return androidx.work.WorkManager.getInstance(context);
        }
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(BG);
        getWindow().setNavigationBarColor(BG);
        store = new AgentTaskStore(this);
        localAi = new OnDeviceAiEngine(getCacheDir().getAbsolutePath());
        buildScreen();
        observeModelDownloadWork();
        loadSavedGitHubSettings();
        renderTasks();
    }

    @Override protected void onResume() {
        super.onResume();
        if (aiStatusText != null) refreshModelStatus();
    }

    @Override protected void onDestroy() {
        if (modelDownloadObserver != null) {
            workManager(getApplicationContext())
                    .getWorkInfosForUniqueWorkLiveData(ModelDownloadWorker.UNIQUE_WORK_NAME)
                    .removeObserver(modelDownloadObserver);
            modelDownloadObserver = null;
            modelDownloadObserverAttached = false;
        }
        localAi.close();
        modelExecutor.shutdownNow();
        networkExecutor.shutdownNow();
        super.onDestroy();
    }

    private void buildScreen() {
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setBackgroundColor(BG);
        // Android 15 enforces edge-to-edge for targetSdk 35; keep content clear
        // of the status and navigation bars on both new and older Android versions.
        scroll.setClipToPadding(false);
        scroll.setOnApplyWindowInsetsListener((view, insets) -> {
            view.setPadding(0, insets.getSystemWindowInsetTop(), 0, insets.getSystemWindowInsetBottom());
            return insets;
        });

        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(18), dp(22), dp(18), dp(28));
        page.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        scroll.addView(page);

        TextView title = text("ISLAM FREE AGENT", 25, Color.WHITE, true);
        title.setGravity(Gravity.CENTER);
        page.addView(title, matchWrap());

        TextView subtitle = text("المدير المساعد لمشروع إسلام", 15, MUTED, false);
        subtitle.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams sub = matchWrap();
        sub.topMargin = dp(6);
        page.addView(subtitle, sub);

        LinearLayout notice = panel();
        TextView noticeTitle = text("مدير محلي مستقل على الهاتف", 16, Color.rgb(255, 205, 120), true);
        notice.addView(noticeTitle, matchWrap());
        TextView noticeBody = text("إدارة المهام والمختبر الحسابي تعمل على الهاتف. ويمكن تشغيل نموذج ذكاء اصطناعي محلي بعد تنزيله مجاناً مرة واحدة؛ لا نستخدم خادماً أو اشتراكاً.", 13, MUTED, false);
        LinearLayout.LayoutParams nb = matchWrap(); nb.topMargin = dp(8);
        notice.addView(noticeBody, nb);
        addPanel(page, notice, 18);

        LinearLayout detectorPanel = panel();
        detectorPanel.addView(text("كاشف إسلام PI — اتصال الهاتف بالجهاز", 17, Color.WHITE, true), matchWrap());
        detectorPanel.addView(text("واجهة الاتصال والقراءات وسجل القياس عبر Wi‑Fi. لا تعمل قراءة حقيقية قبل توصيل عتاد ESP32-S3 والجهاز.", 12, MUTED, false), matchWrap());
        Button openDetector = actionButton("فتح واجهة الكاشف والاتصال بـ ESP32-S3");
        openDetector.setOnClickListener(v -> startActivity(new Intent(this, com.islamdetector.app.MainActivity.class)));
        detectorPanel.addView(openDetector, actionButtonParams());
        addPanel(page, detectorPanel, 12);

        LinearLayout status = panel();
        status.addView(text("حالة التطبيق", 16, Color.WHITE, true), matchWrap());
        TextView state = text("واجهة الهاتف: تعمل", 14, Color.rgb(130, 220, 185), true);
        LinearLayout.LayoutParams st = matchWrap(); st.topMargin = dp(8);
        status.addView(state, st);
        TextView engine = text("الذكاء المحلي: نزّل النموذج المجاني أول مرة لتشغيله دون إنترنت", 13, MUTED, false);
        LinearLayout.LayoutParams en = matchWrap(); en.topMargin = dp(5);
        status.addView(engine, en);
        addPanel(page, status, 12);

        LinearLayout dcLab = panel();
        dcLab.addView(text("مختبر DC المحلي — يعمل دون كمبيوتر أو إنترنت", 17, Color.WHITE, true), matchWrap());
        TextView dcHelp = text("مصدر جهد مثالي بين vcc والأرضي 0. اكتب المقاومات كسطور مفصولة بفاصلة منقوطة، وكل سطر: العقدة الأولى,العقدة الثانية,المقاومة بالأوم. مثال: vcc,mid,1000;mid,0,1000", 12, MUTED, false);
        LinearLayout.LayoutParams dh = matchWrap(); dh.topMargin = dp(7);
        dcLab.addView(dcHelp, dh);
        dcVoltageInput = textInput("جهد المصدر بالفولت — مثال 10", InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL | InputType.TYPE_NUMBER_FLAG_SIGNED);
        dcResistorsInput = textInput("vcc,mid,1000;mid,0,1000", InputType.TYPE_CLASS_TEXT);
        dcResistorsInput.setSingleLine(false);
        dcResistorsInput.setMinLines(2);
        dcResistorsInput.setGravity(Gravity.TOP | Gravity.LEFT);
        addInput(dcLab, dcVoltageInput);
        addInput(dcLab, dcResistorsInput);
        Button runDc = actionButton("تشغيل محاكاة DC على الهاتف");
        runDc.setOnClickListener(v -> runDcLabSimulation());
        dcLab.addView(runDc, actionButtonParams());
        Button queueDc = actionButton("إضافة التجربة إلى قائمة التشغيل التلقائي");
        queueDc.setOnClickListener(v -> enqueueDcLab());
        dcLab.addView(queueDc, actionButtonParams());
        Button enableNight = actionButton("تفعيل التشغيل التلقائي المستمر");
        enableNight.setOnClickListener(v -> {
            try {
                AgentLabScheduler.enable(this);
                dcResultText.setText("تم تفعيل التشغيل التلقائي؛ يفحص قائمة التجارب دورياً كل 15 دقيقة تقريباً دون توقف عند الساعة 06:00. قد يؤخر Android وقت التشغيل حسب البطارية والنظام.");
            } catch (Exception error) {
                dcResultText.setText("تعذر تفعيل الجدولة: " + error.getMessage());
            }
        });
        dcLab.addView(enableNight, actionButtonParams());
        Button disableNight = actionButton("إيقاف الجدولة الليلية");
        disableNight.setOnClickListener(v -> {
            AgentLabScheduler.disable(this);
            dcResultText.setText("تم طلب إيقاف الجدولة الليلية.");
        });
        dcLab.addView(disableNight, actionButtonParams());
        Button queueStatus = actionButton("تحديث حالة تجارب المختبر");
        queueStatus.setOnClickListener(v -> dcResultText.setText(
                AgentLabQueue.summary(this) + "\n" + AgentLabRunStore.summary(this)));
        dcLab.addView(queueStatus, actionButtonParams());
        Button historyButton = actionButton("عرض سجل نتائج المختبر");
        historyButton.setOnClickListener(v -> showLabRunHistory());
        dcLab.addView(historyButton, actionButtonParams());
        Button catalogButton = actionButton("عرض خريطة قدرات المختبر");
        catalogButton.setOnClickListener(v -> new AlertDialog.Builder(this)
                .setTitle("قدرات ISLAM LAB").setMessage(AgentLabCatalog.describe())
                .setPositiveButton("إغلاق", null).show());
        dcLab.addView(catalogButton, actionButtonParams());
        dcResultText = text("لم تُشغّل محاكاة بعد.", 13, MUTED, false);
        LinearLayout.LayoutParams dr = matchWrap(); dr.topMargin = dp(9);
        dcLab.addView(dcResultText, dr);
        addPanel(page, dcLab, 12);

        LinearLayout circuitPanel = panel();
        circuitPanel.addView(text("مصمم الدارات متعدد الأرجل — محلي", 17, Color.WHITE, true), matchWrap());
        TextView circuitHelp = text("أدخل مواصفة JSON بالإصدار 2. يراجع أنواع العناصر والأرجل وأرقام الحزمة والشبكات، ثم يولّد BOM وNetlist أولياً. لا يخمّن أرقام الأرجل ولا يشغّل SPICE أو KiCad على الهاتف في هذه المرحلة.", 12, MUTED, false);
        LinearLayout.LayoutParams ch = matchWrap(); ch.topMargin = dp(7);
        circuitPanel.addView(circuitHelp, ch);
        circuitSpecInput = textInput("JSON: schema_version, name, ground, components", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        circuitSpecInput.setSingleLine(false); circuitSpecInput.setMinLines(5);
        circuitSpecInput.setGravity(Gravity.TOP | Gravity.LEFT);
        circuitSpecInput.setText("{\"schema_version\":2,\"name\":\"Islam circuit\",\"ground\":\"GND\",\"components\":[{\"ref\":\"R1\",\"type\":\"resistor\",\"pins\":{\"1\":\"VIN\",\"2\":\"GND\"},\"pin_numbers\":{\"1\":\"1\",\"2\":\"2\"},\"value\":1000,\"unit\":\"ohm\",\"rating\":{\"power_w\":0.25}}]}");
        addInput(circuitPanel, circuitSpecInput);
        Button compileCircuit = actionButton("تحقق من الدارة وتوليد BOM وNetlist");
        compileCircuit.setOnClickListener(v -> compileCircuitSpec());
        circuitPanel.addView(compileCircuit, actionButtonParams());
        Button showCatalog = actionButton("عرض مكتبة المكونات والأرجل");
        showCatalog.setOnClickListener(v -> {
            try {
                new AlertDialog.Builder(this).setTitle("مكتبة المكونات")
                        .setMessage(AgentCircuitDesigner.catalog().toString(2))
                        .setPositiveButton("إغلاق", null).show();
            } catch (Exception error) {
                circuitResultText.setText("تعذر عرض المكتبة: " + error.getMessage());
            }
        });
        circuitPanel.addView(showCatalog, actionButtonParams());
        circuitResultText = text("لم يتم فحص أي مخطط بعد.", 12, MUTED, false);
        LinearLayout.LayoutParams cr = matchWrap(); cr.topMargin = dp(8);
        circuitPanel.addView(circuitResultText, cr);
        addPanel(page, circuitPanel, 12);

        LinearLayout fullLabPanel = panel();
        fullLabPanel.addView(text("مختبر ISLAM الهندسي المتكامل", 17, Color.WHITE, true), matchWrap());
        TextView fullLabHelp = text("محركات النبضة PI وAFE وتحليل هندسة ملفات TX/RX. النتائج الحسابية مرجعية ولا تصبح قياسات جهاز حقيقي دون عتاد ومعايرة.", 12, MUTED, false);
        fullLabPanel.addView(fullLabHelp, matchWrap());
        Button openFullLab = actionButton("فتح المختبر الهندسي المدمج");
        openFullLab.setOnClickListener(v -> startActivity(new Intent(this, com.islamlab.app.MainActivity.class)));
        fullLabPanel.addView(openFullLab, actionButtonParams());
        addPanel(page, fullLabPanel, 12);

        LinearLayout mapPanel = panel();
        mapPanel.addView(text("خريطة المسح ثلاثية الأبعاد", 17, Color.WHITE, true), matchWrap());
        mapPanel.addView(text("شبكة مرجعية نسبية مع تكبير ومقياس يدوي/تلقائي. لا تعرض طبقات تربة أو فراغات أو معادن قبل وصول قراءات مكانية حقيقية ومعايرة.", 12, MUTED, false), matchWrap());
        groundMapView = new AgentGroundMapView(this);
        LinearLayout.LayoutParams mapParams = matchWrap(); mapParams.height = dp(250);
        mapPanel.addView(groundMapView, mapParams);
        LinearLayout mapControls = new LinearLayout(this);
        mapControls.setOrientation(LinearLayout.HORIZONTAL);
        Button zoomIn = actionButton("+ تكبير");
        zoomIn.setOnClickListener(v -> groundMapView.zoomIn());
        Button zoomOut = actionButton("- تصغير");
        zoomOut.setOnClickListener(v -> groundMapView.zoomOut());
        Button autoScale = actionButton("مقياس تلقائي");
        autoScale.setOnClickListener(v -> groundMapView.useAutomaticScale());
        mapControls.addView(zoomIn, new LinearLayout.LayoutParams(0, dp(46), 1));
        mapControls.addView(zoomOut, new LinearLayout.LayoutParams(0, dp(46), 1));
        mapControls.addView(autoScale, new LinearLayout.LayoutParams(0, dp(46), 1));
        mapPanel.addView(mapControls, matchWrap());
        addPanel(page, mapPanel, 12);

        addMonoSpiralPanel(page);

        addLocalAiPanel(page);
        addGitHubPanel(page);

        LinearLayout heading = new LinearLayout(this);
        heading.setGravity(Gravity.CENTER_VERTICAL);
        heading.setOrientation(LinearLayout.HORIZONTAL);
        TextView queueTitle = text("مهامي المحلية", 19, Color.WHITE, true);
        heading.addView(queueTitle, new LinearLayout.LayoutParams(0, -2, 1));
        countText = text("0 مهمة", 12, MUTED, false);
        heading.addView(countText, wrap());
        LinearLayout.LayoutParams hp = matchWrap(); hp.topMargin = dp(22);
        page.addView(heading, hp);
        TextView taskHelp = text("بعد إضافة المهمة، اضغط «تنفيذ» ليحللها Qwen ويعرض خطة محدودة قبل أي كتابة.", 12, MUTED, false);
        LinearLayout.LayoutParams taskHelpLp = matchWrap(); taskHelpLp.topMargin = dp(6);
        page.addView(taskHelp, taskHelpLp);

        Button add = button("＋ إضافة مهمة", GREEN);
        LinearLayout.LayoutParams ap = matchWrap(); ap.height = dp(50); ap.topMargin = dp(10);
        page.addView(add, ap);
        add.setOnClickListener(v -> showAddTaskDialog());

        taskList = new LinearLayout(this);
        taskList.setOrientation(LinearLayout.VERTICAL);
        LinearLayout.LayoutParams listLp = matchWrap(); listLp.topMargin = dp(8);
        page.addView(taskList, listLp);

        TextView footer = text("المهام والاختبارات والذكاء الاصطناعي بعد تنزيل النموذج تعمل محلياً على الهاتف. تنزيل النموذج يحتاج اتصال Wi-Fi مرة واحدة.", 12, MUTED, false);
        LinearLayout.LayoutParams fp = matchWrap(); fp.topMargin = dp(20);
        page.addView(footer, fp);
        setContentView(scroll);
        scroll.requestApplyInsets();
    }

    private void addLocalAiPanel(LinearLayout page) {
        LinearLayout ai = panel();
        ai.addView(text("الذكاء الاصطناعي المحلي — Qwen3 0.6B", 17, Color.WHITE, true), matchWrap());
        TextView details = text("نموذج مفتوح بترخيص Apache 2.0. حجمه 586 MB تقريباً. التنزيل قابل للاستكمال بعد انقطاع الإنترنت أو إغلاق التطبيق؛ لا نعيد الأجزاء المحفوظة من الصفر. بعد اكتماله يعمل محلياً دون إنترنت.", 12, MUTED, false);
        LinearLayout.LayoutParams detailsLp = matchWrap(); detailsLp.topMargin = dp(7);
        ai.addView(details, detailsLp);

        Button importLocal = actionButton("استيراد ملف النموذج المحلي من الهاتف");
        importLocal.setOnClickListener(v -> chooseLocalModelFile());
        ai.addView(importLocal, actionButtonParams());

        Button download = actionButton("تنزيل / استكمال النموذج دون فقدان التقدم");
        download.setOnClickListener(v -> startModelDownload());
        ai.addView(download, actionButtonParams());

        Button checkDownload = actionButton("تحديث حالة التنزيل");
        checkDownload.setOnClickListener(v -> refreshModelStatus());
        ai.addView(checkDownload, actionButtonParams());

        Button load = actionButton("التحقق من النموذج وتشغيل الذكاء المحلي");
        load.setOnClickListener(v -> verifyAndLoadModel());
        ai.addView(load, actionButtonParams());

        TextView promptLabel = text("اكتب رسالتك أو سؤالك هنا", 13, Color.WHITE, true);
        LinearLayout.LayoutParams promptLabelLp = matchWrap(); promptLabelLp.topMargin = dp(10);
        ai.addView(promptLabel, promptLabelLp);
        aiPromptInput = textInput("اكتب رسالتك لإسلام هنا", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        aiPromptInput.setSingleLine(false);
        aiPromptInput.setMinLines(2);
        aiPromptInput.setGravity(Gravity.TOP | Gravity.RIGHT);
        addInput(ai, aiPromptInput);

        aiSendButton = actionButton("إرسال إلى الذكاء المحلي");
        aiSendButton.setEnabled(false);
        aiSendButton.setOnClickListener(v -> sendLocalAiMessage());
        ai.addView(aiSendButton, actionButtonParams());

        Button reset = actionButton("بدء محادثة جديدة");
        reset.setOnClickListener(v -> localAi.resetConversation(new OnDeviceAiEngine.Callback() {
            @Override public void onSuccess(String message) {
                runOnUiThread(() -> aiStatusText.setText(message));
            }
            @Override public void onFailure(String message) {
                runOnUiThread(() -> aiStatusText.setText("تعذر إعادة المحادثة: " + message));
            }
        }));
        ai.addView(reset, actionButtonParams());

        aiStatusText = text("النموذج غير منزّل بعد.", 12, MUTED, false);
        LinearLayout.LayoutParams statusLp = matchWrap(); statusLp.topMargin = dp(9);
        ai.addView(aiStatusText, statusLp);
        aiReplyText = text("ستظهر إجابة النموذج هنا.", 13, Color.WHITE, false);
        LinearLayout.LayoutParams replyLp = matchWrap(); replyLp.topMargin = dp(9);
        ai.addView(aiReplyText, replyLp);
        addPanel(page, ai, 12);
        refreshModelStatus();
    }

    private File modelFile() {
        File directory = getExternalFilesDir(null);
        return directory == null ? null : new File(directory, OnDeviceModelSpec.FILE_NAME);
    }

    private boolean modelDownloadRunning = false;
    private boolean modelDownloadObserverAttached = false;
    private androidx.lifecycle.Observer<java.util.List<androidx.work.WorkInfo>> modelDownloadObserver;

    private void chooseLocalModelFile() {
        if (modelDownloadRunning) {
            aiStatusText.setText("هناك عملية نموذج جارية بالفعل؛ لن نبدأ عملية ثانية.");
            return;
        }
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("application/octet-stream");
        intent.putExtra(Intent.EXTRA_TITLE, OnDeviceModelSpec.FILE_NAME);
        startActivityForResult(intent, REQUEST_IMPORT_MODEL);
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != REQUEST_IMPORT_MODEL || resultCode != RESULT_OK || data == null) return;
        Uri selected = data.getData();
        if (selected == null) {
            aiStatusText.setText("لم يتم اختيار ملف.");
            return;
        }
        File destination = modelFile();
        if (destination == null) {
            aiStatusText.setText("مساحة ملفات التطبيق غير متاحة.");
            return;
        }
        modelDownloadRunning = true;
        aiStatusText.setText("جارٍ استيراد ملف النموذج المحلي وفحصه…");
        modelExecutor.execute(() -> {
            try (java.io.InputStream input = getContentResolver().openInputStream(selected)) {
                if (input == null) throw new java.io.IOException("تعذر فتح الملف المختار");
                LocalModelFileImporter.importModel(input, destination, (copied, total) -> {
                    long percent = total > 0 ? copied * 100L / total : 0L;
                    runOnUiThread(() -> aiStatusText.setText(
                            "استيراد النموذج: " + percent + "% • "
                                    + copied / (1024 * 1024) + " / " + total / (1024 * 1024) + " MB"));
                });
                runOnUiThread(() -> {
                    modelDownloadRunning = false;
                    aiStatusText.setText("تم استيراد النموذج والتحقق من بصمته. جارٍ اختبار الذكاء المحلي…");
                    verifyAndLoadModel();
                });
            } catch (Exception error) {
                modelDownloadRunning = false;
                runOnUiThread(() -> aiStatusText.setText(
                        "تعذر استيراد ملف النموذج: " + error.getMessage()
                                + "\nاختر ملف Qwen3 الصحيح أو استخدم التنزيل المباشر."));
            }
        });
    }

    private void observeModelDownloadWork() {
        if (modelDownloadObserverAttached) return;
        modelDownloadObserverAttached = true;
        modelDownloadObserver = workInfos -> {
            boolean active = false;
            int progress = 0;
            if (workInfos != null) {
                for (androidx.work.WorkInfo info : workInfos) {
                    androidx.work.WorkInfo.State state = info.getState();
                    if (state == androidx.work.WorkInfo.State.ENQUEUED
                            || state == androidx.work.WorkInfo.State.RUNNING
                            || state == androidx.work.WorkInfo.State.BLOCKED) {
                        active = true;
                    }
                    if (state == androidx.work.WorkInfo.State.RUNNING) {
                        progress = Math.max(progress, info.getProgress()
                                .getInt(ModelDownloadWorker.KEY_PROGRESS, 0));
                    }
                }
            }
            modelDownloadRunning = active;
            if (active && aiStatusText != null) {
                aiStatusText.setText("تنزيل Qwen3 جارٍ في الخلفية: " + progress + "%.");
            } else if (aiStatusText != null) {
                refreshModelStatus();
            }
        };
        workManager(getApplicationContext())
                .getWorkInfosForUniqueWorkLiveData(ModelDownloadWorker.UNIQUE_WORK_NAME)
                .observeForever(modelDownloadObserver);
    }

    private void startModelDownload() {
        File file = modelFile();
        if (file == null) {
            aiStatusText.setText("مساحة ملفات التطبيق غير متاحة.");
            return;
        }
        if (modelDownloadRunning) {
            aiStatusText.setText("مهمة تنزيل النموذج محفوظة وتعمل أو تنتظر الاتصال.");
            return;
        }
        if (file.isFile() && file.length() == OnDeviceModelSpec.EXPECTED_BYTES) {
            aiStatusText.setText("الملف موجود؛ جارٍ التحقق من بصمته…");
            verifyAndLoadModel();
            return;
        }
        try {
            androidx.work.Constraints constraints = new androidx.work.Constraints.Builder()
                    .setRequiredNetworkType(androidx.work.NetworkType.CONNECTED).build();
            androidx.work.OneTimeWorkRequest request =
                    new androidx.work.OneTimeWorkRequest.Builder(ModelDownloadWorker.class)
                            .setConstraints(constraints)
                            .setBackoffCriteria(androidx.work.BackoffPolicy.EXPONENTIAL,
                                    30, java.util.concurrent.TimeUnit.SECONDS)
                            .build();
            workManager(this).enqueueUniqueWork(
                    ModelDownloadWorker.UNIQUE_WORK_NAME,
                    androidx.work.ExistingWorkPolicy.KEEP, request);
            modelDownloadRunning = true;
            aiStatusText.setText("حُفظت مهمة التنزيل في Android؛ ستستمر بالخلفية وتُستكمل من الجزء المحفوظ بعد انقطاع الاتصال.");
        } catch (Exception error) {
            modelDownloadRunning = false;
            aiStatusText.setText("تعذر جدولة تنزيل النموذج: " + error.getMessage());
        }
    }

    private void refreshModelStatus() {
        File file = modelFile();
        if (file != null && file.isFile() && file.length() == OnDeviceModelSpec.EXPECTED_BYTES) {
            aiStatusText.setText("اكتمل تنزيل ملف النموذج (" + file.length()
                    + " بايت). تحقّق من البصمة قبل التشغيل.");
            return;
        }
        File partial = file == null ? null : new File(file.getParentFile(), OnDeviceModelSpec.FILE_NAME + ".part");
        long saved = partial != null && partial.isFile() ? partial.length() : 0L;
        if (saved > 0) {
            long percent = saved * 100L / OnDeviceModelSpec.EXPECTED_BYTES;
            aiStatusText.setText((modelDownloadRunning ? "التنزيل مستمر: " : "يوجد تنزيل محفوظ قابل للاستكمال: ")
                    + percent + "% • " + saved / (1024 * 1024) + " / "
                    + OnDeviceModelSpec.EXPECTED_BYTES / (1024 * 1024) + " MB");
        } else {
            aiStatusText.setText("النموذج غير موجود داخل إسلام بعد. اختر ملفه المحلي أو نزّله عبر Wi-Fi.");
        }
    }

    private void verifyAndLoadModel() {
        File file = modelFile();
        if (file == null || !file.isFile()) {
            aiStatusText.setText("نزّل النموذج أولاً عبر اتصال الإنترنت.");
            return;
        }
        aiStatusText.setText("جارٍ فحص حجم النموذج وبصمة SHA-256…");
        modelExecutor.execute(() -> {
            final boolean valid;
            try {
                valid = OnDeviceModelSpec.isValid(file);
            } catch (Exception error) {
                runOnUiThread(() -> aiStatusText.setText("تعذر فحص الملف: " + error.getMessage()));
                return;
            }
            runOnUiThread(() -> {
                if (!valid) {
                    aiStatusText.setText("ملف النموذج غير مكتمل أو بصمته غير صحيحة. احذف الملف وأعد تنزيله.");
                    return;
                }
                aiStatusText.setText("البصمة صحيحة. جارٍ تحميل النموذج على معالج الهاتف…");
                localAi.load(file.getAbsolutePath(), new OnDeviceAiEngine.Callback() {
                    @Override public void onSuccess(String message) {
                        runOnUiThread(() -> {
                            aiStatusText.setText(message + " — يعمل دون إنترنت.");
                            aiSendButton.setEnabled(true);
                        });
                    }
                    @Override public void onFailure(String message) {
                        runOnUiThread(() -> {
                            aiStatusText.setText("تعذر تشغيل النموذج: " + message);
                            aiSendButton.setEnabled(false);
                        });
                    }
                });
            });
        });
    }

    private void sendLocalAiMessage() {
        String prompt = aiPromptInput.getText().toString().trim();
        if (prompt.isEmpty()) return;
        aiPromptInput.setText("");
        aiSendButton.setEnabled(false);
        aiReplyText.setText("إسلام يفكر محلياً…");
        localAi.sendMessage(prompt, new OnDeviceAiEngine.Callback() {
            @Override public void onSuccess(String message) {
                runOnUiThread(() -> {
                    aiReplyText.setText(message);
                    aiSendButton.setEnabled(true);
                });
            }
            @Override public void onFailure(String message) {
                runOnUiThread(() -> {
                    aiReplyText.setText("تعذر توليد الرد: " + message);
                    aiSendButton.setEnabled(true);
                });
            }
        });
    }

    private void executeTaskWithLocalAi(AgentTaskStore.Task task) {
        if (!store.contains(task.id)) return;
        if (activeExecutionTaskId != null) {
            showMessage("تنفيذ جارٍ", "انتظر انتهاء المهمة الحالية أولاً.");
            return;
        }
        activeExecutionTaskId = task.id;
        store.setExecutionResult(task.id, false, "");
        aiReplyText.setText("جارٍ تحليل المهمة الحالية: " + task.title);
        renderTasks();
        localAi.planTask("عنوان المهمة: " + task.title + "\nالتفاصيل الكاملة: " + task.description, new OnDeviceAiEngine.Callback() {
            @Override public void onSuccess(String rawPlan) {
                try {
                    String cleaned = rawPlan.trim();
                    int start = cleaned.indexOf('{'), end = cleaned.lastIndexOf('}');
                    if (start < 0 || end <= start) throw new IllegalArgumentException("لم يرجع النموذج خطة JSON صالحة.");
                    JSONObject plan = new JSONObject(cleaned.substring(start, end + 1));
                    if ("unsupported".equals(plan.optString("action", "")))
                        throw new IllegalArgumentException("هذه المهمة خارج الأدوات المحلية المسموحة حالياً.");
                    AgentTaskToolRunner.validate(plan);
                    runOnUiThread(() -> {
                        if (store.contains(task.id) && task.id.equals(activeExecutionTaskId))
                            showTaskPlanConfirmation(task, plan);
                        else if (task.id.equals(activeExecutionTaskId)) activeExecutionTaskId = null;
                    });
                } catch (Exception error) {
                    String message = error.getMessage() == null ? "خطة غير صالحة" : error.getMessage();
                    store.setExecutionResult(task.id, false, "لم تُنفذ المهمة: " + message);
                    runOnUiThread(() -> {
                        if (!task.id.equals(activeExecutionTaskId)) return;
                        activeExecutionTaskId = null;
                        aiReplyText.setText("لم تُنفذ المهمة: " + message);
                        renderTasks();
                        showMessage("تعذر تنفيذ المهمة", message);
                    });
                }
            }
            @Override public void onFailure(String message) {
                store.setExecutionResult(task.id, false, "لم تُنفذ المهمة: " + message);
                runOnUiThread(() -> {
                    if (!task.id.equals(activeExecutionTaskId)) return;
                    activeExecutionTaskId = null;
                    aiReplyText.setText("تعذر تحليل المهمة: " + message);
                    renderTasks();
                });
            }
        });
    }

    private void showTaskPlanConfirmation(AgentTaskStore.Task task, JSONObject plan) {
        if (!store.contains(task.id) || !task.id.equals(activeExecutionTaskId)) {
            if (task.id.equals(activeExecutionTaskId)) activeExecutionTaskId = null;
            return;
        }
        if ("simulate_lab".equals(plan.optString("action", ""))) {
            showLabPlanConfirmation(task, plan);
            return;
        }
        if ("design_circuit".equals(plan.optString("action", ""))) {
            showCircuitPlanConfirmation(task, plan);
            return;
        }
        StringBuilder preview = new StringBuilder("العملية: إنشاء الملفات وقراءتها للتحقق\n")
                .append("المجلد: مساحة عمل التطبيق الخاصة\n\n");
        JSONArray plannedFiles = plan.optJSONArray("files");
        if (plannedFiles != null) {
            for (int i = 0; i < plannedFiles.length(); i++) {
                JSONObject file = plannedFiles.optJSONObject(i);
                if (file != null) preview.append("الملف: ").append(file.optString("filename"))
                        .append("\nالمحتوى المقترح:\n").append(file.optString("content")).append("\n\n");
            }
        } else {
            preview.append("الملف: ").append(plan.optString("filename"))
                    .append("\nالمحتوى المقترح:\n").append(plan.optString("content"));
        }
        preview.append("\nلن يسمح التطبيق بمسارات خارج مجلد العمل أو أوامر النظام.");
        new AlertDialog.Builder(this)
                .setTitle("مراجعة تنفيذ المهمة")
                .setMessage(preview.toString())
                .setPositiveButton("موافقة وكتابة الملفات", (dialog, which) -> {
                    if (!store.contains(task.id) || !task.id.equals(activeExecutionTaskId)) {
                        if (task.id.equals(activeExecutionTaskId)) activeExecutionTaskId = null;
                        showMessage("المهمة تغيّرت", "لم يتم التنفيذ لأن المهمة لم تعد موجودة أو لم تعد المهمة الحالية.");
                        return;
                    }
                    aiReplyText.setText("جارٍ إنشاء الملفات وقراءتها للتحقق…");
                    networkExecutor.execute(() -> {
                        try {
                            String verified;
                            // Serialize the final existence check, file writes, and result save
                            // against task deletion. If deletion wins the lock, no files are written.
                            synchronized (store) {
                                if (!store.contains(task.id))
                                    throw new IllegalStateException("حُذفت المهمة قبل بدء الكتابة؛ لم تُنشأ ملفات.");
                                JSONObject result = new AgentTaskToolRunner(this).execute(plan);
                                JSONArray files = result.getJSONArray("files");
                                StringBuilder report = new StringBuilder("تم التنفيذ والتحقق من جميع الملفات (")
                                        .append(files.length()).append(").\n");
                                for (int i = 0; i < files.length(); i++) {
                                    JSONObject file = files.getJSONObject(i);
                                    report.append("\nالملف: ").append(file.getString("filename"))
                                            .append("\nالمسار: ").append(file.getString("path"))
                                            .append("\nالحجم: ").append(file.getInt("bytes")).append(" بايت")
                                            .append("\nالمحتوى المقروء:\n").append(file.getString("content")).append("\n");
                                }
                                verified = report.toString();
                                if (!store.setExecutionResult(task.id, true, verified))
                                    throw new IllegalStateException("تعذر حفظ نتيجة المهمة.");
                            }
                            runOnUiThread(() -> {
                                if (!task.id.equals(activeExecutionTaskId)) return;
                                activeExecutionTaskId = null;
                                aiReplyText.setText(verified);
                                renderTasks();
                                showMessage("اكتملت المهمة بعد التحقق", verified);
                            });
                        } catch (Exception error) {
                            String message = error.getMessage() == null ? "فشل تنفيذ الملفات" : error.getMessage();
                            store.setExecutionResult(task.id, false, "فشل التنفيذ: " + message);
                            runOnUiThread(() -> {
                                if (!task.id.equals(activeExecutionTaskId)) return;
                                activeExecutionTaskId = null;
                                aiReplyText.setText("فشل التنفيذ: " + message);
                                renderTasks();
                                showMessage("لم تكتمل المهمة", message);
                            });
                        }
                    });
                })
                .setNegativeButton("إلغاء", (dialog, which) -> {
                    activeExecutionTaskId = null;
                    aiReplyText.setText("أُلغي تنفيذ المهمة دون كتابة ملفات.");
                })
                .show();
    }

    private java.util.ArrayList<AgentDcLab.Resistor> readDcResistors() {
        java.util.ArrayList<AgentDcLab.Resistor> resistors = new java.util.ArrayList<>();
        String raw = dcResistorsInput.getText().toString().trim();
        if (raw.isEmpty()) throw new IllegalArgumentException("أدخل مقاومة واحدة على الأقل");
        String[] rows = raw.split("[;\n]+");
        if (rows.length > 100) throw new IllegalArgumentException("الحد الأقصى 100 مقاومة في التجربة");
        for (String row : rows) {
            String[] fields = row.trim().split(",");
            if (fields.length != 3) throw new IllegalArgumentException("صيغة كل مقاومة: عقدة,عقدة,أوم");
            resistors.add(new AgentDcLab.Resistor(fields[0].trim(), fields[1].trim(),
                    Double.parseDouble(fields[2].trim())));
        }
        return resistors;
    }

    /**
     * On-device UI for the explicit shared Mono Spiral TX/RX reduced-order model.
     * All physical and timing values are user-supplied; no coil/power defaults are implied.
     */
    private void addMonoSpiralPanel(LinearLayout parent) {
        LinearLayout mono = panel();
        mono.addView(text("مختبر Mono Spiral PI — ملف واحد مشترك TX/RX", 17, Color.WHITE, true), matchWrap());
        TextView help = text(
                "أدخل القيم صراحة. وحدات الإدخال موضحة بجانب كل حقل. مقاومة/جهد التثبيت: املأ واحداً فقط. هذا نموذج RL مكافئ للهدف وليس محاكاة FEM أو اعتماداً لدارة القدرة.",
                12, MUTED, false);
        LinearLayout.LayoutParams hp = matchWrap(); hp.topMargin = dp(7);
        mono.addView(help, hp);

        int numeric = InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL
                | InputType.TYPE_NUMBER_FLAG_SIGNED;
        EditText coilR = textInput("مقاومة الملف Rcoil (Ω)", numeric);
        EditText coilL = textInput("محاثة الملف Lcoil (µH)", numeric);
        EditText targetR = textInput("مقاومة الهدف المكافئة Rtarget (Ω)", numeric);
        EditText targetL = textInput("محاثة الهدف المكافئة Ltarget (µH)", numeric);
        EditText mutual = textInput("المحاثة المتبادلة M (µH)", numeric);
        EditText supply = textInput("جهد التغذية المفترض في النموذج (V)", numeric);
        EditText pulse = textInput("عرض النبضة (µs)", numeric);
        EditText clampR = textInput("مقاومة التثبيت (Ω) — اتركه فارغاً إذا اخترت جهد التثبيت", numeric);
        EditText clampV = textInput("جهد التثبيت (V) — اتركه فارغاً إذا اخترت مقاومة التثبيت", numeric);
        EditText driverR = textInput("مقاومة السائق التسلسلية (Ω)", numeric);
        EditText recovery = textInput("تعافي AFE / blanking (µs)", numeric);
        EditText sampleStart = textInput("بداية نافذة الاستقبال بعد التعافي (µs)", numeric);
        EditText sampleStop = textInput("نهاية نافذة الاستقبال بعد التعافي (µs)", numeric);
        EditText step = textInput("الخطوة الزمنية dt (µs)", numeric);

        EditText[] fields = {coilR, coilL, targetR, targetL, mutual, supply, pulse,
                clampR, clampV, driverR, recovery, sampleStart, sampleStop, step};
        for (EditText field : fields) addInput(mono, field);

        TextView output = text("لم تُشغّل محاكاة Mono Spiral بعد.", 13, MUTED, false);
        LinearLayout.LayoutParams op = matchWrap(); op.topMargin = dp(9);
        mono.addView(output, op);
        Button run = actionButton("تشغيل محاكاة الملف المشترك");
        run.setOnClickListener(v -> {
            final MonoSpiralPiPulseInput input;
            try {
                input = readMonoSpiralInput(fields);
            } catch (Exception error) {
                output.setText("مدخلات غير صالحة: " + error.getMessage());
                return;
            }
            output.setText("جارٍ حساب الاستجابة العابرة للملف المشترك…");
            networkExecutor.execute(() -> {
                try {
                    MonoSpiralPiPulseEngine.Result result = MonoSpiralPiPulseEngine.simulate(input);
                    int activeSamples = 0;
                    for (boolean active : result.rxSampleActive) if (active) activeSamples++;
                    String report = "نتيجة النموذج الحسابي — ليست نتيجة قياس عتادي\\n"
                            + String.format(java.util.Locale.US,
                            "تيار الملف عند إطفاء النبضة: %.6f A\\nأقصى تيار الملف: %.6f A\\n"
                                    + "أقصى تيار هدف مكافئ: %.6f A\\nأقصى جهد RX داخل نافذة العينة: %.9f V\\n"
                                    + "عدد عينات الاستقبال: %d\\n",
                            result.coilCurrentAtTurnoffA, result.peakCoilCurrentA,
                            result.peakTargetCurrentA, result.peakRxVoltageV, activeSamples)
                            + "ملاحظة: لا تستخدم هذه الأرقام لضبط مرحلة القدرة قبل نمذجة MOSFET/TVS والحرارة والتحقق العتادي.";
                    runOnUiThread(() -> output.setText(report));
                } catch (Exception error) {
                    runOnUiThread(() -> output.setText("فشلت المحاكاة: " + error.getMessage()));
                }
            });
        });
        mono.addView(run, actionButtonParams());
        Button queue = actionButton("إضافة المحاكاة إلى التشغيل التلقائي");
        queue.setOnClickListener(v -> {
            try {
                MonoSpiralPiPulseInput input = readMonoSpiralInput(fields);
                String id = AgentLabQueue.enqueueMonoSpiral(this, input);
                AgentLabScheduler.kick(this);
                output.setText("حُفظت المحاكاة في الطابور وبدأ طلب تشغيلها عبر Android WorkManager. المعرّف: "
                        + id + "\\n" + AgentLabQueue.summary(this)
                        + "\\nالتنفيذ خاضع لجدولة Android وتوفير الطاقة.");
            } catch (Exception error) {
                output.setText("تعذر إدراج المحاكاة: " + error.getMessage());
            }
        });
        mono.addView(queue, actionButtonParams());
        addPanel(parent, mono, 12);
    }

    private MonoSpiralPiPulseInput readMonoSpiralInput(EditText[] fields) {
        if (fields == null || fields.length != 14) {
            throw new IllegalArgumentException("حقول Mono Spiral غير مكتملة");
        }
        return new MonoSpiralPiPulseInput(
                requiredValue(fields[0], "Rcoil"),
                requiredValue(fields[1], "Lcoil") * 1e-6,
                requiredValue(fields[2], "Rtarget"),
                requiredValue(fields[3], "Ltarget") * 1e-6,
                requiredValue(fields[4], "M") * 1e-6,
                requiredValue(fields[5], "جهد التغذية"),
                requiredValue(fields[6], "عرض النبضة") * 1e-6,
                optionalValue(fields[7]), optionalValue(fields[8]),
                requiredValue(fields[9], "مقاومة السائق"),
                requiredValue(fields[10], "تعافي AFE") * 1e-6,
                requiredValue(fields[11], "بداية نافذة الاستقبال") * 1e-6,
                requiredValue(fields[12], "نهاية نافذة الاستقبال") * 1e-6,
                requiredValue(fields[13], "dt") * 1e-6);
    }

    private double requiredValue(EditText field, String label) {
        String value = field.getText().toString().trim();
        if (value.isEmpty()) throw new IllegalArgumentException("أدخل " + label);
        double parsed = Double.parseDouble(value);
        if (Double.isNaN(parsed) || Double.isInfinite(parsed)) {
            throw new IllegalArgumentException(label + " يجب أن يكون رقماً محدوداً");
        }
        return parsed;
    }

    private Double optionalValue(EditText field) {
        String value = field.getText().toString().trim();
        if (value.isEmpty()) return null;
        double parsed = Double.parseDouble(value);
        if (Double.isNaN(parsed) || Double.isInfinite(parsed)) {
            throw new IllegalArgumentException("قيمة التثبيت يجب أن تكون رقماً محدوداً");
        }
        return parsed;
    }

    private void enqueueDcLab() {
        try {
            double volts = Double.parseDouble(dcVoltageInput.getText().toString().trim());
            String id = AgentLabQueue.enqueue(this, volts, readDcResistors());
            dcResultText.setText("حُفظت التجربة في قائمة التشغيل التلقائي. المعرّف: " + id
                    + "\n" + AgentLabQueue.summary(this));
        } catch (Exception error) {
            dcResultText.setText("تعذر حفظ التجربة: " + error.getMessage());
        }
    }

    private void runDcLabSimulation() {
        final double volts;
        final java.util.ArrayList<AgentDcLab.Resistor> resistors = new java.util.ArrayList<>();
        try {
            volts = Double.parseDouble(dcVoltageInput.getText().toString().trim());
            String raw = dcResistorsInput.getText().toString().trim();
            if (raw.isEmpty()) throw new IllegalArgumentException("أدخل مقاومة واحدة على الأقل");
            String[] rows = raw.split("[;\n]+");
            if (rows.length > 100) throw new IllegalArgumentException("الحد الأقصى 100 مقاومة في التجربة");
            for (String row : rows) {
                String[] fields = row.trim().split(",");
                if (fields.length != 3) throw new IllegalArgumentException("صيغة كل مقاومة: عقدة,عقدة,أوم");
                resistors.add(new AgentDcLab.Resistor(fields[0].trim(), fields[1].trim(),
                        Double.parseDouble(fields[2].trim())));
            }
        } catch (Exception error) {
            dcResultText.setText("مدخلات غير صحيحة: " + error.getMessage());
            return;
        }
        dcResultText.setText("جارٍ حل الدارة والتحقق من قانون كيرشوف…");
        networkExecutor.execute(() -> {
            try {
                AgentDcLab.Result result = AgentDcLab.solve("0", "vcc", volts, resistors);
                JSONObject labInputs = new JSONObject();
                JSONObject labOutputs = new JSONObject();
                JSONArray resistorRows = new JSONArray();
                JSONObject nodeVoltages = new JSONObject();
                for (AgentDcLab.Resistor resistor : resistors) {
                    resistorRows.put(new JSONObject().put("a", resistor.a).put("b", resistor.b).put("ohms", resistor.ohms));
                }
                for (java.util.Map.Entry<String, Double> entry : result.nodeVoltages.entrySet()) {
                    nodeVoltages.put(entry.getKey(), entry.getValue());
                }
                labInputs.put("lab_id", AgentLabRunner.DC_LAB_ID);
                labInputs.put("ground", "0");
                labInputs.put("source_node", "vcc");
                labInputs.put("source_voltage_v", volts);
                labInputs.put("resistors", resistorRows);
                labOutputs.put("node_voltages_v", nodeVoltages);
                labOutputs.put("source_current_a", result.sourceCurrentAmps);
                labOutputs.put("max_kcl_residual_a", result.maximumKclResidualAmps);
                boolean numericallyVerified = result.maximumKclResidualAmps <= 1.0e-8;
                AgentLabRunStore.record(this, AgentLabRunner.DC_LAB_ID,
                        AgentLabRunner.DC_ENGINE_VERSION, "manual_ui", labInputs, labOutputs,
                        numericallyVerified, "فحص KCL؛ أقصى متبقي تيار = "
                                + String.format(java.util.Locale.US, "%.6e A", result.maximumKclResidualAmps));
                StringBuilder report = new StringBuilder("النتيجة — جهد العقد:\n");
                for (java.util.Map.Entry<String, Double> entry : result.nodeVoltages.entrySet()) {
                    report.append(entry.getKey()).append(" = ")
                            .append(String.format(java.util.Locale.US, "%.6f V", entry.getValue())).append("\n");
                }
                report.append("تيار المصدر: ")
                        .append(String.format(java.util.Locale.US, "%.9f A", result.sourceCurrentAmps))
                        .append("\nأقصى خطأ KCL: ")
                        .append(String.format(java.util.Locale.US, "%.3e A", result.maximumKclResidualAmps));
                final String message = report.toString();
                runOnUiThread(() -> dcResultText.setText(message));
            } catch (Exception error) {
                runOnUiThread(() -> dcResultText.setText("تعذر حل الدارة: " + error.getMessage()));
            }
        });
    }

    private void compileCircuitSpec() {
        try {
            JSONObject spec = new JSONObject(circuitSpecInput.getText().toString());
            JSONObject result = AgentCircuitDesigner.compile(spec);
            circuitResultText.setText(result.toString(2));
        } catch (Exception error) {
            circuitResultText.setText("رفض المخطط: " + error.getMessage());
        }
    }

    private void showCircuitPlanConfirmation(AgentTaskStore.Task task, JSONObject plan) {
        JSONObject design = plan.optJSONObject("design");
        String preview;
        try { preview = design == null ? plan.toString(2) : design.toString(2); }
        catch (Exception error) { preview = plan.toString(); }
        new AlertDialog.Builder(this)
                .setTitle("مراجعة تصميم الدارة")
                .setMessage("سيتم فحص بنية المكونات والأرجل وتوليد BOM وNetlist أوليين فقط. هذا ليس محاكاة كهربائية ولا اعتماداً للتصنيع أو KiCad/ERC.\n\n" + preview)
                .setPositiveButton("موافقة وفحص المخطط", (dialog, which) -> {
                    if (!store.contains(task.id) || !task.id.equals(activeExecutionTaskId)) {
                        activeExecutionTaskId = null;
                        showMessage("المهمة تغيّرت", "أُلغي الفحص لأن المهمة لم تعد موجودة.");
                        return;
                    }
                    networkExecutor.execute(() -> {
                        try {
                            JSONObject result = new AgentTaskToolRunner(this).execute(plan);
                            String report = result.toString(2);
                            if (!store.setExecutionResult(task.id, true, report))
                                throw new IllegalStateException("تعذر حفظ نتيجة فحص المخطط.");
                            runOnUiThread(() -> {
                                if (!task.id.equals(activeExecutionTaskId)) return;
                                activeExecutionTaskId = null;
                                aiReplyText.setText("اكتمل فحص البنية فقط؛ لم تُجرَ محاكاة أو مراجعة تصنيع.\n" + report);
                                circuitResultText.setText(report);
                                renderTasks();
                            });
                        } catch (Exception error) {
                            String message = error.getMessage() == null ? "رفض المخطط" : error.getMessage();
                            store.setExecutionResult(task.id, false, message);
                            runOnUiThread(() -> {
                                if (!task.id.equals(activeExecutionTaskId)) return;
                                activeExecutionTaskId = null;
                                aiReplyText.setText("رُفض المخطط: " + message);
                                renderTasks();
                            });
                        }
                    });
                })
                .setNegativeButton("إلغاء", (dialog, which) -> {
                    activeExecutionTaskId = null;
                    aiReplyText.setText("أُلغي فحص المخطط دون تنفيذ.");
                }).show();
    }

    private void showLabPlanConfirmation(AgentTaskStore.Task task, JSONObject plan) {
        String preview;
        try { preview = plan.toString(2); } catch (Exception error) { preview = plan.toString(); }
        new AlertDialog.Builder(this)
                .setTitle("مراجعة محاكاة المختبر")
                .setMessage("هذه محاكاة DC حسابية لشبكة مقاومات ومصدر جهد مثالي واحد؛ ليست اختباراً مادياً ولا محاكاة PI أو RLC.\n\n" + preview)
                .setPositiveButton("موافقة وتشغيل المحاكاة", (dialog, which) -> {
                    if (!store.contains(task.id) || !task.id.equals(activeExecutionTaskId)) {
                        activeExecutionTaskId = null;
                        showMessage("المهمة تغيّرت", "أُلغيت المحاكاة لأن المهمة لم تعد موجودة.");
                        return;
                    }
                    networkExecutor.execute(() -> {
                        try {
                            JSONObject result = new AgentTaskToolRunner(this).execute(plan);
                            String report = result.toString(2);
                            if (!store.setExecutionResult(task.id, true, report))
                                throw new IllegalStateException("تعذر حفظ نتيجة المحاكاة.");
                            runOnUiThread(() -> {
                                if (!task.id.equals(activeExecutionTaskId)) return;
                                activeExecutionTaskId = null;
                                aiReplyText.setText("اكتملت المحاكاة الحسابية وحُفظت في سجل المختبر.\n" + report);
                                dcResultText.setText(AgentLabRunStore.summary(this));
                                renderTasks();
                            });
                        } catch (Exception error) {
                            String message = error.getMessage() == null ? "تعذر تشغيل محرك المختبر" : error.getMessage();
                            store.setExecutionResult(task.id, false, "فشلت المحاكاة: " + message);
                            runOnUiThread(() -> {
                                if (!task.id.equals(activeExecutionTaskId)) return;
                                activeExecutionTaskId = null;
                                aiReplyText.setText("تعذر تشغيل المحاكاة: " + message);
                                renderTasks();
                            });
                        }
                    });
                })
                .setNegativeButton("إلغاء", (dialog, which) -> {
                    activeExecutionTaskId = null;
                    aiReplyText.setText("أُلغيت المحاكاة دون تشغيل.");
                }).show();
    }

    private void showLabRunHistory() {
        JSONArray history = AgentLabRunStore.recent(this, 20);
        String message;
        try { message = history.toString(2); } catch (Exception error) { message = history.toString(); }
        if (history.length() == 0) message = "لا توجد نتائج محفوظة حتى الآن.";
        new AlertDialog.Builder(this).setTitle("آخر نتائج ISLAM LAB")
                .setMessage(message).setPositiveButton("إغلاق", null).show();
    }

    private EditText textInput(String hint, int type) {
        EditText input = new EditText(this);
        input.setSingleLine(true);
        input.setTextSize(13);
        input.setHint(hint);
        input.setInputType(type);
        input.setTextColor(Color.WHITE);
        input.setHintTextColor(MUTED);
        input.setLayoutDirection(View.LAYOUT_DIRECTION_LTR);
        input.setSelectAllOnFocus(false);
        return input;
    }

    private void addInput(LinearLayout parent, EditText input) {
        LinearLayout.LayoutParams lp = matchWrap();
        lp.topMargin = dp(5);
        parent.addView(input, lp);
    }

    private Button actionButton(String title) {
        Button b = button(title, Color.rgb(40, 83, 112));
        b.setTextSize(13);
        return b;
    }

    private LinearLayout.LayoutParams actionButtonParams() {
        LinearLayout.LayoutParams lp = matchWrap();
        lp.height = dp(44);
        lp.topMargin = dp(6);
        return lp;
    }

    private EditText githubTokenInput;
    private TextView githubStatusText;

    private void addGitHubPanel(LinearLayout page) {
        LinearLayout github = panel();
        github.addView(text("ربط GitHub — مجاني", 18, Color.WHITE, true), matchWrap());
        TextView explanation = text("لوحة اختيارية لقراءة حالة مستودع GitHub مباشرة من الهاتف. لا تنفذ تعديلات أو دمجاً تلقائياً.", 12, MUTED, false);
        LinearLayout.LayoutParams explainLp = matchWrap(); explainLp.topMargin = dp(7);
        github.addView(explanation, explainLp);

        githubTokenInput = textInput("ألصق Fine-grained token هنا", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        githubTokenInput.setSingleLine(true);
        LinearLayout.LayoutParams tokenLp = matchWrap(); tokenLp.topMargin = dp(8);
        github.addView(githubTokenInput, tokenLp);

        Button connect = actionButton("تحقق من الرمز واحفظه بأمان");
        connect.setOnClickListener(v -> connectGitHub());
        github.addView(connect, actionButtonParams());

        Button refresh = actionButton("تحديث بيانات GitHub");
        refresh.setOnClickListener(v -> refreshGitHub());
        github.addView(refresh, actionButtonParams());

        Button disconnect = actionButton("فصل GitHub وحذف الرمز من الهاتف");
        disconnect.setOnClickListener(v -> {
            GitHubTokenStore.clear(this);
            githubTokenInput.setText("");
            githubStatusText.setText("تم فصل الربط محلياً. أعد إنشاء الرمز أو ربطه عند الحاجة.");
            githubStatusText.setTextColor(MUTED);
        });
        github.addView(disconnect, actionButtonParams());

        githubStatusText = text("GitHub غير مربوط. المهام المحلية لا تتأثر.", 12, MUTED, false);
        LinearLayout.LayoutParams statusLp = matchWrap(); statusLp.topMargin = dp(10);
        github.addView(githubStatusText, statusLp);
        addPanel(page, github, 12);
    }

    private void loadSavedGitHubSettings() {
        try {
            String savedToken = GitHubTokenStore.load(this);
            if (savedToken != null && !savedToken.isEmpty()) {
                githubStatusText.setText("رمز GitHub محفوظ ومشفّر على الهاتف. اضغط «تحديث بيانات GitHub» للتحقق من الجلسة.");
                githubStatusText.setTextColor(Color.rgb(130, 220, 185));
            }
        } catch (Exception error) {
            GitHubTokenStore.clear(this);
            githubStatusText.setText("تعذر فتح الرمز المحفوظ؛ احذفه وأنشئ رمزاً جديداً.");
            githubStatusText.setTextColor(Color.rgb(255, 150, 140));
        }
    }

    private void connectGitHub() {
        String token = githubTokenInput.getText().toString().trim();
        runGitHubOperation("جارٍ التحقق من GitHub…", () -> {
            GitHubClient client = new GitHubClient(token);
            String dashboard = client.dashboard();
            GitHubTokenStore.save(this, token);
            runOnUiThread(() -> githubTokenInput.setText(""));
            return dashboard;
        });
    }

    private void refreshGitHub() {
        runGitHubOperation("جارٍ تحديث بيانات المستودع…", () -> {
            String token = GitHubTokenStore.load(this);
            if (token == null) throw new SecurityException("أدخل رمز GitHub واربط الحساب أولاً.");
            return new GitHubClient(token).dashboard();
        });
    }

    private interface Operation { String run() throws Exception; }

    private void runGitHubOperation(String working, Operation operation) {
        githubStatusText.setText(working);
        githubStatusText.setTextColor(Color.rgb(255, 205, 120));
        networkExecutor.execute(() -> {
            try {
                String result = operation.run();
                runOnUiThread(() -> {
                    githubStatusText.setText("تم الاتصال بنجاح — بيانات مباشرة من GitHub.");
                    githubStatusText.setTextColor(Color.rgb(130, 220, 185));
                    new AlertDialog.Builder(this)
                            .setTitle("لوحة GitHub")
                            .setMessage(result)
                            .setPositiveButton("إغلاق", null)
                            .show();
                });
            } catch (Exception error) {
                String message = error.getMessage() == null ? "تعذر الاتصال بـ GitHub" : error.getMessage();
                runOnUiThread(() -> {
                    githubStatusText.setText("لم ينجح الاتصال: " + message);
                    githubStatusText.setTextColor(Color.rgb(255, 150, 140));
                });
            }
        });
    }

    private void showMessage(String title, String message) {
        new AlertDialog.Builder(this)
                .setTitle(title)
                .setMessage(message)
                .setPositiveButton("إغلاق", null)
                .show();
    }

    private void renderTasks() {
        taskList.removeAllViews();
        final List<AgentTaskStore.Task> tasks;
        try {
            tasks = store.all();
        } catch (IllegalStateException storageError) {
            countText.setText("سجل المهام يحتاج إلى إصلاح");
            TextView warning = text(
                    "لم نعرض السجل كأنه فارغ ولم نحذف بياناته. تعذر قراءة التخزين: "
                            + storageError.getMessage(),
                    13, Color.rgb(255, 190, 120), false);
            LinearLayout.LayoutParams warningLp = matchWrap();
            warningLp.topMargin = dp(12);
            taskList.addView(warning, warningLp);
            return;
        }
        int done = 0;
        for (AgentTaskStore.Task task : tasks) if (task.done) done++;
        countText.setText(tasks.size() + " مهمة • " + done + " مكتملة");

        if (tasks.isEmpty()) {
            TextView empty = text("لا توجد مهام بعد. أضف أول مهمة للمدير المساعد.", 14, MUTED, false);
            LinearLayout.LayoutParams ep = matchWrap(); ep.topMargin = dp(12);
            taskList.addView(empty, ep);
            return;
        }

        for (AgentTaskStore.Task task : tasks) {
            LinearLayout card = panel();
            LinearLayout row = new LinearLayout(this);
            row.setGravity(Gravity.CENTER_VERTICAL);
            row.setOrientation(LinearLayout.HORIZONTAL);

            TextView taskTitle = text(task.title, 14, task.done ? MUTED : Color.WHITE, true);
            taskTitle.setMaxLines(2);
            taskTitle.setEllipsize(android.text.TextUtils.TruncateAt.END);
            if (task.done) taskTitle.setPaintFlags(taskTitle.getPaintFlags() | 16);
            row.addView(taskTitle, new LinearLayout.LayoutParams(0, -2, 1));

            Button execute = smallButton(task.done ? "إعادة" : "تنفيذ", task.done ? Color.rgb(75, 91, 111) : GREEN);
            row.addView(execute, new LinearLayout.LayoutParams(dp(66), dp(38)));
            execute.setOnClickListener(v -> executeTaskWithLocalAi(task));

            Button delete = smallButton("حذف", Color.rgb(132, 61, 65));
            delete.setEnabled(!task.id.equals(activeExecutionTaskId));
            LinearLayout.LayoutParams del = new LinearLayout.LayoutParams(dp(62), dp(38));
            del.rightMargin = dp(6);
            row.addView(delete, del);
            delete.setOnClickListener(v -> {
                store.delete(task.id);
                renderTasks();
            });

            card.addView(row, matchWrap());
            if (!task.description.equals(task.title)) {
                TextView description = text(task.description, 12, MUTED, false);
                description.setMaxLines(3);
                description.setEllipsize(android.text.TextUtils.TruncateAt.END);
                LinearLayout.LayoutParams descriptionLp = matchWrap(); descriptionLp.topMargin = dp(5);
                card.addView(description, descriptionLp);
            }
            if (task.result != null && !task.result.isEmpty()) {
                TextView result = text(task.result, 12, task.done ? Color.rgb(130, 220, 185) : MUTED, false);
                LinearLayout.LayoutParams resultLp = matchWrap(); resultLp.topMargin = dp(8);
                card.addView(result, resultLp);
            }
            LinearLayout.LayoutParams cp = matchWrap(); cp.topMargin = dp(8);
            taskList.addView(card, cp);
        }
    }

    private void showAddTaskDialog() {
        LinearLayout fields = new LinearLayout(this);
        fields.setOrientation(LinearLayout.VERTICAL);
        fields.setPadding(dp(8), dp(4), dp(8), dp(4));
        EditText titleInput = new EditText(this);
        titleInput.setSingleLine(true);
        titleInput.setFilters(new InputFilter[]{new InputFilter.LengthFilter(AgentTaskStore.MAX_TITLE_CHARS)});
        titleInput.setTextSize(16);
        titleInput.setHint("عنوان مختصر (80 حرفاً كحد أقصى)");
        titleInput.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        titleInput.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        EditText descriptionInput = new EditText(this);
        descriptionInput.setSingleLine(false);
        descriptionInput.setMinLines(4);
        descriptionInput.setTextSize(15);
        descriptionInput.setHint("التعليمات والتفاصيل الكاملة — لا تختصرها");
        descriptionInput.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_SENTENCES | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        descriptionInput.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        fields.addView(titleInput, matchWrap());
        fields.addView(descriptionInput, matchWrap());
        new AlertDialog.Builder(this).setTitle("مهمة جديدة").setView(fields)
                .setNegativeButton("إلغاء", null)
                .setPositiveButton("حفظ", (dialog, which) -> {
                    try {
                        store.add(titleInput.getText().toString(), descriptionInput.getText().toString());
                        renderTasks();
                    } catch (IllegalArgumentException | IllegalStateException error) {
                        new AlertDialog.Builder(this).setMessage(error.getMessage()).setPositiveButton("حسناً", null).show();
                    }
                }).show();
    }

    private LinearLayout panel() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(14), dp(14), dp(14), dp(14));
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(PANEL);
        bg.setCornerRadius(dp(14));
        bg.setStroke(dp(1), Color.rgb(40, 59, 81));
        box.setBackground(bg);
        return box;
    }

    private void addPanel(LinearLayout parent, LinearLayout panel, int top) {
        LinearLayout.LayoutParams lp = matchWrap(); lp.topMargin = dp(top);
        parent.addView(panel, lp);
    }

    private TextView text(String value, int size, int color, boolean bold) {
        TextView view = new TextView(this);
        view.setText(value);
        view.setTextSize(size);
        view.setTextColor(color);
        if (bold) view.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        view.setGravity(Gravity.RIGHT);
        view.setLineSpacing(dp(3), 1f);
        return view;
    }

    private Button button(String value, int color) {
        Button b = new Button(this);
        b.setText(value);
        b.setTextColor(Color.WHITE);
        b.setTextSize(15);
        b.setAllCaps(false);
        b.setBackground(round(color, 12));
        return b;
    }

    private Button smallButton(String value, int color) {
        Button b = button(value, color);
        b.setTextSize(12);
        b.setPadding(dp(2), 0, dp(2), 0);
        return b;
    }

    private GradientDrawable round(int color, int radius) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(color);
        d.setCornerRadius(dp(radius));
        return d;
    }

    private LinearLayout.LayoutParams matchWrap() {
        return new LinearLayout.LayoutParams(-1, -2);
    }

    private LinearLayout.LayoutParams wrap() {
        return new LinearLayout.LayoutParams(-2, -2);
    }

    private int dp(int value) {
        return (int) (value * getResources().getDisplayMetrics().density + 0.5f);
    }
}
