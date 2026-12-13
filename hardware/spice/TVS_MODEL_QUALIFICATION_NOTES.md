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

## Verified model execution — 2026-12-13

The TX template was corrected to use explicit single-node differential probe sources for each TVS stage. This avoids unsupported two-node voltage expressions in the batch measurement statements. The workflow now validates the clamp energy/power and all three stage-voltage measurements, in addition to the four core TX measurements.

Successful CI runs on the engineering branch:
- Push simulation: https://github.com/Khaledserdani/IslamDetector/actions/runs/49107209661
- Updated validation workflow: https://github.com/Khaledserdani/IslamDetector/actions/runs/49107237113
- Latest simulation PR check: https://github.com/Khaledserdani/IslamDetector/actions/runs/49107243015

Nominal first-order run (L_LOOP=50 nH, RCLAMP=47 ohm, T_PULSE=77.8 us):
- I_TX_PEAK = 4.8916 A
- VDS_PEAK = 155.588 V
- V_COIL_PEAK = 131.400 V
- V_COIL_MIN = -23.799 V
- E_TVS_STACK = 0.409 mJ; P_TVS_STACK_PEAK = 435.37 W
- E_RCLAMP = 1.603 mJ; P_RCLAMP_PEAK = 361.02 W
- Each generic TVS stage reports 43.77 V peak.

45-case sensitivity range (5 loop-inductance values x 3 clamp-resistance values x 3 pulse widths):
- I_TX_PEAK: 3.862–5.567 A
- VDS_PEAK: 97.579–200.843 V
- E_TVS_STACK: 0.010–1551.03 uJ
- P_TVS_STACK_PEAK: 2.004–1010.72 W
- E_RCLAMP: 0.694–2.566 mJ
- P_RCLAMP_PEAK: 171.44–715.69 W
- Per-stage generic TVS voltage peak: 28.526–46.060 V.

These figures are conditional on the current ideal switch, generic diode/TVS models and assumed parasitics. Equal voltage on the three generic stages is an artefact of the identical surrogate subcircuits; it is not evidence that real series TVS parts will share voltage equally. Peak power is not a junction-temperature result. No thermal network, exact vendor model, hardware current limiter, board parasitics, or measured repetitive PI waveform has yet been validated.

## Manufacturer model resources discovered

STMicroelectronics' official SM6T33CAY product page lists the part as active and provides four SM6TY-series SPICE packages, including electro-thermal PSpice model v2.1 (updated 09 Apr 2026), electro-thermal LTspice model v2.0 (13 May 2025), electro-thermal SIMetrix/eDSim model v3.0 (14 May 2025), and an older non-electrothermal PSpice model. The family product overview lists unidirectional and bidirectional variants, 600 W at 10/1000 us and 4 kW at 8/20 us, and a maximum junction temperature of 150 C. This is a model-source lead only; SM6T33CAY is NOT selected for ISLAM 2.

Official sources:
- Product page and available model packages: https://www.st.com/en/protections-and-emi-filters/sm6t33cay.html
- Electro-thermal LTspice package: https://www.st.com/resource/en/spice_model/sm6ty-series_thermal_ltspice.zip
- Electro-thermal PSpice package: https://www.st.com/resource/en/spice_model/sm6ty-series_thermal_pspice.zip
- ST application note AN5704, electro-thermal TVS modeling and repetitive-pulse power/temperature method: https://www.st.com/resource/ja/application_note/an5704-electrothermal-pspice-models-for-tansient-voltage-suprressor-tvs-stmicroelectronics.pdf

The AN5704 method makes clear that a real TVS assessment needs the actual current waveform, pulse duration, peak power, pulse energy, repetition frequency/average power and junction-temperature behavior. Its example automotive pulses are not a substitute for the ISLAM 2 coil waveform. The model archives have been located but have NOT yet been downloaded, parsed, converted, or run in ngspice. PSpice/LTspice electro-thermal syntax compatibility must be checked explicitly before adopting either file.

## Next gate

1. Obtain and inspect the ST electro-thermal model archive and identify the exact SM6T33CAY subcircuit name/pin order and any thermal pins/parameters.
2. Test a standalone model wrapper in ngspice against the vendor's published I-V/pulse examples; record unsupported syntax rather than silently simplifying it.
3. If the thermal model is incompatible, keep it as a reference and create a separately labelled, datasheet-fitted electrical model plus an explicit thermal RC network. Do not call that a vendor model.
4. Only after compatibility and pulse tests, replace the three generic stage models provisionally and run series tolerance/temperature mismatch cases. No purchase or final clamp architecture is approved by this note.
