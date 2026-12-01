#include "rev_a_measurement_producer.h"

#include <stdio.h>
#include <stdint.h>

#define CHECK(condition) do { \
    if (!(condition)) { \
        fprintf(stderr, "FAIL %s:%d: %s\\n", __FILE__, __LINE__, #condition); \
        return 1; \
    } \
} while (0)

int main(void) {
    const uint16_t samples[REV_A_MAX_SAMPLES] = {
        0x0000u, 0x0001u, 0x7FFFu, 0x8000u,
        0xFFFFu, 0x1234u, 0xABCDu, 0x55AAu
    };
    uint8_t frame[REV_A_MAX_FRAME_SIZE] = {0};
    size_t frame_length = 99u;
    uint32_t sequence = 41u;

    CHECK(rev_a_measurement_encode_sweep(
        &sequence, 0x12345678u, 1u, 20000u, 100u,
        samples, frame, sizeof(frame), &frame_length));
    CHECK(sequence == 42u);
    CHECK(frame_length == REV_A_MAX_FRAME_SIZE);

    rev_a_measurement_t decoded = {0};
    CHECK(rev_a_decode_measurement(frame, frame_length, &decoded));
    CHECK(decoded.sequence == 41u);
    CHECK(decoded.timestamp_us == 0x12345678u);
    CHECK(decoded.profile_id == 1u);
    CHECK(decoded.flags ==
          (REV_A_FLAG_PROFILE_VALID | REV_A_FLAG_SWEEP_COMPLETE));
    CHECK(decoded.pulse_width_ns == 20000u);
    CHECK(decoded.pulse_rate_hz == 100u);
    CHECK(decoded.supply_mv == REV_A_INVALID_SUPPLY_MV);
    CHECK(decoded.tx_current_ma == REV_A_INVALID_CURRENT_MA);
    CHECK(decoded.temp_centi_c == REV_A_INVALID_TEMPERATURE);
    CHECK(decoded.valid_mask == 0xFFu);
    CHECK(decoded.sample_count == REV_A_MAX_SAMPLES);
    for (size_t i = 0u; i < REV_A_MAX_SAMPLES; ++i) {
        CHECK(decoded.samples[i] == samples[i]);
    }

    /* A short destination must fail without consuming a sequence number. */
    frame_length = 99u;
    CHECK(!rev_a_measurement_encode_sweep(
        &sequence, 7u, 1u, 20000u, 100u,
        samples, frame, REV_A_MAX_FRAME_SIZE - 1u, &frame_length));
    CHECK(frame_length == 0u);
    CHECK(sequence == 42u);

    /* Invalid rate is rejected by the shared protocol encoder. */
    CHECK(!rev_a_measurement_encode_sweep(
        &sequence, 7u, 1u, 20000u, 0u,
        samples, frame, sizeof(frame), &frame_length));
    CHECK(frame_length == 0u);
    CHECK(sequence == 42u);

    CHECK(!rev_a_measurement_encode_sweep(
        NULL, 7u, 1u, 20000u, 100u,
        samples, frame, sizeof(frame), &frame_length));
    CHECK(!rev_a_measurement_encode_sweep(
        &sequence, 7u, 1u, 20000u, 100u,
        NULL, frame, sizeof(frame), &frame_length));
    CHECK(!rev_a_measurement_encode_sweep(
        &sequence, 7u, 1u, 20000u, 100u,
        samples, frame, sizeof(frame), NULL));
    CHECK(sequence == 42u);

    puts("Rev A measurement producer tests passed.");
    return 0;
}
