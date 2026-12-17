#include "pi_safety_core.h"

#include <assert.h>
#include <stdio.h>

static pi_safety_inputs_t safe_inputs(void)
{
    pi_safety_inputs_t inputs = {
        true, true, true, true,
        true, true, false,
        true, true, true, true
    };
    return inputs;
}

int main(void)
{
    pi_core_t core;
    pi_safety_inputs_t inputs = safe_inputs();
    pi_tx_profile_t approved_profile = { true, 50u, 5000u, 4u };

    pi_core_init(&core);
    assert(pi_core_begin_self_test(&core));
    assert(pi_core_self_test_passed(&core, &inputs));

    /* Even an approved-looking profile cannot unlock a production build. */
    assert(!pi_core_request_tx(&core, &inputs, &approved_profile));
    assert(core.state == PI_STATE_FAULT_LATCHED);
    assert((core.latched_faults & PI_FAULT_PROFILE) != 0u);
    assert(!core.tx_arm_request);
    assert(!core.high_gain_enable_request);

    puts("production TX lock: passed");
    return 0;
}
