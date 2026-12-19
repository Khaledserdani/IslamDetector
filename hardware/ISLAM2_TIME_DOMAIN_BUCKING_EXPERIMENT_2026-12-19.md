# ISLAM 2 — Time-Domain Bucking behavioral screen (revision 2)

## Purpose
This isolated experiment models the preferred third path: subtracting a synthetic
reference decay from the receive waveform before high gain. It remains reversible
and does not modify production TX/RX safety or the existing recovery/reset path.

## Revision 2 improvement
The first screen's matched-pair target subtraction preserved the target term
algebraically by construction. It therefore could not establish physical target
retention. This revision instead computes both analog-like outputs independently,
then applies a finite output headroom clamp to each and calculates their difference.
The same offset, drift and deterministic noise sample are applied to each matched
pair. Reference amplitude/gain and decay-time mismatch leave a visible residual.

## Model outputs
For each analysis time, including the four analysis windows and fifth confirmation:
- no-target output after reference subtraction and headroom clamp;
- target-present output under the same offset/drift/noise conditions;
- measured target delta and ideal target contribution;
- retention ratio (measured delta / ideal contribution);
- saturation flag and remaining no-target headroom margin.

Use the model to sweep reference amplitude/gain, reference time constant,
offset, drift, deterministic noise, target amplitude/time constant and output
headroom. A retention ratio below one indicates loss in this behavioral model;
it is not a measured detector sensitivity.

## Required next comparison
Run the conventional receive path, existing recovery/reset path, and bucking path
against identical synthetic coil waveforms and matched target/no-target pairs.
Report all five windows, worst-case no-target residual, saturation, minimum
headroom margin, retention and sensitivity to mismatch. Do not tune/calibrate
the reference while a possible target is present.

## Limits and safety
This is deterministic reduced-order behavioral Python, not ngspice, a vendor
op-amp/switch macromodel, electromagnetic soil/metal simulation, measured AFE,
or hardware evidence. The headroom clamp is an abstract output limit, not a
specific amplifier specification. It does not model switch charge injection,
recovery dynamics, parasitic coupling, clamp-tail behavior, temperature
coefficients or PCB layout. No component values, gyrator topology, BOM, KiCad
schematic, purchase or production enablement are authorized by this experiment.
Keep TX fail-closed and retain the previous recovery path unless later evidence
shows a robust improvement.


## Revision 3 addition — finite-output bucking-stage surrogate
The three-path deck builder no longer uses an ideal unity-gain dependent source
as the final subtraction output. It now represents the output with:
- explicit gain and offset placeholders;
- a finite series output resistance and output load capacitance;
- upper/lower diode clamps referenced to RX mid-bias;
- the existing synthetic exponential reference input.

The runner records the output-model placeholders in each Bucking CSV row. The
initial defaults (1 kΩ, 1 nF, ±0.35 V clamp, unity gain, zero offset) are only a
reproducible structural/sensitivity starting point; they are not component
choices, measured amplifier limits, or accepted operating conditions. The clamp
is a simple diode surrogate and its knee includes diode-model behavior.

This addition improves the behavioral topology but is not yet a completed
analog model. It does not include vendor op-amp dynamics, slew rate, input
common-mode limits, output-current foldback, broadband noise, temperature
drift, switch charge injection at the subtractor, or PCB coupling. The offset
parameter is exposed for later stress testing; its default zero must not be
read as a noise-free hardware claim. The full runner has not been executed in
ngspice, so no performance or headroom result is claimed.


The three-path runner also records the synthetic subtractor's output minimum and
maximum and peak current through each swing-clamp branch. The general ngspice
result parser accepts these as optional measurements, so conventional and
active-reset decks remain compatible and leave Bucking-only fields blank.
Focused tests cover extraction of these optional values; this proves parsing
logic only, not that ngspice generated a physically valid trace.


## Measurement reference correction
The bucking output minimum and maximum are now measured relative to RX mid-bias (BUCKED_RX minus RX_BIAS), rather than as absolute ground-referenced node voltages. This makes the recorded values directly comparable with the declared positive and negative swing bounds. Clamp-current measurements remain separate.


## Reference polarity sweep
The synthetic bucking reference now has an explicit polarity input constrained
to -1 or +1. The three-path comparison sweeps both polarities for every
amplitude/tau corner and records the chosen sign in the CSV. This avoids
assuming that the measured coil decay has the same sign as an arbitrarily
positive reference. Neither polarity is preselected; the measured no-target
coil waveform must ultimately determine which sign is physically appropriate.
