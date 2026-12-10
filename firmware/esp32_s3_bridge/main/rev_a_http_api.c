#include "sdkconfig.h"
#include "rev_a_http_api.h"

#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "cJSON.h"
#include "esp_event.h"
#include "esp_http_server.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_wifi.h"
#include "nvs_flash.h"
#include "rev_a_http_api_policy.h"
#include "rev_a_uart_bridge.h"

#define TAG "rev_a_http"
#define CONTROL_BODY_MAX 128u

static httpd_handle_t s_http_server;

static esp_err_t send_json(
    httpd_req_t *request,
    const char *status,
    const char *body) {
    httpd_resp_set_status(request, status);
    httpd_resp_set_type(request, "application/json");
    httpd_resp_set_hdr(request, "Cache-Control", "no-store");
    return httpd_resp_sendstr(request, body);
}

static esp_err_t status_get_handler(httpd_req_t *request) {
    rev_a_uart_bridge_status_t bridge_status = {0};
    rev_a_uart_bridge_get_status(&bridge_status);

    rev_a_http_device_status_t device_status = {0};
    device_status.uart_running = bridge_status.running;
    device_status.device_info_valid =
        bridge_status.running && bridge_status.device_info_valid;
    device_status.measurement_session_id =
        bridge_status.running ? bridge_status.measurement_session_id : 0u;
    if (device_status.device_info_valid) {
        device_status.adc_model_id = bridge_status.device_info.adc_model_id;
        device_status.sample_format_id = bridge_status.device_info.sample_format_id;
        device_status.adc_resolution_bits = bridge_status.device_info.adc_resolution_bits;
        device_status.adc_input_mode_id = bridge_status.device_info.adc_input_mode_id;
        device_status.adc_vref_uv = bridge_status.device_info.adc_vref_uv;
        device_status.device_info_generation = bridge_status.device_info_generation;
    }
    if (device_status.device_info_valid && bridge_status.latest_measurement_valid &&
        bridge_status.latest_measurement.info_generation == bridge_status.device_info_generation) {
        const rev_a_measurement_t *raw = &bridge_status.latest_measurement.raw;
        device_status.raw_sweep_available = true;
        device_status.raw_sequence = raw->sequence;
        device_status.raw_timestamp_us = raw->timestamp_us;
        device_status.raw_profile_id = raw->profile_id;
        device_status.raw_profile_crc32 = bridge_status.latest_measurement.profile_crc32;
        device_status.raw_flags = raw->flags;
        device_status.raw_pulse_width_ns = raw->pulse_width_ns;
        device_status.raw_pulse_rate_hz = raw->pulse_rate_hz;
        device_status.raw_valid_mask = raw->valid_mask;
        device_status.raw_sample_count = raw->sample_count;
        memcpy(device_status.raw_samples, raw->samples, sizeof(device_status.raw_samples));
    }

    char body[768];
    if (!rev_a_http_build_status_json(&device_status, body, sizeof(body))) {
        return ESP_FAIL;
    }
    return send_json(request, "200 OK", body);
}



#define REV_A_HTTP_BATCH_LIMIT 16u

static bool parse_query_u32(httpd_req_t *request, const char *name,
                            uint32_t default_value, uint32_t *value_out) {
    if (value_out == NULL) return false;
    *value_out = default_value;
    size_t query_length = httpd_req_get_url_query_len(request);
    if (query_length == 0u) return true;
    if (query_length >= 96u) return false;
    char query[96];
    if (httpd_req_get_url_query_str(request, query, sizeof(query)) != ESP_OK) return false;
    char value[24];
    esp_err_t err = httpd_query_key_value(query, name, value, sizeof(value));
    if (err == ESP_ERR_NOT_FOUND) return true;
    if (err != ESP_OK || value[0] == '\0' || value[0] == '-') return false;
    char *end = NULL;
    errno = 0;
    unsigned long parsed = strtoul(value, &end, 10);
    if (errno == ERANGE || end == value || *end != '\0' || parsed > UINT32_MAX) return false;
    *value_out = (uint32_t)parsed;
    return true;
}

static esp_err_t measurements_get_handler(httpd_req_t *request) {
    uint32_t after_sequence = 0u;
    uint32_t has_cursor_value = 0u;
    uint32_t limit = REV_A_HTTP_BATCH_LIMIT;
    if (!parse_query_u32(request, "after_sequence", 0u, &after_sequence) ||
        !parse_query_u32(request, "has_cursor", 0u, &has_cursor_value) ||
        !parse_query_u32(request, "limit", REV_A_HTTP_BATCH_LIMIT, &limit) ||
        has_cursor_value > 1u ||
        limit == 0u || limit > REV_A_HTTP_BATCH_LIMIT) {
        return send_json(request, "400 Bad Request",
            "{\"accepted\":false,\"reason\":\"INVALID_CURSOR_OR_LIMIT\"}");
    }

    rev_a_session_measurement_t items[REV_A_HTTP_BATCH_LIMIT];
    bool gap_detected = false;
    bool more_available = false;
    uint32_t latest_sequence = 0u;
    uint32_t info_generation = 0u;
    uint64_t history_session_id = 0u;
    const size_t count = rev_a_uart_bridge_copy_measurements_after(
        has_cursor_value != 0u, after_sequence, items, (size_t)limit, &gap_detected,
        &more_available, &latest_sequence, &info_generation, &history_session_id);
    rev_a_uart_bridge_status_t bridge_status;
    rev_a_uart_bridge_get_status(&bridge_status);
    if (!bridge_status.running || !bridge_status.device_info_valid ||
        bridge_status.device_info_generation != info_generation ||
        bridge_status.measurement_session_id != history_session_id) {
        return send_json(request, "409 Conflict",
            "{\"accepted\":false,\"reason\":\"DEVICE_INFO_SESSION_CHANGED\"}");
    }
    /* Validate every record before sending chunked headers: an error response
     * cannot safely replace an HTTP response after its first chunk was sent. */
    for (size_t i = 0u; i < count; ++i) {
        if (items[i].raw.sample_count == 0u || items[i].raw.sample_count > 8u) {
            return send_json(request, "500 Internal Server Error",
                "{\"accepted\":false,\"reason\":\"INVALID_STORED_SAMPLE_COUNT\"}");
        }
    }

    httpd_resp_set_type(request, "application/json");
    httpd_resp_set_hdr(request, "Cache-Control", "no-store");
    char chunk[640];
    int written = snprintf(
        chunk, sizeof(chunk),
        "{\"has_cursor\":%s,\"measurement_session_id\":\"%08lx%08lx\","
        "\"after_sequence\":%lu,\"latest_sequence\":%lu,"
        "\"gap_detected\":%s,\"more_available\":%s,"
        "\"info_generation\":%lu,\"count\":%u,\"measurements\":[",
        has_cursor_value != 0u ? "true" : "false",
        (unsigned long)(uint32_t)(history_session_id >> 32),
        (unsigned long)(uint32_t)history_session_id,
        (unsigned long)after_sequence,
        (unsigned long)latest_sequence,
        gap_detected ? "true" : "false",
        more_available ? "true" : "false",
        (unsigned long)info_generation,
        (unsigned)count);
    if (written < 0 || (size_t)written >= sizeof(chunk)) return ESP_FAIL;
    esp_err_t result = httpd_resp_send_chunk(request, chunk, written);
    if (result != ESP_OK) return result;

    for (size_t i = 0u; i < count; ++i) {
        const rev_a_session_measurement_t *item = &items[i];
        const rev_a_measurement_t *raw = &item->raw;
        written = snprintf(
            chunk, sizeof(chunk),
            "%s{\"raw_sweep_available\":true,"
            "\"raw_sequence\":%lu,\"raw_timestamp_us\":%lu,"
            "\"raw_info_generation\":%lu,\"raw_profile_id\":%u,"
            "\"raw_profile_crc32\":%lu,\"raw_flags\":%u,"
            "\"raw_pulse_width_ns\":%lu,\"raw_pulse_rate_hz\":%u,"
            "\"raw_supply_mv\":%u,\"raw_tx_current_ma\":%u,"
            "\"raw_temp_centi_c\":%d,\"raw_valid_mask\":%u,"
            "\"raw_sample_count\":%u,\"raw_samples\":[",
            i == 0u ? "" : ",",
            (unsigned long)raw->sequence,
            (unsigned long)raw->timestamp_us,
            (unsigned long)item->info_generation,
            (unsigned)raw->profile_id,
            (unsigned long)item->profile_crc32,
            (unsigned)raw->flags,
            (unsigned long)raw->pulse_width_ns,
            (unsigned)raw->pulse_rate_hz,
            (unsigned)raw->supply_mv,
            (unsigned)raw->tx_current_ma,
            (int)raw->temp_centi_c,
            (unsigned)raw->valid_mask,
            (unsigned)raw->sample_count);
        if (written < 0 || (size_t)written >= sizeof(chunk)) return ESP_FAIL;
        result = httpd_resp_send_chunk(request, chunk, written);
        if (result != ESP_OK) return result;

        size_t used = 0u;
        for (uint8_t sample = 0u; sample < raw->sample_count; ++sample) {
            written = snprintf(
                chunk + used, sizeof(chunk) - used,
                "%s%u", sample == 0u ? "" : ",",
                (unsigned)raw->samples[sample]);
            if (written < 0 || (size_t)written >= sizeof(chunk) - used) return ESP_FAIL;
            used += (size_t)written;
        }
        written = snprintf(chunk + used, sizeof(chunk) - used, "]}");
        if (written < 0 || (size_t)written >= sizeof(chunk) - used) return ESP_FAIL;
        result = httpd_resp_send_chunk(request, chunk, used + (size_t)written);
        if (result != ESP_OK) return result;
    }

    result = httpd_resp_send_chunk(request, "]}", 2);
    if (result != ESP_OK) return result;
    return httpd_resp_send_chunk(request, NULL, 0);
}

static const char *status_phrase(int status_code) {
    if (status_code == 200) {
        return "200 OK";
    }
    if (status_code == 409) {
        return "409 Conflict";
    }
    return "400 Bad Request";
}

static esp_err_t control_post_handler(httpd_req_t *request) {
    char body[CONTROL_BODY_MAX + 1u];
    if (request->content_len == 0u || request->content_len > CONTROL_BODY_MAX) {
        return send_json(request, "400 Bad Request",
            "{\"accepted\":false,\"reason\":\"INVALID_BODY\"}");
    }

    size_t received_total = 0u;
    while (received_total < request->content_len) {
        const int received = httpd_req_recv(
            request,
            body + received_total,
            request->content_len - received_total);
        if (received <= 0) {
            ESP_LOGW(TAG, "Control request body receive failed");
            return ESP_FAIL;
        }
        received_total += (size_t)received;
    }
    body[received_total] = '\0';

    cJSON *root = cJSON_Parse(body);
    if (root == NULL) {
        return send_json(request, "400 Bad Request",
            "{\"accepted\":false,\"reason\":\"INVALID_JSON\"}");
    }

    const cJSON *command_item = cJSON_GetObjectItemCaseSensitive(root, "command");
    if (!cJSON_IsString(command_item) || command_item->valuestring == NULL) {
        cJSON_Delete(root);
        return send_json(request, "400 Bad Request",
            "{\"accepted\":false,\"reason\":\"COMMAND_REQUIRED\"}");
    }

    rev_a_http_command_result_t decision;
    rev_a_http_command_decide(command_item->valuestring, &decision);
    cJSON_Delete(root);

    char response[192];
    const int length = snprintf(
        response,
        sizeof(response),
        "{\"accepted\":%s,\"state\":\"%s\",\"reason\":\"%s\"}",
        decision.accepted ? "true" : "false",
        decision.state,
        decision.reason);
    if (length < 0 || (size_t)length >= sizeof(response)) {
        return ESP_FAIL;
    }

    return send_json(request, status_phrase(decision.http_status), response);
}

esp_err_t rev_a_http_api_start(void) {
    if (s_http_server != NULL) {
        return ESP_ERR_INVALID_STATE;
    }

    const size_t ssid_length = strlen(CONFIG_REV_A_WIFI_SSID);
    const size_t password_length = strlen(CONFIG_REV_A_WIFI_PASSWORD);
    if (ssid_length == 0u || ssid_length > 32u ||
        password_length < 8u || password_length > 63u) {
        ESP_LOGE(TAG, "SoftAP requires SSID 1..32 bytes and WPA2 password 8..63 bytes");
        return ESP_ERR_INVALID_ARG;
    }

    esp_err_t error = nvs_flash_init();
    if (error != ESP_OK) {
        ESP_LOGE(TAG, "NVS initialization failed: %s", esp_err_to_name(error));
        return error;
    }

    error = esp_netif_init();
    if (error != ESP_OK && error != ESP_ERR_INVALID_STATE) {
        return error;
    }

    error = esp_event_loop_create_default();
    if (error != ESP_OK && error != ESP_ERR_INVALID_STATE) {
        return error;
    }

    if (esp_netif_create_default_wifi_ap() == NULL) {
        return ESP_FAIL;
    }

    const wifi_init_config_t wifi_init = WIFI_INIT_CONFIG_DEFAULT();
    error = esp_wifi_init(&wifi_init);
    if (error != ESP_OK) {
        return error;
    }

    error = esp_wifi_set_storage(WIFI_STORAGE_RAM);
    if (error != ESP_OK) {
        return error;
    }

    wifi_config_t access_point = {0};
    memcpy(access_point.ap.ssid, CONFIG_REV_A_WIFI_SSID, ssid_length);
    access_point.ap.ssid_len = (uint8_t)ssid_length;
    memcpy(access_point.ap.password, CONFIG_REV_A_WIFI_PASSWORD, password_length);
    access_point.ap.channel = 1;
    access_point.ap.max_connection = 2;
    access_point.ap.authmode = WIFI_AUTH_WPA2_PSK;
    access_point.ap.pmf_cfg.capable = true;
    access_point.ap.pmf_cfg.required = false;

    error = esp_wifi_set_mode(WIFI_MODE_AP);
    if (error != ESP_OK) {
        return error;
    }
    error = esp_wifi_set_config(WIFI_IF_AP, &access_point);
    if (error != ESP_OK) {
        return error;
    }
    error = esp_wifi_start();
    if (error != ESP_OK) {
        return error;
    }

    httpd_config_t server_config = HTTPD_DEFAULT_CONFIG();
    server_config.max_uri_handlers = 3;
    server_config.stack_size = 8192;
    error = httpd_start(&s_http_server, &server_config);
    if (error != ESP_OK) {
        s_http_server = NULL;
        (void)esp_wifi_stop();
        return error;
    }

    const httpd_uri_t status_uri = {
        .uri = "/status",
        .method = HTTP_GET,
        .handler = status_get_handler,
        .user_ctx = NULL
    };
    const httpd_uri_t control_uri = {
        .uri = "/control",
        .method = HTTP_POST,
        .handler = control_post_handler,
        .user_ctx = NULL
    };
    const httpd_uri_t measurements_uri = {
        .uri = "/measurements",
        .method = HTTP_GET,
        .handler = measurements_get_handler,
        .user_ctx = NULL
    };

    error = httpd_register_uri_handler(s_http_server, &status_uri);
    if (error == ESP_OK) {
        error = httpd_register_uri_handler(s_http_server, &control_uri);
    }
    if (error == ESP_OK) {
        error = httpd_register_uri_handler(s_http_server, &measurements_uri);
    }
    if (error != ESP_OK) {
        (void)httpd_stop(s_http_server);
        s_http_server = NULL;
        (void)esp_wifi_stop();
        return error;
    }

    ESP_LOGI(TAG, "WPA2 SoftAP started (SSID=%s, gateway=192.168.4.1)", CONFIG_REV_A_WIFI_SSID);
    ESP_LOGW(TAG, "Measurement values are unavailable; START and CALIBRATE remain blocked");
    return ESP_OK;
}
