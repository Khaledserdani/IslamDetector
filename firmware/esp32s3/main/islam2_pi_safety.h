#ifndef ISLAM2_PI_SAFETY_H
#define ISLAM2_PI_SAFETY_H
#include <stdbool.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef enum {
    ISLAM2_PI_SAFE_IDLE = 0, ISLAM2_PI_ARMED, ISLAM2_PI_TX_ACTIVE,
    ISLAM2_PI_CLAMPING, ISLAM2_PI_RECOVERY, ISLAM2_PI_RX_SAMPLING,
    ISLAM2_PI_PROCESSING, ISLAM2_PI_FAULT_LATCHED
} islam2_pi_state_t;
typedef enum {
    ISLAM2_PI_FAULT_NONE = 0, ISLAM2_PI_FAULT_INTERLOCK,
    ISLAM2_PI_FAULT_PULSE_LIMIT, ISLAM2_PI_FAULT_BAD_SEQUENCE,
    ISLAM2_PI_FAULT_HARDWARE
} islam2_pi_fault_t;
typedef struct {
    bool supply_ok, temperature_ok, current_sensor_ok, hardware_kill_clear;
    bool current_zero, rx_input_safe;
} islam2_pi_interlocks_t;
typedef struct {
    islam2_pi_state_t state;
    islam2_pi_fault_t fault;
    uint32_t max_pulse_us, active_pulse_us;
    bool tx_enable, clamp_enable, rx_connect;
} islam2_pi_fsm_t;
/* A zero pulse limit is a deliberate fail-closed configuration. */
void islam2_pi_fsm_init(islam2_pi_fsm_t *fsm, uint32_t max_pulse_us);
bool islam2_pi_fsm_arm(islam2_pi_fsm_t *fsm, const islam2_pi_interlocks_t *interlocks);
bool islam2_pi_fsm_start_tx(islam2_pi_fsm_t *fsm, uint32_t pulse_us, const islam2_pi_interlocks_t *interlocks);
bool islam2_pi_fsm_turnoff(islam2_pi_fsm_t *fsm);
bool islam2_pi_fsm_begin_recovery(islam2_pi_fsm_t *fsm);
bool islam2_pi_fsm_begin_rx(islam2_pi_fsm_t *fsm, const islam2_pi_interlocks_t *interlocks);
bool islam2_pi_fsm_finish_rx(islam2_pi_fsm_t *fsm);
bool islam2_pi_fsm_finish_cycle(islam2_pi_fsm_t *fsm);
void islam2_pi_fsm_latch_fault(islam2_pi_fsm_t *fsm, islam2_pi_fault_t reason);
bool islam2_pi_fsm_reset_fault(islam2_pi_fsm_t *fsm, const islam2_pi_interlocks_t *interlocks);
#ifdef __cplusplus
}
#endif
#endif
