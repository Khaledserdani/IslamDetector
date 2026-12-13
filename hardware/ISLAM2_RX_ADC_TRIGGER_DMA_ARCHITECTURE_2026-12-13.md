# ISLAM 2 — RX ADC trigger / dual-mode / DMA architecture audit

Date: 2026-12-13  
Target: STM32G474RE, LQFP64  
Status: peripheral capability and timing architecture checked against ST documentation; no register-level firmware or hardware validation yet.

## 1. Proposed channel separation retained from the pin audit

| Signal | Candidate pin | ADC channel | Intended role |
|---|---|---|---|
| RX A | PA0 | ADC1_IN1 | Main receive channel |
| RX B | PA1 | ADC2_IN2 | Simultaneous companion/reference receive channel |
| TX current monitor | PB1 | ADC3_IN1 | Separate TX/flyback observation; not the fast overcurrent trip |

PB1 is also the candidate COMP1 input for the internal comparator route, so its analog network must be designed as a shared Kelvin/current-sense node with the loading and mux interactions explicitly reviewed. ADC3 is for logging/analysis and must not become the primary hardware shutdown path.

This table preserves the earlier pin conflict resolution: PA1 is reserved for RX B and is not reused as the TX shunt input.

## 2. ADC1 + ADC2 receive pair

The preferred acquisition mode remains **dual regular simultaneous**:
- ADC1 acts as master and ADC2 as slave.
- Each ADC has a one-channel regular sequence for its own RX input.
- Both conversions start from the same external trigger event.
- Use equal sequence lengths and compatible resolution/sampling configuration.
- For 12-bit resolution, RM0440 documents the common data register path and the MDMA setting that transfers both half-words through ADCx_CDR.

This gives two synchronized samples for the RX analysis window. It is not a claim that the analog channels have identical gain, phase, or delay; those must be calibrated and verified.

## 3. ADC3 TX monitor must be separately scheduled

ADC3 operates independently from the ADC1/ADC2 dual pair. The first firmware implementation should keep its TX/flyback monitor trigger on a distinct HRTIM ADC trigger event and avoid overlapping the RX pair until the analog/digital crosstalk and ADC interaction are measured.

RM0440 Table 67 maps HRTIM ADC trigger outputs to regular and injected trigger inputs for ADC1/2 and ADC3/4/5. This provides independent trigger choices; it does not automatically schedule or arbitrate them. Firmware must explicitly prevent unwanted overlap and check EOC/EOSMP/overrun state.

## 4. HRTIM-triggered acquisition sequence

Candidate sequence, without locking an exact timer compare or trigger number yet:

1. The safety state machine confirms flyback complete and AFE recovery criteria.
2. The high-gain path is enabled and its physical READY feedback becomes true.
3. HRTIM emits one selected regular ADC trigger event.
4. ADC1 and ADC2 convert simultaneously in dual regular mode.
5. DMA transfers the 32-bit ADC common data register result, or an explicitly reviewed two-DMA arrangement is used.
6. Firmware validates both channel words, ADC overrun/error flags, DMA completion, sequence index and trigger timestamp before marking the RX window complete.
7. A separate HRTIM trigger is reserved for ADC3 TX-current logging, outside the RX-pair acquisition in the first release.
8. Repeat for four analysis windows; a fifth window is kept distinct for user confirmation rather than being silently treated as another automatic analysis window.

HRTIM supports multiple ADC trigger outputs whose source events are programmed in HRTIM_ADC1R…HRTIM_ADC4R and HRTIM_ADCER. Timer compare events can therefore place sampling at a chosen phase. The exact compare event, trigger output and ADC EXTSEL bits remain unselected until the TX/flyback waveform and analog recovery envelope are closed.

## 5. Timing reference used by the RX sweep

For STM32G474 operation with several ADCs active in single-ended mode and VDDA at least 2.7V, the datasheet specifies a maximum ADC clock of 52MHz. The ADC supports sampling times from 2.5 to 640.5 ADC clock cycles. RM0440 gives 12.5 SAR cycles for 12-bit conversion.

The timing sweep therefore uses:
- ADC clock: 52MHz.
- Sampling phase: 12.5 cycles = 0.240385µs.
- 12-bit SAR phase: 12.5 cycles = 0.240385µs.
- Total pair conversion period: 25 cycles = 0.480769µs.

This is a transparent calculation, not an established configuration. The 12.5-cycle sample choice is a starting condition only. Final SMP must be derived from the selected amplifier output impedance, any series isolation resistor, ADC input capacitance, external filter capacitance, signal-step size, and the required fraction of an LSB. ST AN5346 explicitly warns that source impedance and amplifier speed determine the needed sampling time.

## 6. Required firmware checks before implementation is considered complete

- ADC1 and ADC2 are configured as a valid dual regular simultaneous pair, with one conversion per sequence.
- Channel selection matches the actual package pins and analog pin mux.
- Both ADCs use the intended resolution, alignment and sample-time settings.
- ADC12 common mode is set to regular simultaneous and MDMA/CDR packing is explicitly tested.
- DMA buffer width, alignment, circular/normal mode, transfer count and sequence index are tested.
- HRTIM regular trigger source and ADC EXTSEL route agree with RM0440 tables.
- ADC3 uses a distinct trigger and its own DMA/data ownership; no hidden reuse of ADC1/ADC2 state.
- ADC overrun, missed trigger, DMA error, incomplete pair, stale buffer and out-of-order sequence all become faults.
- Trigger timestamps are captured from timer count or a synchronized counter, not inferred from RTOS/task arrival time.
- AFE READY criteria are real measured feedback, not just expiry of a fixed delay.
- Fault-injection verifies that a failed RX acquisition cannot re-arm TX without the normal recovery and explicit re-arm path.

## 7. Boundaries

- No ADC register-level configuration has been committed by this audit.
- No CubeMX project, peripheral initialization or DMA implementation was present in the portable safety state machine.
- No STM32 hardware is in project inventory, and no scope/bench data exists.
- ADC1/ADC2 dual-mode timing and DMA packing have not been tested on silicon.
- ADC3 trigger separation is a conservative scheduling proposal, not a verified cross-talk result.
- TX stays locked in production; no HRTIM route, pinout or component is approved.
- The current RX recovery CSV remains conditional sensitivity analysis only.

## 8. Official ST references

1. STM32G474RE datasheet, DS12288 Rev 6, ADC characteristics (52MHz multiple-ADC single-ended condition):  
   https://www.st.com/resource/en/datasheet/stm32g474re.pdf
2. STM32G4 reference manual RM0440 Rev 9, §21.4.12 and §21.4.16 (sampling-time choices and conversion timing):  
   https://www.st.com/resource/en/reference_manual/dm00355726.pdf
3. RM0440, ADC dual-mode operation and DMA common data register (ADCx_CDR / MDMA):  
   https://www.st.com/resource/en/reference_manual/dm00355726.pdf
4. RM0440, §28.3.20, HRTIM ADC triggers and trigger-source routing:  
   https://www.st.com/resource/en/reference_manual/dm00355726.pdf
5. ST AN5346, STM32G4 ADC use tips and recommendations (source impedance, buffer settling and multiple ADC operation):  
   https://www.st.com/content/st_com/en/technical-documents/an5346-stm32g4-adc-use-tips-and-recommendations-stmicroelectronics.html

**Decision:** keep the architectural allocation ADC1/ADC2 for synchronized RX and ADC3 for separately triggered TX monitoring. Do not write production peripheral register code until the analog source impedance, recovery-ready condition, HRTIM trigger phase and error handling are specified.


## ADC source-impedance constraint from DS12288 Rev 6

A further package/channel-level check closed an important missing condition. PA0/ADC1_IN1 and PA1/ADC2_IN2 are both in the fast-channel group because ST defines ADCx_IN1 through ADCx_IN5 as fast channels (Table 67 footnote 3).

For 12-bit fast channels, ST Table 67 lists maximum external input resistance (R_{AIN}) at the 60MHz reference:
- 6.5 sample cycles: 330Ω.
- 12.5 sample cycles: 680Ω.
- 24.5 sample cycles: 1.5kΩ.
- 47.5 sample cycles: 2.2kΩ.
- 92.5 sample cycles: 4.7kΩ.

The selected timing scenario uses 12.5 cycles at 52MHz, which is 0.240385µs. The published Table 67 value at 60MHz is 0.208333µs; comparing to the 60MHz resistance limit while clocking at 52MHz is a conservative first screen, not a full analog settling proof. For this scenario the **total external source resistance seen by each ADC input** must fit within 680Ω under ST's stated table conditions.

Subtracting only each candidate switch's maximum ON resistance leaves:
- TS5A3166-Q1: 680−1.5 = 678.5Ω for amplifier output impedance + series resistor + interconnect.
- TMUX1101: 680−9.8 = 670.2Ω for those remaining terms.

These are budget ceilings, not target resistor recommendations. The AFE output stage must drive the 5pF internal sample-and-hold capacitor and PCB/pad capacitance, while meeting the accuracy and settling requirements. ST AN5346 explicitly says source impedance and buffer speed must be considered when choosing sample time.

The new `simulation/rx_recovery/adc_source_impedance_budget.py` checks 112 combinations of sample cycle, switch and external series resistor. Its CI should pass before this screen is called complete. The 100Ω–100kΩ switch-node sweep in the separate charge-injection model is not an ADC-drive recommendation: high-impedance switch nodes must be buffered before directly driving the ADC, or the ADC sampling time/source network must be redesigned and rechecked.
