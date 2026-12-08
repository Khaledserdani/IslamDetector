#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "rev_a_protocol.h"

/*
 * Build one complete eight-window MEASUREMENT frame from raw ADS8861 words.
 * This portable helper deliberately does not enable ADC capture or TX hardware.
 * sequence_counter advances only after a valid frame has been encoded.
 */
bool rev_a_measurement_encode_sweep(
    uint32_t *sequence_counter,
    uint32_t timestamp_us,
    uint8_t profile_id,
    uint32_t pulse_width_ns,
    uint16_t pulse_rate_hz,
    const uint16_t samples[REV_A_MAX_SAMPLES],
    uint8_t *frame,
    size_t frame_capacity,
    size_t *frame_length);
