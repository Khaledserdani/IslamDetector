#include "rev_a_http_api_policy.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

int main(void) {
    rev_a_http_command_result_t result;

    rev_a_http_command_decide("stop", &result);
    assert(result.http_status == 200);
    assert(result.accepted);
    assert(strcmp(result.state, "idle") == 0);
    assert(strcmp(result.reason, "SAFE_IDLE_NO_TX_PATH") == 0);

    rev_a_http_command_decide("start", &result);
    assert(result.http_status == 409);
    assert(!result.accepted);
    assert(strcmp(result.reason, "TX_INTERLOCK_NOT_IMPLEMENTED") == 0);

    rev_a_http_command_decide("calibrate", &result);
    assert(result.http_status == 409);
    assert(!result.accepted);
    assert(strcmp(result.reason, "ADC_NOT_INSTALLED") == 0);

    rev_a_http_command_decide("unknown", &result);
    assert(result.http_status == 400);
    assert(!result.accepted);

    rev_a_http_command_decide(NULL, &result);
    assert(result.http_status == 400);
    assert(!result.accepted);


    char status_json[1024];
    rev_a_http_device_status_t device_status = {0};

    assert(!rev_a_http_build_status_json(NULL, NULL, sizeof(status_json)));
    assert(!rev_a_http_build_status_json(NULL, status_json, 0u));
    assert(rev_a_http_build_status_json(NULL, status_json, sizeof(status_json)));
    assert(strstr(status_json, "\"uart_running\":false") != NULL);
    assert(strstr(status_json, "\"device_info_valid\":false") != NULL);
    assert(strstr(status_json, "\"adc_present\":false") != NULL);
    assert(strstr(status_json, "\"measurement_available\":false") != NULL);
    assert(strstr(status_json, "\"tx_armed\":false") != NULL);
    assert(strstr(status_json, "\"availability_reason\":\"UART_DISABLED_OR_STOPPED\"") != NULL);

    device_status.uart_running = true;
    device_status.device_info_valid = true;
    assert(rev_a_http_build_status_json(&device_status, status_json, sizeof(status_json)));
    assert(strstr(status_json, "\"uart_running\":true") != NULL);
    assert(strstr(status_json, "\"device_info_valid\":true") != NULL);
    assert(strstr(status_json, "\"adc_present\":false") != NULL);
    assert(strstr(status_json, "\"availability_reason\":\"ADC_NOT_INSTALLED\"") != NULL);

    device_status.adc_model_id = 1u;
    device_status.sample_format_id = 1u;
    device_status.adc_resolution_bits = 16u;
    device_status.adc_input_mode_id = 1u;
    device_status.adc_vref_uv = 4096000u;
    device_status.measurement_session_id = UINT64_C(0x0123456789ABCDEF);
    assert(rev_a_http_build_status_json(&device_status, status_json, sizeof(status_json)));
    assert(strstr(status_json, "\"measurement_session_id\":\"0123456789abcdef\"") != NULL);
    assert(strstr(status_json, "\"adc_present\":true") != NULL);
    assert(strstr(status_json, "\"adc_model_id\":1") != NULL);
    assert(strstr(status_json, "\"adc_vref_uv\":4096000") != NULL);
    assert(strstr(status_json, "\"measurement_available\":false") != NULL);
    assert(strstr(status_json, "\"availability_reason\":\"MEASUREMENT_PIPELINE_NOT_IMPLEMENTED\"") != NULL);
    device_status.raw_sweep_available = true;
    device_status.raw_sequence = 42u;
    device_status.raw_timestamp_us = 123456u;
    device_status.raw_profile_id = 1u;
    device_status.raw_profile_crc32 = 0x1234ABCDu;
    device_status.raw_flags = 0x0100u;
    device_status.raw_pulse_width_ns = 20000u;
    device_status.raw_pulse_rate_hz = 100u;
    device_status.raw_valid_mask = 0xFFu;
    device_status.raw_sample_count = 8u;
    for (unsigned i = 0u; i < 8u; ++i) {
        device_status.raw_samples[i] = (uint16_t)(0x8000u + i);
    }
    assert(rev_a_http_build_status_json(&device_status, status_json, sizeof(status_json)));
    assert(strstr(status_json, "\"raw_sweep_available\":true") != NULL);
    assert(strstr(status_json, "\"raw_sequence\":42") != NULL);
    assert(strstr(status_json, "\"raw_samples\":[32768,32769,32770,32771,32772,32773,32774,32775]") != NULL);
    assert(strstr(status_json, "\"measurement_available\":false") != NULL);
    assert(strstr(status_json, "\"signal\":null") != NULL);
    assert(strstr(status_json, "\"depth_cm\":null") != NULL);

    char tiny_buffer[8];
    assert(!rev_a_http_build_status_json(&device_status, tiny_buffer, sizeof(tiny_buffer)));

    return 0;
}
