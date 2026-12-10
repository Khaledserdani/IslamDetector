#include "rev_a_measurement_history.h"

#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static rev_a_session_measurement_t make_item(uint32_t sequence) {
    rev_a_session_measurement_t item;
    memset(&item, 0, sizeof(item));
    item.raw.sequence = sequence;
    item.raw.timestamp_us = sequence * 100u;
    item.raw.sample_count = 8u;
    item.raw.valid_mask = 0xFFu;
    item.raw.samples[0] = (uint16_t)sequence;
    item.info_generation = 7u;
    return item;
}

int main(void) {
    rev_a_measurement_history_t history;
    rev_a_measurement_history_reset(&history);

    rev_a_session_measurement_t page[16];
    bool gap = false;
    bool more = false;
    uint32_t latest = 0u;
    assert(rev_a_measurement_history_copy_after(
        &history, false, 0u, page, 16u, &gap, &more, &latest) == 0u);
    assert(!gap && !more && latest == 0u);

    for (uint32_t sequence = 0u; sequence < 3u; ++sequence) {
        rev_a_session_measurement_t item = make_item(sequence);
        rev_a_measurement_history_push(&history, &item);
    }
    size_t count = rev_a_measurement_history_copy_after(
        &history, false, 0u, page, 2u, &gap, &more, &latest);
    assert(count == 2u && !gap && more && latest == 2u);
    assert(page[0].raw.sequence == 0u && page[1].raw.sequence == 1u);
    assert(page[1].raw.samples[0] == 1u);
    // Sequence zero is a real sequence value, not an absent-cursor sentinel.
    count = rev_a_measurement_history_copy_after(
        &history, true, 0u, page, 16u, &gap, &more, &latest);
    assert(count == 2u && page[0].raw.sequence == 1u && page[1].raw.sequence == 2u);
    count = rev_a_measurement_history_copy_after(
        &history, true, 1u, page, 2u, &gap, &more, &latest);
    assert(count == 1u && !gap && !more);
    assert(page[0].raw.sequence == 2u);

    rev_a_measurement_history_reset(&history);
    rev_a_session_measurement_t wrapped = make_item(UINT32_MAX);
    rev_a_measurement_history_push(&history, &wrapped);
    wrapped = make_item(0u);
    rev_a_measurement_history_push(&history, &wrapped);
    wrapped = make_item(1u);
    rev_a_measurement_history_push(&history, &wrapped);
    count = rev_a_measurement_history_copy_after(
        &history, true, UINT32_MAX, page, 16u, &gap, &more, &latest);
    assert(count == 2u && !gap && !more);
    assert(page[0].raw.sequence == 0u && page[1].raw.sequence == 1u);

    rev_a_measurement_history_reset(&history);
    for (uint32_t sequence = 0u; sequence < REV_A_MEASUREMENT_HISTORY_CAPACITY + 1u; ++sequence) {
        rev_a_session_measurement_t item = make_item(sequence);
        rev_a_measurement_history_push(&history, &item);
    }
    count = rev_a_measurement_history_copy_after(
        &history, false, 0u, page, 4u, &gap, &more, &latest);
    assert(count == 4u && gap && more && latest == REV_A_MEASUREMENT_HISTORY_CAPACITY);
    assert(page[0].raw.sequence == 1u && page[3].raw.sequence == 4u);

    count = rev_a_measurement_history_copy_after(
        &history, true, 1u, page, 4u, &gap, &more, &latest);
    assert(count == 4u && !gap && more);
    assert(page[0].raw.sequence == 2u && page[3].raw.sequence == 5u);

    // A dropped queue frame must be reported even when the ring itself did not overwrite.
    rev_a_measurement_history_reset(&history);
    rev_a_session_measurement_t missing = make_item(10u);
    rev_a_measurement_history_push(&history, &missing);
    missing = make_item(12u);
    rev_a_measurement_history_push(&history, &missing);
    count = rev_a_measurement_history_copy_after(
        &history, false, 0u, page, 4u, &gap, &more, &latest);
    assert(count == 2u && gap && !more);
    count = rev_a_measurement_history_copy_after(
        &history, true, 12u, page, 4u, &gap, &more, &latest);
    assert(count == 0u && !gap && !more);
    count = rev_a_measurement_history_copy_after(
        &history, true, 10u, page, 4u, &gap, &more, &latest);
    assert(count == 1u && !gap && page[0].raw.sequence == 12u);

    rev_a_measurement_history_reset(&history);
    assert(history.count == 0u && history.overwrites == 0u);
    puts("Rev A measurement history tests passed");
    return 0;
}
