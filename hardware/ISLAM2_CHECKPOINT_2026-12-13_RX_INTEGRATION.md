# ISLAM 2 — Engineering checkpoint
Date: 2026-12-13
Branch: `engineering/islam2-tx-spice-ci-validation`
Code revision under test: `16ec9227fec7c5b90767b4f1dac85fc42f756af4`\nCheckpoint commit: `c031d6eaf04bc01eec374e320601838dd14909e7`
PR: [#45](https://github.com/Khaledserdani/IslamDetector/pull/45) — open, draft, not merged.

## Work recorded

- Added an integrated behavioral ngspice model connecting the single Mono-PI TX/RX coil path through an RX series limiter, symmetric clamp surrogate, isolation switch, AFE bandwidth surrogate, two buffer paths, and simultaneous ADC1/ADC2 sample-and-hold models.
- Added a 144-case sensitivity sweep spanning switch candidate, RX node capacitance, post-TX switch holdoff, charge-injection stress and polarity.
- Expanded sampling from 7 delays (0.5–50 us) to 10 delays (0.5–500 us), retaining a 10 ns transient maximum step to resolve the 20 ns charge-injection pulse.
- Added per-delay baseline-error reporting and grouping by RX node capacitance.
- Corrected scenario readiness accounting: the CSV contains ten sample rows per scenario, so readiness must be counted once per unique scenario, not once per row.
- Fixed ngspice deck syntax and current-probe implementation; the RX clamp is now represented by a diode pair and a zero-volt series current probe.
- Corrected the clamp diode reverse saturation-current assumption from 1 mA to 1 pA in the behavioral model and added a regression assertion for that value.
- Added/updated the RX recovery README and CI workflow to install ngspice and validate the 1440 sample-pair cardinality.

## Evidence and boundaries

A previous extended-window run, before the latest reverse-leakage correction, showed 12/144 unique scenarios reaching the half-LSB baseline criterion, all first reaching it at 200 us. That result is diagnostic only and must not be treated as the corrected model's final result.

The corrected model at code revision `16ec9227fec7c5b90767b4f1dac85fc42f756af4` had not completed validation when this checkpoint was first written. The checkpoint commit `c031d6eaf04bc01eec374e320601838dd14909e7` then triggered a fresh CI set; at the latest check the runs were:
- Push scientific simulation run `49117941523` — pending.
- Pull-request scientific simulation run `49117945215` — pending.
- Portable STM32 safety-core run `49117945226` — in progress.
- ISLAM FREE AGENT integration run `49117945162` — pending.
- ISLAM 2 RX recovery timing model run `49117945163` — pending.

## Explicitly not complete / not approved

- No physical hardware has been purchased; inventory remains zero.
- No physical RX recovery, ADC1/ADC2 dual-mode or DMA test has been performed.
- No production analog topology, clamp, switch, amplifier, resistor, shunt or MOSFET is approved.
- The AFE and switch remain behavioral approximations, not vendor macromodels.
- The model does not prove target detection, depth, soil response or field performance.
- Production TX remains locked by default. Do not bypass the lock.
- No KiCad schematic/PCB or final BOM has been completed.
- PR #45 remains draft and unmerged. Do not merge without explicit user approval.
- Do not produce or install the final APK until the software integration and verification requirements are met.

## Next actions

1. Recheck the CI runs above against the exact head SHA; capture the corrected 144-case recovery results and any failures.
2. Inspect and improve the RX analog recovery model using realistic amplifier overload recovery, input protection, switch charge injection/leakage, coil ring-down, bias and ADC input loading.
3. Implement fail-closed timeouts for flyback, RX recovery, high-gain settling and ADC DMA in the portable safety core.
4. Implement and verify the actual STM32G474 ADC1/ADC2 simultaneous trigger, data packing and DMA ownership; keep this distinct from SPICE evidence.
5. Continue TX protection nonideal modeling and preserve the production TX lock until hardware fault routing and fault-injection coverage are complete.
6. Only after RX/TX protection and ADC evidence are closed, proceed to integrated hardware schematic, qualified component selection and BOM.
