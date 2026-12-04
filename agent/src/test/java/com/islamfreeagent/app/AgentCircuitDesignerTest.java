package com.islamfreeagent.app;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;

import static org.junit.Assert.*;

@RunWith(RobolectricTestRunner.class)
public class AgentCircuitDesignerTest {
    private JSONObject resistorDesign() throws Exception {
        return new JSONObject().put("schema_version",2).put("name","test").put("ground","GND")
                .put("components",new JSONArray().put(new JSONObject().put("ref","R1").put("type","resistor")
                        .put("pins",new JSONObject().put("1","VIN").put("2","GND"))
                        .put("pin_numbers",new JSONObject().put("1","1").put("2","2"))
                        .put("value",1000).put("unit","ohm").put("rating",new JSONObject().put("power_w",0.25))));
    }
    @Test public void compilesBomAndNetlistWithoutClaimingBuildReady() throws Exception {
        JSONObject result=AgentCircuitDesigner.compile(resistorDesign());
        assertTrue(result.getBoolean("valid"));
        assertEquals(1,result.getInt("component_count"));
        assertEquals(2,result.getInt("pin_count"));
        assertEquals("* test\\nR1 VIN GND 1000\\n",result.getString("spice_netlist"));
        assertFalse(result.getBoolean("simulation_ready"));
        assertFalse(result.getBoolean("build_ready"));
        assertEquals(1,result.getJSONArray("bom").length());
    }
    @Test public void rejectsUnknownComponentAndDuplicateReference() throws Exception {
        JSONObject unknown=resistorDesign();
        unknown.getJSONArray("components").getJSONObject(0).put("type","unknown");
        try { AgentCircuitDesigner.compile(unknown); fail("unknown component accepted"); }
        catch(IllegalArgumentException expected) { assertTrue(expected.getMessage().contains("غير مدعوم")); }
        JSONObject duplicate=resistorDesign();
        duplicate.getJSONArray("components").put(new JSONObject(duplicate.getJSONArray("components").getJSONObject(0).toString()));
        try { AgentCircuitDesigner.compile(duplicate); fail("duplicate reference accepted"); }
        catch(IllegalArgumentException expected) { assertTrue(expected.getMessage().contains("مكرر")); }
    }
    @Test public void rejectsMissingPackagePinMapAndBadValue() throws Exception {
        JSONObject missing=resistorDesign();
        missing.getJSONArray("components").getJSONObject(0).getJSONObject("pin_numbers").remove("2");
        try { AgentCircuitDesigner.compile(missing); fail("missing pin map accepted"); }
        catch(IllegalArgumentException expected) { assertTrue(expected.getMessage().contains("خريطة كاملة")); }
        JSONObject bad=resistorDesign();
        bad.getJSONArray("components").getJSONObject(0).put("value",-1);
        try { AgentCircuitDesigner.compile(bad); fail("negative resistor accepted"); }
        catch(IllegalArgumentException expected) { assertTrue(expected.getMessage().contains("قيمة موجبة")); }
    }
    @Test public void catalogIncludesMultiPinDevicesAndDatasheetRule() throws Exception {
        JSONObject catalog=AgentCircuitDesigner.catalog();
        assertTrue(catalog.has("mosfet_n"));
        assertEquals(4,catalog.getJSONObject("mosfet_n").getJSONArray("pins").length());
        assertTrue(catalog.getJSONObject("mosfet_n").getString("pin_number_policy").contains("ورقة بيانات"));
    }
}
