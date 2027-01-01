package com.islamfreeagent.app;

import android.content.Context;

import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;

import java.util.List;

import static org.junit.Assert.*;

@RunWith(RobolectricTestRunner.class)
public class AgentTaskStoreTest {
    private Context context;
    private AgentTaskStore store;

    @Before public void setUp() {
        context = RuntimeEnvironment.getApplication();
        context.getSharedPreferences("islam_free_agent", Context.MODE_PRIVATE)
                .edit().clear().commit();
        store = new AgentTaskStore(context);
    }

    @Test public void addsAndRestoresTaskFromLocalStorage() {
        AgentTaskStore.Task created = store.add("فحص تشغيل المدير");
        List<AgentTaskStore.Task> restored = new AgentTaskStore(context).all();
        assertEquals(1, restored.size());
        assertEquals(created.id, restored.get(0).id);
        assertEquals("فحص تشغيل المدير", restored.get(0).title);
        assertFalse(restored.get(0).done);
    }

    @Test public void completionAndDeletionArePersisted() {
        AgentTaskStore.Task task = store.add("اختبار الحفظ");
        assertTrue(store.setDone(task.id, true));
        assertTrue(new AgentTaskStore(context).all().get(0).done);
        assertTrue(store.delete(task.id));
        assertTrue(store.all().isEmpty());
    }

    @Test public void preservesConciseTitleAndLongSeparateDescription() {
        String title = "إصلاح الواجهة";
        String description = "تفاصيل المهمة: " + new String(new char[12000]).replace('\0', 'س');
        AgentTaskStore.Task task = store.add(title, description);
        AgentTaskStore.Task restored = new AgentTaskStore(context).all().get(0);
        assertEquals(title, restored.title);
        assertEquals(description, restored.description);
        assertEquals(task.id, restored.id);
    }

    @Test public void rejectsEmptyTitleAndDescription() {
        try { store.add("   "); fail("empty title should be rejected"); }
        catch (IllegalArgumentException expected) { assertEquals("عنوان المهمة فارغ", expected.getMessage()); }
        try { store.add("عنوان", "  "); fail("empty description should be rejected"); }
        catch (IllegalArgumentException expected) { assertEquals("وصف المهمة فارغ", expected.getMessage()); }
    }

    @Test public void rejectsOnlyBeyondDocumentedStorageLimit() {
        try {
            store.add(new String(new char[AgentTaskStore.MAX_TITLE_CHARS + 1]).replace('\0', 'x'));
            fail("title beyond safety bound should be rejected");
        } catch (IllegalArgumentException expected) { assertTrue(expected.getMessage().contains("80")); }
    }

    @Test public void corruptStoredJsonIsReportedAndPreserved() {
        context.getSharedPreferences("islam_free_agent", Context.MODE_PRIVATE)
                .edit().putString("tasks_json", "{broken").commit();
        try {
            store.all();
            fail("corrupt storage must not be silently treated as an empty task list");
        } catch (IllegalStateException expected) {
            assertTrue(expected.getMessage().contains("لم نحذف"));
        }
        assertEquals("{broken", context.getSharedPreferences("islam_free_agent", Context.MODE_PRIVATE)
                .getString("tasks_json", null));
    }

    @Test public void malformedTaskEntryIsNotSilentlyDiscarded() {
        context.getSharedPreferences("islam_free_agent", Context.MODE_PRIVATE)
                .edit().putString("tasks_json", "[{\"id\":\"task-1\",\"title\":\"\"}]").commit();
        try {
            store.all();
            fail("malformed task entry must be reported");
        } catch (IllegalStateException expected) {
            assertTrue(expected.getMessage().contains("مهمة ناقصة"));
        }
    }

    @Test public void interruptedExecutionIsRecoveredAfterStoreRecreation() {
        AgentTaskStore.Task task = store.add("مهمة قابلة للاستئناف");
        assertTrue(store.setExecutionResult(task.id, false,
                AgentTaskStore.EXECUTION_IN_PROGRESS_PREFIX + "planning"));
        AgentTaskStore restoredStore = new AgentTaskStore(context);
        assertEquals(1, restoredStore.recoverInterruptedExecutions());
        AgentTaskStore.Task restored = restoredStore.all().get(0);
        assertFalse(restored.done);
        assertEquals(AgentTaskStore.INTERRUPTED_EXECUTION_RESULT, restored.result);
        assertEquals(0, restoredStore.recoverInterruptedExecutions());
    }

    @Test public void recoversPlanningAndWritingMarkersAcrossMultipleTasks() {
        AgentTaskStore.Task planning = store.add("تحليل منقطع");
        AgentTaskStore.Task writing = store.add("كتابة منقطعة");
        assertTrue(store.setExecutionResult(planning.id, false,
                AgentTaskStore.EXECUTION_IN_PROGRESS_PREFIX + "planning"));
        assertTrue(store.setExecutionResult(writing.id, false,
                AgentTaskStore.EXECUTION_IN_PROGRESS_PREFIX + "writing"));

        AgentTaskStore restoredStore = new AgentTaskStore(context);
        assertEquals(2, restoredStore.recoverInterruptedExecutions());
        for (AgentTaskStore.Task task : restoredStore.all()) {
            assertFalse(task.done);
            assertEquals(AgentTaskStore.INTERRUPTED_EXECUTION_RESULT, task.result);
        }
    }

    @Test public void recoveryDoesNotChangeCompletedOrOrdinaryFailedTasks() {
        AgentTaskStore.Task completed = store.add("مكتملة");
        AgentTaskStore.Task failed = store.add("فاشلة");
        store.setExecutionResult(completed.id, true, "نجاح");
        store.setExecutionResult(failed.id, false, "خطأ عادي");
        assertEquals(0, store.recoverInterruptedExecutions());
        assertEquals("نجاح", store.all().get(1).result);
        assertEquals("خطأ عادي", store.all().get(0).result);
    }

    @Test public void taskQueueHasABoundedCapacity() {
        for (int i = 0; i < AgentTaskStore.MAX_TASKS; i++) {
            store.add("مهمة " + i);
        }
        try {
            store.add("مهمة إضافية");
            fail("task capacity should be enforced");
        } catch (IllegalStateException expected) {
            assertTrue(expected.getMessage().contains("500"));
        }
        assertEquals(AgentTaskStore.MAX_TASKS, store.all().size());
    }

}
