#include "islam2_pi_safety.h"
#include <stddef.h>
static bool interlocks_allow_arm(const islam2_pi_interlocks_t *i)
{
    return i != NULL && i->supply_ok && i->temperature_ok &&
           i->current_sensor_ok && i->hardware_kill_clear && i->current_zero;
}
static void outputs_safe(islam2_pi_fsm_t *fsm)
{
    fsm->tx_enable = false;
    fsm->rx_connect = false;
}
void islam2_pi_fsm_init(islam2_pi_fsm_t *fsm, uint32_t max_pulse_us)
{
    if (fsm == NULL) return;
    fsm->state = ISLAM2_PI_SAFE_IDLE;
    fsm->fault = ISLAM2_PI_FAULT_NONE;
    fsm->max_pulse_us = max_pulse_us;
    fsm->active_pulse_us = 0U;
    fsm->tx_enable = false;
    fsm->clamp_enable = false;
    fsm->rx_connect = false;
}
bool islam2_pi_fsm_arm(islam2_pi_fsm_t *fsm, const islam2_pi_interlocks_t *interlocks)
{
    if (fsm == NULL || fsm->state != ISLAM2_PI_SAFE_IDLE ||
        fsm->fault != ISLAM2_PI_FAULT_NONE) return false;
    if (!interlocks_allow_arm(interlocks) || fsm->max_pulse_us == 0U) {
        if (!interlocks_allow_arm(interlocks))
            islam2_pi_fsm_latch_fault(fsm, ISLAM2_PI_FAULT_INTERLOCK);
        return false;
    }
    fsm->state = ISLAM2_PI_ARMED;
    return true;
}
bool islam2_pi_fsm_start_tx(islam2_pi_fsm_t *fsm, uint32_t pulse_us,
                            const islam2_pi_interlocks_t *interlocks)
{
    if (fsm == NULL || fsm->state != ISLAM2_PI_ARMED) return false;
    if (!interlocks_allow_arm(interlocks)) {
        islam2_pi_fsm_latch_fault(fsm, ISLAM2_PI_FAULT_INTERLOCK);
        return false;
    }
    if (pulse_us == 0U || fsm->max_pulse_us == 0U || pulse_us > fsm->max_pulse_us) {
        islam2_pi_fsm_latch_fault(fsm, ISLAM2_PI_FAULT_PULSE_LIMIT);
        return false;
    }
    fsm->active_pulse_us = pulse_us;
    fsm->clamp_enable = false;
    fsm->rx_connect = false;
    fsm->tx_enable = true;
    fsm->state = ISLAM2_PI_TX_ACTIVE;
    return true;
}
bool islam2_pi_fsm_turnoff(islam2_pi_fsm_t *fsm)
{
    if (fsm == NULL) return false;
    if (fsm->state != ISLAM2_PI_TX_ACTIVE) {
        islam2_pi_fsm_latch_fault(fsm, ISLAM2_PI_FAULT_BAD_SEQUENCE);
        return false;
    }
    fsm->tx_enable = false;
    fsm->rx_connect = false;
    fsm->clamp_enable = true;
    fsm->state = ISLAM2_PI_CLAMPING;
    return true;
}
bool islam2_pi_fsm_begin_recovery(islam2_pi_fsm_t *fsm)
{
    if (fsm == NULL) return false;
    if (fsm->state != ISLAM2_PI_CLAMPING) {
        islam2_pi_fsm_latch_fault(fsm, ISLAM2_PI_FAULT_BAD_SEQUENCE);
        return false;
    }
    fsm->state = ISLAM2_PI_RECOVERY;
    return true;
}
bool islam2_pi_fsm_begin_rx(islam2_pi_fsm_t *fsm, const islam2_pi_interlocks_t *interlocks)
{
    if (fsm == NULL) return false;
    if (fsm->state != ISLAM2_PI_RECOVERY) {
        islam2_pi_fsm_latch_fault(fsm, ISLAM2_PI_FAULT_BAD_SEQUENCE);
        return false;
    }
    /* RX is not enabled until the primary current is confirmed at zero
       and every shared safety interlock is still healthy. */
    if (!interlocks_allow_arm(interlocks) || !interlocks->rx_input_safe) {
        islam2_pi_fsm_latch_fault(fsm, ISLAM2_PI_FAULT_INTERLOCK);
        return false;
    }
    fsm->clamp_enable = false;
    fsm->rx_connect = true;
    fsm->state = ISLAM2_PI_RX_SAMPLING;
    return true;
}
bool islam2_pi_fsm_finish_rx(islam2_pi_fsm_t *fsm)
{
    if (fsm == NULL) return false;
    if (fsm->state != ISLAM2_PI_RX_SAMPLING) {
        islam2_pi_fsm_latch_fault(fsm, ISLAM2_PI_FAULT_BAD_SEQUENCE);
        return false;
    }
    fsm->rx_connect = false;
    fsm->state = ISLAM2_PI_PROCESSING;
    return true;
}
bool islam2_pi_fsm_finish_cycle(islam2_pi_fsm_t *fsm)
{
    if (fsm == NULL) return false;
    if (fsm->state != ISLAM2_PI_PROCESSING) {
        islam2_pi_fsm_latch_fault(fsm, ISLAM2_PI_FAULT_BAD_SEQUENCE);
        return false;
    }
    fsm->active_pulse_us = 0U;
    fsm->state = ISLAM2_PI_SAFE_IDLE;
    return true;
}
void islam2_pi_fsm_latch_fault(islam2_pi_fsm_t *fsm, islam2_pi_fault_t reason)
{
    if (fsm == NULL) return;
    const bool energy_may_remain =
        fsm->state == ISLAM2_PI_TX_ACTIVE || fsm->state == ISLAM2_PI_CLAMPING ||
        fsm->state == ISLAM2_PI_RECOVERY;
    outputs_safe(fsm);
    fsm->clamp_enable = energy_may_remain;
    fsm->fault = reason == ISLAM2_PI_FAULT_NONE ? ISLAM2_PI_FAULT_HARDWARE : reason;
    fsm->state = ISLAM2_PI_FAULT_LATCHED;
}
bool islam2_pi_fsm_reset_fault(islam2_pi_fsm_t *fsm, const islam2_pi_interlocks_t *interlocks)
{
    if (fsm == NULL || fsm->state != ISLAM2_PI_FAULT_LATCHED || interlocks == NULL ||
        !interlocks->supply_ok || !interlocks->temperature_ok ||
        !interlocks->current_sensor_ok || !interlocks->hardware_kill_clear ||
        !interlocks->current_zero) return false;
    fsm->fault = ISLAM2_PI_FAULT_NONE;
    fsm->active_pulse_us = 0U;
    fsm->clamp_enable = false;
    outputs_safe(fsm);
    fsm->state = ISLAM2_PI_SAFE_IDLE;
    return true;
}
