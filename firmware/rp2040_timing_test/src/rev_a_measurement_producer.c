#include "rev_a_measurement_producer.h"

#include <string.h>

bool rev_a_measurement_encode_sweep(
    uint32_t *sequence_counter,
    uint32_t timestamp_us,
    uint8_t profile_id,
    uint32_t pulse_width_ns,
    uint16_t pulse_rate_hz,
    const uint16_t samples[REV_A_MAX_SAMPLES],
    uint8_t *frame,
    size_t frame_capacity,
    size_t *frame_length) {
    if (frame_length == NULL) {
        return false;
    }
    *frame_length = 0u;

    if (sequence_counter == NULL || samples == NULL || frame == NULL) {
        return false;
    }

    rev_a_measurement_t measurement = {0};
    measurement.sequence = *sequence_counter;
    measurement.timestamp_us = timestamp_us;
    measurement.profile_id = profile_id;
    measurement.flags = REV_A_FLAG_PROFILE_VALID | REV_A_FLAG_SWEEP_COMPLETE;
    measurement.pulse_width_ns = pulse_width_ns;
    measurement.pulse_rate_hz = pulse_rate_hz;
    measurement.supply_mv = REV_A_INVALID_SUPPLY_MV;
    measurement.tx_current_ma = REV_A_INVALID_CURRENT_MA;
    measurement.temp_centi_c = REV_A_INVALID_TEMPERATURE;
    measurement.valid_mask = 0xFFu;
    measurement.sample_count = REV_A_MAX_SAMPLES;
    memcpy(measurement.samples, samples, sizeof(measurement.samples));

    if (!rev_a_encode_measurement(
            &measurement, frame, frame_capacity, frame_length)) {
        return false;
    }

    ++(*sequence_counter);
    return true;
}
