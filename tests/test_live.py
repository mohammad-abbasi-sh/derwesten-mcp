"""Live tests — hit the real derwesten.de RSS feed and article pages.
Cautious: few requests.

Run:  pytest tests/test_live.py -v
Skip: pytest -m "not live"  (or set DERWESTEN_SKIP_LIVE=1)
"""
import json
import os
import pathlib
import sys
import unittest

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from derwesten_mcp import server as srv

pytestmark = pytest.mark.live
SKIP = os.environ.get("DERWESTEN_SKIP_LIVE") == "1"


@pytest.mark.skipif(SKIP, reason="DERWESTEN_SKIP_LIVE=1")
class TestLive(unittest.TestCase):
    def test_latest_live(self):
        out = json.loads(srv.derwesten_latest(limit=3))
        self.assertNotIn("error", out)
        self.assertGreaterEqual(out["count"], 1)
        self.assertTrue(all(i["title"] and i["link"] for i in out["items"]))
        self.assertTrue(all(
            i["link"].startswith("https://www.derwesten.de/") for i in out["items"]
        ))
        # Every item carries an image, a teaser and at least one topic.
        self.assertTrue(all(i["image_url"] for i in out["items"]))
        self.assertTrue(all(i["description"] for i in out["items"]))
        self.assertTrue(all(i["topics"] for i in out["items"]))
        print(f"\nLIVE latest: {out['count']} items, first: {out['items'][0]['title']}")

    def test_topics_live(self):
        out = json.loads(srv.derwesten_topics())
        self.assertNotIn("error", out)
        self.assertGreaterEqual(out["total_results"], 1)
        names = [t["topic"] for t in out["topics"]]
        self.assertTrue(
            any(n in names for n in ("Politik", "Region", "BVB", "S04", "Verbraucher")),
            f"expected a known topic in {names[:10]}",
        )
        print(f"\nLIVE topics: {out['total_results']} topics, top: {out['topics'][:3]}")

    def test_by_topic_live(self):
        out = json.loads(srv.derwesten_by_topic("Politik", limit=3))
        self.assertNotIn("error", out)
        self.assertGreaterEqual(out["count"], 1)
        self.assertTrue(all("Politik" in i["topics"] for i in out["items"]))
        print(f"\nLIVE topic Politik: {out['count']} items")

    def test_topic_invalid_live(self):
        out = json.loads(srv.derwesten_by_topic("Bundesliga", limit=3))
        self.assertNotIn("error", out)
        self.assertEqual(out["total_results"], 0)

    def test_search_live(self):
        # "politik" matches the section field, so it hits.
        out = json.loads(srv.derwesten_search_news("politik", limit=3))
        self.assertNotIn("error", out)
        self.assertGreaterEqual(out["total_results"], 1)
        print(f"\nLIVE search politik: {out['total_results']} hits")

    def test_by_author_live(self):
        latest = json.loads(srv.derwesten_latest(limit=40))
        self.assertNotIn("error", latest)
        authors = [i["author"] for i in latest["items"] if i["author"]]
        self.assertTrue(authors, "no authored items in the latest 40")
        out = json.loads(srv.derwesten_by_author(authors[0], limit=3))
        self.assertNotIn("error", out)
        self.assertGreaterEqual(out["total_results"], 1)
        print(f"\nLIVE by_author {authors[0]}: {out['total_results']} hits")

    def test_get_article_live(self):
        latest = json.loads(srv.derwesten_latest(limit=10))
        self.assertNotIn("error", latest)
        out = json.loads(srv.derwesten_get_article(latest["items"][0]["link"]))
        self.assertNotIn("error", out)
        self.assertFalse(out["paywalled"])
        self.assertGreater(out["word_count"], 50)
        print(
            f"\nLIVE article: {out['title'][:60]} — {out['word_count']} words"
        )

    def test_health_live(self):
        out = json.loads(srv.derwesten_health())
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["http_status"], 200)


if __name__ == "__main__":
    unittest.main()
