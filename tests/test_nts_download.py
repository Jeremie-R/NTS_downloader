import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nts_download import build_options, clean_urls, is_episode_url

EPISODE = (
    "https://www.nts.live/shows/bill-spencer/"
    "episodes/bill-spencer-8th-november-2026"
)


class UrlTests(unittest.TestCase):
    def test_accepts_episode_url(self):
        self.assertTrue(is_episode_url(EPISODE))
        self.assertTrue(is_episode_url(EPISODE + "?foo=bar"))

    def test_rejects_non_episode_urls(self):
        self.assertFalse(is_episode_url("https://www.nts.live/shows/bill-spencer"))
        self.assertFalse(is_episode_url("https://example.com/shows/x/episodes/y"))
        self.assertFalse(is_episode_url("not a url"))

    def test_clean_urls_splits_and_dedupes(self):
        other = "https://www.nts.live/shows/breakfast/episodes/breakfast-lil-c"
        self.assertEqual(clean_urls(f"{EPISODE}\n{other}, {EPISODE}"),
                         [EPISODE, other])

    def test_clean_urls_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            clean_urls(["https://example.com/nope"])
        with self.assertRaises(ValueError):
            clean_urls([])


class OptionsTests(unittest.TestCase):
    def test_mp3_options(self):
        options = build_options(Path("out"), 128, "mp3")
        self.assertEqual(options["concurrent_fragment_downloads"], 16)
        extract = options["postprocessors"][0]
        self.assertEqual(extract["key"], "FFmpegExtractAudio")
        self.assertEqual(extract["preferredcodec"], "mp3")
        self.assertEqual(extract["preferredquality"], "128")

    def test_original_keeps_source_audio(self):
        options = build_options(Path("out"), 128, "original")
        keys = [p["key"] for p in options["postprocessors"]]
        self.assertNotIn("FFmpegExtractAudio", keys)


if __name__ == "__main__":
    unittest.main()
