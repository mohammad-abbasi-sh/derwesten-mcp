# derwesten-mcp 📰

mcp-name: io.github.mohammad-abbasi-sh/derwesten-mcp

Unofficial **read-only** MCP server for **[derwesten.de](https://www.derwesten.de)** (DER WESTEN) — Funke's digital news brand for NRW and the Ruhr, the online home of the WAZ — via its official RSS feed (no key, no login) and article pages, whose full text comes from the server-rendered `<article>` paragraphs. Latest news, news by topic, keyword search, news by author, the topics directory, and full article text. No key, no login.

> Built by Mohammad Abbasi as part of the "Germany MCP factory". Not affiliated with derwesten.de.

## For AI agents

Add to your MCP client config (stdio):

```json
{
  "mcpServers": {
    "derwesten": {
      "command": "uvx",
      "args": ["derwesten-mcp==0.1.0"]
    }
  }
}
```

Or run locally: `python -m derwesten_mcp.server` (needs `mcp<2`, `httpx`).

## Tools

| Tool | Description |
|------|-------------|
| `derwesten_latest` | Latest derwesten.de news (the official RSS feed, 49 items), newest first — `limit` 1..40. Every item carries a title, a per-article link, a teaser, the section (from the link path), the topics (the feed `<category>` values), the author (dc:creator — present on all sampled items), an image URL (enclosure, www.derwesten.de/wp-content/uploads) and publish time |
| `derwesten_by_topic` | Latest derwesten.de news about one topic (the feed `<category>` values) — `topic`: `Politik`, `Region`, `BVB`, `S04`, `Verbraucher`, `Deals`, ... (exact match, case-insensitive); `limit` 1..40 |
| `derwesten_search_news` | Search derwesten.de news by keyword (title + teaser + section + topics + author) across the official RSS feed (49 items) — `query` (e.g. "BVB" or "NRW"), `limit` 1..40. Newest first, de-duplicated by link |
| `derwesten_by_author` | Latest derwesten.de news by one author (the feed's dc:creator field) across the RSS feed — `author` (e.g. "Daniel Sobolewski", substring match, case-insensitive), `limit` 1..40 |
| `derwesten_topics` | The derwesten.de topics (the feed `<category>` values) with their item counts, most frequent first — Politik, Region, BVB, S04, Verbraucher, Deals, ... |
| `derwesten_get_article` | Full text of one derwesten.de article page (the server-rendered `<article>` paragraphs) — `url`: a derwesten.de article URL (/politik/<slug>-id<digits>.html). Returns title, publish time, author ("" on agency pieces without a byline), section, body text and word count. A paywalled page (JSON-LD isAccessibleForFree=false + no usable body) returns `paywalled: true` with the teaser only. Feed URLs, the home page and off-site links are refused |
| `derwesten_health` | Reachability probe (ok / blocked / error) — one polite request |

Example output (`derwesten_latest`, `limit` 1):

```json
{"feed_title": "- DerWesten.de", "total_results": 49, "count": 1,
 "items": [
  {"title": "BVB-Star Schlotterbeck im Sommer weg? Klub trifft Transfer-Entscheidung",
   "link": "https://www.derwesten.de/sport/fussball/bvb/bvb-nico-schlotterbeck-transfer-barcelona-ausstiegsklausel-id302215448.html",
   "description": "Um BVB-Star Nico Schlotterbeck halten sich hartnäckig Wechselgerüchte. Nun gibt es bei einem europäischen Topklub eine Entscheidung.",
   "published": "2026-12-11T10:26:45+00:00",
   "section": "sport", "topics": ["BVB", "BVB-Transfers"],
   "author": "Daniel Sobolewski",
   "image_url": "https://www.derwesten.de/wp-content/uploads/sites/8/2026/12/schlotterbeck-....jpg?w=1200&h=800&crop=1",
   "paywalled": false},
  ...]}
```

Notes:
- The server reads the official **RSS feed** — `https://www.derwesten.de/feed` (49 items, channel title "- DerWesten.de", verified live 2026-12-11; `/rss/` 301-redirects to it).
- **There are NO section feeds** — `/rss/politik`, `/rss/sport` and `/rss/region` all return HTTP 200 but serve the section landing page as HTML, not a feed. The single main feed is the only feed. Topics come from the feed `<category>` values (Politik 9, Region 11, BVB 4, S04 6, Verbraucher 3, Deals 6, ... in the sampled feed); the section is derived from the link path (/politik/, /region/, /sport/, /staedte/, /verbraucher/, ...). Search and by-author run over the main feed only, which covers everything.
- **Feed items carry an author, an image and topics, but no paywall flag** — the author is `dc:creator` (49/49 in the sampled feed), the image is the `<enclosure>` URL (image/jpeg, www.derwesten.de/wp-content/uploads), the teaser is the plain-text `<description>`. There is no `content:encoded`. All 49 sampled feed links are on derwesten.de — no off-site links were seen, but the guard stays. DER WESTEN article URLs end in `-id<digits>.html` (WordPress); the article fetcher enforces that.
- **Article text, honestly:** derwesten.de pages carry **one JSON-LD block — an @graph with a NewsArticle** (headline, datePublished, articleSection, wordCount; NO articleBody, NO description, NO isAccessibleForFree on the sampled pages) plus Person nodes the author @id resolves against. Sampled: a Politik article 431 words, a Wetter article 408 words, a BVB article 523 words. The body is the server-rendered `<article>` paragraphs — `<p>` text in document order plus `<h2>` subheadings (kept as section lines, some carry a leading 📌) and `<blockquote>` paragraphs — with the "Folge DER WESTEN auf Social Media:" follow prompt, the ">> Auch interessant: ..." related teaser and the trailing "Mehr Nachrichten:" header filtered out. The JSON-LD author is a list of @id references resolved against the @graph Person nodes ("Svenja Brüning", "Lorenzo Gammuto", "Daniel Sobolewski"). The date comes from the JSON-LD datePublished ("2026-12-11T10:16:20Z"), falling back to the `<time datetime="…">` tag.
- **Paywall (defensive, unverified):** no paywall marker was found on any sampled page (0 hits for "Paywall", "DER WESTEN+", "isAccessibleForFree" or "contentAccessBlocked" across the Politik, Wetter and BVB samples) and the feed carries no premium flag — so there is no marker-based paywall branch. The only paywall signal honoured is the JSON-LD `isAccessibleForFree=false` flag: a page that carries it and has no usable body returns `paywalled: true` with the teaser only, never fabricated text (unit-tested with a synthetic fixture).
- **No video pages:** no "/video/" links were found in the 49-item main feed — there is no video branch.
- **Name note:** `derwesten-mcp` is free on PyPI and npm (both 404) and the official MCP registry lists no derwesten.de server — a totally free lane.
- Data: derwesten.de's public RSS feed and article pages — no key, no login, read-only.

## Development

```bash
python3 -m venv .venv && .venv/bin/pip install "mcp<2" httpx pytest
.venv/bin/pip install -e .
.venv/bin/python -m pytest tests/ -q
```

- `tests/test_domain.py` — offline, parses the real captured feed (5 items) plus three real article pages (Politik, Wetter, BVB) and synthetic paywall / no-JSON-LD fixtures
- `tests/test_live.py` — cautious live requests against derwesten.de

Tests: 22/22 green (14 offline + 8 live, 2026-12-11).

## License

[PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0/) — free for personal and non-commercial use; commercial use needs a separate license (see LICENSE).

---

Built by [Mohammad Abbasi](https://github.com/mohammad-abbasi-sh) — [Almanibama](https://almanibama.ir) · [mabbasi.ir](https://mabbasi.ir)
