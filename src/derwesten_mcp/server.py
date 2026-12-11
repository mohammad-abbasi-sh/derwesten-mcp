"""MCP server: unofficial read-only access to derwesten.de, DER
WESTEN — Funke's digital news brand for NRW and the Ruhr, the
online home of the WAZ — via its official RSS feed (no key, no
login) and article pages (full text from the server-rendered
<article> paragraphs)."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone

from mcp.server.fastmcp import FastMCP

from . import domain as _dom
from . import http as _http

INSTRUCTIONS = """\
Unofficial read-only MCP server for derwesten.de, DER WESTEN —
Funke's digital news brand for NRW and the Ruhr, the online
home of the WAZ — via its official RSS feed (no key, no login)
and article pages. The latest news (the main feed, 49 items,
newest first), news by topic (the feed <category> values:
Politik, Region, BVB, S04, Verbraucher, Deals, ...), keyword
search across the feed (title + teaser + section + topics +
author), news by author (the feed's dc:creator field), the
topics directory with item counts, and full article text (the
server-rendered <article> paragraphs — a Politik article
sampled 13 text lines / 2,746 chars, a BVB article 489
JSON-LD words — with the <h2> subheadings kept as section
lines; the "Folge DER WESTEN auf Social Media:" prompt, the
">> Auch interessant: ..." teaser and the trailing "Mehr
Nachrichten:" header are filtered out; the headline, date and
author come from the page's JSON-LD NewsArticle, the author
@id resolved against the @graph Person nodes). Feed items
carry an author (dc:creator, 49/49), an image (enclosure,
www.derwesten.de/wp-content/uploads) and a teaser; they carry
no paywall flag and no content:encoded. There are NO section
feeds (/rss/politik, /rss/sport and /rss/region return the
section landing page as HTML, not a feed) — the section comes
from the link path. No paywall marker was found on any sampled
page, so a page is only treated as paywalled when its JSON-LD
carries isAccessibleForFree=false and no usable body — then it
returns paywalled=true with the teaser only, never fabricated
text. Built by Mohammad Abbasi (mohammad-abbasi-sh) —
https://almanibama.ir · https://mabbasi.ir — Germany MCP
factory.\
"""


_SOURCE = "derwesten.de"
_DISCLAIMER = "Unofficial read-only data from derwesten.de's public RSS feed and article pages; verify on the site before acting on it."


def _envelope() -> dict:
    return {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": _SOURCE,
        "disclaimer": _DISCLAIMER,
    }


def _ok(payload: dict) -> str:
    return json.dumps({**_envelope(), **payload}, ensure_ascii=False)


def _err(e: Exception) -> str:
    return _ok({"error": str(e)})


mcp = FastMCP("derwesten-mcp", instructions=INSTRUCTIONS)


def _feed_items(url: str) -> dict:
    parsed = _dom.parse_rss(_http.fetch_feed(url))
    merged = _dom.dedupe_sort(parsed["items"])
    return {
        "feed_title": parsed["feed_title"],
        "total_results": len(merged),
        "items": merged,
    }


def _feed_page(url: str, limit: int) -> dict:
    data = _feed_items(url)
    return {
        "feed_title": data["feed_title"],
        "total_results": data["total_results"],
        "count": min(limit, data["total_results"]),
        "items": data["items"][:limit],
    }


def _search_feed() -> list:
    # The single main feed is the only feed (the /rss/<section>/
    # URLs serve HTML landing pages, not feeds), so searching it
    # alone covers everything.
    return _feed_items(_dom.MAIN_FEED)["items"]


@mcp.tool()
def derwesten_latest(limit: int = 10) -> str:
    """Top derwesten.de news (the official RSS feed, 49 items,
    newest first). limit: 1..40 (default 10). Every item carries
    a title, a per-article link for derwesten_get_article, a
    teaser, the section (from the link path: politik, region,
    sport, staedte, verbraucher, ...), the topics (the feed
    <category> values: Politik, Region, BVB, S04, Verbraucher,
    Deals, ...), the author (dc:creator — present on all
    sampled items), an image URL (enclosure,
    www.derwesten.de/wp-content/uploads) and publish time."""
    try:
        lim = _dom.validate_limit(limit)
        out = _feed_page(_dom.MAIN_FEED, lim)
    except (_http.DerwestenError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def derwesten_by_topic(topic: str, limit: int = 10) -> str:
    """Latest derwesten.de news about one topic (the feed
    <category> values). topic: e.g. "Politik", "Region", "BVB",
    "S04", "Verbraucher" or "Deals" (exact match,
    case-insensitive — use derwesten_topics for the full list
    with counts). limit: 1..40 (default 10). Newest first.
    Same item shape as derwesten_latest."""
    try:
        if not (topic or "").strip():
            return _ok({"error": "topic must not be empty"})
        lim = _dom.validate_limit(limit)
        merged = _search_feed()
        found = _dom.filter_by_topic(merged, topic.strip())
        out = {
            "topic": topic.strip(),
            "total_results": len(found),
            "count": min(lim, len(found)),
            "items": found[:lim],
        }
    except (_http.DerwestenError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def derwesten_search_news(query: str, limit: int = 10) -> str:
    """Search derwesten.de news by keyword (title + teaser +
    section + topics + author) across the official RSS feed
    (49 items — the only feed). query: free text, e.g. "BVB"
    or "NRW". limit: 1..40 (default 10). Newest first,
    de-duplicated by link."""
    try:
        if not (query or "").strip():
            return _ok({"error": "query must not be empty"})
        lim = _dom.validate_limit(limit)
        merged = _search_feed()
        found = _dom.search_items(merged, query.strip())
        out = {
            "query": query.strip(),
            "total_results": len(found),
            "count": min(lim, len(found)),
            "items": found[:lim],
        }
    except (_http.DerwestenError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def derwesten_by_author(author: str, limit: int = 10) -> str:
    """Latest derwesten.de news by one author (the feed's
    dc:creator field) across the official RSS feed (49 items).
    author: free text, e.g. "Daniel Sobolewski" (substring
    match, case-insensitive). limit: 1..40 (default 10).
    Newest first, de-duplicated by link. All sampled feed
    items carry an author, so most stories match."""
    try:
        if not (author or "").strip():
            return _ok({"error": "author must not be empty"})
        lim = _dom.validate_limit(limit)
        merged = _search_feed()
        found = _dom.filter_by_author(merged, author.strip())
        out = {
            "author": author.strip(),
            "total_results": len(found),
            "count": min(lim, len(found)),
            "items": found[:lim],
        }
    except (_http.DerwestenError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def derwesten_topics() -> str:
    """The derwesten.de topics (the feed <category> values) with
    their item counts, most frequent first — Politik, Region,
    BVB, S04, Verbraucher, Deals, ... Use derwesten_by_topic
    to read one topic's stories. (Derived from the live feed:
    there are no section feeds to list.)"""
    try:
        merged = _search_feed()
        topics = _dom.topics_directory(merged)
        out = {
            "total_results": len(topics),
            "count": len(topics),
            "topics": topics,
        }
    except (_http.DerwestenError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def derwesten_get_article(url: str) -> str:
    """Full text of one derwesten.de article page (the
    server-rendered <article> paragraphs — <p> text plus <h2>
    subheadings as section lines and <blockquote> paragraphs;
    the "Folge DER WESTEN auf Social Media:" prompt, the ">> Auch
    interessant: ..." teaser and the trailing "Mehr Nachrichten:"
    header are filtered out; the headline, date and author come
    from the page's JSON-LD NewsArticle, the author @id resolved
    against the @graph Person nodes). url: a derwesten.de
    article URL, e.g. from derwesten_latest
    (/politik/<slug>-id<digits>.html). Returns title, publish
    time, author ("" on agency pieces without a byline),
    section, body text and its word count. A paywalled page
    (JSON-LD isAccessibleForFree=false + no usable body) returns
    paywalled=true with the teaser only — never fabricated text.
    Feed URLs, the home page and off-site links are refused.
    Nothing is ever fabricated."""
    try:
        if not (url or "").strip():
            return _ok({"error": "url must not be empty"})
        url = url.strip()
        article = _dom.parse_article(_http.fetch_article(url), url)
        note = ""
        if article["paywalled"]:
            note = (
                "This article is paywalled: only the "
                "teaser is available, the full text is not."
                if not article["body"]
                else "This article is paywalled: the body "
                "below is only the free sample."
            )
        out = {
            "url": url,
            "title": article["title"],
            "author": article["author"],
            "published": article["published"],
            "section": article["section"],
            "kind": article["kind"],
            "teaser_only": article["teaser_only"],
            "paywalled": article["paywalled"],
            "word_count": article["word_count"],
            "body": article["body"],
            "description": article["description"],
            "note": note,
        }
    except (_http.DerwestenError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def derwesten_health() -> str:
    """Check whether the derwesten.de RSS feed is reachable right now.

    Returns status ok (HTTP 200), blocked (HTTP 403/429 — bot wall
    or rate limit) or error, plus the HTTP status and the probed
    URL. One polite request; it does not fetch any listings."""
    return _ok(_http.health_check())


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    sys.exit(main())
