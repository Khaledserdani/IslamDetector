# ISLAM 2 — INA296A2 + comparator current-trip screen Rev B

Date: 2026-12-13  
Branch: `hardware/islam-nextgen-final-platform`  
Status: Research candidate screen only. **No component selection, schematic release, purchase, or TX authorization.**

## 1. New candidate architecture

The strongest new two-stage architecture found in this screening is:

```
20 mΩ Kelvin shunt (candidate only)
        │ differential signal
        ▼
INA296A2 (gain 20, reference-shifted output)
        │ comparator input signal centred at VCC/2 at the proposed trip point
        ▼
TLV3201 or TLV3511 (alternatives; neither selected)
        │
        ▼
External sticky fault latch → dominant-OFF gate permission → gate driver
        ▲
Independent maximum-pulse limiter ───────────────────────────────────────┘
```

The comparator/latch must inhibit the gate driver directly. The STM32 receives fault telemetry but is not the only element able to terminate TX.

## 2. Why INA296A2 is worth advancing

TI INA296A2 is a precision bidirectional shunt amplifier with:
- gain 20 V/V;
- input-referred offset maximum ±15 µV for A2;
- offset drift maximum ±150 nV/°C for A1/A2 over the specified temperature range;
- gain error maximum ±0.01% for A1/A2/A3 in the stated linear output range;
- gain error drift maximum ±1 ppm/°C for A1/A2/A3;
- common-mode operating range −5 V to +110 V;
- minimum DC CMRR 150 dB for INA296A devices over the specified common-mode/temperature range;
- 1.1 MHz bandwidth and 8 V/µs slew rate;
- output reference pins allow a custom output baseline.

The important limitation: the published settling times (1.5 µs to 0.5%, 1 µs to 1%, 0.5 µs to 5%) are **typical**, and the shown test uses 48 V common-mode and an output step from 0.5 V to 4.5 V. They are not maximum guaranteed response times for our low-side PI waveform. This remains a blocker.

Official data: https://www.ti.com/lit/ds/symlink/ina296b.pdf (SBOSA04D, revised December 2024), Electrical Characteristics pp. 5–6, reference pin equation and operation pp. 15–17.

## 3. Illustrative scaling solution

Use only as an analytical example:
- shunt candidate (R_S=20,mΩ);
- amplifier gain (G=20);
- nominal trip target (I_T=4.60,A);
- 5.0 V comparator supply and midpoint (V_M=2.50,V).

The INA296 output equation is:

[
V_{OUT}=G(V_{IN+}-V_{IN-})+rac{V_{REF1}+V_{REF2}}{2}
]

The signal sensitivity is:

[
G R_S=20	imes0.020=0.400;V/A
]

To place the ideal 4.60 A crossing at the TLV comparator's (V_{CC}/2) offset-test point:

[
V_{REF1}=V_{REF2}=2.50-(0.400	imes4.60)=0.660,V
]

Resulting ideal output:
- at 0 A: 0.660 V;
- at 4.60 A: 2.500 V;
- at 5.00 A: 2.660 V.

The INA296 datasheet permits both reference pins to be driven from a low-impedance reference; its A2 reference-voltage-rejection specification is characterized for reference voltages from 0.5 V to 4.5 V, so 0.660 V lies inside that published range. The external 0.660 V source, comparator 2.500 V reference, their ratio/tracking, startup behaviour and noise remain unspecified.

Shunt at the 5 A ceiling:
- (V_S=100,mV);
- instantaneous (P=I^2R=0.50,W);
- constant-5-A upper-bound energy for 100 µs is 50 µJ.

These figures do not select a shunt package. Pulse capability, TCR, tolerance, ESL, Kelvin layout and thermal rise remain open.

## 4. Partial static error sensitivity — not a complete bound

For INA296A2, the screen adds:
- ±15 µV input offset maximum;
- ±150 nV/°C maximum drift over the 100°C largest excursion from the 25°C reference point to +125°C;
- an additional first-order 48 V-to-near-zero common-mode shift using the 150 dB minimum CMRR.

This yields approximately 31.52 µV input-referred, or 1.576 mA through a 20 mΩ shunt.

The gain term uses:
- ±0.01% gain error maximum;
- ±1 ppm/°C maximum gain drift over 100°C;
- total first-order screen 0.02%, or 0.920 mA at 4.60 A.

The datasheet's ±0.001% non-linearity entry is TYP, not MAX; its approximately0.046mA equivalent is shown only as a typical reference and excluded from the partial guaranteed-maximum sum. These terms rely on the cited table's stated linear output conditions and do not include switching-node transients.

### Comparator alternatives

| Comparator | Guaranteed / published data relevant here | Equivalent trip-current sensitivity with 0.400 V/A | Remaining issue |
|---|---|---:|---|
| TLV3201 | ±4 mV offset maximum over −40°C to +125°C at (V_{CM}=V_{CC}/2); 55 ns max propagation at 20 mV overdrive, 15 pF load over the operating temperature range | ±10 mA offset | 1.2 mV hysteresis is typical only; no maximum in the cited table. No startup POR is specified in the cited feature set. |
| TLV3511 | ±6 mV offset max over −40°C to +125°C at (V_{CM}=V_S/2); hysteresis max 3.5 mV over temperature; POR holds output LOW until its positive POR threshold | ±15 mA offset + up to 8.75 mA from the published maximum hysteresis window | Propagation row gives 7 ns max only at 50 mV overdrive and 25°C; no maximum across the full temperature range is provided by that table. |
| TLV3601 | Product page lists 2.5 ns propagation and ±5 mV max offset | ±12.5 mA offset | 2.5 ns headline does not close all overdrive/temperature and threshold/hysteresis requirements; not selected. |

For TLV3201, the sum of the listed published maximum terms only is approximately ±12.496 mA (INA296 offset/drift/CMRR + gain + comparator offset; typical nonlinearity is excluded). This number expressly excludes comparator hysteresis maximum, reference errors, shunt tolerance/TCR, dynamic effects and the downstream shutdown chain. It is **not** the true trip-current worst-case interval.

For TLV3511, offset plus the specified maximum hysteresis window alone is approximately 23.75 mA at this scaling. Its POR may simplify safe startup-state design, but it does not cure its incomplete full-temperature propagation maximum.

## 5. RL current-rise sensitivity

Use the current analytical coil reference, not a measured coil:
- (L=171.42,µH);
- (R=0.3817,Ω);
- (V=12,V).

At 4.60 A:
- ideal time from zero is approximately 71.046 µs;
- current slope is approximately 59.761 mA/µs;
- amplified comparator input slope at 0.400 V/A is approximately 23.904 mV/µs;
- the ideal ramp takes approximately 0.837 µs to develop 20 mV comparator overdrive.

The TLV3201 55 ns maximum is specified for a 20 mV **step**, with 15 pF load. It is not a delay guarantee for a slowly rising ramp. A reference sensitivity that adds 0.837 µs ramp-to-test-overdrive, 55 ns comparator table value, and the INA296A2's 1.5 µs typical settling figure gives a total reference duration of about 2.392 µs and an ideal RL current around 4.743 A. This is an illustration only: the INA296 number is typical under a different test step/common-mode, and no guaranteed full-chain delay is available.

For comparison, substituting the INA240 A1's 9.6 µs typical settling reference into the same idealized screen gives an illustrative value above 5 A. This reinforces why the INA240's enhanced PWM rejection does not automatically make it the preferred fast trip front-end.

## 6. Reproducible calculation

Script:
`simulation/current_limit/screen_ina296a_tlv320x.py`

Tests:
`simulation/current_limit/test_screen_ina296a_tlv320x.py`

Local execution performed on 2026-12-13:
- script self-test: PASS;
- unit tests: 5/5 PASS.

The script explicitly marks the result:
`INCOMPLETE — NO SAFETY PASS`.

It is a first-order RL and datasheet-sensitivity calculator, not ngspice, a vendor macromodel, measured waveform, or safety qualification.

## 7. Work that remains before the candidate can advance

1. Obtain a guaranteed maximum INA296A2 dynamic response/recovery bound for the relevant low-side waveform, or characterize it across unit, supply, temperature, overdrive and common-mode transient corners.
2. Resolve the TLV3201 hysteresis maximum, or adopt a comparator with a complete guaranteed offset/hysteresis/delay specification at the required conditions. Compare TLV3511 only with its full-temperature delay gap visible.
3. Specify a low-noise, low-impedance 0.660 V amplifier reference and a 2.500 V comparator threshold; close their absolute tolerance, ratio, drift, noise and startup.
4. Select a Kelvin shunt only after pulse energy, TCR, self-heating, parasitic inductance and power rating close.
5. Close sticky fault latch, dominant-off gate permission and fail-safe response to comparator/reference/latch supply loss or open wire.
6. Close independent maximum-pulse timing and failure modes.
7. Bound comparator-to-gate-driver, gate-driver, MOSFET gate-discharge and board delay; verify VGS-off, not merely a logic transition.
8. Correlate the full chain on a limited-energy bench before any real coil operation.

## 8. Decision

Advance INA296A2 + external comparator as the **leading two-stage candidate for further analysis**, with TLV3201, TLV3511 and TLV3211 retained as comparator alternatives. Do not freeze a BOM, use the 0.660 V/2.500 V references as final resistor design, select a setpoint, or turn on TX.

**Release status: NOT FOR FABRICATION / NOT FOR ENERGIZING TX.**

## 9. Official source references

- TI INA296A/B datasheet SBOSA04D: https://www.ti.com/lit/ds/symlink/ina296b.pdf
- TI TLV3201/TLV3202 datasheet SBOS561C: https://www.ti.com/lit/ds/symlink/tlv3201.pdf
- TI TLV3511/TLV3512 datasheet SNOSDJ9B (revised November 2025): https://www.ti.com/lit/ds/symlink/tlv3511.pdf
- TI TLV3211/TLV3221 datasheet SNOSDK9C (revised September 2026): https://www.ti.com/lit/ds/symlink/tlv3211.pdf
- TI INA240 datasheet SBOS662C: https://www.ti.com/lit/ds/symlink/ina240.pdf
- TI TLV3601 product page: https://www.ti.com/product/TLV3601


## 10. New comparator alternative — TI TLV3211 / TLV3221 Rev C (September 2026)

Official datasheet: SNOSDK9C, revised September 2026:
https://www.ti.com/lit/ds/symlink/tlv3211.pdf

This newer family is important because it publishes both a maximum hysteresis window and a known startup output state:

| Parameter | TI table value | Test condition | Design interpretation |
|---|---:|---|---|
| Input offset | ±6mV MAX (±1mV is TYP) | VS=5V, VCM=VS/2, −40°C to125°C | Use ±6mV; do not mistake the feature-page ±1mV shorthand for the table maximum |
| Hysteresis | 1.8mV TYP; 4mV MAX | VS=5V, VCM=VS/2, −40°C to125°C for max row | Unlike TLV3201, a maximum hysteresis window is published |
| tPHL | 50ns MAX | 100mV overdrive, −40°C to125°C | Guaranteed maximum only after the input reaches 100mV overdrive |
| tPLH (push-pull) | 50ns MAX | 100mV overdrive, −40°C to125°C | Same overdrive limitation |
| tPHL/tPLH at 20mV | 56ns TYP / 54ns TYP | 25°C standard table | No maximum is specified at 20mV |
| POR | 1.65V typical threshold; output LOW during POR for up to32µs after crossing | Power-up | Useful deterministic startup state; system latch and gate bias must still be fail-safe |

### Error conversion at the current analytical scale

For (R_S=20mΩ) and gain20, signal sensitivity is0.400V/A:
- TLV3211 ±6mV maximum input offset = ±15mA equivalent.
- TLV3211 4mV maximum hysteresis window = 10mA equivalent full-window contribution (conservative; actual switching threshold depends on direction/state).
- INA296A2 listed partial offset and gain maximum terms = about2.496mA; the0.046mA nonlinearity equivalent is typical-only and excluded.
- Combined listed partial maximum terms plus the full comparator hysteresis window ≈27.496mA.

This still excludes reference-source tolerance/noise, shunt tolerance/TCR/self-heating, transient recovery, current-sense dynamic delay, latch and gate path delays. It is not a complete trip-current bound.

### Dynamic ramp implication — the main concern

The published TLV3211 50ns maximum is specified only at100mV overdrive. In the ideal current-ramp model (12V,171.42µH,0.3817Ω, 20mΩ shunt, gain20):
- comparator signal slope near4.60A ≈23.904mV/µs;
- time to build100mV overdrive after nominal threshold crossing ≈4.183µs;
- simplified current at 100mV overdrive plus50ns comparator delay ≈4.852A;
- after applying only the approximately27.496mA partial late-side static terms, the illustrated corner is ≈4.8790A.

The model does not include guaranteed maximum INA296A2 settling/recovery (not published for this waveform), both reference networks, real shunt parasitics, latch, permission gate, gate driver, MOSFET turn-off or clamp current. Therefore the true current ceiling margin is unknown. The result is useful because it shows that a low comparator propagation number does not eliminate the ramp-to-overdrive delay.

### Startup and output logic

TLV3211 (push-pull) / TLV3221 (open-drain) POR holds output LOW during the startup POR interval. This can be mapped to an active fault/inhibit state, but only after verifying:
- comparator polarity and output logic truth table;
- how the output behaves when comparator supply is absent or brownout occurs;
- external pull-down/pull-up and the dominant-off latch logic;
- no automatic re-arm after POR ends or the comparator input returns normal.

POR does not replace a sticky fault latch or an independent pulse limiter.

### Updated candidate disposition

- TLV3211/TLV3221 advances as a **comparator alternative with a specified maximum hysteresis window and a known POR state**.
- TLV3201 remains a lower-offset candidate but its cited hysteresis entry is typical-only and it does not offer the same POR behavior.
- TLV3511 remains an alternative with 3.5mV maximum hysteresis and POR-low, but its 7ns maximum timing row is only specified at50mV overdrive and25°C.
- No comparator is selected. Do not use the 40ns/50ns headline as the full shutdown timing budget.
- The front-end remains incomplete because INA296A2 settling maximum for the relevant ramp is unknown.
- TX remains disabled; no setpoint, shunt, references, BOM or schematic values are approved.



## 11. Corrected INA296 nonlinearity classification and A1–A5 gain/shunt sweep

A closer reading of TI INA296x datasheet SBOSA04D Rev D Table 6.5 (PDF page 6) shows the nonlinearity entry **±0.001% is in the TYP column**, not the MAX column. It must not be included in a guaranteed worst-case threshold error sum. Earlier illustrative partial sums that included 0.001% as a maximum are superseded. The automated screen now keeps this term as a typical-only reference and excludes it from partial maximum error totals.

### A1–A5 equal-sensitivity comparison

The sweep fixes comparator midpoint at 2.500V, INA REF1=REF2=0.500V, nominal trip input4.60A, and therefore equal signal sensitivity:

`S=(2.500-0.500)/4.60=0.434783 V/A`

For each gain, the shunt shown below is calculated as S/G. These are mathematical values, not standard resistor selections or approved BOM values.

| Variant | Gain | Analytical shunt | Shunt loss at 5A | Partial listed maximum threshold error | Illustrative RL current after 100mV OD + 50ns |
|---|---:|---:|---:|---:|---:|
| INA296A1 | 10 | 43.478mΩ | 1.087W | 25.036mA | 4.8568A |
| INA296A2 | 20 | 21.739mΩ | 0.543W | 25.416mA | 4.8572A |
| INA296A3 | 50 | 8.696mΩ | 0.217W | 26.441mA | 4.8582A |
| INA296A4 | 100 | 4.348mΩ | 0.109W | 29.605mA | 4.8613A |
| INA296A5 | 200 | 2.174mΩ | 0.054W | 33.634mA | 4.8653A |

The partial threshold error includes listed maximum INA input offset plus max temperature drift, the first-order 48V-to-low-common-mode CMRR sensitivity term, gain error plus gain drift, TLV3211 ±6mV max offset and its 4mV max hysteresis window. It excludes external reference absolute error/drift/noise, shunt tolerance/TCR/self-heating, transient response, and the entire INA-to-MOSFET shutdown delay.

**Trade-off:** A3 reduces the calculated 5A shunt dissipation by 60% versus A2 (0.217W vs0.543W) while increasing the partial listed maximum threshold error by about1.025mA. But the signal sensitivity is intentionally held constant, so the time to build100mV comparator overdrive remains about3.849µs for every gain option. Higher INA gain does not remove the comparator ramp-to-overdrive delay.

### Reference-range caveat

The 0.500V value is the lower endpoint of the published INA296A2–A5 reference-rejection ratio test range (REF1=REF2=0.5V to4.5V). It is not evidence that a real 0.500V source is accurate enough. The table's separate “reference divider accuracy” rows are tested only with REF1=VS/REF2=GND or vice versa, so those values do not establish accuracy for both REF pins tied to an external0.500V source. An external reference's accuracy, drift, tracking, noise, startup, output impedance and fault behaviour remain open.

### Reproducible model

The gain/shunt sweep is generated by:
- `simulation/current_limit/screen_ina296a_tlv320x.py`
- `simulation/current_limit/test_screen_ina296a_tlv320x.py`

The tests hold sensitivity and trip output constant across all five gains, verify A3's analytical shunt/loss, and confirm the result remains `INCOMPLETE — NO SAFETY PASS`.

**Disposition:** A3 becomes a useful loss-vs-accuracy research comparison point, not the selected configuration. No shunt value, current threshold, reference circuit, comparator, BOM or PCB is approved. TX remains disabled.
