import unittest
import numpy as np
from recon.grid_delta import drop


class GridDeltaTests(unittest.TestCase):
    def test_drop_removes_only_the_rejected_step(self):
        base = np.zeros((4, 4, 4), np.float32)
        after = base.copy()
        after[0] += 1
        later = after.copy()
        later[3] -= 2
        result, overlap = drop(base, after, later)
        expected = base.copy()
        expected[3] -= 2
        np.testing.assert_allclose(result, expected)
        self.assertEqual(overlap, 0)

    def test_drop_reports_overlap_with_later_edits(self):
        base = np.zeros((2, 2, 2), np.float32)
        after = base+1
        later = after.copy()
        later[0, 0, 0] += 1
        _, overlap = drop(base, after, later)
        self.assertEqual(overlap, 1)


if __name__ == '__main__':
    unittest.main()
