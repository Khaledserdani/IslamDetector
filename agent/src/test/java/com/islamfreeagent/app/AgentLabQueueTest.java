package com.islamfreeagent.app;

import android.content.Context;

import org.json.JSONObject;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;

import java.util.Arrays;

import static org.junit.Assert.*;

@RunWith(RobolectricTestRunner.class)
public class AgentLabQueueTest {
    private Context context;

    @Before public void setUp() {
        context = RuntimeEnvironment.getApplication();
        context.getSharedPreferences("islam_free_agent_lab", Context.MODE_PRIVATE)
                .edit().clear().commit();
    }

    @Test public void queuedExperimentPersistsUntilWorkerMarksItComplete() throws Exception {
        String id = AgentLabQueue.enqueue(context, 10.0, Arrays.asList(
                new AgentDcLab.Resistor("vcc", "mid", 1000.0),
                new AgentDcLab.Resistor("mid", "0", 1000.0)));
        JSONObject pending = AgentLabQueue.nextPending(context);
        assertNotNull(pending);
        assertEquals(id, pending.getString("id"));
        assertEquals("pending", pending.getString("status"));
        assertEquals(0, pending.getInt("attempts"));

        JSONObject claim = AgentLabQueue.claimNext(context, 1000L);
        assertNotNull(claim);
        assertEquals(1, claim.getInt("attempts"));
        JSONObject result = new JSONObject().put("mid_voltage_v", 5.0);
        assertTrue(AgentLabQueue.finish(context, id, claim.getString("claim_token"), result, null));
        assertNull(AgentLabQueue.nextPending(context));
        assertTrue(AgentLabQueue.summary(context).contains("مكتملة: 1"));
    }

    @Test public void claimIsExclusiveUntilFinished() throws Exception {
        String id = AgentLabQueue.enqueue(context, 10.0, Arrays.asList(
                new AgentDcLab.Resistor("vcc", "0", 1000.0)));
        JSONObject claimed = AgentLabQueue.claimNext(context, 1000L);
        assertNotNull(claimed);
        assertEquals(id, claimed.getString("id"));
        assertEquals("running", claimed.getString("status"));
        assertNull("a second worker must not claim the same running job",
                AgentLabQueue.claimNext(context, 2000L));
        assertTrue(AgentLabQueue.summary(context).contains("قيد التنفيذ: 1"));
    }

    @Test public void staleClaimIsRecoveredAfterWorkerInterruption() throws Exception {
        String id = AgentLabQueue.enqueue(context, 10.0, Arrays.asList(
                new AgentDcLab.Resistor("vcc", "0", 1000.0)));
        JSONObject first = AgentLabQueue.claimNext(context, 1000L);
        assertNotNull(first);
        assertNull(AgentLabQueue.claimNext(context, 1000L + AgentLabQueue.CLAIM_TIMEOUT_MS - 1L));
        JSONObject recovered = AgentLabQueue.claimNext(context, 1000L + AgentLabQueue.CLAIM_TIMEOUT_MS);
        assertNotNull(recovered);
        assertEquals(id, recovered.getString("id"));
        assertEquals("running", recovered.getString("status"));
        assertNotEquals(first.getString("claim_token"), recovered.getString("claim_token"));
        assertEquals(2, recovered.getInt("attempts"));
        assertEquals(1000L + AgentLabQueue.CLAIM_TIMEOUT_MS, recovered.getLong("claimed_at_ms"));
    }

    @Test public void staleWorkerCannotOverwriteRecoveredClaim() throws Exception {
        String id = AgentLabQueue.enqueue(context, 10.0, Arrays.asList(
                new AgentDcLab.Resistor("vcc", "0", 1000.0)));
        JSONObject oldClaim = AgentLabQueue.claimNext(context, 1000L);
        JSONObject newClaim = AgentLabQueue.claimNext(context, 1000L + AgentLabQueue.CLAIM_TIMEOUT_MS);
        assertNotNull(newClaim);
        assertFalse(AgentLabQueue.finish(context, id, oldClaim.getString("claim_token"),
                new JSONObject().put("wrong", true), null));
        assertTrue(AgentLabQueue.finish(context, id, newClaim.getString("claim_token"),
                new JSONObject().put("correct", true), null));
    }

    @Test public void failedExperimentIsRecordedAndNotRepeated() throws Exception {
        String id = AgentLabQueue.enqueue(context, 5.0, Arrays.asList(
                new AgentDcLab.Resistor("vcc", "0", 1000.0)));
        JSONObject claim = AgentLabQueue.claimNext(context, 1000L);
        assertTrue(AgentLabQueue.finish(context, id, claim.getString("claim_token"), null,
                "simulated failure"));
        assertNull(AgentLabQueue.nextPending(context));
        assertTrue(AgentLabQueue.summary(context).contains("فاشلة: 1"));
    }

    @Test public void invalidCircuitCannotEnterPersistentQueue() {
        try {
            AgentLabQueue.enqueue(context, 5.0, Arrays.asList(
                    new AgentDcLab.Resistor("vcc", "0", 1000.0),
                    new AgentDcLab.Resistor("floating_a", "floating_b", 1000.0)));
            fail("singular circuit must be rejected");
        } catch (IllegalArgumentException expected) {
            assertTrue(AgentLabQueue.summary(context).contains("انتظار: 0"));
        }
    }

    @Test public void corruptQueueIsNotSilentlyResetOrOverwritten() {
        context.getSharedPreferences("islam_free_agent_lab", Context.MODE_PRIVATE)
                .edit().putString("dc_queue", "{broken-json").commit();
        try {
            AgentLabQueue.summary(context);
            fail("corrupt queue must be surfaced rather than silently treated as empty");
        } catch (IllegalStateException expected) {
            assertTrue(expected.getMessage().contains("تالفة"));
        }
        assertEquals("{broken-json", context.getSharedPreferences(
                "islam_free_agent_lab", Context.MODE_PRIVATE).getString("dc_queue", ""));
    }

    @Test public void monoSpiralJobPersistsRunsAndStoresModelOutput() throws Exception {
        MonoSpiralPiPulseInput input = new MonoSpiralPiPulseInput(
                0.3831, 175.8e-6, 0.08, 20e-6, 5e-6,
                1.0, 100e-6, 20.0, null,
                0.1, 10e-6, 15e-6, 60e-6, 0.25e-6);
        String id = AgentLabQueue.enqueueMonoSpiral(context, input);
        JSONObject claim = AgentLabQueue.claimNext(context, 1000L);
        assertNotNull(claim);
        assertEquals(id, claim.getString("id"));
        assertEquals("mono_spiral_pi", claim.getString("job_type"));
        assertEquals(1, claim.getInt("attempts"));

        MonoSpiralPiPulseInput restored = AgentLabQueue.monoSpiralInputFromJob(claim);
        assertEquals(input.coilInductanceH, restored.coilInductanceH, 0.0);
        assertEquals(input.mutualInductanceH, restored.mutualInductanceH, 0.0);
        assertNull(restored.clampVoltageV);
        MonoSpiralPiPulseEngine.Result result = MonoSpiralPiPulseEngine.simulate(restored);
        JSONObject output = new JSONObject()
                .put("peak_coil_current_a", result.peakCoilCurrentA)
                .put("peak_rx_voltage_v", result.peakRxVoltageV)
                .put("hardware_measurement", false);
        assertTrue(AgentLabQueue.finish(context, id, claim.getString("claim_token"), output, null));
        assertNull(AgentLabQueue.nextPending(context));
        assertTrue(AgentLabQueue.summary(context).contains("مكتملة: 1"));
    }

    @Test public void clockMovingBackwardsDoesNotStealAClaim() throws Exception {
        AgentLabQueue.enqueue(context, 10.0, Arrays.asList(
                new AgentDcLab.Resistor("vcc", "0", 1000.0)));
        assertNotNull(AgentLabQueue.claimNext(context, 5000L));
        assertNull(AgentLabQueue.claimNext(context, 1000L));
    }
}
