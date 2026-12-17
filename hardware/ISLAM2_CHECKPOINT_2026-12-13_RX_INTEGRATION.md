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


## AFE input-reset comparison result — 2026-12-17

GitHub Actions [active-reset comparison run 50031069417](https://github.com/Khaledserdani/IslamDetector/actions/runs/50031069417) completed successfully on code head `3a8a4b6176d3a3190ad177caac24b1360b3a546a`.

- 7/7 active-reset screen unit tests passed.
- 144 ngspice behavioural cases completed: 16 no-reset controls and 128 active-input-reset variants.
- 1,296 grouped four/five-window observations were generated.
- Four-window-ready groups: 0/1,296.
- Five-window-ready groups including user confirmation: 0/1,296.
- No-reset controls: 0/144 four-window passes and 0/144 five-window passes.
- Active-reset variants: 0/1,152 four-window passes and 0/1,152 five-window passes.
- Worst group error reported by the screen: 361.579mV for controls and 361.575mV for active-reset variants. This aggregate worst-case comparison does not demonstrate a meaningful recovery improvement.
- The run had no uploaded CSV artifact; the summary above is taken from its completed job log.

### Decision

The candidate 10Ω AFE-input shunt reset, released 0.1–0.5µs before RX enable, is **not accepted as an RX closure solution**. It resets only the isolated AFE input node; once RX is reconnected, residual coil/clamp voltage and the 10kΩ series protection path can recharge the input. The next model iteration must inspect the residual at the coil, protected node and AFE input together, and compare a coil-side damping/blanking strategy without compromising TX flyback protection. Do not increase TX current or bypass the production TX lock to compensate.

This active-reset screen still used a first-order passive AFE bandwidth surrogate, not OPA365. The independent TI OPA365 integrated RX screen is now running in workflow [run 50031914498](https://github.com/Khaledserdani/IslamDetector/actions/runs/50031914498); its output must be inspected before claiming any amplifier recovery result.


## TI OPA365 integrated RX screen — 2026-12-17

GitHub Actions [OPA365 integrated RX run 50031914498](https://github.com/Khaledserdani/IslamDetector/actions/runs/50031914498) completed successfully on code head `bcc7e54920ee31fd327675df449ac3fb13778147`.

- Official TI OPA365 PSpice library was downloaded in CI and used directly by ngspice; no vendor model was committed.
- OPA365 assembly unit tests passed.
- 24 TX→RX macro-model simulations completed: gains 1, 5 and 10; no-reset vs active-input-reset; two RX switch surrogates; both charge-injection polarities.
- 216 grouped five-window observations were written and the row-count/gain/mode validation passed.
- Four-window and five-window readiness counts were zero in every gain/mode group.

| Gain screen | AFE output range in model | Worst five-window error |
|---:|---:|---:|
| 1 | 1.649298–2.035065V (no reset) | 355.938mV |
| 5 | 1.628957–3.293891V (no reset) | 1,643.732mV |
| 10 | 1.621729–3.293971V (no reset) | 1,643.815mV |

Active input reset produced essentially the same output ranges and readiness counts. At gain 5 and 10, the modeled OPA365 output approaches the 3.3V positive rail under the present TX/RX residual stimulus. This indicates that a high-gain path left active during TX/recovery is at risk of saturation in this model.

### Interpretation boundary and next change

This was a gain-stress screen with each selected gain active throughout the simulated cycle. It did **not** model the intended state-machine sequence in which high gain stays disabled during TX and RX recovery, while a low-gain monitor remains active and high gain is enabled only after a valid recovery-ready decision. Therefore the saturation result is not a rejection of OPA365, nor proof of a real circuit's overload recovery.

Next: extend the model to separate low-gain monitoring from a switched high-gain path, including switch off-capacitance/charge injection, and sweep high-gain enable only after the low-gain recovery criterion. Do not select a fixed firmware delay from these runs. The surrounding coil, clamp, T/R switch and protection remain behavioural assumptions, so no hardware AFE is approved.


## Follow-up verification — 2026-12-17

Branch head before this update: 4c62c88dc8665220ea544166e4311426507b1343. PR #45 remains open, Draft and unmerged.

### Matched active-reset comparison

GitHub Actions run 50032989649 completed successfully on code head c699ac13d3a5433c11353cdb9a5f88ab611300da.

- 7/7 active-reset unit tests passed.
- 144 behavioural ngspice cases: 16 matched no-reset controls and 128 active-input-reset variants.
- 1,296 grouped observations; all eight reset variants were matched to each of 144 control bases.
- Under the previous absolute-bias metric, four/five-window ready counts were zero.
- Matched median baseline-offset reduction rounded to 0.00% at all nine candidate starts. At 500µs: 2.236mV control median and 2.236mV active-reset median.
- No CSV artifact existed for this historical run; values came from the completed job log.

Decision: the tested 10Ω AFE-input reset candidate did not materially reduce the modeled residual. It is not accepted as the RX closure solution.

### OPA365 low-to-high gain screen — first pass

GitHub Actions run 50033131211 completed successfully on head 4c62c88dc8665220ea544166e4311426507b1343.

- TI official OPA365 library downloaded and SHA-256 checked in CI.
- 5/5 gain-sequence unit tests passed.
- 40 ngspice cases completed: gains 5/10, candidate enable times 10–500µs, two RX switch surrogates, both charge polarities.
- Under the previous absolute-1.65V metric all four/five-window counts were zero. At 500µs the low-gain output offset was 1.067–1.376mV for gain 5; for gain 10 it was 1.075mV with TS5A3166-Q1 and 0.375mV with TMUX1101.
- These are baseline offsets, not stable READY evidence. The first screen forced a high-gain transition at each candidate time for characterization; it did not implement a firmware READY interlock.

### Correction to acceptance definition

A detector target response may remain non-zero relative to 1.65V. Returning every sample to 1.65V within half an LSB was the wrong readiness metric. The revised criterion measures drift from the first sample across four analysis windows and the fifth confirmation, while reporting absolute baseline offset separately. It adds a provisional 0.10–3.20V output-headroom guard.

The 100mV guard is a model-screen assumption, not a component specification. The model still lacks the real coil waveform, physical protection circuit, board parasitics, target response, analogue noise and measured ADC channels. Corrected simulations must not set firmware timing or qualify a component by themselves.

### CI data retention

The updated RX, active-reset and OPA365 workflows upload raw CSV results as 14-day GitHub Actions artifacts, making new comparisons inspectable beyond summary logs.

Physical inventory remains zero. Production TX stays locked. No component, gain, delay, reset topology, schematic, PCB or BOM is approved.
