package com.islamfreeagent.app;

import org.json.JSONArray;
import org.json.JSONObject;
import java.util.*;

/** Offline, deterministic circuit-schema v2 validator and limited netlist/BOM compiler.
 * Physical pin numbers are always user supplied; this engine never guesses package pinouts.
 */
final class AgentCircuitDesigner {
    private AgentCircuitDesigner() {}
    private static final class Pin { final String key,name,role; Pin(String k,String n,String r){key=k;name=n;role=r;} }
    private static final class Kind {
        final String prefix,unit; final boolean model; final String rating; final Pin[] pins;
        Kind(String p,String u,boolean m,String r,Pin... ps){prefix=p;unit=u;model=m;rating=r;pins=ps;}
    }
    private static Pin p(String k,String n,String r){return new Pin(k,n,r);}
    private static final Map<String,Kind> LIB;
    static {
        Map<String,Kind> m=new LinkedHashMap<>();
        m.put("resistor",new Kind("R","ohm",false,"power_w",p("1","1","passive"),p("2","2","passive")));
        m.put("capacitor",new Kind("C","F",false,"voltage_v",p("1","1","passive"),p("2","2","passive")));
        m.put("inductor",new Kind("L","H",false,"current_a",p("1","1","passive"),p("2","2","passive")));
        m.put("dc_voltage_source",new Kind("V","V",false,null,p("1","+","passive"),p("2","-","passive")));
        m.put("dc_current_source",new Kind("I","A",false,null,p("1","+","passive"),p("2","-","passive")));
        m.put("potentiometer",new Kind("RV","ohm",false,"power_w",p("1","A","passive"),p("2","W","passive"),p("3","B","passive")));
        m.put("diode",new Kind("D",null,true,null,p("1","A","passive"),p("2","K","passive")));
        m.put("zener_diode",new Kind("DZ",null,true,null,p("1","A","passive"),p("2","K","passive")));
        m.put("schottky_diode",new Kind("D",null,true,null,p("1","A","passive"),p("2","K","passive")));
        m.put("led",new Kind("LED",null,true,null,p("1","A","passive"),p("2","K","passive")));
        m.put("bjt_npn",new Kind("Q",null,true,null,p("1","B","input"),p("2","C","passive"),p("3","E","passive")));
        m.put("bjt_pnp",new Kind("Q",null,true,null,p("1","B","input"),p("2","C","passive"),p("3","E","passive")));
        m.put("mosfet_n",new Kind("M",null,true,null,p("1","G","input"),p("2","D","passive"),p("3","S","passive"),p("4","B","passive")));
        m.put("mosfet_p",new Kind("M",null,true,null,p("1","G","input"),p("2","D","passive"),p("3","S","passive"),p("4","B","passive")));
        m.put("jfet_n",new Kind("J",null,true,null,p("1","G","input"),p("2","D","passive"),p("3","S","passive")));
        m.put("jfet_p",new Kind("J",null,true,null,p("1","G","input"),p("2","D","passive"),p("3","S","passive")));
        m.put("igbt_n",new Kind("Q",null,true,null,p("1","G","input"),p("2","C","passive"),p("3","E","passive")));
        m.put("opamp",new Kind("U",null,true,null,p("1","OUT","output"),p("2","IN-","input"),p("3","IN+","input"),p("4","V-","power_in"),p("5","V+","power_in")));
        m.put("comparator",new Kind("U",null,true,null,p("1","OUT","output"),p("2","IN-","input"),p("3","IN+","input"),p("4","V-","power_in"),p("5","V+","power_in")));
        m.put("timer_555",new Kind("U",null,true,null,p("1","GND","power_in"),p("2","TRIG","input"),p("3","OUT","output"),p("4","RESET","input"),p("5","CTRL","input"),p("6","THRESH","input"),p("7","DISCH","output"),p("8","VCC","power_in")));
        m.put("logic_gate_2input",new Kind("U",null,true,null,p("1","A","input"),p("2","B","input"),p("3","Y","output"),p("4","VSS","power_in"),p("5","VDD","power_in")));
        m.put("d_flip_flop",new Kind("U",null,true,null,p("1","D","input"),p("2","CLK","input"),p("3","Q","output"),p("4","Q_N","output"),p("5","VSS","power_in"),p("6","VDD","power_in")));
        m.put("switch_spst",new Kind("S",null,true,null,p("1","A","passive"),p("2","B","passive")));
        m.put("switch_spdt",new Kind("S",null,true,null,p("1","COM","passive"),p("2","NO","passive"),p("3","NC","passive")));
        m.put("transformer_1p1s",new Kind("T",null,true,null,p("1","P1","passive"),p("2","P2","passive"),p("3","S1","passive"),p("4","S2","passive")));
        m.put("connector_2",new Kind("J",null,false,null,p("1","1","passive"),p("2","2","passive")));
        m.put("connector_3",new Kind("J",null,false,null,p("1","1","passive"),p("2","2","passive"),p("3","3","passive")));
        m.put("connector_4",new Kind("J",null,false,null,p("1","1","passive"),p("2","2","passive"),p("3","3","passive"),p("4","4","passive")));
        m.put("test_point",new Kind("TP",null,false,null,p("1","1","passive")));
        m.put("ground",new Kind("GND",null,false,null,p("1","GND","passive")));
        LIB=Collections.unmodifiableMap(m);
    }

    static JSONObject catalog() throws Exception {
        JSONObject out=new JSONObject();
        for(Map.Entry<String,Kind> e:LIB.entrySet()){
            JSONArray pins=new JSONArray();
            for(Pin pin:e.getValue().pins)pins.put(new JSONObject().put("logical_key",pin.key).put("name",pin.name).put("electrical_type",pin.role));
            out.put(e.getKey(),new JSONObject().put("reference_prefix",e.getValue().prefix).put("pins",pins)
                    .put("value_unit",e.getValue().unit==null?JSONObject.NULL:e.getValue().unit)
                    .put("required_rating",e.getValue().rating==null?JSONObject.NULL:e.getValue().rating)
                    .put("simulation_model_required",e.getValue().model)
                    .put("pin_number_policy","أدخل رقم الرجل من ورقة بيانات القطعة والحزمة المحددة"));
        }
        return out;
    }

    static JSONObject compile(JSONObject spec) throws Exception {
        if(spec==null || spec.optInt("schema_version",-1)!=2 || spec.length()!=4 ||
                !spec.has("name") || !spec.has("ground") || !spec.has("components"))
            throw new IllegalArgumentException("مخطط الدارة يجب أن يطابق schema_version 2 وحقوله الأربعة");
        String name=spec.getString("name"),ground=spec.getString("ground");
        if(name.trim().isEmpty()||name.length()>120||!node(ground))throw new IllegalArgumentException("اسم الدارة أو الأرضي غير صالح");
        JSONArray parts=spec.getJSONArray("components");
        if(parts.length()<1||parts.length()>256)throw new IllegalArgumentException("عدد العناصر يجب أن يكون بين 1 و256");
        Set<String> refs=new HashSet<>(),nodes=new TreeSet<>();nodes.add(ground);
        Map<String,List<String>> roles=new HashMap<>();
        JSONArray bom=new JSONArray(),warnings=new JSONArray();
        StringBuilder net=new StringBuilder("* ").append(name).append("\n");
        for(int i=0;i<parts.length();i++){
            JSONObject part=parts.getJSONObject(i);String type=part.getString("type");Kind kind=LIB.get(type);
            if(kind==null)throw new IllegalArgumentException("نوع عنصر غير مدعوم: "+type);
            String ref=part.getString("ref");
            if(!ref.matches("[A-Z]{1,3}[0-9]{1,4}")||!ref.startsWith(kind.prefix)||!refs.add(ref))
                throw new IllegalArgumentException("مرجع العنصر غير صالح أو مكرر: "+ref);
            JSONObject pins=part.getJSONObject("pins"),numbers=part.getJSONObject("pin_numbers");
            if(pins.length()!=kind.pins.length||numbers.length()!=kind.pins.length)
                throw new IllegalArgumentException(ref+" يحتاج خريطة كاملة للأرجل المنطقية وأرقام أرجل الحزمة");
            List<String> pinNodes=new ArrayList<>();
            for(Pin pin:kind.pins){
                String node=pins.getString(pin.key),physical=numbers.getString(pin.key);
                if(!node(node)||!physical.matches("[A-Za-z0-9_]{1,8}"))throw new IllegalArgumentException("شبكة أو رقم رجل غير صالح في "+ref);
                if(pinNodes.contains(physical))throw new IllegalArgumentException(ref+" يربط أكثر من رجل برقم حزمة واحد");
                pinNodes.add(physical);nodes.add(node);
                roles.computeIfAbsent(node,k->new ArrayList<>()).add(pin.role);
            }
            if(kind.unit!=null){
                double value=part.getDouble("value");
                if(!finite(value)||value<=0||!kind.unit.equals(part.getString("unit")))throw new IllegalArgumentException(ref+" يحتاج قيمة موجبة ووحدة "+kind.unit);
            } else if(part.has("value")||part.has("unit"))throw new IllegalArgumentException(ref+" لا يقبل قيمة عددية عامة");
            if(kind.rating!=null){
                JSONObject rating=part.getJSONObject("rating");double v=rating.getDouble(kind.rating);
                if(rating.length()!=1||!finite(v)||v<=0)throw new IllegalArgumentException(ref+" يحتاج تصنيف "+kind.rating+" موجب");
            }
            if(kind.model){
                if(part.optString("model_id","").trim().isEmpty()||part.optString("pinout_source","").trim().isEmpty())
                    throw new IllegalArgumentException(ref+" يحتاج model_id ومصدر pinout من ورقة بيانات الحزمة");
            }
            if(kind.unit!=null && (type.equals("resistor")||type.equals("capacitor")||type.equals("inductor"))){
                JSONObject row=new JSONObject().put("reference",ref).put("type",type).put("value",part.getDouble("value"))
                        .put("unit",kind.unit).put("rating",part.getJSONObject("rating"));
                bom.put(row);
            } else bom.put(new JSONObject().put("reference",ref).put("type",type)
                    .put("package",part.optString("package","غير محدد")).put("manufacturer_part",part.optString("manufacturer_part","غير محدد")));
            if(kind.unit!=null && (type.equals("resistor")||type.equals("capacitor")||type.equals("inductor")||type.equals("dc_voltage_source"))){
                String a=pins.getString("1"),b=pins.getString("2");
                net.append(ref).append(' ').append(a).append(' ').append(b).append(' ').append(part.get("value")).append('\n');
            }
        }
        if(nodes.size()>512)throw new IllegalArgumentException("تجاوز المخطط 512 شبكة");
        for(Map.Entry<String,List<String>> e:roles.entrySet()){
            int outputs=0;boolean allInput=true;
            for(String role:e.getValue()){if(role.equals("output"))outputs++;if(!role.equals("input")&&!role.equals("power_in"))allInput=false;}
            if(outputs>1)throw new IllegalArgumentException("تعارض مخارج القيادة على الشبكة "+e.getKey());
            if(allInput)warnings.put("الشبكة "+e.getKey()+" قد تكون عائمة");
            if(e.getValue().size()==1&&e.getValue().get(0).equals("passive"))warnings.put("الشبكة "+e.getKey()+" متصلة برجل سلبية واحدة فقط");
        }
        if(!roles.containsKey(ground))warnings.put("الأرضي المرجعي غير متصل بأي رجل");
        return new JSONObject().put("valid",true).put("schema_version",2).put("design_name",name)
                .put("component_count",parts.length()).put("pin_count",countPins(parts)).put("net_count",nodes.size())
                .put("nets",new JSONArray(nodes)).put("bom",bom).put("spice_netlist",net.toString())
                .put("electrical_warnings",warnings).put("simulation_ready",false).put("build_ready",false)
                .put("note","مخرجات أولية؛ لا تتضمن بعد محاكاة SPICE فعلية أو تحقق KiCad أصلياً أو اعتماد BOM");
    }
    private static int countPins(JSONArray parts)throws Exception{int n=0;for(int i=0;i<parts.length();i++)n+=parts.getJSONObject(i).getJSONObject("pins").length();return n;}
    private static boolean node(String s){return s!=null&&s.matches("[A-Za-z][A-Za-z0-9_]{0,31}");}
    private static boolean finite(double v){return !Double.isNaN(v)&&!Double.isInfinite(v);}
}
