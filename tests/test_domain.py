"""Offline tests — parse the real captured feed and article pages.

Run:  pytest tests/test_domain.py -v
"""
import json
import pathlib
import re
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from derwesten_mcp import domain as dom

FIX = pathlib.Path(__file__).resolve().parent / "fixtures"


def _read(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


class TestFeeds(unittest.TestCase):
    def test_main_feed(self):
        parsed = dom.parse_rss(_read("feed.xml"))
        self.assertEqual(parsed["feed_title"], "- DerWesten.de")
        self.assertEqual(parsed["count"], 5)
        first = parsed["items"][0]
        self.assertTrue(first["title"].startswith("BVB-Star Schlotterbeck"))
        self.assertEqual(first["author"], "Daniel Sobolewski")
        self.assertEqual(first["section"], "sport")
        self.assertEqual(first["topics"], ["BVB", "BVB-Transfers"])
        self.assertTrue(first["image_url"].startswith(
            "https://www.derwesten.de/wp-content/uploads/"))
        self.assertEqual(first["published"], "2026-12-11T10:26:45+00:00")
        self.assertFalse(first["paywalled"])
        self.assertTrue(first["description"])
        # All links are derwesten.de article URLs ending -id<digits>.html.
        self.assertTrue(all(
            i["link"].startswith("https://www.derwesten.de/")
            and re.search(r"-id\d+\.html$", i["link"])
            for i in parsed["items"]
        ))

    def test_multi_topic_item(self):
        parsed = dom.parse_rss(_read("feed.xml"))
        leiche = [i for i in parsed["items"]
                  if "Zerstückelte Leiche" in i["title"]][0]
        self.assertEqual(leiche["topics"], ["Region", "Polizeieinsätze NRW"])
        self.assertEqual(leiche["author"], "Lorenzo Gammuto")

    def test_topics_directory(self):
        items = dom.parse_rss(_read("feed.xml"))["items"]
        topics = dom.topics_directory(items)
        self.assertEqual(topics[0], {"topic": "Region", "count": 3})
        self.assertIn({"topic": "Politik", "count": 1}, topics)
        self.assertIn({"topic": "BVB-Transfers", "count": 1}, topics)

    def test_parse_rss_rejects_bad_xml(self):
        with self.assertRaises(ValueError):
            dom.parse_rss("<html>not a feed</html>")
        with self.assertRaises(ValueError):
            dom.parse_rss("")

    def test_search_author_topic_filters(self):
        items = dom.parse_rss(_read("feed.xml"))["items"]
        found = dom.search_items(items, "politik")
        self.assertTrue(all(
            "politik" in (i["title"] + i["description"] + i["section"]
                          + " ".join(i["topics"]) + i["author"]).casefold()
            for i in found
        ))
        self.assertGreaterEqual(len(found), 1)
        self.assertEqual(
            [i["title"] for i in dom.search_items(items, "Schlotterbeck")],
            ["BVB-Star Schlotterbeck im Sommer weg? Klub trifft "
             "Transfer-Entscheidung"],
        )
        by_author = dom.filter_by_author(items, "lorenzo gammuto")
        self.assertEqual(len(by_author), 2)
        self.assertTrue(all(i["author"] == "Lorenzo Gammuto" for i in by_author))
        self.assertEqual(dom.filter_by_author(items, "Niemand"), [])
        by_topic = dom.filter_by_topic(items, "region")
        self.assertEqual(len(by_topic), 3)
        self.assertTrue(all("Region" in i["topics"] for i in by_topic))
        self.assertEqual(dom.filter_by_topic(items, "Bundesliga"), [])
        with self.assertRaises(ValueError):
            dom.search_items(items, "  ")
        with self.assertRaises(ValueError):
            dom.filter_by_topic(items, "  ")

    def test_dedupe_sort(self):
        items = dom.parse_rss(_read("feed.xml"))["items"]
        doubled = items + [dict(items[0])]
        merged = dom.dedupe_sort(doubled)
        self.assertEqual(len(merged), len(items))
        pubs = [i["published"] for i in merged]
        self.assertEqual(pubs, sorted(pubs, reverse=True))

    def test_validate_limit(self):
        self.assertEqual(dom.validate_limit(1), 1)
        self.assertEqual(dom.validate_limit(40), 40)
        for bad in (0, 41, -3):
            with self.assertRaises(ValueError):
                dom.validate_limit(bad)

    def test_german_datetime(self):
        self.assertEqual(
            dom._german_datetime("2026-12-11T10:16:20Z"),
            "2026-12-11T10:16:20+00:00",
        )
        self.assertEqual(
            dom._german_datetime("2026-12-11T11:16:20+01:00"),
            "2026-12-11T10:16:20+00:00",
        )
        self.assertEqual(
            dom._german_datetime("11.12.2026, 11:16 Uhr"),
            "2026-12-11T10:16:00+00:00",
        )
        self.assertIsNone(dom._german_datetime("not a date"))


class TestArticles(unittest.TestCase):
    def test_politik_article(self):
        art = dom.parse_article(
            _read("article-politik.html"),
            "https://www.derwesten.de/politik/israel-praesidentschaft-benjamin-netanjahu-gadi-eisenkot-uebernahme-id302215420.html",
        )
        self.assertIn("Netanjahu", art["title"])
        self.assertEqual(art["author"], "Svenja Brüning")  # @id -> Person node
        self.assertEqual(art["published"], "2026-12-11T10:16:20+00:00")
        self.assertEqual(art["section"], "politik")
        self.assertFalse(art["paywalled"])
        self.assertFalse(art["teaser_only"])
        self.assertEqual(art["word_count"], 431)
        self.assertTrue(art["body"].startswith(
            "Es kam zu einem Machtwechsel in der israelischen Regierung."))
        self.assertNotIn("Folge DER WESTEN", art["body"])
        self.assertNotIn("Auch interessant", art["body"])
        self.assertNotIn("Mehr Nachrichten", art["body"])
        self.assertTrue(art["description"].startswith(
            "Gadi Eisenkot wird neuer Ministerpräsident Israels"))

    def test_wetter_article(self):
        art = dom.parse_article(
            _read("article-wetter.html"),
            "https://www.derwesten.de/region/nrw-wetter-schnee-regen-wolken-dritte-adventswochenende-id302215493.html",
        )
        self.assertEqual(art["author"], "Lorenzo Gammuto")
        self.assertEqual(art["published"], "2026-12-11T09:58:46+00:00")
        self.assertEqual(art["section"], "region")
        self.assertEqual(art["word_count"], 408)
        self.assertFalse(art["paywalled"])
        self.assertTrue(art["body"].startswith(
            "Pünktlich zum dritten Adventswochenende"))
        self.assertNotIn("Folge DER WESTEN", art["body"])

    def test_sport_article_author_resolved(self):
        art = dom.parse_article(
            _read("article-sport.html"),
            "https://www.derwesten.de/sport/fussball/bvb/bvb-nico-schlotterbeck-transfer-barcelona-ausstiegsklausel-id302215448.html",
        )
        self.assertEqual(art["author"], "Daniel Sobolewski")
        self.assertEqual(art["section"], "sport")
        self.assertEqual(art["word_count"], 523)
        self.assertFalse(art["paywalled"])
        self.assertTrue(art["body"].startswith(
            "Sportlich könnte es für Nico Schlotterbeck beim BVB"))

    def test_article_without_json_ld_still_works(self):
        html_text = _read("article-politik.html")
        # Strip the JSON-LD block entirely: title falls back to
        # the <h1>, the date to the <time datetime> tag, the body
        # still comes from the SSR <article> paragraphs.
        stripped = re.sub(
            r'<script[^>]*type="application/ld\+json"[^>]*>.*?</script>',
            "", html_text, flags=re.S,
        )
        self.assertNotIn("application/ld+json", stripped)
        art = dom.parse_article(
            stripped,
            "https://www.derwesten.de/politik/israel-praesidentschaft-benjamin-netanjahu-gadi-eisenkot-uebernahme-id302215420.html",
        )
        self.assertIn("Netanjahu", art["title"])
        self.assertEqual(art["author"], "")
        self.assertEqual(art["published"], "2026-12-11T10:16:20+00:00")
        self.assertFalse(art["paywalled"])
        self.assertEqual(art["word_count"], 431)

    def test_flagged_page_returns_teaser_only(self):
        html_text = _read("article-politik.html")
        # Give the page a real paywall flag: it must come back
        # teaser-only, never with SSR text as a "sample".
        m = re.search(
            r'(<script[^>]*type="application/ld\+json"[^>]*>)(.*?)(</script>)',
            html_text, re.S,
        )
        self.assertIsNotNone(m)
        data = json.loads(m.group(2))
        for node in data["@graph"]:
            if isinstance(node, dict) and "NewsArticle" in str(node.get("@type")):
                node["isAccessibleForFree"] = False
        patched = (
            html_text[:m.start(2)]
            + json.dumps(data, ensure_ascii=False)
            + html_text[m.end(2):]
        )
        art = dom.parse_article(
            patched,
            "https://www.derwesten.de/politik/israel-praesidentschaft-benjamin-netanjahu-gadi-eisenkot-uebernahme-id302215420.html",
        )
        self.assertTrue(art["paywalled"])
        self.assertTrue(art["teaser_only"])
        self.assertEqual(art["body"], "")
        self.assertEqual(art["word_count"], 0)
        self.assertTrue(art["description"])

    def test_article_without_body_raises(self):
        with self.assertRaises(ValueError):
            dom.parse_article(
                "<html><head><title>Leer</title></head><body></body></html>",
                "https://www.derwesten.de/politik/leer-id1.html",
            )


if __name__ == "__main__":
    unittest.main()
