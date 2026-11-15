"""Partial synthetic captures exercise missing/null handling, not physical hardware."""
from collections import Counter
from contextlib import closing, redirect_stderr, redirect_stdout
import csv
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from naseem.cli import main
from naseem.config import load_config
from naseem.engine import RuleEngine
from naseem.model import SENSORS, parse_line
from naseem.simulate import make_packet, SCENARIOS, SENSOR_PROFILES


PARTIAL = ("sgp30", "sgp30-pms7003")


class PartialSimulationTests(unittest.TestCase):
    def test_absent_channels_stay_missing_null_for_every_scenario(self):
        for profile in PARTIAL:
            for scenario in SCENARIOS:
                engine = RuleEngine(load_config())
                for index in range(72):
                    with self.subTest(profile=profile, scenario=scenario, index=index):
                        packet = make_packet(index, scenario, sensors=profile)
                        reading = parse_line(json.dumps(packet))
                        self.assertEqual(reading.source, "synthetic")
                        self.assertEqual(reading.sequence, index)
                        self.assertEqual(reading.uptime_ms, index * 5000)
                        for sensor, fields in SENSORS.items():
                            if sensor not in SENSOR_PROFILES[profile]:
                                self.assertEqual(packet["sensor_status"][sensor], "missing")
                                self.assertTrue(all(packet["readings"][field] is None for field in fields))
                        result = engine.evaluate(reading)
                        self.assertNotEqual(result.prototype_status, "NORMAL")
                        self.assertNotEqual(result.data_quality, "VALID")

    def test_stable_warmed_partial_setup_is_unknown(self):
        for profile in PARTIAL:
            packet = make_packet(10, "stable", sensors=profile)
            result = RuleEngine(load_config()).evaluate(parse_line(json.dumps(packet)))
            self.assertEqual((result.prototype_status, result.data_quality), ("UNKNOWN", "PARTIAL"))
            self.assertTrue(any("bme280: missing" in reason for reason in result.reasons))
            self.assertTrue(any("mq7: missing" in reason for reason in result.reasons))

    def test_high_active_signal_remains_high_with_partial_quality(self):
        for profile in PARTIAL:
            packet = make_packet(10, "high", sensors=profile)
            result = RuleEngine(load_config()).evaluate(parse_line(json.dumps(packet)))
            self.assertEqual((result.prototype_status, result.data_quality), ("HIGH", "PARTIAL"))
        # SGP-only has no PM readings to support an elevated classification.
        packet = make_packet(10, "high", sensors="sgp30")
        packet["readings"].update(tvoc_ppb=100, eco2_ppm=500)
        result = RuleEngine(load_config()).evaluate(parse_line(json.dumps(packet)))
        self.assertEqual((result.prototype_status, result.data_quality), ("UNKNOWN", "PARTIAL"))

    def test_warmup_is_preserved_only_for_enabled_sensors(self):
        for profile in PARTIAL:
            early = make_packet(0, sensors=profile)
            self.assertEqual(early["sensor_status"]["sgp30"], "warming_up")
            self.assertIsNone(early["readings"]["tvoc_ppb"])
            self.assertIsNone(early["readings"]["eco2_ppm"])
            self.assertEqual(early["sensor_status"]["pms7003"],
                             "missing" if profile == "sgp30" else "warming_up")
            result = RuleEngine(load_config()).evaluate(parse_line(json.dumps(early)))
            self.assertEqual((result.prototype_status, result.data_quality), ("UNKNOWN", "WARMING_UP"))
            at_fifteen = make_packet(3, sensors=profile)
            self.assertEqual(at_fifteen["sensor_status"]["sgp30"], "ok")
            if profile == "sgp30-pms7003":
                self.assertEqual(at_fifteen["sensor_status"]["pms7003"], "warming_up")
                self.assertEqual(make_packet(6, sensors=profile)["sensor_status"]["pms7003"], "ok")

    def test_default_all_sensor_demo_keeps_previous_behavior(self):
        engine = RuleEngine(load_config())
        counts = Counter()
        for index in range(72):
            packet = make_packet(index)
            self.assertEqual(packet, make_packet(index, sensors="all"))
            counts[engine.evaluate(parse_line(json.dumps(packet))).prototype_status] += 1
        self.assertEqual(counts, {"UNKNOWN": 12, "NORMAL": 45, "WATCH": 9, "HIGH": 6})
        stable = make_packet(10, "stable")
        self.assertEqual(stable["sensor_status"], dict.fromkeys(SENSORS, "ok"))
        self.assertEqual(stable["readings"]["mq7_adc_raw"], 420)

    def test_unknown_profile_rejected_by_api_and_cli_before_files(self):
        for profile in ("mq7", "other-dust", "", None, []):
            with self.subTest(profile=profile), self.assertRaises(ValueError):
                make_packet(0, sensors=profile)
        with tempfile.TemporaryDirectory() as tmp, redirect_stderr(io.StringIO()):
            database = Path(tmp) / "must-not-create.sqlite3"
            with self.assertRaises(SystemExit) as error:
                main(["simulate", "--sensors", "other-dust", "--db", str(database)])
            self.assertEqual(error.exception.code, 2)
            self.assertFalse(database.exists())

    def test_cli_capture_replay_and_csv_preserve_availability_and_provenance(self):
        for profile in PARTIAL:
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                capture, database, replay, exported = (root / name for name in
                    ("packets.jsonl", "synthetic.sqlite3", "replay.sqlite3", "records.csv"))
                with redirect_stdout(io.StringIO()) as stdout, redirect_stderr(io.StringIO()) as stderr:
                    self.assertEqual(main(["simulate", "--sensors", profile, "--scenario", "mixed",
                                           "--samples", "72", "--db", str(database), "--jsonl", str(capture)]), 0)
                    simulated = json.loads(stdout.getvalue())
                self.assertIn("SYNTHETIC DEMO ONLY", stderr.getvalue())
                self.assertEqual((simulated["accepted"], simulated["rejected"]), (72, 0))
                self.assertNotIn("NORMAL", simulated["status_counts"])
                packets = [json.loads(line) for line in capture.read_text(encoding="utf-8").splitlines()]
                self.assertTrue(capture.read_bytes().endswith(b"\n"))
                self.assertEqual(len(packets), 72)
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                    self.assertEqual(main(["replay", str(capture), "--db", str(replay)]), 0)
                    self.assertEqual(main(["export", "--db", str(database), "--csv", str(exported)]), 0)
                histories = []
                for path, mode in ((database, "simulate"), (replay, "replay")):
                    with closing(sqlite3.connect(path)) as db:
                        self.assertEqual(db.execute("SELECT mode FROM runs").fetchone(), (mode,))
                        self.assertEqual(db.execute("SELECT count(*) FROM events").fetchone(), (0,))
                        histories.append(db.execute("SELECT sequence,source,prototype_status,data_quality,readings_json,sensor_status_json FROM records ORDER BY id").fetchall())
                self.assertEqual(histories[0], histories[1])
                with exported.open(encoding="utf-8", newline="") as handle:
                    rows = list(csv.DictReader(handle))
                self.assertEqual(len(rows), 72)
                for packet, record, row in zip(packets, histories[0], rows):
                    self.assertEqual((record[1], row["source"], packet["source"]), ("synthetic",) * 3)
                    self.assertEqual(json.loads(record[4]), packet["readings"])
                    self.assertEqual(json.loads(record[5]), packet["sensor_status"])
                    self.assertEqual(row["prototype_status"], record[2])
                    self.assertEqual(row["data_quality"], record[3])
                    for sensor, fields in SENSORS.items():
                        if sensor not in SENSOR_PROFILES[profile]:
                            self.assertEqual(row[sensor + "_status"], "missing")
                            self.assertTrue(all(row[field] == "" for field in fields))


if __name__ == "__main__":
    unittest.main()
