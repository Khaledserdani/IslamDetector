#ifndef ISLAM_REV_A_HTTP_API_POLICY_H
#define ISLAM_REV_A_HTTP_API_POLICY_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    int http_status;
    bool accepted;
    const char *state;
    const char *reason;
} rev_a_http_command_result_t;

typedef struct {
    bool uart_running;
    bool device_info_valid;
    uint8_t adc_model_id;
    uint8_t sample_format_id;
    uint8_t adc_resolution_bits;
    uint8_t adc_input_mode_id;
    uint32_t adc_vref_uv;
    uint32_t device_info_generation;
    uint64_t measurement_session_id;
    bool raw_sweep_available;
    uint32_t raw_sequence;
    uint32_t raw_timestamp_us;
    uint8_t raw_profile_id;
    uint32_t raw_profile_crc32;
    uint16_t raw_flags;
    uint32_t raw_pulse_width_ns;
    uint16_t raw_pulse_rate_hz;
    uint8_t raw_valid_mask;
    uint8_t raw_sample_count;
    uint16_t raw_samples[8];
} rev_a_http_device_status_t;

/*
 * Conservative Rev A policy:
 * - STOP is idempotently accepted while the TX path is not implemented.
 * - START remains blocked until an independently verified hardware interlock exists.
 * - CALIBRATE remains blocked until a real ADC measurement path is installed.
 */
void rev_a_http_command_decide(
    const char *command,
    rev_a_http_command_result_t *result_out);

/* Build a truthful /status snapshot. A DEVICE_INFO-validated raw sweep may be
 * reported, but interpreted measurements and TX remain unavailable until their
 * respective processing path and independent hardware interlock are validated. */
bool rev_a_http_build_status_json(
    const rev_a_http_device_status_t *device_status,
    char *buffer,
    size_t buffer_capacity);

#ifdef __cplusplus
}
#endif

#endif
