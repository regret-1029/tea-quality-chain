"""Tests for image loading and colour features (no Pillow needed)."""

import os
import tempfile
import unittest

from tea_chain.image import ImageData, extract_features, load_image, save_ppm


def solid(color, w=10, h=10):
    return ImageData(width=w, height=h, pixels=[color] * (w * h))


class TestFeatures(unittest.TestCase):
    def test_pure_green_is_green(self):
        feats = extract_features(solid((40, 180, 60)))
        self.assertGreater(feats["greenness"], 0.8)
        self.assertEqual(feats["yellow_ratio"], 0.0)
        self.assertEqual(feats["dark_spot_ratio"], 0.0)

    def test_white_background_is_not_leaf(self):
        feats = extract_features(solid((255, 255, 255)))
        self.assertEqual(feats["leaf_coverage"], 0.0)

    def test_black_is_dark_spot(self):
        feats = extract_features(solid((10, 10, 10)))
        self.assertEqual(feats["dark_spot_ratio"], 1.0)
        self.assertAlmostEqual(feats["mean_luminance"], 0.04, places=2)

    def test_yellow_pixels_counted(self):
        feats = extract_features(solid((200, 160, 40)))
        self.assertGreater(feats["yellow_ratio"], 0.9)

    def test_brown_pixels_counted(self):
        feats = extract_features(solid((110, 70, 30)))
        self.assertGreater(feats["brown_ratio"], 0.9)
        self.assertGreater(feats["yellow_ratio"], 0.9)

    def test_uniform_image_is_uniform(self):
        feats = extract_features(solid((50, 150, 60)))
        self.assertGreater(feats["uniformity"], 0.9)

    def test_mixed_image_is_not_uniform(self):
        pixels = [(40, 180, 60)] * 50 + [(200, 160, 40)] * 50
        feats = extract_features(ImageData(width=10, height=10, pixels=pixels))
        self.assertLess(feats["uniformity"], 0.9)

    def test_empty_image_raises(self):
        with self.assertRaises(ValueError):
            extract_features(ImageData(width=0, height=0, pixels=[]))

    def test_all_features_in_0_to_1(self):
        img = ImageData(width=4, height=4, pixels=[
            (10, 200, 30), (220, 180, 50), (5, 5, 5), (250, 250, 250),
            (90, 120, 50), (140, 90, 40), (60, 160, 70), (200, 200, 200),
            (30, 140, 40), (180, 140, 60), (0, 0, 0), (255, 255, 255),
            (70, 170, 80), (120, 100, 60), (45, 155, 55), (210, 170, 90),
        ])
        feats = extract_features(img)
        for key, value in feats.items():
            self.assertGreaterEqual(value, 0.0, key)
            self.assertLessEqual(value, 1.0, key)


class TestPpmRoundTrip(unittest.TestCase):
    def test_save_and_load_ppm(self):
        img = ImageData(width=3, height=2, pixels=[
            (255, 0, 0), (0, 255, 0), (0, 0, 255),
            (10, 20, 30), (200, 210, 220), (1, 2, 3),
        ])
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "test.ppm")
            save_ppm(img, path)
            loaded = load_image(path)
        self.assertEqual(loaded.width, 3)
        self.assertEqual(loaded.height, 2)
        self.assertEqual(loaded.pixels, img.pixels)

    def test_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            load_image("/nonexistent/nope.png")


if __name__ == "__main__":
    unittest.main()
