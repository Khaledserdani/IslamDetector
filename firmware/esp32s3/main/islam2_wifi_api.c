#include "islam2_wifi_api.h"

#include <stdio.h>
#include <string.h>

#include "esp_check.h"
#include "esp_event.h"
#include "esp_http_server.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_wifi.h"
#include "nvs_flash.h"

#include "sdkconfig.h"

static const char *TAG = "ISLAM2_WIFI";
static islam2_pi_fsm_t *s_fsm;
static httpd_handle_t s_httpd;

static const char *state_name(islam2_pi_state_t state)
{
    switch (state) {
        case ISLAM2_PI_SAFE_IDLE: return "SAFE_IDLE";
        case ISLAM2_PI_ARMED: return "ARMED";
        case ISLAM2_PI_TX_ACTIVE: return "TX_ACTIVE";
        case ISLAM2_PI_CLAMPING: return "CLAMPING";
        case ISLAM2_PI_RECOVERY: return "RECOVERY";
        case ISLAM2_PI_RX_SAMPLING: return "RX_SAMPLING";
        case ISLAM2_PI_PROCESSING: return "PROCESSING";
        case ISLAM2_PI_FAULT_LATCHED: return "FAULT_LATCHED";
        default: return "UNKNOWN";
    }
}

static esp_err_t send_json(httpd_req_t *req, const char *status, const char *json)
{
    httpd_resp_set_status(req, status);
    httpd_resp_set_type(req, "application/json; charset=utf-8");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    return httpd_resp_sendstr(req, json);
}

static esp_err_t status_handler(httpd_req_t *req)
{
    char body[512];
    const char *state = s_fsm == NULL ? "UNKNOWN" : state_name(s_fsm->state);
    const bool tx_locked = s_fsm == NULL || !s_fsm->tx_enable || s_fsm->max_pulse_us == 0U;
    snprintf(body, sizeof(body),
        "{\"ok\":true,\"valid\":false,\"device\":\"ISLAM2-ESP32S3\",\"state\":\"%s\","
        "\"hardware_ready\":false,\"tx_locked\":%s,"
        "\"data\":{\"surface_signal\":null,\"confidence_percent\":null,"
        "\"predicted_depth_cm\":null,\"calibrated\":false}}",
        state, tx_locked ? "true" : "false");
    return send_json(req, "200 OK", body);
}

static esp_err_t surface_handler(httpd_req_t *req)
{
    return send_json(req, "200 OK",
        "{\"ok\":true,\"valid\":false,\"reason\":\"NO_HARDWARE_DATA\","
        "\"data\":{\"surface_signal\":null,\"confidence_percent\":null}}");
}

static esp_err_t depth_handler(httpd_req_t *req)
{
    return send_json(req, "200 OK",
        "{\"ok\":true,\"valid\":false,\"reason\":\"NO_CALIBRATED_DEPTH\","
        "\"data\":{\"predicted_depth_cm\":null,\"confidence_percent\":null}}");
}

static esp_err_t reset_handler(httpd_req_t *req)
{
    if (s_fsm == NULL) {
        return send_json(req, "503 Service Unavailable",
            "{\"ok\":false,\"reason\":\"FSM_UNAVAILABLE\"}");
    }
    if (s_fsm->state == ISLAM2_PI_SAFE_IDLE && s_fsm->fault == ISLAM2_PI_FAULT_NONE) {
        return send_json(req, "200 OK",
            "{\"ok\":true,\"state\":\"SAFE_IDLE\",\"message\":\"Already safe; no power output enabled.\"}");
    }
    /* No sensor-backed interlocks exist yet; never clear a latched fault remotely. */
    return send_json(req, "409 Conflict",
        "{\"ok\":false,\"reason\":\"INTERLOCKS_UNAVAILABLE\","
        "\"message\":\"Fault reset requires verified local hardware interlocks.\"}");
}

static esp_err_t shutdown_handler(httpd_req_t *req)
{
    if (s_fsm != NULL) {
        islam2_pi_fsm_latch_fault(s_fsm, ISLAM2_PI_FAULT_HARDWARE);
    }
    ESP_LOGW(TAG, "Remote software stop requested; physical supply is not disconnected.");
    return send_json(req, "200 OK",
        "{\"ok\":true,\"state\":\"FAULT_LATCHED\","
        "\"message\":\"Software outputs disabled; disconnect physical power separately.\"}");
}

static esp_err_t start_http_server(void)
{
    httpd_config_t config = HTTPD_DEFAULT_CONFIG();
    config.server_port = 80;
    config.max_uri_handlers = 8;
    esp_err_t err = httpd_start(&s_httpd, &config);
    if (err != ESP_OK) return err;

    const httpd_uri_t routes[] = {
        { .uri = "/status", .method = HTTP_GET, .handler = status_handler, .user_ctx = NULL },
        { .uri = "/surface", .method = HTTP_GET, .handler = surface_handler, .user_ctx = NULL },
        { .uri = "/depth", .method = HTTP_GET, .handler = depth_handler, .user_ctx = NULL },
        { .uri = "/reset", .method = HTTP_POST, .handler = reset_handler, .user_ctx = NULL },
        { .uri = "/shutdown", .method = HTTP_POST, .handler = shutdown_handler, .user_ctx = NULL }
    };
    for (size_t i = 0; i < sizeof(routes) / sizeof(routes[0]); ++i) {
        err = httpd_register_uri_handler(s_httpd, &routes[i]);
        if (err != ESP_OK) {
            httpd_stop(s_httpd);
            s_httpd = NULL;
            return err;
        }
    }
    return ESP_OK;
}

esp_err_t islam2_wifi_api_start(islam2_pi_fsm_t *fsm)
{
    if (fsm == NULL) return ESP_ERR_INVALID_ARG;
    if (s_httpd != NULL) return ESP_OK;
    s_fsm = fsm;

    esp_err_t err = nvs_flash_init();
    if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_RETURN_ON_ERROR(nvs_flash_erase(), TAG, "NVS erase failed");
        err = nvs_flash_init();
    }
    ESP_RETURN_ON_ERROR(err, TAG, "NVS init failed");
    ESP_RETURN_ON_ERROR(esp_netif_init(), TAG, "netif init failed");
    err = esp_event_loop_create_default();
    if (err != ESP_OK && err != ESP_ERR_INVALID_STATE) return err;
    if (esp_netif_create_default_wifi_ap() == NULL) return ESP_FAIL;

    wifi_init_config_t wifi_init = WIFI_INIT_CONFIG_DEFAULT();
    ESP_RETURN_ON_ERROR(esp_wifi_init(&wifi_init), TAG, "Wi-Fi init failed");
    ESP_RETURN_ON_ERROR(esp_wifi_set_mode(WIFI_MODE_AP), TAG, "AP mode failed");

    wifi_config_t ap = {0};
    const char *ssid = CONFIG_ISLAM2_WIFI_AP_SSID;
    const char *password = CONFIG_ISLAM2_WIFI_AP_PASSWORD;
    const size_t ssid_len = strlen(ssid);
    const size_t password_len = strlen(password);
    if (ssid_len == 0 || ssid_len > sizeof(ap.ap.ssid)
            || password_len < 8 || password_len >= sizeof(ap.ap.password)) {
        return ESP_ERR_INVALID_ARG;
    }
    memcpy(ap.ap.ssid, ssid, ssid_len);
    ap.ap.ssid_len = (uint8_t)ssid_len;
    memcpy(ap.ap.password, password, strlen(password));
    ap.ap.channel = 1;
    ap.ap.max_connection = 2;
    ap.ap.authmode = WIFI_AUTH_WPA2_PSK;
    ESP_RETURN_ON_ERROR(esp_wifi_set_config(WIFI_IF_AP, &ap), TAG, "AP config failed");
    ESP_RETURN_ON_ERROR(esp_wifi_start(), TAG, "Wi-Fi start failed");
    ESP_RETURN_ON_ERROR(start_http_server(), TAG, "HTTP server start failed");
    ESP_LOGI(TAG, "Local AP '%s' ready; HTTP API at http://192.168.4.1", ssid);
    ESP_LOGW(TAG, "Measurements are explicitly invalid until ADC hardware and calibration are implemented.");
    return ESP_OK;
}
