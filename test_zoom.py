import tempfile
import unittest
from pathlib import Path
import numpy as np
from core import History
from zoom import bounds, crop, selection


class ZoomTests(unittest.TestCase):
    def test_reverse_drag_and_resize(self):
        area = selection((300, 150), (100, 50), 400, 200)
        self.assertEqual(bounds(area, 1920, 1080), (480, 270, 1440, 810))
        self.assertEqual(bounds(area, 1280, 720), (320, 180, 960, 540))

    def test_edges(self):
        self.assertEqual(selection((-3, 30), (900, 130), 500, 100), (0, 0.3, 1, 1))
        self.assertIsNone(selection((10, 10), (12, 14), 500, 100))

    def test_only_selected_pixels(self):
        a = np.zeros((100, 200, 3), dtype=np.uint8)
        a[:, 100:] = 255
        self.assertTrue(crop(a, (0.5, 0, 1, 1)).all())
        self.assertFalse(crop(a, (0, 0, 0.5, 1)).any())
        self.assertIs(crop(a, None), a)

    def test_persistence(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "test.db"
            h = History(path)
            area = (0.1, 0.2, 0.8, 0.9)
            h.set_area("a", area)
            h.db.close()
            h = History(path)
            self.assertEqual(h.area("a"), area)
            self.assertIsNone(h.area("b"))
            h.set_area("a", None)
            self.assertIsNone(h.area("a"))
            h.db.close()
