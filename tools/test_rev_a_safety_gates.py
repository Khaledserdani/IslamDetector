"""Static regression guards for Rev A's safe, logic-only bring-up defaults."""

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
RP_MAIN = ROOT / "firmware/rp2040_timing_test/src/main.c"
RP_CMAKE = ROOT / "firmware/rp2040_timing_test/CMakeLists.txt"
ADC_DRIVER = ROOT / "firmware/rp2040_timing_test/src/ads8861_capture.c"
UART_KCONFIG = ROOT / "firmware/esp32_s3_bridge/main/Kconfig"
ESP32_SDKCONFIG_DEFAULTS = ROOT / "firmware/esp32_s3_bridge/sdkconfig.defaults"
ESP32_WORKFLOW = ROOT / ".github/workflows/main.yml"
UART_APP_MAIN = ROOT / "firmware/esp32_s3_bridge/main/app_main.c"
UART_DRIVER = ROOT / "firmware/esp32_s3_bridge/components/rev_a_uart_bridge/rev_a_uart_bridge.c"
SESSION_C = ROOT / "firmware/esp32_s3_bridge/components/rev_a_protocol/rev_a_session.c"
SESSION_HEADER = ROOT / "firmware/esp32_s3_bridge/components/rev_a_protocol/include/rev_a_session.h"
PROTOCOL_C_TEST = ROOT / "firmware/esp32_s3_bridge/tests/test_rev_a_protocol.c"
ANDROID_MAIN = ROOT / "app/src/main/java/com/islamdetector/app/MainActivity.java"
TX_INTERLOCK_SPEC = ROOT / "docs/engineering/REV_A_TX_INTERLOCK_SPEC_AR.md"
TX_CURRENT_LIMIT_CANDIDATES = ROOT / "docs/engineering/REV_A_TX_CURRENT_LIMIT_CANDIDATES_AR.md"
TX_CLAMP_SCHEMATIC = ROOT / "docs/engineering/REV_A_TX_POWER_STAGE_BLOCK_SCHEMATIC_AR.md"
TX_CLAMP_COMPARISON = ROOT / "docs/engineering/REV_A_TX_CLAMP_COMPARISON_AR.md"
PINMAP_DRAFT = ROOT / "docs/engineering/REV_A_PINMAP_DRAFT_AR.md"
ESP32_UART_GUIDE = ROOT / "docs/engineering/REV_A_ESP32_UART_INTEGRATION_AR.md"
PURCHASE_PLAN = ROOT / "docs/engineering/REV_A_PURCHASE_PLAN_AR.md"
COIL_STUDY = ROOT / "docs/engineering/COIL_TOPOLOGY_STUDY_AR.md"
HTTP_POLICY = ROOT / "firmware/esp32_s3_bridge/main/rev_a_http_api_policy.c"
HTTP_API = ROOT / "firmware/esp32_s3_bridge/main/rev_a_http_api.c"
UART_BRIDGE_HEADER = ROOT / "firmware/esp32_s3_bridge/components/rev_a_uart_bridge/include/rev_a_uart_bridge.h"
HISTORY_HEADER = ROOT / "firmware/esp32_s3_bridge/components/rev_a_uart_bridge/include/rev_a_measurement_history.h"
HISTORY_C = ROOT / "firmware/esp32_s3_bridge/components/rev_a_uart_bridge/rev_a_measurement_history.c"
HISTORY_TEST = ROOT / "firmware/esp32_s3_bridge/tests/test_rev_a_measurement_history.c"
UART_POLICY_HEADER = ROOT / "firmware/esp32_s3_bridge/main/rev_a_http_api_policy.h"


class RevASafetyGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rp_main = RP_MAIN.read_text(encoding="utf-8")
        cls.rp_cmake = RP_CMAKE.read_text(encoding="utf-8")
        cls.adc_driver = ADC_DRIVER.read_text(encoding="utf-8")
        cls.kconfig = UART_KCONFIG.read_text(encoding="utf-8")
        cls.esp32_sdkconfig_defaults = ESP32_SDKCONFIG_DEFAULTS.read_text(encoding="utf-8")
        cls.esp32_workflow = ESP32_WORKFLOW.read_text(encoding="utf-8")
        cls.app_main = UART_APP_MAIN.read_text(encoding="utf-8")
        cls.uart_driver = UART_DRIVER.read_text(encoding="utf-8")
        cls.session_c = SESSION_C.read_text(encoding="utf-8")
        cls.session_header = SESSION_HEADER.read_text(encoding="utf-8")
        cls.protocol_c_test = PROTOCOL_C_TEST.read_text(encoding="utf-8")
        cls.android_main = ANDROID_MAIN.read_text(encoding="utf-8")
        cls.tx_interlock_spec = TX_INTERLOCK_SPEC.read_text(encoding="utf-8")
        cls.tx_current_limit_candidates = TX_CURRENT_LIMIT_CANDIDATES.read_text(encoding="utf-8")
        cls.tx_clamp_schematic = TX_CLAMP_SCHEMATIC.read_text(encoding="utf-8")
        cls.tx_clamp_comparison = TX_CLAMP_COMPARISON.read_text(encoding="utf-8")
        cls.pinmap_draft = PINMAP_DRAFT.read_text(encoding="utf-8")
        cls.esp32_uart_guide = ESP32_UART_GUIDE.read_text(encoding="utf-8")
        cls.purchase_plan = PURCHASE_PLAN.read_text(encoding="utf-8")
        cls.coil_study = COIL_STUDY.read_text(encoding="utf-8")
        cls.http_policy = HTTP_POLICY.read_text(encoding="utf-8")
        cls.http_api = HTTP_API.read_text(encoding="utf-8")
        cls.uart_bridge_header = UART_BRIDGE_HEADER.read_text(encoding="utf-8")
        cls.history_header = HISTORY_HEADER.read_text(encoding="utf-8")
        cls.history_c = HISTORY_C.read_text(encoding="utf-8")
        cls.history_test = HISTORY_TEST.read_text(encoding="utf-8")
        cls.http_policy_header = UART_POLICY_HEADER.read_text(encoding="utf-8")

    def test_ads8861_capture_is_disabled_in_default_rp2040_firmware(self):
        self.assertIn("#define ENABLE_ADS8861_CAPTURE 0", self.rp_main)

    def test_adc_capture_requires_the_documented_system_clock(self):
        self.assertIn("clock_get_hz(clk_sys) != ADS8861_SYS_CLOCK_HZ", self.adc_driver)
        self.assertIn("#define ADS8861_SYS_CLOCK_HZ 125000000u", self.adc_driver)

    def test_uart_bridge_is_disabled_and_gpio_defaults_are_unassigned(self):
        self.assertRegex(self.kconfig, r"config REV_A_UART_ENABLE[\s\S]*?default n")
        self.assertRegex(self.kconfig, r"config REV_A_UART_TX_GPIO[\s\S]*?default -1")
        self.assertRegex(self.kconfig, r"config REV_A_UART_RX_GPIO[\s\S]*?default -1")

    def test_esp32_s3_target_is_pinned_in_defaults_and_ci(self):
        self.assertIn('CONFIG_IDF_TARGET="esp32s3"', self.esp32_sdkconfig_defaults)
        self.assertIn("idf.py set-target esp32s3", self.esp32_workflow)
        self.assertIn('CONFIG_IDF_TARGET_ESP32S3=y', self.esp32_workflow)
        self.assertIn("--chip esp32s3", self.esp32_workflow)
        self.assertIn("image_info", self.esp32_workflow)
        self.assertIn("IslamDetector-RevA-ESP32S3-BUILD-ONLY", self.esp32_workflow)

    def test_enabling_uart_without_verified_gpio_fails_the_build(self):
        self.assertIn("#if CONFIG_REV_A_UART_ENABLE", self.app_main)
        self.assertIn("#if CONFIG_REV_A_UART_TX_GPIO < 0 || CONFIG_REV_A_UART_RX_GPIO < 0", self.app_main)
        self.assertIn("#error", self.app_main)

    def test_uart_driver_rejects_console_port_and_invalid_or_shared_pins(self):
        self.assertIn("cfg->uart_port <= UART_NUM_0", self.uart_driver)
        self.assertIn("cfg->tx_gpio_num < 0", self.uart_driver)
        self.assertIn("cfg->rx_gpio_num < 0", self.uart_driver)
        self.assertIn("cfg->tx_gpio_num == cfg->rx_gpio_num", self.uart_driver)

    def test_android_requires_accepted_adc_identity_before_showing_or_saving_measurements(self):
        self.assertIn(
            'measurementAvailable = data.optBoolean("measurement_available", false)',
            self.android_main,
        )
        self.assertIn('&& deviceInfoValid && adcPresent;', self.android_main)
        self.assertIn(
            'double signal = measurementAvailable\n                ? number(data, "signal", "raw", "amplitude") : Double.NaN;',
            self.android_main,
        )
        self.assertIn(
            'double confidence = measurementAvailable\n                ? number(data, "confidence", "confidence_percent") : Double.NaN;',
            self.android_main,
        )
        self.assertIn(
            'double depth = measurementAvailable\n                ? number(data, "depth_cm", "depth") : Double.NaN;',
            self.android_main,
        )
        self.assertIn('if (measurementAvailable && !Double.isNaN(signal)', self.android_main)

    def test_logic_only_timing_output_starts_low_and_requires_manual_start(self):
        self.assertIn("gpio_put(TX_TEST_PIN, 0);", self.rp_main)
        self.assertIn("Safe boot: no pulse is generated until command R.", self.rp_main)
        self.assertIn("if (ch == 'R' || ch == 'r')", self.rp_main)
        self.assertIn("Do NOT connect GP4 to a gate driver or coil.", self.rp_main)

    def test_protocol_start_is_rejected_until_a_hardware_tx_interlock_exists(self):
        self.assertIn("case REV_A_TYPE_START:", self.rp_main)
        self.assertIn("REV_A_ACK_STATUS_REJECTED", self.rp_main)
        self.assertIn("REV_A_ACK_REASON_TX_NOT_ARMED", self.rp_main)

    def test_protocol_uart0_is_not_shared_with_stdio_console(self):
        self.assertIn("pico_enable_stdio_uart(islam_rev_a_timing_test 0)", self.rp_cmake)
        self.assertIn("pico_enable_stdio_usb(islam_rev_a_timing_test 1)", self.rp_cmake)

    def test_tx_interlock_spec_requires_independent_hardware_cutoff(self):
        self.assertIn("Hardware one-shot", self.tx_interlock_spec)
        self.assertIn("Fast analog comparator", self.tx_interlock_spec)
        self.assertIn("fault latch", self.tx_interlock_spec)
        self.assertIn("Gate OFF", self.tx_interlock_spec)

    def test_tx_clamp_forbids_unidirectional_tvs_directly_across_coil(self):
        self.assertIn("TVS1 bidirectional", self.tx_clamp_schematic)
        self.assertIn("ممنوع TVS أحادي الاتجاه مباشرة عبر الملف", self.tx_clamp_schematic)
        self.assertIn("blocking diode", self.tx_clamp_comparison)
        self.assertIn("SMBJ18CA", self.tx_clamp_comparison)

    def test_current_limit_candidate_records_offset_and_delay_tradeoff(self):
        self.assertIn("TLV3201", self.tx_current_limit_candidates)
        self.assertIn("55ns max", self.tx_current_limit_candidates)
        self.assertIn("4mV", self.tx_current_limit_candidates)
        self.assertIn("لا يعتمد comparator أو الشنت بعد", self.tx_current_limit_candidates)


    def test_docs_keep_dd32_as_rev_a_baseline_and_mono_spiral_as_alternative(self):
        self.assertIn("baseline Rev A النشط هو **DD32 ببنية TX/RX منفصلين**", self.purchase_plan)
        self.assertIn("Mono Spiral PI المشترك T/R", self.purchase_plan)
        self.assertNotIn("خطة الشراء تخص المسار النشط **Mono Spiral", self.purchase_plan)
        self.assertIn("DD32 ببنية TX/RX منفصلين هو baseline Rev A الحالي", self.coil_study)
        self.assertNotIn("الملف Mono Spiral المشترك هو المسار المعتمد", self.coil_study)
        self.assertIn("Mono Spiral PI 35×35cm/13 لفة/0.60mm بملف T/R مشترك بديل محفوظ للمقارنة", self.coil_study)

    def test_n16r8_module_level_gpio_exclusions_are_documented_without_assigning_uart_pins(self):
        self.assertIn("ESP32-S3-WROOM-1-N16R8", self.pinmap_draft)
        self.assertIn("−40 إلى +65°C", self.pinmap_draft)
        for gpio in ("GPIO33–GPIO37", "GPIO0", "GPIO3", "GPIO45", "GPIO46",
                     "GPIO19", "GPIO20", "GPIO43", "GPIO44"):
            self.assertIn(gpio, self.pinmap_draft)
        self.assertIn("CONFIG_REV_A_UART_TX_GPIO=-1", self.pinmap_draft)
        self.assertIn("CONFIG_REV_A_UART_RX_GPIO=-1", self.pinmap_draft)
        self.assertIn("default -1", self.kconfig)
        self.assertIn("GPIO33–GPIO37", self.esp32_uart_guide)

    def test_esp32_measurement_queue_has_a_consumer_and_http_exposes_raw_only(self):
        self.assertIn("measurement_consumer_task", self.uart_driver)
        self.assertIn("esp_random()", self.uart_driver)
        self.assertIn("measurement_session_id", self.uart_bridge_header)
        self.assertIn("xQueueReceive(s_measurement_queue", self.uart_driver)
        self.assertIn("s_history_mutex = xSemaphoreCreateMutex()", self.uart_driver)
        self.assertIn("xSemaphoreTake(s_history_mutex, portMAX_DELAY)", self.uart_driver)
        self.assertIn("xSemaphoreGive(s_history_mutex)", self.uart_driver)
        self.assertIn("if (s_history_mutex == NULL)", self.uart_driver)
        self.assertIn("s_history_mutex remains valid for in-flight HTTP history readers", self.uart_driver)
        self.assertNotIn("vSemaphoreDelete(s_history_mutex)", self.uart_driver)
        consumer_start = self.uart_driver.index("static void measurement_consumer_task")
        history_push = self.uart_driver.index("rev_a_measurement_history_push", consumer_start)
        consumer_critical_end = self.uart_driver.index("portEXIT_CRITICAL(&s_status_mux);", consumer_start)
        self.assertGreater(history_push, consumer_critical_end)
        copy_start = self.uart_driver.index("size_t rev_a_uart_bridge_copy_measurements_after")
        history_copy = self.uart_driver.index("rev_a_measurement_history_copy_after", copy_start)
        copy_critical_end = self.uart_driver.index("portEXIT_CRITICAL(&s_status_mux);", copy_start)
        self.assertGreater(history_copy, copy_critical_end)
        self.assertIn("measurement.info_generation == s_status.device_info_generation", self.uart_driver)
        self.assertIn("REV_A_SESSION_SEQUENCE_RESET", self.uart_driver)
        self.assertIn("REV_A_SESSION_DUPLICATE_MEASUREMENT", self.uart_driver)
        self.assertIn("measurement_sequence_resets", self.uart_bridge_header)
        self.assertIn("duplicate_measurements", self.uart_bridge_header)
        self.assertIn("uint64_t *measurement_session_id_out", self.uart_bridge_header)
        self.assertIn("*measurement_session_id_out = s_status.measurement_session_id", self.uart_driver)
        self.assertIn("bridge_status.measurement_session_id != history_session_id", self.http_api)
        self.assertIn("history_session_id >> 32", self.http_api)
        self.assertIn("raw_sweep_available", self.http_policy)
        self.assertIn("measurement_session_id", self.http_policy)
        self.assertIn("measurement_available", self.http_policy)
        self.assertIn("signal", self.http_policy)
        self.assertIn("raw_samples[8]", self.http_policy_header)

    def test_session_detects_rp2040_sequence_restart_and_allows_uint32_wrap(self):
        self.assertIn("measurement_sequence_valid", self.session_header)
        self.assertIn("last_measurement_sequence", self.session_header)
        self.assertIn("sequence_is_after", self.session_c)
        self.assertIn("REV_A_SESSION_DUPLICATE_MEASUREMENT", self.session_c)
        self.assertIn("REV_A_SESSION_SEQUENCE_RESET", self.session_c)
        self.assertIn("rev_a_session_invalidate_device_info(session)", self.session_c)
        self.assertIn("UINT32_MAX - 1u", self.protocol_c_test)
        self.assertIn("== REV_A_SESSION_DUPLICATE_MEASUREMENT", self.protocol_c_test)
        self.assertIn("== REV_A_SESSION_SEQUENCE_RESET", self.protocol_c_test)
        self.assertIn("== REV_A_SESSION_MEASUREMENT_ACCEPTED", self.protocol_c_test)
        self.assertIn("measurement_sequence_resets", self.uart_bridge_header)
        self.assertIn("s_info_request_sent = false;", self.uart_driver)
        self.assertIn("Measurement sequence rolled backwards", self.uart_driver)

    def test_android_persists_raw_sweeps_without_treating_them_as_depth_or_signal(self):
        self.assertIn("persistRawSweepIfAvailable", self.android_main)
        self.assertIn("db.addRawSweep", self.android_main)
        self.assertIn("CREATE TABLE IF NOT EXISTS raw_sweeps", self.android_main)
        self.assertIn("SQLiteDatabase.CONFLICT_IGNORE", self.android_main)
        self.assertIn('measurementAvailable = data.optBoolean("measurement_available", false)', self.android_main)
        self.assertIn("&& deviceInfoValid && adcPresent;", self.android_main)

    def test_raw_measurement_history_is_bounded_and_reports_sequence_gaps(self):
        self.assertIn("#define REV_A_MEASUREMENT_HISTORY_CAPACITY 256u", self.history_header)
        self.assertIn("rev_a_uart_bridge_copy_measurements_after", self.uart_bridge_header)
        self.assertIn("rev_a_measurement_history_push", self.uart_driver)
        self.assertIn("sequence_after(oldest->raw.sequence, after_sequence + 1u)", self.history_c)
        self.assertIn("item->raw.sequence != previous_relevant_sequence + 1u", self.history_c)
        self.assertIn("*gap_detected_out = true;", self.history_c)
        self.assertIn("history->overwrites", self.history_c)
        self.assertIn("bool has_cursor", self.history_header)
        self.assertIn("if (has_cursor && !sequence_after(item->raw.sequence, after_sequence))", self.history_c)
        self.assertIn("*more_available_out = true;", self.history_c)
        self.assertIn("UINT32_MAX", self.history_test)
        self.assertIn("REV_A_MEASUREMENT_HISTORY_CAPACITY + 1u", self.history_test)
        self.assertIn("Test bounded raw measurement history", self.esp32_workflow)

    def test_http_batch_endpoint_is_paginated_and_marks_loss(self):
        self.assertIn('.uri = "/measurements"', self.http_api)
        self.assertIn('httpd_resp_send_chunk', self.http_api)
        self.assertIn("gap_detected", self.http_api)
        self.assertIn("more_available", self.http_api)
        self.assertIn("REV_A_HTTP_BATCH_LIMIT 16u", self.http_api)
        self.assertIn("has_cursor", self.http_api)
        self.assertIn("has_cursor_value > 1u", self.http_api)
        self.assertIn("#include <errno.h>", self.http_api)
        self.assertIn("errno = 0;", self.http_api)
        self.assertIn("errno == ERANGE", self.http_api)
        self.assertIn("info_generation", self.http_api)
        handler_start = self.http_api.index("static esp_err_t measurements_get_handler")
        sample_guard = self.http_api.index(
            "items[i].raw.sample_count == 0u || items[i].raw.sample_count > 8u",
            handler_start,
        )
        first_chunk = self.http_api.index(
            "httpd_resp_send_chunk(request, chunk, written)", handler_start
        )
        self.assertLess(sample_guard, first_chunk)

    def test_android_reads_all_batch_pages_and_migrates_raw_metadata(self):
        self.assertIn("fetchRawMeasurementBatches(host, data)", self.android_main)
        self.assertIn("/measurements?has_cursor=", self.android_main)
        self.assertIn("for (int page = 0; page < 16; page++)", self.android_main)
        self.assertIn("rawSequenceGapDetected", self.android_main)
        self.assertIn("super(c, \"islam_detector.db\", null, 5)", self.android_main)
        self.assertIn("UNIQUE(bridge_session_id, device_info_generation, sequence, device_timestamp_us)", self.android_main)
        self.assertIn("temperature_centi_c", self.android_main)
        self.assertIn("device_info_generation", self.android_main)
        self.assertIn("rawCursorValid", self.android_main)
        self.assertIn("lastPersistedRawInfoGeneration", self.android_main)
        self.assertIn("lastPersistedRawBridgeSessionId", self.android_main)
        self.assertIn("measurement_session_id", self.android_main)
        self.assertIn("bridge_session_id", self.android_main)
        self.assertIn("rawSweepExists", self.android_main)
        self.assertIn("raw_info_generation", self.android_main)
        self.assertIn("raw->sample_count > 8u", self.http_api)
        self.assertIn("measurement_session_id", self.http_api)
        self.assertIn("lastPersistedRawSequence", self.android_main)
        self.assertIn("rawPersistenceBlocked", self.android_main)
        self.assertIn("flushStorageWrites", self.android_main)
        self.assertIn("restoreRawMeasurementCursor", self.android_main)
        self.assertIn("latestRawCursor()", self.android_main)
        self.assertIn("matches(\"[0-9a-fA-F]{16}\")", self.android_main)
        apply_status_start = self.android_main.index("private void applyStatus(")
        raw_helper_start = self.android_main.index(
            "private String persistRawSweepIfAvailable(", apply_status_start
        )
        self.assertNotIn(
            "persistRawSweepIfAvailable",
            self.android_main[apply_status_start:raw_helper_start],
        )
        self.assertIn("fetchRawMeasurementBatches(host, data)", self.android_main)

    def test_esp32_build_artifact_packaging_uses_single_shell_continuations(self):
        lines = self.esp32_workflow.splitlines()
        self.assertFalse(
            any(line.endswith("\\\\") for line in lines),
            "Workflow continuation lines must never end with two backslashes.",
        )
        target_check = self.esp32_workflow.index(
            "grep -Fxq 'CONFIG_IDF_TARGET_ESP32S3=y'"
        )
        package_start = self.esp32_workflow.index("sh -c '", target_check)
        package_end = self.esp32_workflow.index("            '", package_start + len("sh -c '"))
        package_script = self.esp32_workflow[package_start:package_end]
        self.assertIn("image_info", package_script)
        self.assertIn("BUILD-ONLY-NOT-FOR-FLASH.txt", package_script)
        self.assertIn(
            "tar -czf build/IslamDetector-RevA-ESP32S3-BUILD-ONLY.tar.gz",
            package_script,
        )
        self.assertIn(
            'test -s "$ESP32_DIR/build/IslamDetector-RevA-ESP32S3-BUILD-ONLY.tar.gz"',
            self.esp32_workflow,
        )


if __name__ == "__main__":
    unittest.main()
