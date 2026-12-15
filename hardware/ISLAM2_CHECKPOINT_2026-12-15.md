# ISLAM 2 — Engineering checkpoint 2026-12-15

## Repository state
- Repository: `Khaledserdani/IslamDetector`
- Default branch: `main`
- Active hardware study branch: `engineering/islam2-tx-spice-ci-validation`
- PR #45: open, Draft, unmerged. It contains a 145-commit engineering branch and is not approved for merge.
- Latest recorded commit for this checkpoint: `ac10ed6fef172407e91ec7cada2af64f65190b9c`.
- CI run #49626787631 completed successfully for the analytical simulation workflow, including the newly added direct COMP1/larger-shunt screen. A duplicate workflow run was still in progress at checkpoint time.
- The run validates source consistency, the 45-case TX sweep, model harnesses and calculation tests. It does not qualify hardware.

## Android / agent integration
- Unified single-APK architecture remains in `main`: detector app + ISLAM LAB + ISLAM FREE AGENT.
- PR #47 (task-result persistence and outside-workspace symlink regression tests) passed its Android module tests, APK workflow, Python tests and artifact verification. It remains a Draft PR and has not been merged.
- PR #48 extends the executor to reject internal, external and dangling symbolic links. Its first CI attempt failed because Robolectric did not detect the dangling link through `Os.lstat`. The implementation was changed to use `Os.readlink` and re-check the target before write and after write. New CI is in progress; do not declare this correction passed until it completes.
- The task writer remains limited to TXT files in the app workspace; no shell or unrestricted file paths are introduced.

## TX — 1 mm Mono PI candidate
- Analytical candidate: 13 turns, 1.00 mm conductor, 1.30 mm winding pitch, L≈171.42 µH and R≈0.3817 Ω at 20°C. These are calculated candidates, not measured coil values.
- The 45-case open-loop clamp sweep still shows unacceptable cases:
  - Peak current range ≈3.862–5.567 A; all 15 cases at 90 µs exceed 5 A.
  - Peak switch VDS reaches ≈200.843 V, just beyond the 200 V engineering screen in one case.
  - Generic TVS energy/power and stage-voltage outputs are stress indicators only, not thermal or repetitive-life qualification.
- No fixed TX pulse width is approved. A fixed 100 µs pulse exceeds 6.2 A in the first-order RL model.
- Production TX remains fail-closed / locked by default.

## New direct COMP1 + larger-shunt screen
A new calculation pipeline was added:
- `simulation/current_limit/compare_comp1_large_shunt.py`
- `simulation/current_limit/test_comp1_large_shunt.py`
- `hardware/ISLAM2_COMP1_HIGH_SHUNT_SCREEN_2026-12-15_AR.md`

It compares 47/68/82/100 mΩ shunts with nominal thresholds of 4.3/4.4/4.5/4.6 A. The COMP1 reference path has been checked against official ST documents:
- RM0440 Rev 9 Table 200 maps COMP1_INM selection 100 to DAC3_CH1.
- DAC3 is an internal 15MSPS DAC; DS12288 Rev 6 Table 77 gives TUE ±5 LSB (CL≤50pF, no RL), or 4.028320mV at assumed VREF+=3.3V.
- DS12288 Rev 6 Table 79 gives COMP offset −9mV..+3mV; conservative magnitude 9mV. Combined threshold budget is ±13.028320mV.
- DS12288 Rev 6 Table 76 gives DAC3 settling to 1LSB max 87ns with VDDA>2.7V and one comparator load, wake-up max 3.5µs under CL≤10pF, and dynamic code spike up to 4 LSB on decreasing code. Table 79 gives COMP startup max 5µs.
- These DAC/COMP waits are pre-arm requirements. The threshold code must not change while TX is armed or active.
Assumptions are explicitly provisional:
- 13.2 V maximum supply (+10%).
- Coil L minimum = 154.278 µH (−10% from 171.42 µH).
- Coil R minimum = 0.34353 Ω (−10% from 0.3817 Ω).
- Shunt tolerance ±1% placeholder.
- Existing conservative threshold budget = ±13.03 mV (DAC TUE + COMP offset magnitude); actual DAC code/temperature behavior is not measured.
- Current screen limit = 5 A.

At a 4.5 A nominal setpoint:
| Shunt | Upper trip-current estimate | Modelled maximum threshold-crossing-to-gate-off delay budget before the RL model reaches 5 A | Shunt drop at 5 A | Instantaneous shunt power at 5 A |
|---:|---:|---:|---:|---:|
| 47 mΩ | 4.825 A | 2.386 µs | 0.237 V | 1.187 W |
| 68 mΩ | 4.739 A | 3.595 µs | 0.343 V | 1.717 W |
| 82 mΩ | 4.706 A | 4.073 µs | 0.414 V | 2.071 W |
| 100 mΩ | 4.677 A | 4.505 µs | 0.505 V | 2.525 W |

Interpretation:
- The larger shunt improves the current-equivalent error associated with the same voltage-domain DAC+COMP error.
- It also increases the voltage drop and pulse dissipation.
- At 68 mΩ / 4.5 A nominal, the first-order RL model allows about 3.596 µs from comparator threshold crossing until MOSFET gate-off before the RL ramp reaches 5 A. This is not the time until coil current becomes zero; post-turn-off flyback/current decay and commutation are not modelled by this screen.
- The 31 ns COMP→HRTIM analog-fault characterization number does not bound pull-up, driver, MOSFET turn-off or commutation delay.
- The CI screen passed 16 threshold scenarios and its self-tests. This validates calculations and harness logic only.

**No shunt value, DAC code, current threshold, comparator route, MOSFET, TVS, clamp or purchase is approved.** The direct COMP1 option is reopened for further comparison, not selected.

## RX — main unresolved physical-model blocker
- Integrated TX-to-RX behavioural ngspice sweep: 144 scenarios, 1,296 diagnostic sample pairs and 6,480 five-window observations.
- Only 12/144 scenarios produced any single sample within half the ideal 12-bit LSB.
- Sustained readiness remained 0/1,296 four-analysis-window groups and 0/1,296 five-window groups including user confirmation.
- Worst sample error remained 9.007 mV even at the 500 µs candidate start in the aggregate sweep; requirement used by the model is approximately 0.403 mV.
- No fixed RX recovery delay is approved. The present AFE/switch/clamp/buffer are behavioural surrogates, not manufacturer macro-models or physical measurements.
- ADC1/ADC2 simultaneous trigger, common data register / DMA, HRTIM timing and the actual AFE recovery path remain unimplemented or untested on STM32 silicon.

## Physical state
- Actual component inventory remains zero.
- No coil/electronics have been purchased or assembled.
- No released KiCad schematic, PCB or final BOM exists.
- No oscilloscope / bench correlation / fault-injection results exist.
- No validated metal classification, calibrated depth or real subsurface reconstruction is claimed.

## Next engineering gates
1. Complete and pass PR #48 symlink regression CI; fold the persistence regression tests into the final agent test set before release.
2. Replace the open-loop TX sweep with a non-ideal current-terminated model including shunt Kelvin path, TCR/ESL, threshold bounds, comparator overdrive response, latch, maximum-on-time cutoff, HRTIM, driver, MOSFET gate and commutation.
3. Compare 68–100 mΩ COMP1 direct sensing with the external INA310A route using a single consistent worst-case error/timing model.
4. Evaluate the shunt's pulse-overload rating and actual 100 Hz thermal behavior from a selected manufacturer's datasheet; no part is selected.
5. Improve RX with a bounded amplifier recovery model and an explicit reset / bias-discharge architecture; require all four analysis windows and the separate fifth confirmation to meet the stability criterion across all accepted scenarios.
6. Implement STM32G474 peripheral-level ADC/HRTIM/DMA drivers and host/target tests while production TX remains locked.
7. Only after those gates pass: release schematic, qualified parts and BOM; then perform current-limited bench validation and field calibration.

**This checkpoint is an engineering progress record. It does not declare TX or RX closed, authorize hardware operation or purchase, unlock production TX, or authorize merging PR #45.**


## Follow-up verification — 2026-12-15 19:36 local

### Unified Android task-executor protection
- PR #47's persistence and outside-workspace symlink tests were migrated into PR #48, together with additional internal-alias and dangling-symlink tests.
- PR #48 branch uses `Files.isSymbolicLink` on Android API 26+ and `Os.lstat` on API 24/25, with a limited dangling-link fallback on the older API path.
- Latest PR #48 head at this checkpoint: `ae09267b84872342de33aa046187cdd4500702be`.
- All three PR-specific workflows passed:
  - Run 49628330094 — ISLAM FREE AGENT GitHub integration checks: success (Android test/verification and Python agent tests).
  - Run 49628330231 — Build and test ISLAM Android modules: success (all app/lab/agent tests, AAR/APK verification).
  - Run 49628330082 — Build ISLAM FREE AGENT APK: success (Android tests, APK assembly, package/version/DEX verification).
- No workflow artifact was uploaded; success confirms an APK was built and verified on CI, not that a downloadable release exists or that the APK has been installed on a physical phone.
- PR #47 was closed as superseded after its test content was carried into PR #48. PR #48 remains Draft/open and unmerged.

### STM32 hardware-trip readiness contract
- PR #49 adds the independent `tx_hardware_trip_path_ready` input to the portable STM32G474 safety core.
- The core now latches `PI_FAULT_HW_INTERLOCK` if the trip path is not ready during self-test or TX request, even when no fault is currently active.
- Host validation passed on run 49628558992 with strict `-std=c99 -Wall -Wextra -Werror -pedantic`; `pi_safety_core: all tests passed` and `production TX lock: passed`.
- PR #49 is Draft/open/unmerged. It defines a software readiness contract only; DAC3, COMP1, HRTIM register-level drivers and hardware feedback are not yet implemented.

### TX timing terminology and current branch validation
- The large-shunt screen's time budget is now named `maximum_trip_to_gate_off_delay_us_before_5a`: it is the maximum allowed time from COMP threshold crossing until the MOSFET gate is off, before the first-order RL ramp reaches 5A.
- The screen explicitly does not model post-gate-off coil-current decay, flyback or commutation. These remain separate engineering tasks.
- A first re-run after the rename failed because the CSV print statement still referenced the previous column name. The reference and regression test were corrected.
- Current PR #45 head: `563f9d8a8523c339d08d96026190020cbd572eeb`.
- Latest scientific simulation workflow run 49629006406 is in progress at the time of this checkpoint. Do not treat the new renamed-column screen as passed until that run completes.
- PR #45 remains Draft/open/unmerged. The current 45-case open-loop TX sweep remains outside acceptance limits; RX sustained-window readiness remains 0/1296.

## Immediate next gates
1. Confirm run 49629006406 passes the renamed COMP1 larger-shunt calculation output and the 45-case TX harness.
2. Confirm the PR #45 RX workflow and Android integration workflow complete; inspect any failures before changing source.
3. Confirm PR #48 and PR #49 remain green after final CI runs; retain Draft state pending review.
4. Continue RX reset/discharge architecture and full current-terminated TX + gate-off/flyback modelling; no hardware selection or purchase until the complete timing and SOA budgets close.


## Final CI reconciliation — 2026-12-15 19:37 local

- Latest code-validation commit for PR #45: `563f9d8a8523c339d08d96026190020cbd572eeb`. A subsequent checkpoint-only documentation commit is `78f34d5c9f16baabf34e278335aa4ba05b72cfac`; no simulation source changed after the tested code commit.
- Scientific simulation run 49629006406 completed successfully on the code commit:
  - 45 ngspice TX clamp sensitivity cases passed harness validation.
  - 16 COMP1/DAC3 larger-shunt screening rows and self-tests passed.
  - Behavioural TX current-cutoff sweep stayed ≤5A under its stated assumptions.
  - This does not qualify the MOSFET/TVS/shunt, analog protection chain or flyback thermal response.
- Corrected screen output at 4.5A nominal:
  - 47mΩ: trip-high 4.825A, gate-off budget 2.387µs, 0.237V drop at5A, 1.187W instantaneous power.
  - 68mΩ: trip-high 4.739A, budget 3.596µs, 0.343V drop, 1.717W.
  - 82mΩ: trip-high 4.706A, budget 4.073µs, 0.414V drop, 2.071W.
  - 100mΩ: trip-high 4.677A, budget 4.505µs, 0.505V drop, 2.525W.
  The gate-off budget is a modelled comparator-crossing-to-MOSFET-gate-off maximum before the RL current ramp reaches5A. It does not model post-turn-off current decay or flyback.
- PR #48 is green on all three workflows (49628330094, 49628330231, 49628330082). The last workflow built and verified the integrated APK but uploaded no artifact. PR #47 is closed as superseded by #48; no merge was performed.
- PR #49 strict STM32 host safety CI passed (49628558992), including the new hardware-trip-path readiness gate and unchanged production TX lock.
- Latest PR #45 RX model run 49629006322 was cancelled during subsequent branch updates. The last fully completed integrated RX model remains run 49309605057 (success as a harness); it reports 0/1296 sustained four-window groups and 0/1296 sustained five-window groups meeting half-LSB readiness. This is still a design failure and remains the largest unresolved technical blocker.
- PR #45 Android integration run 49629006342 was still in progress at this checkpoint. PR #45, #48, and #49 all remain Draft/open/unmerged except PR #47, which is closed as superseded.

**No physical validation, purchase, final schematic/PCB/BOM, TX unlock or detector readiness is claimed.**


## 2026-12-15 — Closure principle and schedule baseline

The project now uses a closure-first execution principle: optimize for a fully assembled, closed, field-tested detector, not an indefinitely experimental prototype. Workstreams may proceed in parallel only where their interfaces and safety assumptions are explicit. No stage is called complete based solely on simulation or CI.

### Planning estimate (not a guarantee)
- RX recovery architecture and TX protection/turn-off closure: 3–6 weeks.
- Final schematic, PCB design review and controlled BOM: 2–3 weeks, partly parallel with the first workstream.
- Parts procurement and physical assembly: 2–6 weeks, dependent on availability and user purchasing/shipping.
- Bring-up, calibration and field validation: 2–4 weeks.
- Overall planning window: approximately 3–5 months from 2026-12-15, assuming timely decisions, parts availability and no major redesign. This is a planning range, not a promised delivery date.

### Closure gates (must all pass)
1. RX: explicit T/R isolation, coil residual decay, clamp discharge and AFE bias reset are separately modelled; four analysis windows plus the fifth confirmation pass across the declared sensitivity matrix. No arbitrary delay-only workaround.
2. TX: comparator threshold path, independent maximum-on-time, gate-driver/MOSFET turn-off, flyback/commutation and component stress have bounded worst-case margins. Production remains locked until evidence supports release.
3. Design: complete reviewed KiCad schematic, ERC/DRC-clean PCB, traceable BOM with real purchasable part numbers, thermal/layout review and documented test points.
4. Build: actual purchased parts and assembled hardware are recorded distinctly from candidate parts; controlled first-power procedure and current-limited bench bring-up.
5. Validation: measured TX/RX waveforms, dual-ADC timing, repeatability, soil/target trials and regression evidence. Simulation results never substitute for these measurements.
6. Delivery: one integrated Android APK version paired with the verified firmware/hardware revision and clear installation/update instructions.

### Current critical path
RX recovery is the largest unresolved design-model blocker. Next engineering action is to split the current lumped RX model into independently observable states: coil differential/residual, T/R switch isolation and charge injection, clamp discharge, AFE input bias reset, and amplifier recovery. Add a controlled reset/discharge path as a candidate architecture and sweep its reset timing/resistance/capacitance without selecting hardware values prematurely. Re-run all 144 scenarios and evaluate the complete four-plus-one window criterion. In parallel, extend TX timing through gate-driver, MOSFET turn-off and flyback/commutation; the existing threshold-to-gate-off budget alone is not a complete TX safety proof.

### Status discipline
As of this checkpoint, physical inventory remains zero; no final schematic, PCB, approved BOM, assembled device or field measurements exist. PR #45, #48 and #49 remain Draft/open/unmerged. The 25% progress figure previously discussed is a rough planning indicator only, not a measured engineering metric; the remaining 75% must not be converted linearly into elapsed time.


## 2026-12-15 — Active RX input reset/discharge experiment

- Added `simulation/rx_recovery/run_rx_active_reset_screen.py` and `test_rx_active_reset_screen.py`.
- Added workflow step **Screen active AFE input reset and discharge against controls** in `.github/workflows/simulation.yml`.
- Added design note `hardware/ISLAM2_RX_ACTIVE_RESET_SCREEN_2026-12-15_AR.md`.
- The model adds a controlled shunt from the isolated AFE input node to the 1.65 V bias node after TX-off, then releases it before RX-enable. It deliberately does not short an amplifier output.
- The screen contains 144 cases: 16 no-reset controls and 128 active-reset variants. RX-switch charge stress stays fixed at multiplier 5 across controls and active reset. Active reset varies 10/100 ohm switch resistance, 0.1/0.5 us release guard, both polarities and 1/5 release-charge stress.
- It evaluates each of nine candidate start delays for all four analysis windows and the fifth confirmation against the existing half-LSB limit (~0.402832 mV).
- First run 49632016880 failed in the new screen's Python tests because of a formatter-name typo and a test fixture; it is not accepted as scientific evidence. These were corrected in commit `d3ad76fee091ba5812b2f13738ba09e76009118a`.
- Validation retry run 49632285102 was queued at checkpoint time; do not report any active-reset performance result until it finishes and its CSV is reviewed.
- The new topology is only a behavioural candidate. No hardware component, reset circuit, fixed delay or AFE architecture is selected. PR #45 remains Draft/open/unmerged, and production TX remains locked.

### Retry reconciliation update
- Run 49632285102 also failed in the new Python test layer (exact-line terminator fixture and an expected charge-injection amplitude mismatch). This run did not execute the ngspice active-reset matrix.
- Corrected the terminator check to count exact .end lines (not substring matches) and aligned the polarity test with the 5x release-charge stress case.
- Latest source/test heads: run_rx_active_reset_screen.py commit 279138aefc4ffa55f56d9188898620b64d5ca24d; test_rx_active_reset_screen.py commit a0250000e55658ee4a7960c6960131022ee52c0c. Current PR head is a0250000e55658ee4a7960c6960131022ee52c0c.
- Retry workflow 49632587940 (Scientific simulation references, push) was pending/queued when this update was recorded. RX timing workflow 49632587976 was also running, with its pre-existing integrated RX sweep about to start. Re-check latest run state before drawing conclusions.
- The prior two failed workflow attempts are retained in history; only a green run with the CSV inspected can establish that this screening code completed. Even a green screen is behavioural simulation, not hardware qualification.
## 2026-12-15 — User-approved resume checkpoint (continue from here)

User instruction: preserve all work and, when the user next says “واصل”, resume from this exact checkpoint without asking them to repeat context.

### Completed in this continuation
- Added `simulation/rx_recovery/run_rx_active_reset_screen.py`: behavioural active AFE-input reset/discharge sweep with 16 no-reset controls and 128 active-reset variants (144 total). It varies RX switch surrogate, AFE input capacitance, RX holdoff, reset switch resistance (10/100 ohm), reset-release guard (0.1/0.5 us), release charge polarity and release-charge stress (1x/5x); RX-switch charge stress remains fixed at 5x for controls and active-reset cases.
- Added `simulation/rx_recovery/test_rx_active_reset_screen.py` and CI workflow step `Screen active AFE input reset and discharge against controls` in `.github/workflows/simulation.yml`.
- Added `hardware/ISLAM2_RX_ACTIVE_RESET_SCREEN_2026-12-15_AR.md` describing candidate topology, matrix, acceptance gates and limitations.
- Corrected two rounds of Python/test issues: reset resistance formatter variable; exact `.end` directive detection (not `.ends` substring); and release-charge test amplitude aligned with 5x stress.
- Existing TX analytical workflow steps completed successfully in run 49632587940: 45-case TX transient/sensitivity, COMP1 larger-shunt screen, and behavioural TX current-cutoff sweep. This does not model the complete physical gate-driver/MOSFET turn-off/flyback chain and is not hardware qualification.

### Validation state at pause — MUST RECHECK BEFORE CLAIMING RESULTS
- Run 49632587940 (`Scientific simulation references`, push) reached step 12 `Screen active AFE input reset and discharge against controls`; it was still `in_progress` when last inspected. Step 13 `Record analytical outputs` was pending. No active-reset CSV or scientific outcome has yet been inspected or accepted.
- Run 49632587976 (RX timing workflow) was still running when last inspected. Recheck status and logs.
- Earlier attempts 49632016880 and 49632285102 failed in the new Python test layer and were not scientific active-reset results. They are superseded by the corrected source but remain historical failures.
- Do not infer the 144-case screen passed merely because earlier workflow steps passed. Fetch latest run jobs/logs, inspect the CSV summary, verify all 144 cases and all 9 candidate starts per case, and separately report four-window and five-window readiness.

### Immediate next actions on resume
1. Recheck PR #45 head and latest workflow runs for the active-reset commit. Inspect final job conclusion, logs and CSV/step summary.
2. If the new run fails, fix the specific defect, rerun tests and simulation; do not accept partial results.
3. If it passes, analyze best/worst active-reset cases against matched controls. Determine whether four automatic windows and fifth confirmation meet the half-LSB requirement (~0.402832 mV) across the required worst-case matrix. Do not approve a fixed delay based on isolated passing cases.
4. Continue TX model: add explicit gate-driver output/gate-charge and MOSFET turn-off behaviour, clamp/flyback/commutation energy path, and component stress; compare alternatives under the same current-limit threshold assumptions.
5. Update this checkpoint only with verified evidence. Keep PR #45, #48 and #49 Draft/open/unmerged unless the user explicitly approves merging.

### Safety and project status remain unchanged
- Physical inventory remains zero; no hardware is claimed to be present or purchased.
- No final selected reset switch, AFE topology, shunt, TX MOSFET, gate driver, flyback network, final KiCad schematic/PCB/BOM, assembled device, or field measurement is established.
- RX and TX simulations remain behavioural/analytical screens, not manufacturer-model or physical validation.
- Production TX remains locked/fail-closed. Do not bypass the hardware interlock or arm TX without verified hardware trip-path readiness.
- The overall closure-first planning estimate remains 3–5 months from 2026-12-15, conditional and not guaranteed.