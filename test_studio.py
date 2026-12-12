import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import packs
import studio
import retouch
from anima_prompt import tidy_prompt


class StudioTests(unittest.TestCase):
    def test_tidy(self):
        self.assertEqual(tidy_prompt("正面全身，柔光\n柔光\n不要逆光"),
                         "front view, full body\nsoft lighting\n不要逆光")
        self.assertEqual(tidy_prompt("柔光", ["柔光"]), "柔光")
        self.assertEqual(tidy_prompt("格纹背带裙", multi=True), "格纹背带裙")

    def test_index_and_cancel(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            p = root / "dummy.png"
            p.touch()
            with patch.object(studio.messagebox, "askyesno", return_value=False):
                self.assertFalse(studio.recycle(None, p))
            self.assertEqual(studio.pictures(root), [p])
            p.rename(root / "dummy.tmp")
            self.assertEqual(studio.pictures(root), [])

    def test_packs(self):
        with TemporaryDirectory() as folder:
            p = Path(folder) / next(iter(packs.PACKS))
            p.write_bytes(b"hello")
            packs.verify(p, 5, hashlib.sha256(b"hello").hexdigest())
            with self.assertRaises(ValueError):
                packs.install(p.parent, p.name, print)
            self.assertEqual(p.read_bytes(), b"hello")

    def test_square_stays_inside_picture(self):
        for x, y, side in [(-5, 100, 99), (1000, 1000, 16), (1, 2, 1000)]:
            cx, cy, edge = retouch.square(640, 481, x, y, side)
            self.assertGreaterEqual(cx-edge//2, 0)
            self.assertGreaterEqual(cy-edge//2, 0)
            self.assertLessEqual(cx-edge//2+edge, 640)
            self.assertLessEqual(cy-edge//2+edge, 481)
