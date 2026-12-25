"""Unit tests for sports news feed pipeline."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from sports_news_feed import clean_html_text, classify_news_item, save_news_digest


class SportsNewsFeedTest(unittest.TestCase):
    def test_clean_html_text(self):
        raw = "<p>Fenerbahçe <b>Emre Belözoğlu</b> ile anlaştı &amp; imza atıldı.</p>"
        cleaned = clean_html_text(raw)
        self.assertEqual(cleaned, "Fenerbahçe Emre Belözoğlu ile anlaştı & imza atıldı.")

    def test_classify_manager_change(self):
        title = "Fenerbahçe'de Emre Belözoğlu dönemi! KAP'a bildirildi"
        desc = "Teknik direktörlük için anlaşma sağlandı."
        clubs, events = classify_news_item(title, desc)
        self.assertIn("Fenerbahçe", clubs)
        self.assertIn("manager_change", events)

    def test_classify_injury(self):
        title = "Arteta backs Saliba readiness after injury absence"
        desc = "Arsenal defender ruled out previously with hamstring surgery."
        clubs, events = classify_news_item(title, desc)
        self.assertIn("Arsenal", clubs)
        self.assertIn("injury_absence", events)

    def test_save_news_digest(self):
        sample_news = [
            {
                "source": "AA Spor",
                "region": "turkey",
                "language": "tr",
                "title": "Fenerbahçe'de Emre Belözoğlu ilk antrenmana çıktı",
                "link": "https://example.com/test",
                "description": "Yeni teknik direktör takımla buluştu.",
                "published_at": "2026-11-04 12:00:00",
                "tagged_clubs": ["Fenerbahçe"],
                "event_categories": ["manager_change"],
                "is_critical": True
            }
        ]
        # Write to a temporary folder; the real news archive must survive a test run.
        with tempfile.TemporaryDirectory() as folder, patch("sports_news_feed.ROOT", Path(folder)):
            json_path, report_path = save_news_digest(sample_news, "2026-11-04")
            self.assertTrue(json_path.exists())
            text = report_path.read_text(encoding="utf-8")
        self.assertIn("Emre Belözoğlu", text)
        self.assertIn("Fenerbahçe", text)


if __name__ == "__main__":
    unittest.main()

