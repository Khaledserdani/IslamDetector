# ISLAM 2 — Engineering checkpoint 2026-12-14

## Repository state
- Repository: `Khaledserdani/IslamDetector`
- Active engineering branch: `engineering/islam2-tx-spice-ci-validation`
- Latest recorded branch commit in this checkpoint: `967c7f29f5f1293c548e45bb218965ce11235596`
- Branch comparison: 144 commits ahead of `main`, 0 behind at the time of review.
- PR #45: open, draft, unmerged. No merge to `main` is authorized by this checkpoint.
- Latest commit added the TX shunt gain / comparator error-budget comparison note:
  `hardware/ISLAM2_TX_SENSE_GAIN_COMPARISON_2026-12-14_AR.md`

## TX findings
1. The 1 mm conductor / 1.30 mm pitch Mono-PI candidate remains analytical only: 13 turns, L≈171.42µH, R≈0.3817Ω at 20°C.
2. The ideal 12V RL model reaches 5A in ≈77.8µs. A fixed 100µs pulse exceeds 6.2A in that model; no fixed pulse width is approved.
3. The 45-case open-loop TX clamp sweep is not accepted across its full envelope:
   - Peak current 3.862–5.567A; all 15 cases at 90µs exceed 5A.
   - Peak switch VDS reaches 200.843V, exceeding the 200V engineering screen in one case.
   - Generic TVS energy and peak-power outputs are stress indicators only, not thermal qualification.
4. A behavioural current-terminated shunt path using INA310A screening bounds passed 15 model cases at assumed total delays of 1.20/1.35/1.50µs, with peak current 4.894666–4.924081A. The amplifier/comparator/latch and shutdown chain are behavioural abstractions, not vendor/hardware qualification. TI's headline propagation values do not provide a guaranteed maximum for the complete chain.
5. INA310A-Q1 is only the leading datasheet candidate for further screening. No shunt, resistor divider, comparator, MOSFET, TVS, or clamp is selected.
6. Two MCU fault routes must remain distinct until a single architecture is selected:
   - Internal STM32G474 COMP1 → HRTIM FLT4.
   - External INA310A open-drain comparator → candidate PA12 / HRTIM1_FLT1 (LQFP64 pin 46, AF13 candidate).
   PA12 still needs full pin-conflict, power-sequencing, pull-up, polarity, latch and reset review. The host-tested safety core is not a peripheral-level HRTIM implementation.
7. Production TX remains fail-closed / locked by default.

## RX findings
- Integrated TX-to-RX ngspice run 49120886924 passed its harness checks: 28 Python tests, 720 flyback/AFE/ADC cases, 72 switch charge-injection cases, 112 ADC source-impedance cases, and 144 integrated TX→RX scenarios.
- The integrated runner records 1,296 diagnostic sample pairs and 6,480 five-window observations.
- Only 12/144 scenarios had a single diagnostic sample within half an ideal 12-bit LSB.
- Sustained readiness failed: 0/1,296 four-window groups and 0/1,296 five-window groups passed.
- Therefore no fixed RX recovery delay is approved. A single crossing at 200µs is not a stable readiness condition.
- Current AFE, clamp, switch and buffer are behavioural surrogates. ADC1/ADC2 share an ideal source in the model; the zero mismatch is by construction.
- Actual STM32 ADC1/ADC2 dual mode, CDR/DMA, HRTIM triggering, and physical AFE recovery remain untested on silicon/board.

## Coil and physical state
- 1.00mm is conductor diameter; 1.30mm is winding pitch. These must never be conflated.
- Final pitch still depends on enamelled-wire outside diameter and tolerance.
- No physical components are in inventory; no coil or electronics has been purchased or assembled.
- No final KiCad schematic, PCB, or BOM exists.

## Next engineering gates
1. Replace the open-loop TX pulse in the sensitivity model with current-terminated control, bounded late-trip threshold, non-ideal shunt/Kelvin path, and independent maximum-on-time cutoff.
2. Bound the complete comparator → MCU fault input → HRTIM output → gate driver → MOSFET turn-off delay; do not use the comparator's typical headline delay as a guaranteed maximum.
3. Resolve one fault architecture (internal FLT4 or external PA12/FLT1) and verify reset, brownout, open-wire, comparator power-loss, latch and explicit re-arm behavior.
4. Improve RX recovery by modelling residual coil tail separately from AFE baseline storage/charge injection; evaluate an active AFE reset/bias-discharge path and a bounded amplifier model.
5. Implement and test ADC1/ADC2 simultaneous trigger, CDR/DMA and timeout/fail-closed behavior on STM32G474 silicon before choosing any firmware timing.
6. Re-run all coupled sweeps and require every accepted case to meet current, VDS, clamp, thermal/SOA and sustained RX-window limits.
7. Only after those gates pass: release schematic, qualified parts and BOM; then proceed to physical assembly and bench correlation.

## Explicit status
This checkpoint records engineering progress and remaining blockers. It does not declare TX/RX closed, authorize hardware operation or purchase, authorize unlocking production TX, or authorize merging PR #45.
