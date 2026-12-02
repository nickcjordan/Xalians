import unittest
import numpy as np
from PIL import Image
from review.step_board import changed, crop_box


class StepBoardTests(unittest.TestCase):
    def test_crop_centers_on_the_change_and_stays_inside(self):
        a = Image.new('RGB', (400, 400), 'white')
        b = a.copy()
        b.paste((0, 0, 0), (380, 380, 400, 400))
        mask = changed(a, b)
        self.assertEqual(int(mask.sum()), 400)
        x0, y0, x1, y1 = crop_box(mask, a.size)
        self.assertTrue(0 <= x0 < 380 and 0 <= y0 < 380 and x1 == 400 and y1 == 400)

    def test_no_change_gives_the_whole_image(self):
        mask = np.zeros((50, 60), bool)
        self.assertEqual(crop_box(mask, (60, 50)), (0, 0, 60, 50))


if __name__ == '__main__':
    unittest.main()
