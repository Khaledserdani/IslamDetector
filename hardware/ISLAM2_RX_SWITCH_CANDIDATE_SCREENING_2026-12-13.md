# ISLAM 2 — RX analog-switch candidate screening

Date: 2026-12-13  
Status: literature screening only; no device selected, ordered, or approved.

## 1. What the switch must do

The RX switch is not allowed to receive the raw TX flyback voltage. A separate clamp/series-limiting/protection network must first keep the switch pin inside its absolute maximum and recommended signal range during:
- TX drive and flyback;
- startup, reset and power-sequencing;
- loss of the AFE supply while the coil may still carry energy;
- a failed or disconnected control signal.

After the clamp, the switch must have sufficiently low on-resistance and capacitance not to load the RX path, low charge injection not to create a large baseline transient, and bounded turn-on/turn-off behavior. The AFE must settle after the switch transition; switch propagation time alone is not the recovery time.

## 2. Candidate comparison at a 3.3-V single supply

| Device | On resistance | Capacitance | Charge injection / switching | Temperature / notes |
|---|---|---|---|---|
| CD4066B | TI product page lists 125Ω typical at 15V; do not transplant this value to 3.3V | Product page lists 8pF typical on capacitance | No low-voltage RX-path qualification made here | Wide supply range, but no specific 3.3V RON evidence was established in this screening |
| TS5A3166-Q1 | At 3V supply, about 1Ω typical, 1.5Ω max at 25°C; max 1.5Ω full-temperature in the cited table | 36pF typical ON; 19pF NO-off / 18pF COM-off at 3.3V | About 1pC typical charge injection; tON max 11ns and tOFF max 13ns at 3V–3.6V under datasheet load conditions | Automotive variant, −40°C to +125°C; TI product overview lists a maximum on-state leakage current of 0.4µA, so leakage needs close review. Signal range is 0V to V+ |
| TMUX1101 | At VDD=3.3V, 3.7Ω typical and 8.8Ω max at 25°C; max 9.8Ω over −40°C to +125°C | 17pF ON; 6pF source-off and 10pF drain-off at 1MHz | −1.5pC typical charge injection; transition time max 18ns at −40°C to +125°C under stated conditions | 1.08–5.5V supply, fail-safe logic, break-before-make, very low leakage; signal range is 0V to VDD |

Values are taken from vendor product pages and the associated datasheets under their stated test conditions. They are not directly interchangeable measurements: the specified load, temperature, source voltage and test setup differ.

## 3. Engineering observations

### CD4066B
Its published 125Ω typical RON at 15V is much larger than the two newer low-RON candidates. Because the design is considering a 3.3V analog domain, the 15V figure cannot be used as the 3.3V specification. Until a full 3.3V RON / distortion / charge-injection budget is built, CD4066B should not be the default low-level RX switch.

### TS5A3166-Q1
It is the lowest-RON option in this small comparison. That helps reduce the series resistance seen by the RX source and ADC buffer. Its approximately 36pF ON capacitance and 1pC typical charge injection can still disturb a high-impedance or low-amplitude receive node. The signal must stay within the 0V-to-V+ range after protection and biasing.

### TMUX1101
Its RON is higher than TS5A3166-Q1, but still far below the CD4066B's published 15V value. It offers notably low leakage, lower listed ON capacitance (17pF), fail-safe logic and a −40°C to +125°C operating range. This makes it a useful alternate candidate if leakage and high-temperature behavior matter more than minimum RON. Its charge injection remains a required baseline-recovery term.

## 4. Current decision

No switch is selected. TS5A3166-Q1 and TMUX1101 remain candidates for a protected 3.3V RX path; CD4066B is retained only as a historical candidate pending better low-voltage characterization.

A part cannot be selected until these values are known:
1. Maximum positive and negative RX-node transient after the clamp.
2. AFE signal common-mode and peak range during normal reception.
3. Maximum source impedance at the proposed switch node.
4. Total switched capacitance including PCB, amplifier, ADC and protection.
5. Baseline excursion caused by charge injection, and the required recovery threshold.
6. Required operating ambient and internal enclosure temperature.
7. Required off-state isolation from TX and acceptable capacitive feedthrough.

The input clamp and switch must be evaluated together. A low-RON switch connected ahead of the protection network would not be acceptable.

## 5. Required next test model

When the AFE schematic is defined, simulate and measure:
- charge-injection step: (\Delta V=Q_{inj}/C_{node});
- RC settling of the switch node and ADC input;
- amplifier stability with switch ON/OFF capacitance;
- feedthrough during TX edge and flyback;
- leakage-induced offset at the highest node impedance;
- switch behavior when analog supply is absent and TX transient remains.

The RX readiness condition must be based on the measured residual baseline and noise band after the entire protection + switch + amplifier chain. It must not be defined solely by tON/tOFF.

## Official vendor references

- TI CD4066B: https://www.ti.com/product/CD4066B
- TI TS5A3166-Q1: https://www.ti.com/product/TS5A3166-Q1
- TI TS5A3166 3.3V electrical characteristics: https://www.ti.com/lit/ds/symlink/ts5a3166.pdf
- TI TMUX1101: https://www.ti.com/product/TMUX1101
- TI TMUX1101 datasheet: https://www.ti.com/lit/ds/symlink/tmux1101.pdf

**Project boundary:** no physical inventory; no purchase or approval; no KiCad circuit/PCB; production TX remains locked.


## Charge-injection / baseline-settling sensitivity

The new independent model `simulation/rx_recovery/switch_charge_injection_budget.py` uses:
[
\Delta V=|Q_{inj}|/C_{node},\qquad \tau=R_{source}C_{node}
]
and estimates the time for the injected step to fall below half an LSB of a 3.3V, 12-bit converter.

Across 72 combinations of the two candidate switches, 100Ω–100kΩ assumed source resistance, 100pF–10nF external node capacitance and 1×/2×/5× charge stress:
- Initial step: 0.100–64.103mV.
- Calculated settling to 0.5 LSB (0.4028mV): 0–620.909µs.

The longest result is an intentionally severe high-R/high-C case. It does not describe the actual AFE until the switch location and Thevenin impedance are fixed. It demonstrates why a fixed 0.1–2µs analog settling assumption must not be finalized yet. The charge injection anchors are typical values rather than guaranteed maxima; the 2×/5× values are sensitivity multipliers, not published limits.

The charge-injection model is separate from the 720-case flyback budget. Do not add its time mechanically to the flyback range: the final integrated circuit model must avoid double-counting any common node capacitance, source resistance or amplifier settling.
