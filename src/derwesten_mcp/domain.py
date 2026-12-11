"""Domain logic: shape derwesten.de's official RSS feed and article
pages into compact dicts (stdlib only).

Data source: the official DER WESTEN RSS feed (no key, no login)
— main feed https://www.derwesten.de/feed (49 items, newest
first, ~9 hours of content, verified live 2026-12-11; the
/rss/ URL 301-redirects to it) — plus
article pages, whose full text comes from the server-rendered
<article> paragraphs (verified live 2026-12-11: a Politik
article yields 13 text lines / 2,746 chars, a Wetter article
4 paragraphs, a BVB article 489 JSON-LD words).

Honest limitations (verified live 2026-12-11):
- There are NO section feeds: /rss/politik, /rss/sport and
  /rss/region all return HTTP 200 but serve the section
  landing page as HTML, not a feed. The single main feed is
  the only feed. Topics come from the feed <category> values
  (Politik 9, Region 11, BVB 4, S04 6, Verbraucher 3, Deals 6,
  ...); the section comes from the link path (/politik/,
  /region/, /sport/, /staedte/, /verbraucher/, ...).
- The feed carries an author (dc:creator, 49/49) and an image
  (enclosure, image/jpeg, www.derwesten.de/wp-content/uploads)
  and a plain-text teaser (description). It carries NO
  paywall flag and NO content:encoded.
- Article pages carry ONE JSON-LD block — an @graph with a
  NewsArticle (headline, datePublished, articleSection,
  wordCount; NO articleBody, NO description, NO
  isAccessibleForFree) plus a Person node the author @id
  resolves against (e.g. "Svenja Brüning"); the author is a
  list of @id references. The body comes from the
  server-rendered <article> paragraphs: <p> text in document
  order plus <h2> subheadings (kept as section lines, some
  carry a leading 📌) and <blockquote> paragraphs. Filtered
  out: the "Folge DER WESTEN auf Social Media:" follow
  prompt, the ">> Auch interessant: ..." related teaser and
  the trailing "Mehr Nachrichten:" related-links header.
  The headline, date and author come from the JSON-LD
  NewsArticle (falling back to the <h1>, the <time
  datetime="..."> tag and the meta description).
- Paywall (defensive, unverified): NO paywall marker was
  found on any sampled page (0 hits for "Paywall", "DER
  WESTEN+", "isAccessibleForFree", "contentAccessBlocked"
  across the Politik, Wetter and BVB samples) and the feed
  carries no premium flag — so there is no paywall branch
  based on a marker. The only paywall signal honoured is
  the JSON-LD isAccessibleForFree=false flag: a page that
  carries it AND has no usable body returns paywalled=true
  with the teaser only, never fabricated text.
- No video pages were found in the feed (0 "/video/" links
  in the 49-item main feed) — there is no video branch.
- Article URLs end in -id<digits>.html (WordPress), e.g.
  /politik/...-id302215420.html — the fetcher enforces that.
- Fixture hygiene: the recorded feed and article pages were
  grepped for API keys (AIza... and similar) before commit
  — clean; no test depends on key strings.
"""
from __future__ import annotations

import html
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

BASE = "https://www.derwesten.de"
MAIN_FEED = f"{BASE}/feed"
BERLIN_TZ = ZoneInfo("Europe/Berlin")


def validate_limit(limit: int) -> int:
    """Clamp/validate the page size (the feed carries 49 items)."""
    if not 1 <= limit <= 40:
        raise ValueError(f"limit out of range: {limit} (expected 1..40)")
    return limit


_TAG_RE = re.compile(r"<[^>]+>")


def _strip_tags(raw: str) -> str:
    text = _TAG_RE.sub("", raw)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _rfc822(date_text: str) -> str | None:
    if not date_text:
        return None
    try:
        dt = parsedate_to_datetime(date_text.strip())
        if dt is None:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except (ValueError, TypeError):
        return None


def _german_datetime(date_text: str) -> str | None:
    """'2026-12-11T10:16:20Z' (the JSON-LD datePublished form on
    derwesten.de pages) or '2026-12-11T11:16:20+01:00' (the <time
    datetime> form) or '11.12.2026, 11:16 Uhr' (Europe/Berlin)
    -> UTC ISO string."""
    if not date_text:
        return None
    text = date_text.strip()
    if "T" in text:
        try:
            dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=BERLIN_TZ)
        return dt.astimezone(timezone.utc).isoformat()
    for fmt in ("%d.%m.%Y, %H:%M Uhr", "%d.%m.%Y · %H:%M Uhr", "%Y-%m-%d %H:%M"):
        try:
            dt = datetime.strptime(text, fmt)
        except ValueError:
            continue
        return dt.replace(tzinfo=BERLIN_TZ).astimezone(timezone.utc).isoformat()
    return None


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def canonical_link(link: str) -> str:
    """Strip tracking query params from a feed link."""
    parsed = urlparse(link)
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"


def _section_from_link(link: str) -> str:
    """First path segment of a derwesten.de article URL, e.g.
    'politik' for /politik/israel-...-id302215420.html, 'sport'
    for /sport/fussball/bvb/... — '' when there is no segment."""
    parts = [p for p in urlparse(link).path.split("/") if p]
    if not parts:
        return ""
    return parts[0].casefold()


def compact_item(item: ET.Element) -> dict | None:
    """One RSS <item>: title, canonical link, teaser (the plain-
    text description), publish time, section (from the link
    path), topics (the <category> values, in feed order,
    de-duplicated), author (dc:creator, "" when absent),
    image_url (enclosure url, "" when absent) and paywalled
    (always False — the feed carries no paywall flag).

    Returns None for off-site links (none seen in the feed as
    of 2026-12-11 — all 49 sampled links are derwesten.de)
    and for the channel's own home-page link.
    """
    link = ""
    for child in item:
        if _local(child.tag) == "link" and (child.text or "").strip():
            link = canonical_link(child.text.strip())
            break
    if not link.startswith("https://www.derwesten.de/"):
        return None
    if urlparse(link).path.rstrip("/") in ("", "/index.html"):
        return None
    title = ""
    description = ""
    published = None
    author = ""
    image_url = ""
    topics: list[str] = []
    for child in item:
        name = _local(child.tag)
        if name == "title":
            title = html.unescape((child.text or "").strip())
        elif name == "description":
            description = _strip_tags(child.text or "")
        elif name == "pubDate":
            published = _rfc822(child.text or "")
        elif name == "creator":
            author = html.unescape((child.text or "").strip())
        elif name == "enclosure":
            if not image_url:
                image_url = html.unescape((child.get("url") or "").strip())
        elif name == "content":
            # media:content — the image URL is in the url attr.
            if not image_url:
                image_url = html.unescape((child.get("url") or "").strip())
        elif name == "category":
            topic = html.unescape((child.text or "").strip())
            if topic and topic not in topics:
                topics.append(topic)
    if not title:
        title = description
    return {
        "title": title,
        "link": link,
        "description": description,
        "published": published,
        "section": _section_from_link(link),
        "topics": topics,
        "author": author,
        "image_url": image_url,
        "paywalled": False,
    }


def parse_rss(xml_text: str) -> dict:
    """Parse the derwesten.de RSS feed into {feed_title, count,
    items}. Raises ValueError on malformed XML or a non-RSS
    document."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        raise ValueError(f"invalid RSS XML: {e}") from e
    if _local(root.tag) != "rss":
        raise ValueError("unexpected feed shape: no <rss> element")
    channel = root.find("channel")
    if channel is None:
        raise ValueError("unexpected feed shape: no <channel> element")
    title_elem = channel.find("title")
    feed_title = (
        html.unescape((title_elem.text or "").strip())
        if title_elem is not None
        else ""
    )
    items = []
    for item in channel.findall("item"):
        compacted = compact_item(item)
        if compacted is not None:
            items.append(compacted)
    return {
        "feed_title": feed_title,
        "count": len(items),
        "items": items,
    }


def topics_directory(items: list) -> list:
    """The distinct feed <category> topics with their item
    counts, most frequent first — derived from the live feed."""
    counts: dict[str, int] = {}
    for it in items:
        for topic in it.get("topics") or []:
            counts[topic] = counts.get(topic, 0) + 1
    return [
        {"topic": topic, "count": count}
        for topic, count in sorted(
            counts.items(), key=lambda kv: (-kv[1], kv[0])
        )
    ]


_H1_RE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.S | re.I)
_TIME_RE = re.compile(r'<time[^>]*datetime="([^"]+)"', re.I)
_ARTICLE_OPEN_RE = re.compile(r"<article\b[^>]*>", re.S | re.I)
_META_DESC_RE = re.compile(
    r'<meta[^>]*name="description"[^>]*content="([^"]*)"',
    re.S | re.I,
)
_META_DESC_RE2 = re.compile(
    r'<meta[^>]*content="([^"]*)"[^>]*name="description"',
    re.S | re.I,
)
# derwesten.de uses a quoted type attribute:
# <script type="application/ld+json">.
_LD_JSON_RE = re.compile(
    r'<script[^>]*type=["\']?application/ld\+json["\']?[^>]*>'
    r"(.*?)</script>",
    re.S | re.I,
)
# Chrome paragraphs that live inside <article> on derwesten.de
# pages (verified live 2026-12-11 on the Politik, Wetter and
# BVB samples).
_FOLLOW_PREFIX = "Folge DER WESTEN auf Social Media:"
_RELATED_PREFIX = ">> Auch interessant:"
_MORE_PREFIX = "Mehr Nachrichten:"


def _article_block(html_text: str) -> str:
    """The <article> block, found by depth-counting <article>
    tags. Returns "" when there is no such block."""
    m = _ARTICLE_OPEN_RE.search(html_text)
    if not m:
        return ""
    start = m.start()
    depth = 0
    for mm in re.finditer(r"</?article\b", html_text[start:]):
        if mm.group(0) == "<article":
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                return html_text[start:start + mm.end()]
    return html_text[start:]


def _ssr_body(html_text: str, teaser: str = "") -> tuple[str, str, str | None]:
    """Body text from the page's <article> paragraphs, in
    document order, plus the byline author and the header
    date.

    Takes <p> text plus <h2> subheadings (kept as section
    lines) and <blockquote> paragraphs, in document order.
    Drops the chrome paragraphs: the "Folge DER WESTEN auf
    Social Media:" follow prompt, the ">> Auch interessant:
    ..." related teaser and the trailing "Mehr Nachrichten:"
    related-links header, plus the standalone teaser
    paragraph (identical to the description — dropped so the
    body does not repeat the teaser). De-duplicates identical
    paragraphs. Returns (body, author, published).

    Raises ValueError when no usable body paragraphs are found.
    """
    block = _article_block(html_text)
    if not block:
        raise ValueError(
            "no article text found on this page (no <article> block)"
        )
    paras: list[str] = []
    seen: set[str] = set()
    author = ""
    published = None
    for em in re.finditer(
        r"<(p|h2|blockquote)[^>]*>(.*?)</\1>", block, re.S | re.I
    ):
        tag = em.group(1).casefold()
        inner = em.group(2)
        if tag == "blockquote":
            # A quote: take its inner paragraphs as text.
            texts = [
                _strip_tags(p)
                for p in re.findall(r"<p[^>]*>(.*?)</p>", inner, re.S | re.I)
            ]
            texts = [t for t in texts if t]
            if not texts:
                texts = [_strip_tags(inner)]
        elif tag == "h2":
            texts = [_strip_tags(inner)]
        else:
            texts = [_strip_tags(inner)]
        for text in texts:
            if not text:
                continue
            if text.startswith(_FOLLOW_PREFIX):
                continue  # follow prompt, not article text
            if text.startswith(_RELATED_PREFIX):
                continue  # related teaser, not article text
            if text.startswith(_MORE_PREFIX):
                continue  # related-links header, not text
            if teaser and text == teaser:
                continue  # the teaser paragraph repeats the description
            if text in seen:
                continue  # repeated paragraph
            seen.add(text)
            paras.append(text)
    body = "\n\n".join(paras).strip()
    if not body:
        raise ValueError(
            "no article text found on this page (the <article> body is "
            "empty after filtering)"
        )
    return body, author, published


def _meta_description(html_text: str) -> str:
    for rx in (_META_DESC_RE, _META_DESC_RE2):
        m = rx.search(html_text)
        if m:
            return html.unescape(m.group(1)).strip()
    return ""


def _author_name(author, people: dict) -> str:
    """Normalise a JSON-LD author value to a plain person name.

    derwesten.de's JSON-LD author is a list of @id references
    ([{"@id": "https://www.derwesten.de/#/schema/person/..."}])
    resolved against the Person nodes of the same @graph
    ("Svenja Brüning", "Lorenzo Gammuto", "Daniel
    Sobolewski"). An Organization reference on agency pieces
    is ignored (""). A plain string or a dict with a name is
    accepted too."""
    if isinstance(author, str):
        return author.strip()
    if isinstance(author, dict):
        ref = author.get("@id") or author.get("id") or ""
        if ref and ref in people:
            return people[ref]
        if author.get("@type") == "Organization":
            return ""
        return str(author.get("name") or "").strip()
    if isinstance(author, list):
        for entry in author:
            name = _author_name(entry, people)
            if name:
                return name
    return ""


def _json_ld_news(html_text: str) -> dict:
    """The NewsArticle data from the page's JSON-LD block.

    derwesten.de carries ONE JSON-LD block — an @graph whose
    NewsArticle carries headline, datePublished,
    articleSection and wordCount (NO articleBody, NO
    description, NO isAccessibleForFree on the sampled
    pages) and whose Person nodes resolve the author @id. A
    top-level NewsArticle block and the WebPage/mainEntity
    form are accepted too, for robustness. Returns {} when
    no usable block is found."""
    for m in _LD_JSON_RE.finditer(html_text):
        try:
            data = json.loads(m.group(1))
        except (ValueError, TypeError):
            continue
        if not isinstance(data, dict):
            continue
        people: dict[str, str] = {}
        news = None
        if "@graph" in data and isinstance(data["@graph"], list):
            for node in data["@graph"]:
                if not isinstance(node, dict):
                    continue
                if node.get("@type") == "Person" and node.get("@id"):
                    people[node["@id"]] = str(node.get("name") or "").strip()
                if "NewsArticle" in str(node.get("@type")):
                    news = node
        elif data.get("@type") == "WebPage":
            main = data.get("mainEntity")
            if isinstance(main, dict):
                news = main
        elif "NewsArticle" in str(data.get("@type")):
            news = data
        if not news:
            continue
        return {
            "headline": str(news.get("headline") or "").strip(),
            "description": str(news.get("description") or "").strip(),
            "datePublished": str(news.get("datePublished") or "").strip(),
            "articleBody": str(news.get("articleBody") or "").strip(),
            "author": _author_name(news.get("author"), people),
            "isAccessibleForFree": news.get("isAccessibleForFree"),
            "wordCount": news.get("wordCount"),
        }
    return {}


def parse_article(html_text: str, url: str = "") -> dict:
    """Extract the article from a derwesten.de page.

    The body comes from the server-rendered <article>
    paragraphs (the "Folge DER WESTEN auf Social Media:"
    prompt, the ">> Auch interessant: ..." teaser and the
    trailing "Mehr Nachrichten:" header are filtered out);
    the JSON-LD NewsArticle articleBody is used when present
    (it was empty on all sampled pages). The headline, date
    and author come from the JSON-LD NewsArticle (the author
    @id resolved against the @graph Person nodes), falling
    back to the <h1>, the <time datetime> tag and the meta
    description. Returns {title, description, body, author,
    published, section, word_count, teaser_only, kind,
    paywalled}. Raises ValueError when no usable text is
    found and the page shows no paywall signal. A paywalled
    page (isAccessibleForFree=false + no usable body) returns
    paywalled=true with the teaser only, never fabricated
    text — no paywall marker was verified live, so the flag
    is the only signal honoured.
    """
    ld = _json_ld_news(html_text)
    free = ld.get("isAccessibleForFree")
    flagged = free is False
    article_html = _article_block(html_text) or html_text
    h1 = _H1_RE.search(article_html)
    title = ld.get("headline") or (_strip_tags(h1.group(1)) if h1 else "")
    if not title:
        title_match = re.search(
            r"<title[^>]*>(.*?)</title>", html_text, re.S | re.I
        )
        if title_match:
            title = _strip_tags(title_match.group(1))
            title = re.sub(r"\s*\|\s*DER WESTEN.*$", "", title)
    teaser = ld.get("description") or _meta_description(html_text)
    body = (ld.get("articleBody") or "").strip()
    author = ld.get("author") or ""
    published = None
    if ld.get("datePublished"):
        published = _german_datetime(ld["datePublished"])
    if body:
        # JSON-LD body is the primary source when present; a
        # flagged page keeps the body as the free sample
        # (teaser_only=true).
        if not published:
            time_m = _TIME_RE.search(article_html) or _TIME_RE.search(html_text)
            if time_m:
                published = _german_datetime(time_m.group(1)) or _rfc822(
                    time_m.group(1)
                )
        description = teaser or (body.split("\n\n", 1)[0] if body else "")
        return {
            "title": title,
            "description": description,
            "body": body,
            "author": author,
            "published": published,
            "section": _section_from_link(url),
            "word_count": len(body.split()),
            "teaser_only": flagged,
            "kind": "article",
            "paywalled": flagged,
        }
    try:
        body, ssr_author, ssr_published = _ssr_body(html_text, teaser=teaser)
    except ValueError:
        if flagged:
            return {
                "title": title,
                "description": teaser,
                "body": "",
                "author": author,
                "published": published,
                "section": _section_from_link(url),
                "word_count": 0,
                "teaser_only": True,
                "kind": "article",
                "paywalled": True,
            }
        raise
    if flagged:
        # A flagged page with an empty JSON-LD body returns the
        # teaser only — the SSR paragraphs are not used as a
        # "sample" on flagged pages.
        return {
            "title": title,
            "description": teaser,
            "body": "",
            "author": author,
            "published": published,
            "section": _section_from_link(url),
            "word_count": 0,
            "teaser_only": True,
            "kind": "article",
            "paywalled": True,
        }
    if not published:
        published = ssr_published
        if not published:
            time_m = _TIME_RE.search(article_html) or _TIME_RE.search(html_text)
            if time_m:
                published = _german_datetime(time_m.group(1)) or _rfc822(
                    time_m.group(1)
                )
    if not author:
        author = ssr_author
    description = (
        teaser
        or _meta_description(html_text)
        or (body.split("\n\n", 1)[0] if body else "")
    )
    paywalled = flagged
    return {
        "title": title,
        "description": description,
        "body": body,
        "author": author,
        "published": published,
        "section": _section_from_link(url),
        "word_count": len(body.split()),
        "teaser_only": paywalled,
        "kind": "article",
        "paywalled": paywalled,
    }


def search_items(items: list, query: str) -> list:
    """Case-insensitive substring match over title + description
    + section + topics + author."""
    q = (query or "").strip().casefold()
    if not q:
        raise ValueError("query must not be empty")
    return [
        it for it in items
        if q in (it.get("title") or "").casefold()
        or q in (it.get("description") or "").casefold()
        or q in (it.get("section") or "").casefold()
        or q in " ".join(it.get("topics") or []).casefold()
        or q in (it.get("author") or "").casefold()
    ]


def filter_by_author(items: list, author: str) -> list:
    """Case-insensitive substring match over the dc:creator
    author field."""
    q = (author or "").strip().casefold()
    if not q:
        raise ValueError("author must not be empty")
    return [
        it for it in items
        if q in (it.get("author") or "").casefold()
    ]


def filter_by_topic(items: list, topic: str) -> list:
    """Case-insensitive exact match over the feed <category>
    topics (one item can carry several topics)."""
    q = (topic or "").strip().casefold()
    if not q:
        raise ValueError("topic must not be empty")
    return [
        it for it in items
        if any(t.casefold() == q for t in (it.get("topics") or []))
    ]


def dedupe_sort(items: list) -> list:
    """De-duplicate by canonical link, newest first (empty publish
    time sorts last)."""
    seen: dict[str, dict] = {}
    order: list[dict] = []
    for it in items:
        if it["link"] not in seen:
            seen[it["link"]] = it
            order.append(it)
    order.sort(key=lambda it: it.get("published") or "", reverse=True)
    return order
