package com.islamfreeagent.app;
import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import static org.junit.Assert.*;

@RunWith(RobolectricTestRunner.class)
public class AgentTaskToolRunnerTest {
    @Rule public TemporaryFolder temporary = new TemporaryFolder();

    @Test public void writesAndReadsBackMultipleArabicFilesExactly() throws Exception {
        String first="الأول", second="الثاني";
        JSONObject plan=new JSONObject().put("action","write_and_read_text_files").put("files",new JSONArray()
            .put(new JSONObject().put("filename","first.txt").put("content",first))
            .put(new JSONObject().put("filename","second.txt").put("content",second)));
        JSONObject result=new AgentTaskToolRunner(temporary.getRoot()).execute(plan);
        assertTrue(result.getBoolean("verified"));
        JSONArray files=result.getJSONArray("files"); assertEquals(2,files.length());
        assertEquals(first,files.getJSONObject(0).getString("content"));
        assertEquals(second,files.getJSONObject(1).getString("content"));
        assertEquals(first,new String(Files.readAllBytes(new File(temporary.getRoot(),"first.txt").toPath()),StandardCharsets.UTF_8));
        assertEquals(second,new String(Files.readAllBytes(new File(temporary.getRoot(),"second.txt").toPath()),StandardCharsets.UTF_8));
    }

    @Test public void preservesLegacySingleFilePlan() throws Exception {
        JSONObject plan=new JSONObject().put("action","write_and_read_text_file").put("filename","test.txt").put("content","مرحبا إسلام");
        JSONObject result=new AgentTaskToolRunner(temporary.getRoot()).execute(plan);
        assertTrue(result.getBoolean("verified"));
        assertEquals("مرحبا إسلام",result.getJSONArray("files").getJSONObject(0).getString("content"));
    }

    @Test public void rejectsTraversalDuplicateNamesAndUnknownActions() throws Exception {
        JSONObject traversal=new JSONObject().put("action","write_and_read_text_files").put("files",new JSONArray()
            .put(new JSONObject().put("filename","../escape.txt").put("content","blocked")));
        try { AgentTaskToolRunner.validate(traversal); fail("path traversal must be rejected"); }
        catch(IllegalArgumentException expected) { assertTrue(expected.getMessage().contains("اسم الملف")); }
        JSONObject duplicate=new JSONObject().put("action","write_and_read_text_files").put("files",new JSONArray()
            .put(new JSONObject().put("filename","same.txt").put("content","a"))
            .put(new JSONObject().put("filename","same.txt").put("content","b")));
        try { AgentTaskToolRunner.validate(duplicate); fail("duplicate names must be rejected"); }
        catch(IllegalArgumentException expected) { assertTrue(expected.getMessage().contains("مكرر")); }
        try { AgentTaskToolRunner.validate(new JSONObject().put("action","run_shell")); fail("unknown action must be rejected"); }
        catch(IllegalArgumentException expected) { }
    }

    @Test public void rejectsDirectoryTargetBeforeWritingAnyFiles() throws Exception {
        File directory = new File(temporary.getRoot(), "second.txt");
        assertTrue(directory.mkdir());
        JSONObject plan = new JSONObject().put("action", "write_and_read_text_files").put("files", new JSONArray()
            .put(new JSONObject().put("filename", "first.txt").put("content", "الأول"))
            .put(new JSONObject().put("filename", "second.txt").put("content", "الثاني")));
        try {
            new AgentTaskToolRunner(temporary.getRoot()).execute(plan);
            fail("a directory must not be replaced by a text file");
        } catch (IllegalArgumentException expected) {
            assertTrue(expected.getMessage().contains("ليس ملفاً عادياً"));
        }
        assertFalse(new File(temporary.getRoot(), "first.txt").exists());
        assertTrue(directory.isDirectory());
    }

    @Test public void approvedCircuitDesignPlanRunsSchemaValidationAndReturnsBom() throws Exception {
        JSONObject design = new JSONObject().put("schema_version", 2).put("name", "test circuit").put("ground", "GND")
            .put("components", new JSONArray().put(new JSONObject().put("ref", "R1").put("type", "resistor")
                .put("pins", new JSONObject().put("1", "VIN").put("2", "GND"))
                .put("pin_numbers", new JSONObject().put("1", "1").put("2", "2"))
                .put("value", 1000).put("unit", "ohm")
                .put("rating", new JSONObject().put("power_w", 0.25))));
        JSONObject plan = new JSONObject().put("action", "design_circuit").put("design", design);
        AgentTaskToolRunner.validate(plan);
        JSONObject result = new AgentTaskToolRunner(temporary.getRoot()).execute(plan);
        assertFalse(result.getBoolean("verified"));
        assertEquals("schema_validated_only", result.getString("status"));
        JSONObject compiled = result.getJSONObject("design_result");
        assertTrue(compiled.getBoolean("valid"));
        assertEquals(1, compiled.getJSONArray("bom").length());
        assertFalse(compiled.getBoolean("simulation_ready"));
        assertFalse(compiled.getBoolean("build_ready"));
    }

    @Test public void circuitDesignRejectsMissingPhysicalPinMap() throws Exception {
        JSONObject design = new JSONObject().put("schema_version", 2).put("name", "test circuit").put("ground", "GND")
            .put("components", new JSONArray().put(new JSONObject().put("ref", "R1").put("type", "resistor")
                .put("pins", new JSONObject().put("1", "VIN").put("2", "GND"))
                .put("pin_numbers", new JSONObject().put("1", "1"))
                .put("value", 1000).put("unit", "ohm")
                .put("rating", new JSONObject().put("power_w", 0.25))));
        try {
            AgentTaskToolRunner.validate(new JSONObject().put("action", "design_circuit").put("design", design));
            fail("incomplete physical pin map must be rejected");
        } catch (IllegalArgumentException expected) {
            assertTrue(expected.getMessage().contains("خريطة كاملة"));
        }
    }

    @Test public void rejectsExtraFieldsAndEmptyFileLists() throws Exception {
        JSONObject extra=new JSONObject().put("action","write_and_read_text_files").put("files",new JSONArray()).put("command","rm -rf /");
        try { AgentTaskToolRunner.validate(extra); fail("extra fields must be rejected"); }
        catch(IllegalArgumentException expected) { assertTrue(expected.getMessage().contains("حقول")); }
        JSONObject empty=new JSONObject().put("action","write_and_read_text_files").put("files",new JSONArray());
        try { AgentTaskToolRunner.validate(empty); fail("empty file list must be rejected"); }
        catch(IllegalArgumentException expected) { assertTrue(expected.getMessage().contains("20")); }
    }
}
