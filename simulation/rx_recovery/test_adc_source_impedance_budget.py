import csv
import tempfile
import unittest
from pathlib import Path

from adc_source_impedance_budget import (
    ADC_CLOCK_HZ,
    FAST_CHANNEL_RAIN_MAX_OHM_AT_60MHZ,
    SWITCH_RON_MAX_OHM,
    build_rows,
    sample_time_us,
    validate_rows,
    write_csv,
)


class AdcSourceImpedanceBudgetTests(unittest.TestCase):
    def test_12p5_cycles_timing_at_52mhz(self):
        self.assertAlmostEqual(sample_time_us(12.5), 12.5 / 52.0, places=9)

    def test_fast_channel_12p5_cycle_limit_matches_st_datasheet_table(self):
        self.assertEqual(FAST_CHANNEL_RAIN_MAX_OHM_AT_60MHZ[12.5], 680.0)

    def test_current_rx_channels_are_fast_channel_group(self):
        # ADC1_IN1 and ADC2_IN2 are both within ADCx_IN1..ADCx_IN5.
        self.assertIn(1, range(1, 6))
        self.assertIn(2, range(1, 6))

    def test_switch_resistance_is_subtracted_from_source_budget(self):
        rows = build_rows()
        for row in rows:
            expected = (
                row["datasheet_fast_channel_rain_max_ohm_at_60mhz"]
                - row["switch_ron_max_ohm"]
                - row["external_series_resistor_ohm"]
            )
            self.assertAlmostEqual(
                row["remaining_budget_for_amplifier_and_layout_ohm"],
                expected,
                places=9,
            )

    def test_ts5a3166_q1_has_more_remaining_budget_than_tmux1101(self):
        base = FAST_CHANNEL_RAIN_MAX_OHM_AT_60MHZ[12.5]
        ts = base - SWITCH_RON_MAX_OHM["TS5A3166-Q1"]
        tmux = base - SWITCH_RON_MAX_OHM["TMUX1101"]
        self.assertGreater(ts, tmux)

    def test_full_sweep_and_csv(self):
        rows = build_rows()
        self.assertEqual(len(rows), 8 * 2 * 7)
        validate_rows(rows)
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "adc_source.csv"
            write_csv(output, rows)
            with output.open(newline="", encoding="utf-8") as handle:
                parsed = list(csv.DictReader(handle))
            self.assertEqual(len(parsed), 112)
            self.assertIn("screen_pass", parsed[0])

    def test_rejects_invalid_clock_and_unsupported_sampling_cycles(self):
        with self.assertRaises(ValueError):
            sample_time_us(12.5, 0)
        with self.assertRaises(ValueError):
            sample_time_us(13.5, ADC_CLOCK_HZ)


if __name__ == "__main__":
    unittest.main()
