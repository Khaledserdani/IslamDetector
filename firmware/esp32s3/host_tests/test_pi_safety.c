#include "../main/islam2_pi_safety.h"
#include <assert.h>
#include <stdio.h>
static islam2_pi_interlocks_t safe_inputs(void)
{
    islam2_pi_interlocks_t i = {true, true, true, true, true, true};
    return i;
}
static void test_zero_limit_fails_closed(void)
{
    islam2_pi_fsm_t f; islam2_pi_interlocks_t i = safe_inputs();
    islam2_pi_fsm_init(&f, 0U);
    assert(!islam2_pi_fsm_arm(&f, &i));
    assert(f.state == ISLAM2_PI_SAFE_IDLE && !f.tx_enable && !f.rx_connect);
}
static void test_nonzero_coil_current_blocks_arm(void)
{
    islam2_pi_fsm_t f; islam2_pi_interlocks_t i = safe_inputs();
    islam2_pi_fsm_init(&f, 100U);
    i.current_zero = false;
    assert(!islam2_pi_fsm_arm(&f, &i));
    assert(f.state == ISLAM2_PI_FAULT_LATCHED);
    assert(f.fault == ISLAM2_PI_FAULT_INTERLOCK);
    assert(!f.tx_enable && !f.rx_connect);
}
static void test_bad_sequence_latches_fault(void)
{
    islam2_pi_fsm_t f;
    islam2_pi_fsm_init(&f, 100U);
    assert(!islam2_pi_fsm_turnoff(&f));
    assert(f.state == ISLAM2_PI_FAULT_LATCHED);
    assert(f.fault == ISLAM2_PI_FAULT_BAD_SEQUENCE);
    assert(!f.tx_enable && !f.rx_connect);
}
static void test_full_cycle(void)
{
    islam2_pi_fsm_t f; islam2_pi_interlocks_t i = safe_inputs();
    islam2_pi_fsm_init(&f, 150U); /* Test-only limit, not a device setting. */
    assert(islam2_pi_fsm_arm(&f, &i));
    assert(islam2_pi_fsm_start_tx(&f, 100U, &i));
    assert(f.tx_enable && !f.rx_connect);
    assert(islam2_pi_fsm_turnoff(&f));
    assert(!f.tx_enable && f.clamp_enable && !f.rx_connect);
    assert(islam2_pi_fsm_begin_recovery(&f) && f.clamp_enable);
    assert(islam2_pi_fsm_begin_rx(&f, &i));
    assert(!f.clamp_enable && f.rx_connect && !f.tx_enable);
    assert(islam2_pi_fsm_finish_rx(&f) && !f.rx_connect);
    assert(islam2_pi_fsm_finish_cycle(&f));
    assert(f.state == ISLAM2_PI_SAFE_IDLE);
}
static void test_over_limit_latches_fault(void)
{
    islam2_pi_fsm_t f; islam2_pi_interlocks_t i = safe_inputs();
    islam2_pi_fsm_init(&f, 100U);
    assert(islam2_pi_fsm_arm(&f, &i));
    assert(!islam2_pi_fsm_start_tx(&f, 101U, &i));
    assert(f.state == ISLAM2_PI_FAULT_LATCHED);
    assert(f.fault == ISLAM2_PI_FAULT_PULSE_LIMIT);
    assert(!f.tx_enable && !f.rx_connect);
    assert(!islam2_pi_fsm_arm(&f, &i));
    assert(islam2_pi_fsm_reset_fault(&f, &i));
}
static void test_fault_during_tx_keeps_clamp(void)
{
    islam2_pi_fsm_t f; islam2_pi_interlocks_t i = safe_inputs();
    islam2_pi_fsm_init(&f, 100U);
    assert(islam2_pi_fsm_arm(&f, &i));
    assert(islam2_pi_fsm_start_tx(&f, 80U, &i));
    islam2_pi_fsm_latch_fault(&f, ISLAM2_PI_FAULT_HARDWARE);
    assert(f.state == ISLAM2_PI_FAULT_LATCHED);
    assert(!f.tx_enable && !f.rx_connect && f.clamp_enable);
    i.current_zero = false;
    assert(!islam2_pi_fsm_reset_fault(&f, &i));
    i.current_zero = true;
    assert(islam2_pi_fsm_reset_fault(&f, &i));
}
static void test_bad_rx_interlock(void)
{
    islam2_pi_fsm_t f; islam2_pi_interlocks_t i = safe_inputs();
    islam2_pi_fsm_init(&f, 100U);
    assert(islam2_pi_fsm_arm(&f, &i));
    assert(islam2_pi_fsm_start_tx(&f, 80U, &i));
    assert(islam2_pi_fsm_turnoff(&f));
    assert(islam2_pi_fsm_begin_recovery(&f));
    i.rx_input_safe = false;
    assert(!islam2_pi_fsm_begin_rx(&f, &i));
    assert(f.state == ISLAM2_PI_FAULT_LATCHED);
    assert(!f.tx_enable && !f.rx_connect && f.clamp_enable);
}

static void test_interlock_loss_before_tx_latches_fault(void)
{
    islam2_pi_fsm_t f; islam2_pi_interlocks_t i = safe_inputs();
    islam2_pi_fsm_init(&f, 100U);
    assert(islam2_pi_fsm_arm(&f, &i));
    i.supply_ok = false;
    assert(!islam2_pi_fsm_start_tx(&f, 80U, &i));
    assert(f.state == ISLAM2_PI_FAULT_LATCHED);
    assert(f.fault == ISLAM2_PI_FAULT_INTERLOCK);
    assert(!f.tx_enable && !f.rx_connect && !f.clamp_enable);
}
static void test_fault_while_clamping_keeps_clamp_requested(void)
{
    islam2_pi_fsm_t f; islam2_pi_interlocks_t i = safe_inputs();
    islam2_pi_fsm_init(&f, 100U);
    assert(islam2_pi_fsm_arm(&f, &i));
    assert(islam2_pi_fsm_start_tx(&f, 80U, &i));
    assert(islam2_pi_fsm_turnoff(&f));
    islam2_pi_fsm_latch_fault(&f, ISLAM2_PI_FAULT_HARDWARE);
    assert(f.state == ISLAM2_PI_FAULT_LATCHED);
    assert(!f.tx_enable && !f.rx_connect && f.clamp_enable);
}
static void test_fault_while_recovering_keeps_clamp_requested(void)
{
    islam2_pi_fsm_t f; islam2_pi_interlocks_t i = safe_inputs();
    islam2_pi_fsm_init(&f, 100U);
    assert(islam2_pi_fsm_arm(&f, &i));
    assert(islam2_pi_fsm_start_tx(&f, 80U, &i));
    assert(islam2_pi_fsm_turnoff(&f));
    assert(islam2_pi_fsm_begin_recovery(&f));
    islam2_pi_fsm_latch_fault(&f, ISLAM2_PI_FAULT_HARDWARE);
    assert(f.state == ISLAM2_PI_FAULT_LATCHED);
    assert(!f.tx_enable && !f.rx_connect && f.clamp_enable);
}


static void test_rx_requires_zero_current_and_valid_sensor(void)
{
    islam2_pi_fsm_t f; islam2_pi_interlocks_t i = safe_inputs();
    islam2_pi_fsm_init(&f, 100U);
    assert(islam2_pi_fsm_arm(&f, &i));
    assert(islam2_pi_fsm_start_tx(&f, 80U, &i));
    assert(islam2_pi_fsm_turnoff(&f));
    assert(islam2_pi_fsm_begin_recovery(&f));

    i.current_zero = false;
    assert(!islam2_pi_fsm_begin_rx(&f, &i));
    assert(f.state == ISLAM2_PI_FAULT_LATCHED);
    assert(!f.tx_enable && !f.rx_connect && f.clamp_enable);

    i = safe_inputs();
    islam2_pi_fsm_init(&f, 100U);
    assert(islam2_pi_fsm_arm(&f, &i));
    assert(islam2_pi_fsm_start_tx(&f, 80U, &i));
    assert(islam2_pi_fsm_turnoff(&f));
    assert(islam2_pi_fsm_begin_recovery(&f));
    i.current_sensor_ok = false;
    assert(!islam2_pi_fsm_begin_rx(&f, &i));
    assert(f.state == ISLAM2_PI_FAULT_LATCHED);
    assert(!f.tx_enable && !f.rx_connect && f.clamp_enable);
}

int main(void)
{
    test_zero_limit_fails_closed();
    test_nonzero_coil_current_blocks_arm();
    test_bad_sequence_latches_fault();
    test_full_cycle();
    test_over_limit_latches_fault();
    test_fault_during_tx_keeps_clamp();
    test_bad_rx_interlock();
    test_rx_requires_zero_current_and_valid_sensor();
    test_interlock_loss_before_tx_latches_fault();
    test_fault_while_clamping_keeps_clamp_requested();
    test_fault_while_recovering_keeps_clamp_requested();
    puts("ISLAM2 PI safety FSM host tests: PASS");
    return 0;
}
