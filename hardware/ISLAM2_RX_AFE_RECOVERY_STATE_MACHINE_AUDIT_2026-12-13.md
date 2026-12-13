# ISLAM 2 — RX AFE recovery and high-gain sequencing audit

Date: 2026-12-13  
Branch: `engineering/islam2-tx-spice-ci-validation`  
Status: portable firmware state-machine correction passed host CI. This is not an analog AFE design qualification or a hardware measurement.

## Defect found

The portable STM32G474 PI safety state machine originally included `afe_high_gain_disabled` in its global input-fault predicate. The RX recovery transition then requested high-gain enable and moved to `PI_STATE_SAMPLING`, but the sample-completion path called the same global predicate and therefore still required high gain to remain disabled.

This made the intended sampling state contradictory: the state machine requested high-gain operation but rejected the corresponding enabled state as an AFE fault.

## Correction implemented

The input contract now separates:
- `afe_high_gain_disabled`: feedback that the high-gain path is confirmed disabled.
- `afe_high_gain_ready`: feedback that the high-gain path is enabled and settled for acquisition.

The state sequence is now:

1. **SELF_TEST / READY / TX_ARMED:** high gain must be disabled and must not report ready.
2. **TX_ACTIVE / FLYBACK:** high-gain enable request remains false.
3. **RX_RECOVERY:** require flyback completion, AFE recovery completion, healthy low-gain monitor, and high gain still disabled.
4. **SAMPLING request:** set `high_gain_enable_request=true`.
5. **Sampling readiness poll:** `pi_core_sampling_ready()` waits until `afe_high_gain_disabled=false` and `afe_high_gain_ready=true`. A normal settling wait is not treated as a fault. General safety faults still latch; the impossible combination “disabled and ready” latches an AFE fault.
6. **ADC completion:** `pi_core_samples_finished()` accepts completion only if sampling readiness is still true and ADC DMA is complete. It then drops the high-gain enable request and returns to READY.
7. **Next TX:** remains blocked until external feedback confirms high gain has returned to disabled.

## Verification

- Tested PR head commit: `0c52b3743c88e43a072c0e557e0ad774e78ff50c`
- GitHub Actions: [run 49112681292](https://github.com/Khaledserdani/IslamDetector/actions/runs/49112681292)
- Workflow: `ISLAM STM32 portable safety core`
- Job: `host-safety-core` — success.
- Strict compile flags: `-std=c99 -Wall -Wextra -Werror -pedantic`.
- State-machine test: `pi_safety_core: all tests passed`.
- Production-default test: `production TX lock: passed`.
- An earlier run on the first revision failed at the new readiness assertion; the failure exposed that a normal high-gain settling wait was incorrectly latching a fault. The readiness poll was corrected to wait without latching unless a real safety fault or contradictory feedback is present. The subsequent run passed.

## What this does not prove

- No analog recovery time, AFE saturation recovery, amplifier overload recovery, switch charge injection, clamp residue, or ADC settling has been measured.
- `afe_recovery_complete` and `afe_high_gain_ready` are abstract feedback inputs; no GPIO/ADC comparator/DAC/analog-switch hardware driver currently supplies them in this portable state-machine file.
- No HRTIM/COMP hardware configuration or gate output was implemented by this change.
- No ADC trigger timing, sample-window placement, DMA buffer integrity, or signal-to-noise performance was validated on hardware.
- This is host CI only; it is not a physical STM32 target build or bench test.

## Next engineering closure

1. Define a real AFE topology and identify the low-gain monitor and high-gain channel components; no parts are selected yet.
2. Model TX-to-RX recovery through the clamp, coil, analog switch, protection network, amplifier overload recovery, and ADC input network.
3. Derive measurable recovery-ready criteria from amplifier output/common-mode settling and residual baseline/noise, not a guessed fixed delay.
4. Connect actual hardware status signals to the state-machine inputs and add timeout handling for flyback, recovery, high-gain settling, and ADC DMA.
5. Add timer-triggered ADC1/ADC2 simultaneous acquisition and a separate ADC3 TX-monitor schedule; confirm pin and DMA ownership.
6. Keep TX profile locked in production until hardware fault routing, independent maximum-on-time cutoff, and fault-injection tests are complete.

## Project boundary

Inventory remains empty. No component, pinout, schematic, PCB, BOM, or purchase is approved. PR #45 remains draft and unmerged.


## Final readiness-poll refinement — CI run 49112796528

A further invariant was added: `pi_core_sampling_ready()` returns false unless the core is in `PI_STATE_SAMPLING` **and** its own `high_gain_enable_request` is active. The host test now explicitly asserts that the normal settling wait leaves the state in SAMPLING with no latched fault, and that the enable request is dropped after successful acquisition.

- Final firmware/test commit: `0c237a85fbdd2f29e8758e362aa45e24df68104b`
- GitHub Actions: [run 49112796528](https://github.com/Khaledserdani/IslamDetector/actions/runs/49112796528), run 54.
- `host-safety-core`: success.
- Strict C99 compile with `-Wall -Wextra -Werror -pedantic`: success.
- State-machine and production TX-lock tests: success.

The report's original run 49112681292 validates the first corrected implementation; run 49112796528 validates the additional request-state invariant and the stronger wait-state assertions.
