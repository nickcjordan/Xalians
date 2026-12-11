"""A blink cannot reuse an open-eye render just because the body is unchanged."""
import unittest

import numpy as np

from readiness.hypnopet_render_identity import render_identity


class RenderIdentityTests(unittest.TestCase):
    def setUp(self):
        self.body = np.zeros((3, 3))
        self.lid = np.array([[0., 0., 1.], [1., 0., 1.], [0., 1., 1.]])
        self.matrix = np.eye(4)

    def identity(self, lid=None, matrix=None, view='threequarter'):
        return render_identity(self.body, [('lid', self.lid if lid is None else lid,
                                            self.matrix if matrix is None else matrix)], view)

    def test_changed_lid_invalidates_body_identical_render(self):
        closed = self.lid.copy(); closed[:, 2] -= .2
        self.assertNotEqual(self.identity(), self.identity(lid=closed))

    def test_changed_attachment_frame_invalidates_render(self):
        moved = self.matrix.copy(); moved[0, 3] = .1
        self.assertNotEqual(self.identity(), self.identity(matrix=moved))

    def test_view_is_part_of_render_identity(self):
        self.assertNotEqual(self.identity(), self.identity(view='front'))

    def test_identical_evaluated_state_can_reuse_render(self):
        self.assertEqual(self.identity(), self.identity(lid=self.lid.copy(), matrix=self.matrix.copy()))


if __name__ == '__main__':
    unittest.main()
