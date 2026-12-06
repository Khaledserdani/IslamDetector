import unittest

from mono_spiral_transient import Coil, Pulse, Target, simulate, window_peak_abs


class CoupledTransientTests(unittest.TestCase):
    def setUp(self):
        self.coil = Coil()
        # Explicit synthetic test scenario only; these are not device settings.
        self.pulse = Pulse(
            voltage_v=1.0,
            on_time_s=100e-6,
            clamp_resistance_ohm=20.0,
            driver_series_resistance_ohm=0.1,
            time_step_s=0.5e-6,
        )

    def test_zero_mutual_coupling_gives_zero_rx(self):
        target = Target(0.05, 20e-6, 0.0)
        rows = simulate(self.coil, target, self.pulse)
        self.assertEqual(window_peak_abs(rows, 0.0, 1e-3), 0.0)

    def test_nonzero_coupling_gives_finite_rx(self):
        target = Target(0.05, 20e-6, 5e-6)
        rows = simulate(self.coil, target, self.pulse)
        peak = max(abs(row.get("rx_voltage_v", 0.0)) for row in rows)
        self.assertGreater(peak, 0.0)
        self.assertTrue(peak < float("inf"))

    def test_target_current_decays_after_isolation(self):
        target = Target(0.05, 20e-6, 5e-6)
        rows = simulate(self.coil, target, self.pulse)
        rx_rows = [r for r in rows if r["phase"] == 2.0]
        self.assertGreater(len(rx_rows), 2)
        self.assertGreater(abs(rx_rows[0]["target_current_a"]),
                           abs(rx_rows[-1]["target_current_a"]))

    def test_rejects_nonphysical_mutual_inductance(self):
        target = Target(0.05, 20e-6, 100e-6)
        with self.assertRaises(ValueError):
            simulate(self.coil, target, self.pulse)

    def test_rx_sample_gate_honours_configured_relative_window(self):
        target = Target(0.05, 20e-6, 5e-6)
        pulse = Pulse(
            voltage_v=1.0,
            on_time_s=100e-6,
            clamp_resistance_ohm=20.0,
            sample_start_s=30e-6,
            sample_stop_s=90e-6,
            time_step_s=0.5e-6,
        )
        rows = simulate(self.coil, target, pulse)
        rx_rows = [r for r in rows if r["phase"] == 2.0]
        self.assertFalse(rx_rows[0]["rx_sample_active"])
        active = [r for r in rx_rows if r["rx_sample_active"]]
        self.assertGreater(len(active), 0)
        self.assertGreaterEqual(active[0]["rx_elapsed_s"], 30e-6)
        self.assertLessEqual(active[-1]["rx_elapsed_s"], 90e-6)
        self.assertGreater(window_peak_abs(rows, 0.0, float("inf")), 0.0)

    def test_rx_window_peak_is_zero_outside_rx_phase(self):
        target = Target(0.05, 20e-6, 5e-6)
        rows = simulate(self.coil, target, self.pulse)
        self.assertEqual(window_peak_abs(rows, 0.0, 1e-9), 0.0)

    def test_afe_recovery_blanks_rx_and_target_current_decays(self):
        target = Target(0.05, 20e-6, 5e-6)
        pulse = Pulse(
            voltage_v=1.0,
            on_time_s=100e-6,
            clamp_resistance_ohm=20.0,
            sample_start_s=5e-6,
            sample_stop_s=80e-6,
            afe_recovery_s=40e-6,
            time_step_s=0.5e-6,
        )
        rows = simulate(self.coil, target, pulse)
        recovery = [row for row in rows if row["phase"] == 1.5]
        rx_rows = [row for row in rows if row["phase"] == 2.0]
        self.assertGreater(len(recovery), 0)
        self.assertTrue(all(not row["rx_sample_active"] for row in recovery))
        self.assertTrue(all("rx_voltage_v" not in row for row in recovery))
        self.assertLess(
            abs(recovery[-1]["target_current_a"]),
            abs(recovery[0]["target_current_a"]),
        )
        self.assertGreater(len(rx_rows), 0)
        self.assertGreaterEqual(
            rx_rows[0]["time_s"] - recovery[-1]["time_s"], 0.0
        )
        active = [row for row in rx_rows if row["rx_sample_active"]]
        self.assertGreater(len(active), 0)
        self.assertGreaterEqual(active[0]["rx_elapsed_s"], pulse.sample_start_s)


    def test_pulse_requires_explicit_voltage_width_and_clamp_resistance(self):
        with self.assertRaises(ValueError):
            simulate(self.coil, Target(0.05, 20e-6, 5e-6), Pulse())

    def test_energy_accounting_is_present_monotonic_and_nonnegative(self):
        target = Target(0.05, 20e-6, 5e-6)
        rows = simulate(self.coil, target, self.pulse)
        final = rows[-1]
        for key in (
            "source_energy_j",
            "coil_copper_energy_j",
            "driver_series_energy_j",
            "clamp_resistor_energy_j",
            "target_dissipation_j",
        ):
            self.assertGreaterEqual(final[key], 0.0)
            values = [row[key] for row in rows]
            self.assertTrue(all(b >= a for a, b in zip(values, values[1:])))
        self.assertGreater(final["source_energy_j"], 0.0)
        self.assertGreater(final["clamp_resistor_energy_j"], 0.0)
        self.assertGreater(final["target_dissipation_j"], 0.0)


    def test_energy_estimates_converge_under_time_step_refinement(self):
        target = Target(0.05, 20e-6, 5e-6)
        coarse_pulse = Pulse(
            voltage_v=self.pulse.voltage_v,
            on_time_s=self.pulse.on_time_s,
            clamp_resistance_ohm=self.pulse.clamp_resistance_ohm,
            driver_series_resistance_ohm=self.pulse.driver_series_resistance_ohm,
            sample_start_s=self.pulse.sample_start_s,
            sample_stop_s=self.pulse.sample_stop_s,
            afe_recovery_s=self.pulse.afe_recovery_s,
            time_step_s=self.pulse.time_step_s / 4.0,
        )
        refined_pulse = Pulse(
            voltage_v=self.pulse.voltage_v,
            on_time_s=self.pulse.on_time_s,
            clamp_resistance_ohm=self.pulse.clamp_resistance_ohm,
            driver_series_resistance_ohm=self.pulse.driver_series_resistance_ohm,
            sample_start_s=self.pulse.sample_start_s,
            sample_stop_s=self.pulse.sample_stop_s,
            afe_recovery_s=self.pulse.afe_recovery_s,
            time_step_s=self.pulse.time_step_s / 8.0,
        )
        coarse = simulate(self.coil, target, coarse_pulse)[-1]
        refined = simulate(self.coil, target, refined_pulse)[-1]
        for key in ("source_energy_j", "coil_copper_energy_j",
                    "clamp_resistor_energy_j", "target_dissipation_j"):
            scale = max(abs(refined["source_energy_j"]), 1e-15)
            normalized_error = abs(coarse[key] - refined[key]) / scale
            self.assertLess(
                normalized_error, 1e-2,
                msg=f"{key} error normalized to source energy={normalized_error}",
            )


    def test_tvs_like_clamp_records_absorbed_energy_and_voltage_estimate(self):
        target = Target(0.05, 20e-6, 5e-6)
        pulse = Pulse(
            voltage_v=1.0,
            on_time_s=100e-6,
            clamp_voltage_v=5.0,
            driver_series_resistance_ohm=0.1,
            time_step_s=0.25e-6,
        )
        rows = simulate(self.coil, target, pulse)
        clamp_rows = [row for row in rows if row["phase"] == 1.0]
        self.assertGreater(len(clamp_rows), 0)
        self.assertTrue(all(row["ideal_low_side_vds_estimate_v"] == 6.0
                            for row in clamp_rows))
        self.assertGreater(rows[-1]["tvs_absorbed_energy_j"], 0.0)
        self.assertEqual(rows[-1]["clamp_resistor_energy_j"], 0.0)

    def test_clamp_model_requires_exactly_one_representation(self):
        target = Target(0.05, 20e-6, 5e-6)
        with self.assertRaises(ValueError):
            simulate(self.coil, target, Pulse(
                voltage_v=1.0, on_time_s=100e-6
            ))
        with self.assertRaises(ValueError):
            simulate(self.coil, target, Pulse(
                voltage_v=1.0, on_time_s=100e-6,
                clamp_resistance_ohm=20.0, clamp_voltage_v=5.0
            ))

    def test_negative_afe_recovery_is_rejected(self):
        pulse = Pulse(
            voltage_v=1.0, on_time_s=100e-6,
            clamp_resistance_ohm=20.0, afe_recovery_s=-1e-6
        )
        with self.assertRaises(ValueError):
            pulse.validate()


if __name__ == "__main__":
    unittest.main()
