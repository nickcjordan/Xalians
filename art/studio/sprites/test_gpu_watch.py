"""Offline tests for the graphics-memory guard. No GPU, no Blender: the reading and the process are faked."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu_watch


class Proc:
    def __init__(self, polls, code=0):
        self.left, self.code, self.pid, self.returncode, self.stopped = polls, code, 1, None, False

    def poll(self):
        if self.returncode is None:
            self.left -= 1
            if self.left < 0:
                self.returncode = self.code
        return self.returncode


def stop(proc):
    proc.stopped, proc.returncode = True, 1


class Guard(unittest.TestCase):
    def run_with(self, readings, polls=3, code=0, limit=6000, health=None):
        values = iter(readings)
        states = iter(health or [])

        def read():
            value = next(values)
            if isinstance(value, Exception):
                raise value
            return value

        self.proc = Proc(polls, code)
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "gpu-memory.log"
            try:
                return gpu_watch.run_guarded(["render"], log, limit=limit, read=read, poll=0,
                                             start=lambda command: self.proc, stop=stop,
                                             health=lambda: next(states, None), every=0)
            finally:
                self.log = log.read_text() if log.exists() else ""

    def test_returns_the_peak(self):
        seen = self.run_with([450, 900, 2067, 2000])
        self.assertEqual(seen, dict(peakMiB=2067, maxTempC=None, minHeadroomC=None))
        self.assertFalse(self.proc.stopped)
        self.assertIn("end peak 2067", self.log)

    def test_refuses_without_a_reading(self):
        with self.assertRaisesRegex(RuntimeError, "not started"):
            self.run_with([OSError("no nvidia-smi")])
        self.assertEqual(self.proc.left, 3)

    def test_refuses_above_the_limit(self):
        with self.assertRaisesRegex(RuntimeError, "Not started"):
            self.run_with([6001])
        self.assertEqual(self.proc.left, 3)

    def test_stops_past_the_limit(self):
        with self.assertRaisesRegex(RuntimeError, "above the 6000 MiB limit"):
            self.run_with([450, 5999, 6001, 100], polls=50)
        self.assertTrue(self.proc.stopped)
        self.assertIn("stopped at 6001", self.log)

    def test_stops_when_the_reading_is_lost(self):
        with self.assertRaisesRegex(RuntimeError, "Lost the graphics memory reading"):
            self.run_with([450] + [OSError("gone")] * gpu_watch.LOST, polls=50)
        self.assertTrue(self.proc.stopped)

    def test_a_short_gap_in_readings_is_tolerated(self):
        self.assertEqual(self.run_with([450, OSError("busy"), 800, 700], polls=3)["peakMiB"], 800)
        self.assertFalse(self.proc.stopped)

    def test_a_failed_render_is_reported(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_with([450, 500, 500, 500], code=1)

    def test_temperature_is_logged_and_reported(self):
        warm = [dict(tempC=61.0, headroomC=26.0, loadPercent=98.0, watts=70.0),
                dict(tempC=74.0, headroomC=13.0, loadPercent=99.0, watts=None), None]
        seen = self.run_with([450, 900, 950, 950], health=warm)
        self.assertEqual(seen, dict(peakMiB=950, maxTempC=74.0, minHeadroomC=13.0))
        self.assertIn("temp 74.0 headroom 13.0 load 99.0 watts None", self.log)
        self.assertFalse(self.proc.stopped)

    def test_stops_at_the_thermal_limit(self):
        hot = dict(tempC=87.0, headroomC=0.0, loadPercent=100.0, watts=90.0)
        cool = dict(hot, tempC=80.0, headroomC=7.0)
        # Three hot readings, one cooler, then three more: never four in a row.
        seen = self.run_with([450] + [900] * 8, polls=7, health=[hot] * 3 + [cool] + [hot] * 3)
        self.assertEqual(seen["minHeadroomC"], 0.0)
        self.assertFalse(self.proc.stopped)
        with self.assertRaisesRegex(RuntimeError, "thermal limit"):
            self.run_with([450] + [900] * 50, polls=50, health=[hot] * gpu_watch.HOT)
        self.assertTrue(self.proc.stopped)
        self.assertIn("stopped at the thermal limit", self.log)

    def test_real_vitals(self):
        state = gpu_watch.vitals()
        if state is None:
            self.skipTest("no nvidia-smi on this machine")
        self.assertEqual(set(state), {"tempC", "headroomC", "loadPercent", "watts"})

    def test_real_reading_or_clear_refusal(self):
        try:
            value = gpu_watch.reading()
        except Exception:
            self.skipTest("no nvidia-smi on this machine")
        self.assertGreaterEqual(value, 0)


if __name__ == "__main__":
    unittest.main()
