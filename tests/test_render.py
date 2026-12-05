#!/usr/bin/env python3
"""Unit tests for the pieces the picture depends on.

Run: python3 -m unittest discover -s tests
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import main as M  # noqa: E402

CHARS = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
         "!?.,'()-:+/ ")


class FontTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = M.Font(os.path.join(ROOT, "assets", "Inter-Regular.ttf"))
        cls.semi = M.Font(os.path.join(ROOT, "assets", "Inter-SemiBold.ttf"))

    def test_every_glyph_in_the_script_draws(self):
        # composites included: Inter builds i, j, comma and colon out of parts
        blank = [c for c in CHARS if c != " "
                 and M.coverage(self.reg.outline(c, 28)) is None]
        self.assertEqual(blank, [])

    def test_composite_glyphs_are_not_dropped(self):
        for c in "ij,:":
            cov = M.coverage(self.reg.outline(c, 28))
            self.assertIsNotNone(cov, c)
            self.assertGreater(sum(cov[4]), 100, c)

    def test_subpixel_phases_shift_the_glyph(self):
        boxes = []
        for phase in (0, 1, 2):
            cov = self.reg.glyph("e", 28, phase)
            assert cov is not None
            boxes.append((cov[0], sum(cov[4])))
        self.assertTrue(boxes[0][0] < boxes[2][0] or boxes[0][0] < boxes[1][0],
                        "later phases must sit further right")

    def test_hole_survives_the_fill_rule(self):
        # "o" is two contours: the counter must stay empty at the centre
        cov = self.reg.glyph("o", 40, 0)
        assert cov is not None
        x0, y0, bw, bh, a = cov
        self.assertEqual(a[(bh // 2) * bw + bw // 2], 0)

    def test_width_matches_advances_and_tracking(self):
        s = "Dave's at work"
        self.assertAlmostEqual(
            self.reg.width(s, 28),
            sum(self.reg.advance(c, 28) for c in s) + self.reg.track(28) * (len(s) - 1),
            places=6)

    def test_wrap_never_exceeds_the_limit(self):
        text = "Tom. You were the one in the blue dress right?"
        lines = self.reg.wrap(text, M.BODY, M.MAXTXT)
        self.assertGreater(len(lines), 1)
        for line in lines:
            self.assertLessEqual(self.reg.width(line, M.BODY), M.MAXTXT)


class ShapeTest(unittest.TestCase):
    def test_bubble_tail_is_mirrored_not_duplicated(self):
        a = M.bubble_path(24, 100, 300, 160, 26.0, False)
        b = M.bubble_path(24, 100, 300, 160, 26.0, True)
        mirror = [(24 + 300 - x, y) for x, y in a]
        self.assertEqual([round(v, 6) for p in mirror for v in p],
                         [round(v, 6) for p in b for v in p])

    def test_rounded_rect_stays_inside_its_box(self):
        pts = M.rr_pts(10, 20, 100, 200, 26)
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        self.assertAlmostEqual(min(xs), 10, places=6)
        self.assertAlmostEqual(max(xs), 100, places=6)
        self.assertAlmostEqual(min(ys), 20, places=6)
        self.assertAlmostEqual(max(ys), 200, places=6)

    def test_downsample_averages_a_block(self):
        cov = (0, 0, 3, 3, bytearray([255] * 9))
        out = M.downsample(cov, 3)
        self.assertEqual(out[:4], (0, 0, 1, 1))
        self.assertEqual(out[4][0], 255)


if __name__ == "__main__":
    unittest.main()
