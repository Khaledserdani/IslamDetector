#include "esp_log.h"
#include "islam2_pi_safety.h"
#include "islam2_wifi_api.h"
static const char *TAG = "ISLAM2";
static islam2_pi_fsm_t s_pi_fsm;
void app_main(void)
{
    /* Fail-closed: power-stage limits and board pin map are not approved.
       This scaffold configures no power GPIO and never enables TX. */
    islam2_pi_fsm_init(&s_pi_fsm, 0U);
    ESP_LOGW(TAG, "Safety FSM scaffold started; TX LOCKED OUT pending power-stage review.");
    ESP_LOGI(TAG, "Initial state=%d, tx_enable=%d, rx_connect=%d",
             (int)s_pi_fsm.state, (int)s_pi_fsm.tx_enable, (int)s_pi_fsm.rx_connect);
    esp_err_t wifi_err = islam2_wifi_api_start(&s_pi_fsm);
    if (wifi_err != ESP_OK) {
        ESP_LOGE(TAG, "Local Wi-Fi API failed to start: %s", esp_err_to_name(wifi_err));
    }
}
