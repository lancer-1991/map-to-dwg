import unittest
from pathlib import Path
import cv2
import numpy as np
from converter import contour_groups, TRUE


class BlocksTest(unittest.TestCase):
    def test_building_courtyard_and_bridge(self):
        path = Path(__file__).parent / "examples" / "blocks.png"
        image = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)
        for name, counts in [("building", (7, 1)), ("road", (1, 0)), ("water", (2, 0))]:
            bgr = tuple(TRUE[name].to_bytes(3, "little"))
            mask = cv2.inRange(image, bgr, bgr)
            outer, holes = contour_groups(mask, image.shape[0], 10, 0.001)
            self.assertEqual((len(outer), len(holes)), counts, name)
