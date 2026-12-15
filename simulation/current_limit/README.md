# ISLAM 2 TX protection comparison lab

This folder contains a reproducible screening pipeline for the preliminary 5 A TX current-limit decision.

## Pipeline

1. `compare_tx_current_limit.py` compares the STM32G474 DAC3/COMP1 direct-shunt baseline with INA310A-Q1 A1–A5 variants. It applies the datasheet gain-specific RTI offset limits, maximum offset drift, gain error, comparator threshold range, and explicit passive-tolerance assumptions.
2. `run_tx_protection_spice.py` reads the worst-case late-trip thresholds from the CSV and runs behavioural ngspice cutoff cases for the electrically feasible INA310A configurations at 1.20/1.35/1.50 µs total delay assumptions.
3. The existing simulation workflow runs the Mono PI TX clamp deck and its 45-case pulse/loop/clamp sweep in the same CI job.

## Model boundaries

- The INA310A circuit is a behavioural comparator/latch approximation, not a TI vendor macromodel.
- The RL coil uses the current first-order design candidate values; measured coil/cable/PCB parasitics are unavailable.
- Shunt ±1%, divider-ratio ±0.1%, and downstream delays are engineering placeholders, not purchased-part specifications.
- TI's 1 µs propagation-delay statement is a reference, not a guaranteed upper bound for the complete detector shutdown chain.
- HRTIM, gate driver, MOSFET, and physical current commutation are represented only by the assumed total-delay block in this first screening stage.
- No result from this lab approves a shunt, comparator, MOSFET, TVS, PCB, or BOM.

## Run locally

```bash
python3 simulation/current_limit/compare_tx_current_limit.py --self-test --out-dir /tmp/islam2-current-limit-lab
python3 simulation/current_limit/run_tx_protection_spice.py /tmp/islam2-current-limit-lab/tx_current_limit_comparison.csv /tmp/islam2-current-limit-lab/tx_protection_spice_results.csv
```

The second command requires ngspice. CI installs and runs it automatically.


## Additional direct COMP1/DAC3 screen — larger low-side shunt

`compare_comp1_large_shunt.py` compares 47/68/82/100mΩ shunts and 4.3–4.6A nominal thresholds using the existing conservative 13.03mV DAC+COMP error budget. It includes shunt tolerance, supply/coil worst-case corners, shunt pulse drop/power, and the maximum threshold-to-current-stop delay before a 5A RL screen is exceeded.

This is a first-order alternative study, not a component selection or hardware proof. The internal COMP1/HRTIM path, DAC accuracy, Kelvin shunt layout, filter delay, gate driver, MOSFET turn-off and bench correlation remain open.

Run locally:

```bash
python3 simulation/current_limit/compare_comp1_large_shunt.py --self-test
python3 -m unittest -v simulation/current_limit/test_comp1_large_shunt.py
```
