# ISLAM 2 TX clamp — TVS model qualification notes

Status: research note only. No TVS part is selected or approved for purchase.

## Current SPICE deck limitation

`hardware/spice/ISLAM2_TX_CLAMP_1MM_FIRST_ORDER_TEMPLATE.cir` still uses a generic three-element series TVS surrogate (`TVS_BI_GENERIC`). It is not a manufacturer macromodel and does not model guaranteed dynamic sharing, lead inductance, pulse heating, repetitive pulse life, or the exact installed PCB loop.

The 45-case ngspice sweep is useful for sensitivity only. Its 10–200 nH loop inductance and 22–100 ohm clamp resistor are assumed parameters, not measured parasitics or selected components.

## Manufacturer reference located

Littelfuse 5KP series official datasheet:
https://www.littelfuse.com/assetdocs/littelfuse_tvs_diode_5kp_datasheet.pdf?assetguid=b1ddd6a2-fccb-4327-bea1-7d77c0793479

For the bidirectional 5KP33CA entry, the published table gives:
- Reverse stand-off voltage: 33 V
- Breakdown voltage: 36.7–40.6 V at the stated test current
- Maximum clamping voltage: 53.3 V at 95.7 A
- Series peak-pulse rating: 5 kW on the specified 10/1000 us waveform

These table values must not be treated as a clamp voltage at the detector's coil current. The 95.7 A test point is not the expected 4.9–5.0 A operating pulse. The 5 kW rating is not, by itself, proof of suitability for repetitive PI pulses. The intended pulse repetition rate, actual energy per event, thermal impedance, ambient temperature, mounting, and voltage margin must all be checked.

## Required before replacing the generic model

1. Obtain a manufacturer SPICE model for the exact selected TVS, or create a clearly labelled datasheet-fitted approximation and keep it separate from a vendor model.
2. Validate the model against the datasheet I–V/clamping points, including tolerance and temperature.
3. Measure or bound actual coil, cable, connector, MOSFET and PCB loop parasitics.
4. Integrate transient power in every clamp element and calculate pulse energy and average dissipation at the intended repetition rate.
5. Check MOSFET repetitive avalanche/SOA and TVS pulse/thermal limits with margin.
6. Re-run worst-case voltage, current, temperature, tolerance and fault cases before schematic/PCB release.

## Decision

Do not infer a final TVS part, resistor value, MOSFET rating, or safe pulse width from the current ideal-switch model. No hardware is available in the project inventory; bench correlation is still outstanding.
