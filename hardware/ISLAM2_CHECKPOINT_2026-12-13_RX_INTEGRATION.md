# ISLAM 2 — Engineering checkpoint
Date: 2026-12-13
Branch: `engineering/islam2-tx-spice-ci-validation`
Current branch head at checkpoint update: `39414d0da2a5d3f40d861d6796b6aa6b504a0d34`
Integrated RX model tested head: `3c2ec844f92e7e5db5c27a6322da9b837cca3aa0`
PR: [#45](https://github.com/Khaledserdani/IslamDetector/pull/45) — open, draft, not merged.

## Work recorded

- Preserved the single Mono-PI coil architecture and connected the TX deck into an RX path consisting of a series limiter, symmetric diode clamp surrogate, isolation switch, AFE node/bandwidth surrogate, buffer paths and ADC1/ADC2 sample-and-hold models.
- Added 144 integrated scenarios spanning candidate switch, external RX node capacitance, post-TX holdoff, charge-injection stress and polarity.
- Added a diagnostic grid at nine non-overlapping RX start points: 0.5, 3, 6, 10, 20, 50, 100, 200 and 500µs.
- Added sustained acquisition checks at every candidate start: four consecutive analysis pairs, followed by a fifth confirmation pair. Each pair cadence is 0.480769µs at the assumed 52MHz and 12.5+12.5 conversion cycles.
- The first pair in each group reuses the matching diagnostic pair, avoiding an artificial duplicate ADC sample-capacitor load. Nine diagnostics per scenario and nine five-window groups are recorded in separate CSV observation rows.
- Candidate start points are separated by more than the 2.163µs five-window sequence span, so hypothetical groups do not overlap in time.
- Corrected ngspice diode clamp syntax, series current-probe usage and reverse leakage assumption (from 1mA to a 1pA behavioural value).
- Added per-sample probes for TX coil current/differential voltage, protected RX node and AFE input/buffer node.
- Added automated CI for the integrated TX→RX deck with ngspice installation.

## Latest verified result

GitHub Actions [run 49120886924](https://github.com/Khaledserdani/IslamDetector/actions/runs/49120886924) succeeded on tested head `3c2ec844f92e7e5db5c27a6322da9b837cca3aa0`:
- 28/28 Python tests.
- 720 standalone flyback/AFE/ADC timing cases.
- 72 switch charge-injection cases.
- 112 STM32G474 ADC source-impedance checks.
- 144 integrated ngspice scenarios.
- 1,296 diagnostic sample pairs and 6,480 five-window observations.

Sustained readiness at the stated candidate start points:
- Single-sample baseline-ready scenarios: 12/144.
- Four consecutive analysis windows ready: **0/1,296 candidate start groups**.
- Four analysis windows plus fifth confirmation ready: **0/1,296 candidate start groups**.
- Pair cadence: 0.480769µs.
- Half-LSB threshold used: 0.402832mV.
- TX model peak: 4.8916A under the idealized original TX deck.
- RX clamp peak: 16.026mA in the behavioural clamp surrogate.

The isolated single-sample crossing did not persist across four windows. Therefore 200µs is not an approved RX delay; it is not even sufficient for the sustained-window requirement. Across the tested nine candidate start points, the integrated model did not produce one valid four-window sequence or one valid five-window sequence. The exact output is recorded in `simulation/rx_recovery/README.md`.

## Explicitly not complete / not approved

- Physical component inventory remains zero; no coil or electronics has been purchased or assembled.
- No physical RX recovery or oscilloscope measurement exists.
- ADC1/ADC2 simultaneous mode, CDR/MDMA/DMA and HRTIM triggering have not been tested on STM32 silicon.
- Both ADC model paths share the same ideal buffered source; zero modeled channel mismatch is by construction, not a matching qualification.
- TX switch/TVS, RX clamp/switch and AFE remain generic or behavioural models, not complete vendor-model or hardware qualification.
- The integrated model does not prove target detection, depth, soil response, or field performance.
- No approved analog topology, switch, amplifier, clamp, resistor, shunt or MOSFET.
- No KiCad schematic/PCB or final BOM.
- Production TX lock remains fail-closed. Do not bypass it.
- Final APK remains blocked until actual software integration and verification are complete.
- PR #45 remains draft and unmerged. Do not merge without the user's explicit approval.

## Next actions

1. Correct the readiness denominator display in the integrated runner from the old 1,440 start-point count to the correct 1,296 groups, then verify CI on the resulting head.
2. Improve the RX recovery model: distinguish residual coil tail from AFE baseline storage/charge injection; assess the needed active AFE reset/bias-discharge path and coil damping while preserving TX protection.
3. Integrate the retrieved TI OPA365 model into the actual TX→RX recovery deck, first checking overload/recovery and output saturation at candidate gains. Do not imply that OPA365 is selected.
4. Implement fail-closed timeouts in the portable safety core for flyback, RX recovery, high-gain settling and ADC DMA; verify them with host tests.
5. Implement and verify real STM32G474 ADC1/ADC2 dual regular simultaneous triggering, CDR packing and DMA ownership separately from SPICE.
6. Continue nonideal TX protection, real comparator/HRTIM fault routing, independent maximum-on-time shutdown and fault-injection before any production TX unlock.
7. Only after those are closed, proceed to integrated schematic, qualified parts and BOM.

No final hardware, purchase, or firmware enablement decision is made by this checkpoint.


## Vendor-model audit update — 2026-12-17

GitHub Actions [vendor model audit run 50031448082](https://github.com/Khaledserdani/IslamDetector/actions/runs/50031448082) completed successfully on commit `39414d0da2a5d3f40d861d6796b6aa6b504a0d34`.

- Official TI OPA365 PSpice archive fetched from `https://www.ti.com/lit/zip/SBOC133`.
- Archive SHA-256: `657264dc909924bd6fc31224e3f5ed9b8445e05781033f22731cdefab40c5565`.
- Extracted official library: `OPA365-PSpiceFiles/SCHEMATIC1/TransientAnalysis/OPA365.lib`.
- Subcircuit header observed: `.SUBCKT OPA365 3 4 5 2 1`, matching the test harness pin order (+IN, −IN, V+, V−, OUT).
- ngspice include/parser test: PASS.
- Closed-loop gain-of-two transient sanity test: PASS; peak 1.700333V, final 1.669950V, expected final 1.670000V.
- Official Diodes BAT54S model: ngspice include, one-junction DC sweep, and dual-junction clamp polarity DC check passed. The dual clamp drove opposite-polarity currents at the endpoints (about ±112.491mA).

### Limitations

The OPA365 check is a small-signal closed-loop model sanity test only. It does **not** establish amplifier overload recovery under the actual PI pulse, RX input protection interaction, selected gain stability, ADC drive settling, noise, or hardware suitability. The model archive is downloaded only in CI and is not committed or redistributed.

The ST SMAJ electro-thermal archive remains unavailable to anonymous CI because its official download requires myST email verification and NDA acceptance. No ST TVS model was downloaded or validated. The BAT54S DC clamp test does not qualify high-energy repetitive TX clamping, pulse life, thermal limits, PCB parasitics or suitability as the final RX protection network.

PR #45 remains draft and unmerged; production TX remains locked; inventory remains zero.
