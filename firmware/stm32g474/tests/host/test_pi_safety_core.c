#include "pi_safety_core.h"
#include <assert.h>
#include <stdio.h>

static pi_safety_inputs_t safe_inputs(void) {
    pi_safety_inputs_t x = {
        true, true, true, true,
        true, true, false,
        true, true, true, true
    };
    return x;
}
static pi_tx_profile_t valid_profile(void) {
    pi_tx_profile_t p = {true, 50u, 5000u, 4u};
    return p;
}
static void prepare_sampling(pi_safety_inputs_t *in) {
    in->afe_high_gain_disabled = false;
    in->afe_high_gain_ready = true;
}

int main(void) {
    pi_core_t c;
    pi_safety_inputs_t in = safe_inputs();
    pi_tx_profile_t p = valid_profile();

    pi_core_init(&c);
    assert(c.state == PI_STATE_LOCKED && !c.tx_arm_request);
    assert(!pi_core_request_tx(&c, &in, &p));
    assert(pi_core_begin_self_test(&c));
    assert(pi_core_self_test_passed(&c, &in));
    assert(pi_core_request_tx(&c, &in, &p));
    assert(c.tx_arm_request && pi_core_tx_started(&c));
    assert(!c.tx_arm_request && !c.high_gain_enable_request);
    assert(pi_core_tx_stopped(&c, PI_FAULT_NONE));
    assert(!pi_core_recovery_finished(&c, &in));
    assert(pi_core_flyback_finished(&c, &in));
    assert(!pi_core_sampling_ready(&c, &in));
    assert(pi_core_recovery_finished(&c, &in));
    assert(c.high_gain_enable_request);
    assert(!pi_core_sampling_ready(&c, &in));
    assert(c.state == PI_STATE_SAMPLING && c.latched_faults == PI_FAULT_NONE);
    assert(!pi_core_samples_finished(&c, &in));
    prepare_sampling(&in);
    assert(pi_core_sampling_ready(&c, &in));
    assert(pi_core_samples_finished(&c, &in));
    assert(c.state == PI_STATE_READY && c.completed_pulses == 1u);
    assert(!c.high_gain_enable_request);

    assert(pi_core_request_tx(&c, &in, &p) == false);
    /* TX must not arm while the high-gain path is enabled. */
    assert((c.latched_faults & PI_FAULT_AFE_STATE) != 0u);

    pi_core_init(&c); in = safe_inputs(); p = valid_profile();
    assert(pi_core_begin_self_test(&c));
    assert(pi_core_self_test_passed(&c, &in));
    assert(pi_core_request_tx(&c, &in, &p));
    assert(pi_core_tx_started(&c));
    assert(pi_core_tx_stopped(&c, PI_FAULT_HW_OVERCURRENT));
    in.flyback_complete = false;
    assert(!pi_core_flyback_finished(&c, &in));
    in.flyback_complete = true;
    assert(pi_core_flyback_finished(&c, &in));
    assert(c.state == PI_STATE_FAULT_LATCHED);
    assert(!pi_core_clear_fault(&c, &in, false, true));
    assert(!pi_core_clear_fault(&c, &in, true, false));
    assert(pi_core_clear_fault(&c, &in, true, true));
    assert(c.state == PI_STATE_SELF_TEST);

    pi_core_init(&c); in = safe_inputs(); in.afe_high_gain_disabled = false;
    assert(pi_core_begin_self_test(&c));
    assert(!pi_core_self_test_passed(&c, &in));
    assert((c.latched_faults & PI_FAULT_AFE_STATE) != 0u);

    pi_core_init(&c); in = safe_inputs();
    assert(pi_core_begin_self_test(&c));
    assert(pi_core_self_test_passed(&c, &in));
    p.current_trip_ma = 6000u;
    assert(!pi_core_request_tx(&c, &in, &p));
    assert((c.latched_faults & PI_FAULT_PROFILE) != 0u);

    pi_core_init(&c); pi_core_watchdog_reset(&c);
    assert(c.state == PI_STATE_FAULT_LATCHED);
    assert((c.latched_faults & PI_FAULT_WATCHDOG) != 0u);

    pi_core_init(&c); in = safe_inputs(); p = valid_profile();
    assert(pi_core_begin_self_test(&c));
    assert(pi_core_self_test_passed(&c, &in));
    assert(pi_core_request_tx(&c, &in, &p));
    assert(pi_core_tx_started(&c));
    pi_core_watchdog_reset(&c);
    assert(c.state == PI_STATE_FAULT_FLYBACK);
    assert((c.latched_faults & PI_FAULT_WATCHDOG) != 0u);
    assert(!c.tx_arm_request && !c.high_gain_enable_request);
    in.flyback_complete = false;
    assert(!pi_core_flyback_finished(&c, &in));
    in.flyback_complete = true;
    assert(pi_core_flyback_finished(&c, &in));
    assert(c.state == PI_STATE_FAULT_LATCHED);

    pi_core_init(&c); in = safe_inputs(); p = valid_profile();
    assert(pi_core_begin_self_test(&c));
    assert(pi_core_self_test_passed(&c, &in));
    assert(pi_core_request_tx(&c, &in, &p));
    assert(pi_core_tx_started(&c));
    assert(pi_core_tx_stopped(&c, PI_FAULT_NONE));
    assert(pi_core_flyback_finished(&c, &in));
    in.head_identified = false;
    assert(!pi_core_recovery_finished(&c, &in));
    assert(c.state == PI_STATE_FAULT_LATCHED);
    assert((c.latched_faults & PI_FAULT_HEAD) != 0u);

    pi_core_init(&c); in = safe_inputs(); p = valid_profile();
    assert(pi_core_begin_self_test(&c));
    assert(pi_core_self_test_passed(&c, &in));
    assert(pi_core_request_tx(&c, &in, &p));
    assert(pi_core_tx_started(&c));
    assert(pi_core_tx_stopped(&c, PI_FAULT_NONE));
    assert(pi_core_flyback_finished(&c, &in));
    assert(pi_core_recovery_finished(&c, &in));
    prepare_sampling(&in);
    in.temperatures_ok = false;
    assert(!pi_core_samples_finished(&c, &in));
    assert(c.state == PI_STATE_FAULT_LATCHED);
    assert((c.latched_faults & PI_FAULT_TEMPERATURE) != 0u);
    assert(c.completed_pulses == 0u);

    puts("pi_safety_core: all tests passed");
    return 0;
}
