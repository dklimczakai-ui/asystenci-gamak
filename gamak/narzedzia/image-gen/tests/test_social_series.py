import importlib.util
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw


MODULE_PATH = Path(__file__).resolve().parents[1] / "social_series.py"
SPEC = importlib.util.spec_from_file_location("social_series", MODULE_PATH)
assert SPEC and SPEC.loader
social_series = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = social_series
SPEC.loader.exec_module(social_series)


class SocialSeriesTests(unittest.TestCase):
    def test_series_cost_is_under_hard_cap(self):
        self.assertEqual(social_series.series_cost_usd(), 0.265)
        self.assertLessEqual(social_series.series_cost_usd(), social_series.HARD_SERIES_CAP_USD)

    def test_output_name_contains_date_and_sequence(self):
        original_outdir = social_series.OUTDIR
        try:
            with tempfile.TemporaryDirectory() as temporary_directory:
                social_series.OUTDIR = Path(temporary_directory)
                path = social_series.output_path_for(social_series.POSTS[0], date(2026, 7, 14))
        finally:
            social_series.OUTDIR = original_outdir
        self.assertEqual(path.name, "2026-07-14_01_pytania-przed-inwestycja-sportowa.png")

    def test_compose_card_creates_valid_square_png(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            temporary = Path(temporary_directory)
            source = temporary / "source.png"
            output = temporary / "result.png"
            Image.new("RGB", (1200, 800), (38, 104, 156)).save(source)
            social_series.compose_card(source, output, social_series.POSTS[0])
            self.assertTrue(output.exists())
            with Image.open(output) as result:
                self.assertEqual(result.size, (1024, 1024))
                self.assertEqual(result.format, "PNG")

    def test_badge_expands_for_long_label(self):
        image = Image.new("RGB", (1024, 1024), "white")
        draw = ImageDraw.Draw(image)
        font = social_series._font(22, True)
        short = social_series._badge_right(draw, "PROCES  ·  04/05", font)
        long = social_series._badge_right(draw, "DOBRA PRAKTYKA  ·  05/05", font)
        self.assertGreaterEqual(short, 356)
        self.assertGreater(long, short)
        self.assertLessEqual(long, 952)


if __name__ == "__main__":
    unittest.main()
