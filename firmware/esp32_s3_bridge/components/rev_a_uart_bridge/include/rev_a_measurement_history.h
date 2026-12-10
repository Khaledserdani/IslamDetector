#ifndef ISLAM_REV_A_MEASUREMENT_HISTORY_H
#define ISLAM_REV_A_MEASUREMENT_HISTORY_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "rev_a_session.h"

#ifdef __cplusplus
extern "C" {
#endif

#define REV_A_MEASUREMENT_HISTORY_CAPACITY 256u

typedef struct {
    rev_a_session_measurement_t records[REV_A_MEASUREMENT_HISTORY_CAPACITY];
    size_t start;
    size_t count;
    uint32_t overwrites;
} rev_a_measurement_history_t;

void rev_a_measurement_history_reset(rev_a_measurement_history_t *history);
void rev_a_measurement_history_push(
    rev_a_measurement_history_t *history,
    const rev_a_session_measurement_t *measurement);
size_t rev_a_measurement_history_copy_after(
    const rev_a_measurement_history_t *history,
    bool has_cursor,
    uint32_t after_sequence,
    rev_a_session_measurement_t *out,
    size_t capacity,
    bool *gap_detected_out,
    bool *more_available_out,
    uint32_t *latest_sequence_out);

#ifdef __cplusplus
}
#endif

#endif
