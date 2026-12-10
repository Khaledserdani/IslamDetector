#!/usr/bin/env python3
"""Host-side SQLite migration regression tests for Android raw_sweeps schema v1-v5.

These tests mirror the SQL in MainActivity.DetectorDb.onUpgrade and also assert
that the Java migration retains the matching version/key contract. They do not
replace an Android runtime test.
"""
from pathlib import Path
import sqlite3
import unittest

ROOT = Path(__file__).resolve().parents[1]
MAIN_ACTIVITY = ROOT / "app/src/main/java/com/islamdetector/app/MainActivity.java"


def create_readings(db: sqlite3.Connection) -> None:
    db.execute(
        "CREATE TABLE readings (id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "timestamp INTEGER NOT NULL, signal REAL NOT NULL, confidence REAL, "
        "depth REAL, calibrated INTEGER NOT NULL)"
    )


def create_raw_sweep_v5(db: sqlite3.Connection) -> None:
    db.execute(
        "CREATE TABLE IF NOT EXISTS raw_sweeps ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT,"
        "received_timestamp INTEGER NOT NULL,"
        "sequence INTEGER NOT NULL,"
        "device_timestamp_us INTEGER NOT NULL,"
        "device_info_generation INTEGER NOT NULL DEFAULT 0,"
        "bridge_session_id TEXT NOT NULL DEFAULT '0000000000000000',"
        "adc_model_id INTEGER NOT NULL,"
        "sample_format_id INTEGER NOT NULL,"
        "resolution_bits INTEGER NOT NULL,"
        "input_mode_id INTEGER NOT NULL,"
        "vref_uv INTEGER NOT NULL,"
        "profile_id INTEGER NOT NULL,"
        "profile_crc32 INTEGER NOT NULL,"
        "flags INTEGER NOT NULL,"
        "pulse_width_ns INTEGER NOT NULL,"
        "pulse_rate_hz INTEGER NOT NULL,"
        "supply_mv INTEGER NOT NULL DEFAULT 65535,"
        "tx_current_ma INTEGER NOT NULL DEFAULT 65535,"
        "temperature_centi_c INTEGER NOT NULL DEFAULT 32767,"
        "valid_mask INTEGER NOT NULL,"
        "sample_count INTEGER NOT NULL,"
        "raw_samples TEXT NOT NULL,"
        "UNIQUE(bridge_session_id, device_info_generation, sequence, device_timestamp_us))"
    )
    db.execute(
        "CREATE INDEX IF NOT EXISTS idx_raw_sweeps_time "
        "ON raw_sweeps(received_timestamp DESC)"
    )


def migrate_raw_sweeps(db: sqlite3.Connection, old_version: int) -> None:
    # Keep the branch sequence identical to DetectorDb.onUpgrade.
    if old_version < 2:
        create_raw_sweep_v5(db)
        return

    if old_version < 3:
        db.execute(
            "ALTER TABLE raw_sweeps ADD COLUMN "
            "device_info_generation INTEGER NOT NULL DEFAULT 0"
        )
        db.execute(
            "ALTER TABLE raw_sweeps ADD COLUMN supply_mv INTEGER NOT NULL DEFAULT 65535"
        )
        db.execute(
            "ALTER TABLE raw_sweeps ADD COLUMN tx_current_ma INTEGER NOT NULL DEFAULT 65535"
        )
        db.execute(
            "ALTER TABLE raw_sweeps ADD COLUMN "
            "temperature_centi_c INTEGER NOT NULL DEFAULT 32767"
        )
        old_version = 3

    if old_version < 4:
        db.execute("DROP INDEX IF EXISTS idx_raw_sweeps_time")
        db.execute("ALTER TABLE raw_sweeps RENAME TO raw_sweeps_v3")
        create_raw_sweep_v5(db)
        db.execute(
            "INSERT INTO raw_sweeps (received_timestamp,sequence,device_timestamp_us,"
            "device_info_generation,adc_model_id,sample_format_id,resolution_bits,input_mode_id,"
            "vref_uv,profile_id,profile_crc32,flags,pulse_width_ns,pulse_rate_hz,supply_mv,"
            "tx_current_ma,temperature_centi_c,valid_mask,sample_count,raw_samples) "
            "SELECT received_timestamp,sequence,device_timestamp_us,device_info_generation,"
            "adc_model_id,sample_format_id,resolution_bits,input_mode_id,vref_uv,profile_id,"
            "profile_crc32,flags,pulse_width_ns,pulse_rate_hz,supply_mv,tx_current_ma,"
            "temperature_centi_c,valid_mask,sample_count,raw_samples FROM raw_sweeps_v3"
        )
        db.execute("DROP TABLE raw_sweeps_v3")
        old_version = 4

    if old_version < 5:
        db.execute("DROP INDEX IF EXISTS idx_raw_sweeps_time")
        db.execute("ALTER TABLE raw_sweeps RENAME TO raw_sweeps_v4")
        create_raw_sweep_v5(db)
        db.execute(
            "INSERT INTO raw_sweeps (received_timestamp,sequence,device_timestamp_us,"
            "device_info_generation,bridge_session_id,adc_model_id,sample_format_id,"
            "resolution_bits,input_mode_id,vref_uv,profile_id,profile_crc32,flags,"
            "pulse_width_ns,pulse_rate_hz,supply_mv,tx_current_ma,temperature_centi_c,"
            "valid_mask,sample_count,raw_samples) "
            "SELECT received_timestamp,sequence,device_timestamp_us,device_info_generation,"
            "'0000000000000000',adc_model_id,sample_format_id,resolution_bits,input_mode_id,"
            "vref_uv,profile_id,profile_crc32,flags,pulse_width_ns,pulse_rate_hz,supply_mv,"
            "tx_current_ma,temperature_centi_c,valid_mask,sample_count,raw_samples "
            "FROM raw_sweeps_v4"
        )
        db.execute("DROP TABLE raw_sweeps_v4")


def create_legacy_database(version: int) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    create_readings(db)
    if version == 1:
        return db

    unique = (
        "UNIQUE(sequence, device_timestamp_us, device_info_generation)"
        if version >= 4
        else "UNIQUE(sequence, device_timestamp_us)"
    )
    generation_column = (
        "device_info_generation INTEGER NOT NULL DEFAULT 0,"
        if version >= 3 else ""
    )
    db.execute(
        "CREATE TABLE raw_sweeps ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, received_timestamp INTEGER NOT NULL,"
        "sequence INTEGER NOT NULL, device_timestamp_us INTEGER NOT NULL,"
        + generation_column +
        "adc_model_id INTEGER NOT NULL, sample_format_id INTEGER NOT NULL,"
        "resolution_bits INTEGER NOT NULL, input_mode_id INTEGER NOT NULL,"
        "vref_uv INTEGER NOT NULL, profile_id INTEGER NOT NULL, profile_crc32 INTEGER NOT NULL,"
        "flags INTEGER NOT NULL, pulse_width_ns INTEGER NOT NULL, pulse_rate_hz INTEGER NOT NULL,"
        "valid_mask INTEGER NOT NULL, sample_count INTEGER NOT NULL, raw_samples TEXT NOT NULL,"
        + unique + ")"
    )
    db.execute(
        "CREATE INDEX idx_raw_sweeps_time ON raw_sweeps(received_timestamp DESC)"
    )
    if version >= 3:
        db.execute(
            "ALTER TABLE raw_sweeps ADD COLUMN supply_mv INTEGER NOT NULL DEFAULT 65535"
        )
        db.execute(
            "ALTER TABLE raw_sweeps ADD COLUMN tx_current_ma INTEGER NOT NULL DEFAULT 65535"
        )
        db.execute(
            "ALTER TABLE raw_sweeps ADD COLUMN "
            "temperature_centi_c INTEGER NOT NULL DEFAULT 32767"
        )
    db.execute(
        "INSERT INTO raw_sweeps (received_timestamp,sequence,device_timestamp_us,"
        "adc_model_id,sample_format_id,resolution_bits,input_mode_id,vref_uv,profile_id,"
        "profile_crc32,flags,pulse_width_ns,pulse_rate_hz,valid_mask,sample_count,raw_samples) "
        "VALUES (1,10,100,1,1,16,1,4096000,1,123,0,20000,100,255,8,'[1,2,3,4,5,6,7,8]')"
    )
    return db


class RawSweepMigrationTests(unittest.TestCase):
    def test_all_legacy_versions_upgrade_to_v5_and_preserve_rows(self):
        expected_columns = {
            "device_info_generation", "bridge_session_id", "supply_mv",
            "tx_current_ma", "temperature_centi_c", "raw_samples",
        }
        for version in (1, 2, 3, 4):
            with self.subTest(old_version=version):
                db = create_legacy_database(version)
                try:
                    migrate_raw_sweeps(db, version)
                    columns = {
                        row[1] for row in db.execute("PRAGMA table_info(raw_sweeps)")
                    }
                    self.assertTrue(expected_columns.issubset(columns))
                    self.assertEqual(
                        db.execute("SELECT COUNT(*) FROM raw_sweeps").fetchone()[0],
                        0 if version == 1 else 1,
                    )
                    if version > 1:
                        row = db.execute(
                            "SELECT sequence, bridge_session_id, raw_samples "
                            "FROM raw_sweeps"
                        ).fetchone()
                        self.assertEqual(row, (10, "0000000000000000", "[1,2,3,4,5,6,7,8]"))
                    db.close()
                finally:
                    try:
                        db.close()
                    except sqlite3.Error:
                        pass

    def test_new_session_can_reuse_sequence_without_colliding(self):
        db = sqlite3.connect(":memory:")
        try:
            create_raw_sweep_v5(db)
            columns = (
                "received_timestamp,sequence,device_timestamp_us,device_info_generation,"
                "bridge_session_id,adc_model_id,sample_format_id,resolution_bits,input_mode_id,"
                "vref_uv,profile_id,profile_crc32,flags,pulse_width_ns,pulse_rate_hz,"
                "supply_mv,tx_current_ma,temperature_centi_c,valid_mask,sample_count,raw_samples"
            )
            values = (1, 0, 0, 1, "1111111111111111", 1, 1, 16, 1, 4096000,
                      1, 1, 0, 20000, 100, 65535, 65535, 32767, 255, 8, "[1,2,3,4,5,6,7,8]")
            placeholders = ",".join("?" for _ in values)
            db.execute(
                f"INSERT OR IGNORE INTO raw_sweeps ({columns}) VALUES ({placeholders})",
                values,
            )
            db.execute(
                f"INSERT OR IGNORE INTO raw_sweeps ({columns}) VALUES ({placeholders})",
                values,
            )
            next_session = (2, 0, 0, 1, "2222222222222222", 1, 1, 16, 1, 4096000,
                            1, 1, 0, 20000, 100, 65535, 65535, 32767, 255, 8, "[9]")
            db.execute(
                f"INSERT OR IGNORE INTO raw_sweeps ({columns}) VALUES ({placeholders})",
                next_session,
            )
            self.assertEqual(
                db.execute("SELECT COUNT(*) FROM raw_sweeps").fetchone()[0], 2
            )
        finally:
            db.close()

    def test_java_schema_version_and_session_unique_key_match(self):
        source = MAIN_ACTIVITY.read_text(encoding="utf-8")
        self.assertIn('super(c, "islam_detector.db", null, 5)', source)
        self.assertIn(
            "UNIQUE(bridge_session_id, device_info_generation, sequence, device_timestamp_us)",
            source,
        )
        self.assertIn('ALTER TABLE raw_sweeps RENAME TO raw_sweeps_v4', source)
        self.assertIn("'0000000000000000'", source)


if __name__ == "__main__":
    unittest.main()
