idf_component_register(
    SRCS "main.c" "islam2_pi_safety.c" "islam2_wifi_api.c"
    INCLUDE_DIRS "."
    REQUIRES esp_wifi esp_event esp_netif nvs_flash esp_http_server
)
