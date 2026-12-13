#include "pi_safety_core.h"
#define PI_MAX_DESIGN_CURRENT_MA 5000u
#define PI_MAX_SAMPLE_WINDOWS 4u

/*
 * Production builds remain fail-closed. Only the host state-machine test
 * explicitly opts in so it can exercise transitions without physical hardware.
 * This macro is not a hardware enable and must never be set in release firmware.
 */
#ifndef PI_SAFETY_TEST_ALLOW_TX_PROFILE
#define PI_SAFETY_TEST_ALLOW_TX_PROFILE 0
#endif
static uint32_t input_faults(const pi_safety_inputs_t *in) {
    uint32_t f=0u;
    if (!in || !in->head_identified || !in->coil_rl_valid) f|=PI_FAULT_HEAD;
    if (!in || !in->battery_and_rails_ok) f|=PI_FAULT_POWER;
    if (!in || !in->temperatures_ok) f|=PI_FAULT_TEMPERATURE;
    if (!in || !in->afe_low_gain_monitor_ready) f|=PI_FAULT_AFE_STATE;
    if (!in || !in->hardware_fault_inactive) f|=PI_FAULT_HW_INTERLOCK;
    return f;
}
static uint32_t tx_entry_faults(const pi_safety_inputs_t *in) {
    uint32_t f=input_faults(in);
    if (!in || !in->afe_high_gain_disabled || in->afe_high_gain_ready)
        f|=PI_FAULT_AFE_STATE;
    return f;
}
static bool profile_safe(const pi_tx_profile_t *p) {
#if PI_SAFETY_TEST_ALLOW_TX_PROFILE
    return p && p->approved && p->max_tx_on_us>0u && p->current_trip_ma>0u &&
        p->current_trip_ma<=PI_MAX_DESIGN_CURRENT_MA && p->sample_window_count>0u &&
        p->sample_window_count<=PI_MAX_SAMPLE_WINDOWS;
#else
    (void)p;
    return false;
#endif
}
void pi_core_init(pi_core_t *c) {
    if (!c) return;
    c->state=PI_STATE_LOCKED; c->latched_faults=0u; c->completed_pulses=0u; c->tx_max_on_us=0u;
    c->tx_arm_request=false; c->tx_force_off_request=false; c->high_gain_enable_request=false;
}
bool pi_core_begin_self_test(pi_core_t *c) {
    if (!c || (c->state!=PI_STATE_LOCKED && c->state!=PI_STATE_READY)) return false;
    c->tx_arm_request=false; c->high_gain_enable_request=false; c->state=PI_STATE_SELF_TEST; return true;
}
bool pi_core_self_test_passed(pi_core_t *c, const pi_safety_inputs_t *in) {
    if (!c || c->state!=PI_STATE_SELF_TEST) return false;
    uint32_t f=tx_entry_faults(in); if (f) { pi_core_latch_fault(c,f); return false; }
    c->state=PI_STATE_READY; return true;
}
bool pi_core_request_tx(pi_core_t *c, const pi_safety_inputs_t *in, const pi_tx_profile_t *p) {
    if (!c || c->state!=PI_STATE_READY) return false;
    uint32_t f=tx_entry_faults(in); if (!profile_safe(p)) f|=PI_FAULT_PROFILE;
    if (f) { pi_core_latch_fault(c,f); return false; }
    c->tx_arm_request=true; c->tx_force_off_request=false; c->tx_max_on_us=p->max_tx_on_us;
    c->high_gain_enable_request=false; c->state=PI_STATE_TX_ARMED; return true;
}
bool pi_core_tx_started(pi_core_t *c) {
    if (!c || c->state!=PI_STATE_TX_ARMED) return false;
    c->tx_arm_request=false; c->tx_force_off_request=false; c->state=PI_STATE_TX_ACTIVE; return true;
}
bool pi_core_tx_stopped(pi_core_t *c, uint32_t hw_faults) {
    if (!c || c->state!=PI_STATE_TX_ACTIVE) return false;
    c->tx_arm_request=false; c->high_gain_enable_request=false; c->tx_max_on_us=0u;
    if (hw_faults!=PI_FAULT_NONE) {
        c->latched_faults|=hw_faults;
        c->tx_force_off_request=true;
        c->state=PI_STATE_FAULT_FLYBACK;
    } else {
        c->tx_force_off_request=false;
        c->state=PI_STATE_FLYBACK;
    }
    return true;
}
bool pi_core_flyback_finished(pi_core_t *c, const pi_safety_inputs_t *in) {
    if (!c || !in || !in->flyback_complete) return false;
    if (c->state==PI_STATE_FAULT_FLYBACK) { c->state=PI_STATE_FAULT_LATCHED; return true; }
    if (c->state!=PI_STATE_FLYBACK) return false;
    c->state=PI_STATE_RX_RECOVERY; return true;
}
bool pi_core_recovery_finished(pi_core_t *c, const pi_safety_inputs_t *in) {
    if (!c || c->state!=PI_STATE_RX_RECOVERY || !in || !in->afe_recovery_complete) return false;
    uint32_t f=input_faults(in);
    if (!in->afe_high_gain_disabled || in->afe_high_gain_ready) f|=PI_FAULT_AFE_STATE;
    if (f != 0u) { pi_core_latch_fault(c,f); return false; }
    c->high_gain_enable_request=true; c->state=PI_STATE_SAMPLING; return true;
}
bool pi_core_sampling_ready(pi_core_t *c, const pi_safety_inputs_t *in) {
    if (!c || c->state!=PI_STATE_SAMPLING || !c->high_gain_enable_request || !in) return false;
    uint32_t f=input_faults(in);
    if (f != 0u) { pi_core_latch_fault(c,f); return false; }
    /* High-gain settling is a wait condition, not a fault by itself. */
    if (in->afe_high_gain_disabled && in->afe_high_gain_ready) {
        pi_core_latch_fault(c,PI_FAULT_AFE_STATE);
        return false;
    }
    return !in->afe_high_gain_disabled && in->afe_high_gain_ready;
}
bool pi_core_samples_finished(pi_core_t *c, const pi_safety_inputs_t *in) {
    if (!c || c->state!=PI_STATE_SAMPLING || !in || !in->adc_dma_complete) return false;
    if (!pi_core_sampling_ready(c,in)) return false;
    c->high_gain_enable_request=false; c->state=PI_STATE_READY; c->completed_pulses++; return true;
}

bool pi_core_check_timeout(pi_core_t *c, uint32_t elapsed_us,
                           const pi_safety_timeouts_t *t,
                           const pi_safety_inputs_t *in) {
    if (!c) return false;
    if (!t || t->tx_active_max_us == 0u || t->flyback_max_us == 0u ||
        t->rx_recovery_max_us == 0u || t->high_gain_settle_max_us == 0u ||
        t->adc_dma_max_us == 0u) {
        pi_core_latch_fault(c, PI_FAULT_PROFILE);
        return true;
    }

    uint32_t limit = 0u;
    uint32_t fault = PI_FAULT_NONE;
    switch (c->state) {
    case PI_STATE_TX_ACTIVE:
        if (c->tx_max_on_us == 0u) {
            pi_core_latch_fault(c, PI_FAULT_PROFILE);
            return true;
        }
        limit = (c->tx_max_on_us < t->tx_active_max_us)
            ? c->tx_max_on_us : t->tx_active_max_us;
        fault = PI_FAULT_TX_TIMEOUT;
        break;
    case PI_STATE_FLYBACK:
        limit = t->flyback_max_us;
        fault = PI_FAULT_RECOVERY_TIMEOUT;
        break;
    case PI_STATE_RX_RECOVERY:
        limit = t->rx_recovery_max_us;
        fault = PI_FAULT_RECOVERY_TIMEOUT;
        break;
    case PI_STATE_SAMPLING:
        if (!in) {
            pi_core_latch_fault(c, PI_FAULT_AFE_STATE);
            return true;
        }
        if (in->afe_high_gain_disabled || !in->afe_high_gain_ready) {
            limit = t->high_gain_settle_max_us;
            fault = PI_FAULT_RECOVERY_TIMEOUT;
        } else if (!in->adc_dma_complete) {
            limit = t->adc_dma_max_us;
            fault = PI_FAULT_ADC_DMA;
        } else {
            return false;
        }
        break;
    default:
        return false;
    }

    if (elapsed_us < limit) return false;
    pi_core_latch_fault(c, fault);
    return true;
}

void pi_core_latch_fault(pi_core_t *c, uint32_t mask) {
    if (!c || mask==PI_FAULT_NONE) return;
    c->latched_faults|=mask; c->tx_arm_request=false; c->tx_force_off_request=true; c->high_gain_enable_request=false;
    c->state=(c->state==PI_STATE_TX_ACTIVE)?PI_STATE_FAULT_FLYBACK:PI_STATE_FAULT_LATCHED;
}
bool pi_core_clear_fault(pi_core_t *c, const pi_safety_inputs_t *in, bool ack, bool hw_rearmed) {
    if (!c || c->state!=PI_STATE_FAULT_LATCHED || !in || !ack || !hw_rearmed ||
        tx_entry_faults(in)!=0u || !in->flyback_complete) return false;
    c->latched_faults=0u; c->tx_force_off_request=false; c->tx_max_on_us=0u; c->state=PI_STATE_SELF_TEST; return true;
}
void pi_core_watchdog_reset(pi_core_t *c) {
    if (!c) return;
    c->latched_faults|=PI_FAULT_WATCHDOG;
    c->tx_arm_request=false;
    c->tx_force_off_request=true;
    c->tx_max_on_us=0u;
    c->high_gain_enable_request=false;
    c->state=(c->state==PI_STATE_TX_ACTIVE)?PI_STATE_FAULT_FLYBACK:PI_STATE_FAULT_LATCHED;
}
