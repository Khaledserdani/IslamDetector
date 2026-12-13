#ifndef ISLAM_PI_SAFETY_CORE_H
#define ISLAM_PI_SAFETY_CORE_H
#include <stdbool.h>
#include <stdint.h>
typedef enum { PI_STATE_LOCKED=0, PI_STATE_SELF_TEST, PI_STATE_READY, PI_STATE_TX_ARMED, PI_STATE_TX_ACTIVE, PI_STATE_FLYBACK, PI_STATE_RX_RECOVERY, PI_STATE_SAMPLING, PI_STATE_FAULT_FLYBACK, PI_STATE_FAULT_LATCHED } pi_state_t;
typedef enum { PI_FAULT_NONE=0, PI_FAULT_HEAD=1u<<0, PI_FAULT_POWER=1u<<1, PI_FAULT_TEMPERATURE=1u<<2, PI_FAULT_AFE_STATE=1u<<3, PI_FAULT_HW_OVERCURRENT=1u<<4, PI_FAULT_HW_OVERVOLTAGE=1u<<5, PI_FAULT_ADC_DMA=1u<<6, PI_FAULT_RECOVERY_TIMEOUT=1u<<7, PI_FAULT_PROFILE=1u<<8, PI_FAULT_WATCHDOG=1u<<9, PI_FAULT_HW_INTERLOCK=1u<<10, PI_FAULT_TX_TIMEOUT=1u<<11 } pi_fault_t;
typedef struct {
    bool head_identified, coil_rl_valid, battery_and_rails_ok, temperatures_ok;
    bool afe_low_gain_monitor_ready, afe_high_gain_disabled, afe_high_gain_ready;
    bool hardware_fault_inactive, flyback_complete, afe_recovery_complete, adc_dma_complete;
} pi_safety_inputs_t;
typedef struct { bool approved; uint32_t max_tx_on_us; uint32_t current_trip_ma; uint8_t sample_window_count; } pi_tx_profile_t;
typedef struct {
    uint32_t tx_active_max_us;
    uint32_t flyback_max_us;
    uint32_t rx_recovery_max_us;
    uint32_t high_gain_settle_max_us;
    uint32_t adc_dma_max_us;
} pi_safety_timeouts_t;
typedef struct {
    pi_state_t state;
    uint32_t latched_faults, completed_pulses, tx_max_on_us;
    bool tx_arm_request, tx_force_off_request, high_gain_enable_request;
} pi_core_t;
void pi_core_init(pi_core_t *core);
bool pi_core_begin_self_test(pi_core_t *core);
bool pi_core_self_test_passed(pi_core_t *core, const pi_safety_inputs_t *in);
bool pi_core_request_tx(pi_core_t *core, const pi_safety_inputs_t *in, const pi_tx_profile_t *profile);
bool pi_core_tx_started(pi_core_t *core);
bool pi_core_tx_stopped(pi_core_t *core, uint32_t hardware_fault_mask);
bool pi_core_flyback_finished(pi_core_t *core, const pi_safety_inputs_t *in);
bool pi_core_recovery_finished(pi_core_t *core, const pi_safety_inputs_t *in);
bool pi_core_sampling_ready(pi_core_t *core, const pi_safety_inputs_t *in);
bool pi_core_samples_finished(pi_core_t *core, const pi_safety_inputs_t *in);
/* Call from the periodic safety task with elapsed time in the current state.
 * Use wrap-safe unsigned tick subtraction in the caller. A TX timeout raises
 * tx_force_off_request; an independent hardware one-shot must also gate TX. */
bool pi_core_check_timeout(pi_core_t *core, uint32_t state_elapsed_us,
                           const pi_safety_timeouts_t *timeouts,
                           const pi_safety_inputs_t *in);
void pi_core_latch_fault(pi_core_t *core, uint32_t fault_mask);
bool pi_core_clear_fault(pi_core_t *core, const pi_safety_inputs_t *in, bool operator_acknowledged, bool hardware_fault_rearmed);
void pi_core_watchdog_reset(pi_core_t *core);
#endif
