package com.islamfreeagent.app

import com.google.ai.edge.litertlm.Backend
import com.google.ai.edge.litertlm.Contents
import com.google.ai.edge.litertlm.Conversation
import com.google.ai.edge.litertlm.ConversationConfig
import com.google.ai.edge.litertlm.Engine
import com.google.ai.edge.litertlm.EngineConfig
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors

/**
 * Owns LiteRT-LM on one worker thread. No network inference, cloud API, or computer bridge.
 * Runs the pinned Qwen3 LiteRT-LM artifact from ISLAM's own private app storage.
 */
internal class OnDeviceAiEngine(
    private val cacheDirectory: String
) {
    interface Callback {
        fun onSuccess(message: String)
        fun onFailure(message: String)
    }

    private val systemInstruction = "أنت إسلام، مساعد عربي يعمل محلياً دون إنترنت. " +
        "أجب بالعربية الواضحة والدارجة الجزائرية عند الحاجة. " +
        "كن دقيقاً، لا تخترع نتائج اختبارات أو قدرات غير موجودة. " +
        "في المسائل الهندسية افصل بين الحساب النظري والقياس الفعلي، " +
        "واطلب التحقق قبل أي إجراء يؤثر في الملفات أو الأجهزة."

    private val executor: ExecutorService = Executors.newSingleThreadExecutor()
    private var engine: Engine? = null
    private var conversation: Conversation? = null
    private var loadedPath: String? = null
    @Volatile private var closed = false

    fun load(modelPath: String, callback: Callback) {
        executor.execute {
            if (closed) {
                callback.onFailure("محرك الذكاء الاصطناعي متوقف")
                return@execute
            }
            if (loadedPath == modelPath && conversation != null) {
                callback.onSuccess("النموذج جاهز")
                return@execute
            }
            closeModel()
            // Keep construction and initialization inside the guarded block: native/runtime
            // setup can fail before initialize() is reached, and the UI must receive a result.
            val candidate = try {
                Engine(
                    EngineConfig(
                        modelPath = modelPath,
                        backend = Backend.CPU(),
                        cacheDir = cacheDirectory
                    )
                ).also { it.initialize() }
            } catch (error: Exception) {
                // LiteRT-LM requires that an Engine whose initialize() failed is not closed.
                callback.onFailure(error.message ?: "فشل تحميل النموذج")
                return@execute
            } catch (error: LinkageError) {
                callback.onFailure(error.message ?: "مكتبات تشغيل الذكاء المحلي غير متاحة على هذا الهاتف")
                return@execute
            }
            engine = candidate
            var smokeConversation: Conversation? = null
            try {
                val config = ConversationConfig(
                    systemInstruction = Contents.of(systemInstruction),
                    thinkingConfig = com.google.ai.edge.litertlm.ThinkingConfig(
                        enableThinking = false,
                        thinkingTokenBudget = 0
                    ),
                    maxOutputToken = 512
                )
                smokeConversation = candidate.createConversation(config)
                val smokeReply = smokeConversation.sendMessage("أجب بكلمة واحدة: جاهز").toString().trim()
                check(smokeReply.isNotBlank()) { "تم تحميل النموذج لكن اختبار الاستدلال المحلي لم ينتج إجابة" }
                smokeConversation.close()
                smokeConversation = null
                conversation = candidate.createConversation(config)
                loadedPath = modelPath
                callback.onSuccess("النموذج المحلي اجتاز اختبار الاستدلال وأصبح جاهزاً على الهاتف")
            } catch (error: Exception) {
                runCatching { smokeConversation?.close() }
                closeModel()
                callback.onFailure(error.message ?: "تعذر اختبار الاستدلال المحلي")
            } catch (error: LinkageError) {
                runCatching { smokeConversation?.close() }
                closeModel()
                callback.onFailure(error.message ?: "مكتبات الاستدلال المحلي غير متوافقة مع هذا الهاتف")
            }
        }
    }

    fun sendMessage(prompt: String, callback: Callback) {
        executor.execute {
            if (closed || conversation == null) {
                callback.onFailure("حمّل النموذج المحلي أولاً")
                return@execute
            }
            try {
                val reply = conversation!!.sendMessage(prompt).toString()
                callback.onSuccess(reply)
            } catch (error: Exception) {
                callback.onFailure(error.message ?: "تعذر توليد الرد محلياً")
            }
        }
    }

    fun planTask(taskDescription: String, callback: Callback) {
        executor.execute {
            val activeEngine = engine
            if (closed || activeEngine == null || conversation == null) {
                callback.onFailure("حمّل النموذج المحلي أولاً")
                return@execute
            }
            var planner: Conversation? = null
            try {
                val instruction = "أنت مخطط أدوات آمن داخل تطبيق إسلام. لا تنفذ أي شيء بنفسك. " +
                    "إذا كانت المهمة تطلب إنشاء ملف أو ملفات نصية وكتابة محتواها ثم قراءتها، أعد كائن JSON فقط " +
                    "إذا طلبت ملفاً واحداً فأعد JSON بالمفاتيح action وfilename وcontent واجعل action write_and_read_text_file. " +
                    "إذا طلبت عدة ملفات فأعد JSON بالمفاتيح action وfiles واجعل action write_and_read_text_files، " +
                    "وfiles مصفوفة تضم عنصراً لكل ملف مطلوب، وكل عنصر يحوي filename وcontent. لا تسقط أي ملف. " +
                    "استخدم أسماء TXT بسيطة دون مسارات، وانقل المحتوى العربي المطلوب حرفياً دون ترجمته. " +
                    "إذا طلب المستخدم تحليل أو محاكاة دارة DC بمقاومات ومصدر جهد مثالي واحد، أعد JSON فقط بالمفاتيح action وlab_id وground وsource_node وsource_voltage_v وresistors. " +
                    "اجعل action يساوي simulate_lab وlab_id يساوي dc_resistive_network، وground يساوي 0 وsource_node يساوي vcc. " +
                    "resistors مصفوفة عناصرها كائنات بالمفاتيح a وb وohms. لا تخترع أي قيمة ناقصة؛ استخدم unsupported إذا لم تكن بيانات الدارة كافية. " +
                    "المحرك المتاح يحل شبكات مقاومات DC الخطية ومصدر جهد مثالي واحد فقط؛ لا يدعم AC أو RLC أو التبديل أو الحرارة أو SPICE العام. " +
                    "إذا طلب المستخدم تصميم دارة أو إعداد مخطط، أعد JSON فقط بالمفتاحين action وdesign واجعل action يساوي design_circuit. " +
                    "اجعل design كائن schema_version=2 وname وground وcomponents. كل عنصر يحتوي ref وtype وpins وpin_numbers. " +
                    "للمقاومة استخدم type=resistor وpins بالمفتاحين 1 و2 وpin_numbers بالمفتاحين 1 و2 وvalue موجب وunit=ohm وrating.power_w موجب. " +
                    "للمكثف استخدم type=capacitor وunit=F وrating.voltage_v؛ وللمحث type=inductor وunit=H وrating.current_a. " +
                    "لا تخترع أرقام الأرجل الفعلية للحزم؛ استخدم فقط الأرقام التي أعطاها المستخدم أو أرفقها صراحةً من datasheet. " +
                    "لأشباه الموصلات يجب توفير model_id وpinout_source وخرائط الأرجل الفعلية؛ إذا نقصت معلومة أساسية فأعد unsupported واطلبها في الرد العادي. " +
                    "المصمم يتحقق من بنية المخطط ويخرج BOM وNetlist أولياً فقط؛ لا يثبت عمل الدارة ولا يشغّل SPICE أو KiCad على الهاتف. " +
                    "إذا لم تكن المهمة من الأنواع المحددة أعلاه فأعد JSON فقط بالمفتاح action وقيمته unsupported. " +
                    "لا تضف Markdown أو شرحاً خارج JSON، ولا تقترح أوامر نظام أو شبكة أو حذف ملفات.";
                val taskConversation = activeEngine.createConversation(
                    ConversationConfig(
                        systemInstruction = Contents.of(instruction),
                        thinkingConfig = com.google.ai.edge.litertlm.ThinkingConfig(
                            enableThinking = false,
                            thinkingTokenBudget = 0
                        ),
                        maxOutputToken = 2048
                    )
                )
                planner = taskConversation
                val reply = taskConversation.sendMessage(taskDescription).toString()
                callback.onSuccess(reply)
            } catch (error: Exception) {
                callback.onFailure(error.message ?: "تعذر تحليل المهمة محلياً")
            } finally {
                planner?.close()
            }
        }
    }

    fun resetConversation(callback: Callback) {
        executor.execute {
            val activeEngine = engine
            if (closed || activeEngine == null) {
                callback.onFailure("النموذج غير محمّل")
                return@execute
            }
            try {
                conversation?.close()
                conversation = activeEngine.createConversation(
                    ConversationConfig(
                        systemInstruction = Contents.of(systemInstruction),
                        thinkingConfig = com.google.ai.edge.litertlm.ThinkingConfig(
                            enableThinking = false,
                            thinkingTokenBudget = 0
                        ),
                        maxOutputToken = 512
                    )
                )
                callback.onSuccess("بدأت محادثة جديدة")
            } catch (error: Exception) {
                callback.onFailure(error.message ?: "تعذر بدء محادثة جديدة")
            }
        }
    }

    fun close() {
        if (closed) return
        closed = true
        executor.execute {
            closeModel()
            executor.shutdown()
        }
    }

    private fun closeModel() {
        conversation?.close()
        conversation = null
        engine?.close()
        engine = null
        loadedPath = null
    }
}
