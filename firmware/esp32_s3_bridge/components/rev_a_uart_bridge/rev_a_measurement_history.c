#include "rev_a_measurement_history.h"

static bool sequence_after(uint32_t a, uint32_t b) {
    const uint32_t delta = a - b;
    return delta != 0u && delta < 0x80000000u;
}

void rev_a_measurement_history_reset(rev_a_measurement_history_t *history) {
    if (history == NULL) return;
    /* The history object may be reset while the bridge status lock is held.
     * Reset indices only; zeroing the full 256-record buffer would extend the
     * critical section unnecessarily. Records are ignored while count is zero. */
    history->start = 0u;
    history->count = 0u;
    history->overwrites = 0u;
}

void rev_a_measurement_history_push(
    rev_a_measurement_history_t *history,
    const rev_a_session_measurement_t *measurement) {
    if (history == NULL || measurement == NULL) return;

    size_t index;
    if (history->count < REV_A_MEASUREMENT_HISTORY_CAPACITY) {
        index = (history->start + history->count) % REV_A_MEASUREMENT_HISTORY_CAPACITY;
        ++history->count;
    } else {
        index = history->start;
        history->start = (history->start + 1u) % REV_A_MEASUREMENT_HISTORY_CAPACITY;
        ++history->overwrites;
    }
    history->records[index] = *measurement;
}

size_t rev_a_measurement_history_copy_after(
    const rev_a_measurement_history_t *history,
    bool has_cursor,
    uint32_t after_sequence,
    rev_a_session_measurement_t *out,
    size_t capacity,
    bool *gap_detected_out,
    bool *more_available_out,
    uint32_t *latest_sequence_out) {
    if (history == NULL || (capacity > 0u && out == NULL) ||
        gap_detected_out == NULL || more_available_out == NULL ||
        latest_sequence_out == NULL) {
        return 0u;
    }

    *gap_detected_out = false;
    *more_available_out = false;
    *latest_sequence_out = 0u;
    if (history->count == 0u) return 0u;

    const rev_a_session_measurement_t *oldest = &history->records[history->start];
    const size_t newest_index =
        (history->start + history->count - 1u) % REV_A_MEASUREMENT_HISTORY_CAPACITY;
    const rev_a_session_measurement_t *newest = &history->records[newest_index];
    *latest_sequence_out = newest->raw.sequence;

    if ((!has_cursor &&
         (history->overwrites != 0u || oldest->raw.sequence != 0u)) ||
        (has_cursor && sequence_after(oldest->raw.sequence, after_sequence + 1u))) {
        *gap_detected_out = true;
    }

    size_t copied = 0u;
    bool previous_relevant_valid = has_cursor;
    uint32_t previous_relevant_sequence = after_sequence;
    for (size_t i = 0u; i < history->count; ++i) {
        const size_t index = (history->start + i) % REV_A_MEASUREMENT_HISTORY_CAPACITY;
        const rev_a_session_measurement_t *item = &history->records[index];
        if (has_cursor && !sequence_after(item->raw.sequence, after_sequence)) {
            continue;
        }
        if (previous_relevant_valid &&
            item->raw.sequence != previous_relevant_sequence + 1u) {
            *gap_detected_out = true;
        }
        previous_relevant_sequence = item->raw.sequence;
        previous_relevant_valid = true;
        if (copied >= capacity) {
            *more_available_out = true;
            break;
        }
        out[copied++] = *item;
    }
    return copied;
}
