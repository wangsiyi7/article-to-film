"""Offline checks. Run with python -B cases/first-nostalgia/test_case.py."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import case


class TestStudy(unittest.TestCase):
    def setUp(self):
        self.t = case.read("timeline.json")
        self.s = case.read("sound.json")
        self.m = case.read("metrics.json")

    def test_reference(self):
        receipt = case.check(self.t, self.s, self.m)
        self.assertEqual(receipt["frames"], 7968)
        self.assertEqual(receipt["third_beat_delta_db"], -13.96)

    def test_bad_frame_range(self):
        self.t["shots"][8]["start_frame"] += 1
        with self.assertRaisesRegex(ValueError, "range S09"):
            case.check(self.t, self.s, self.m)

    def test_cue_crossing_a_cut(self):
        def ids(i):
            return [c["id"] for c in case.card(
                self.t, self.s, self.t["shots"][i-1])["voice"]]
        self.assertEqual(ids(9), [])
        self.assertEqual(ids(10), [5, 6])
        self.assertEqual(ids(11), [6, 7, 8])
        self.assertEqual(self.m["shots"][10]["voice_cues"], 2)

    def test_cross_check_audio(self):
        self.s["envelope"]["S26"][101] = -1.0
        with self.assertRaisesRegex(ValueError, "RMS S26"):
            case.check(self.t, self.s, self.m)

    def test_parallel_time_is_not_wall_time(self):
        self.m["timing"]["coverage_by_concurrent_frames_ms"]["2"] -= 2000
        with self.assertRaisesRegex(ValueError, "frame coverage"):
            case.check(self.t, self.s, self.m)

    def test_rain_transfer(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "rain"
            report = case.exercise(path)
            self.assertEqual(report["seconds"], 11)
            rows = json.loads((path / "shots.json").read_text(encoding="utf-8"))
            self.assertEqual([r["seconds"] for r in rows], [4, 3, 4])
            self.assertTrue(all(r["prompt"] and r["sound"] and r["cut"] for r in rows))
            if case.HERE == case.REPO / "cases" / "first-nostalgia":
                source = (case.REPO / "examples/rain.txt").read_text(encoding="utf-8-sig")
                self.assertEqual("".join(r["text"] for r in rows), "".join(source.split()))

    def test_export(self):
        with tempfile.TemporaryDirectory() as temp:
            destination = Path(temp) / "study 练习"
            case.export(self.t, destination)
            self.assertEqual(list((destination / "clips").iterdir()), [])
            cards = json.loads((destination / "shots.json").read_text(encoding="utf-8"))
            dialog = json.loads((destination / "study-dialog.json").read_text(encoding="utf-8"))
            self.assertEqual(len(cards), 38)
            self.assertEqual(len(dialog), 38)
            self.assertEqual(cards[25]["id"], "S026")
            self.assertEqual(cards[25]["case_id"], "S26")
            self.assertEqual(dialog[25][:2], [209, 217])
            self.assertEqual(dialog[-1][1], 332)
            with self.assertRaisesRegex(ValueError, "unused directory"):
                case.export(self.t, destination)
            cli = case.REPO / "film.py"
            if (cli.exists() and case.HERE == case.REPO / "cases" / "first-nostalgia"
                    and (case.REPO / "AGENTS.md").exists()):
                subprocess.run([sys.executable, "-B", str(cli), "flow", str(destination)],
                               capture_output=True, check=True)
                text = (destination / "flow.txt").read_text(encoding="utf-8")
                self.assertEqual(text.count("--- S"), 38)
                self.assertIn("clips/S009.mp4", text)


if __name__ == "__main__":
    unittest.main()
