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
    def run_with(self, readings, polls=3, code=0, limit=6000):
        values = iter(readings)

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
                                             start=lambda command: self.proc, stop=stop)
            finally:
                self.log = log.read_text() if log.exists() else ""

    def test_returns_the_peak(self):
        self.assertEqual(self.run_with([450, 900, 2067, 2000]), 2067)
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
        self.assertEqual(self.run_with([450, OSError("busy"), 800, 700], polls=3), 800)
        self.assertFalse(self.proc.stopped)

    def test_a_failed_render_is_reported(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_with([450, 500, 500, 500], code=1)

    def test_real_reading_or_clear_refusal(self):
        try:
            value = gpu_watch.reading()
        except Exception:
            self.skipTest("no nvidia-smi on this machine")
        self.assertGreaterEqual(value, 0)


if __name__ == "__main__":
    unittest.main()
