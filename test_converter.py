import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

import converter


class ConversionTest(unittest.TestCase):
    def test_scripts(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "示例.png"
            target = root / "map.dwg"
            img = np.full((120, 200, 3), (170, 36, 142), np.uint8)
            img[10:40, 10:40] = (53, 57, 229)
            img[60:70, :] = (0, 214, 255)
            img[80:110, 80:110] = (192, 101, 21)
            cv2.imencode(".png", img)[1].tofile(source)
            source.with_suffix(".ocr.json").write_text(json.dumps({"labels": [
                {"text": "学院", "box": [[10,10],[40,10],[40,30],[10,30]]}
            ]}), encoding="utf-8")
            with patch.object(sys, "argv", ["converter", str(source), str(target)]):
                converter.main()
                work = root / ".cad-map-high-detail"
                lisp = (work / "draw_map.lsp").read_text(encoding="utf-8-sig")
                for name in ("jianzhu", "daolu", "shuiti"):
                    self.assertIn('"' + name + '"', lisp.split("(defun c:DRAW")[0])
                self.assertIn("学院", lisp)
                self.assertNotIn("ERASE", lisp)
                self.assertIn("Documents.Add()", (work / "run_map.ps1").read_text(encoding="utf-8-sig"))
                target.touch()
                with self.assertRaises(ValueError):
                    converter.main()
