#ifndef ISLAM2_WIFI_API_H
#define ISLAM2_WIFI_API_H
#include "esp_err.h"
#include "islam2_pi_safety.h"
#ifdef __cplusplus
extern "C" {
#endif
esp_err_t islam2_wifi_api_start(islam2_pi_fsm_t *fsm);
#ifdef __cplusplus
}
#endif
#endif
