# ISLAM 2 — TX 45-case sweep acceptance review (2026-12-14)

## Scope and source
- Reviewed PR #45: `engineering/islam2-tx-spice-ci-validation`
- Reviewed model template: `hardware/spice/ISLAM2_TX_CLAMP_1MM_FIRST_ORDER_TEMPLATE.cir`
- Reviewed the recorded 45-case ngspice sweep output from GitHub Actions.
- This is a model review only. It is not hardware qualification or approval to purchase/build.

## Important geometry terminology
The project requirement "1.0 mm wire" refers to conductor diameter. The SPICE template separately states a 1.30 mm winding pitch. Wire diameter and winding pitch are different dimensions and must not be silently substituted for one another. The 1.30 mm pitch in this template is not evidence that the conductor is 1.30 mm. Before the next coil model is frozen, the winding drawing/calculation must explicitly state conductor diameter, insulation allowance, pitch, turn count, winding window, and measured/estimated L and R.

## Observed 45-case results
Sweep axes:
- Loop inductance: 10, 25, 50, 100, 200 nH
- Flyback clamp resistance: 22, 47, 100 ohm
- Pulse width: 60, 77.8, 90 us

Observed ranges:
- Peak TX current: 3.8620–5.5672 A
- Peak switch drain voltage: 97.579–200.843 V
- TVS stack energy: approximately 0.010–1551.03 uJ
- Flyback resistor energy: 0.694–2.566 mJ
- Individual generic TVS stage peak voltage: 28.526–46.060 V

### Acceptance failures / critical cases
1. **Current ceiling failure:** all 15 cases at 90 us are above 5 A in this model (approximately 5.5619–5.5672 A). The current peak is therefore not controlled by the nominal 5 A target in the open-loop pulse template.
2. **VDS limit failure:** the 200 nH / 100 ohm / 90 us case reaches 200.843 V, exceeding the stated 200 V engineering screen.
3. **TVS stress:** the largest modeled TVS stack energy is about 1.551 mJ at 10 nH / 100 ohm / 90 us; peak stack power reaches about 1010.72 W in the same model case. These pulse metrics cannot be translated into junction temperature or repetitive lifetime without a vendor electrothermal model and duty-cycle assumptions.
4. **Model symmetry limitation:** the three identical generic TVS elements show equal stage voltages because of the surrogate model. This does not establish real-world voltage sharing.

## Engineering decision
- PR #45's 45-case workflow is useful as a sensitivity harness, but the TX design does **not** pass a 5 A ceiling across the requested sweep.
- The 200 V screen also does **not** pass every case.
- Do not label the TX stage "closed", "safe", or ready for BOM release.
- Do not select the generic TVS stack or clamp resistor from this sweep alone.
- Keep the TX pulse profile locked in production firmware; do not bypass the fail-closed interlock.

## Required next work
1. Replace the fixed open-loop pulse with a current-terminated pulse model (comparator threshold + bounded sensing delay + latched gate-off), while retaining an independent maximum-on-time cutoff.
2. Add a non-ideal shunt model: tolerance, TCR, ESL, Kelvin traces, return-path impedance, and switching common-mode effects.
3. Replace ideal amplifier/comparator/latch abstractions with vendor models where available; otherwise document min/typ/max bounds from datasheets and sweep them.
4. Model the actual selected MCU fault route, reset/re-arm behavior, gate-driver propagation, MOSFET gate charge/turn-off, and parasitic commutation.
5. Sweep supply, coil L/R, loop inductance, clamp tolerances, temperature, and pulse timing together; assert hard limits in CI instead of only checking that measurements are finite.
6. Import and validate a manufacturer TVS model, then perform pulse-energy/thermal/repetition checks.
7. Re-run the full sweep and require every accepted case to satisfy the chosen current, VDS, clamp, and component-SOA margins before schematic/BOM release.

## Explicit project boundaries
- No physical components are currently in the inventory.
- No component is approved for purchase.
- No final KiCad schematic, PCB, or BOM is released.
- This report does not authorize merging PR #45 or any other draft.
