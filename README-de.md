# derwesten-mcp 📰

mcp-name: io.github.mohammad-abbasi-sh/derwesten-mcp

Inoffizieller **schreibgeschützter** MCP-Server für **[derwesten.de](https://www.derwesten.de)** (DER WESTEN) — Funkes digitale Nachrichtenmarke für NRW und das Ruhrgebiet, das Online-Zuhause der WAZ — über den offiziellen RSS-Feed (kein Schlüssel, kein Login) und Artikelseiten, deren Volltext aus den serverseitig gerenderten `<article>`-Absätzen stammt. Neueste Meldungen, Nachrichten nach Thema, Stichwortsuche, Nachrichten nach Autor, Themenverzeichnis und Artikeltexte. Kein Schlüssel, kein Login.

> Gebaut von Mohammad Abbasi im Rahmen der „Germany MCP factory". Nicht mit derwesten.de verbunden.

## Für KI-Agenten

In die MCP-Client-Konfiguration eintragen (stdio):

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

Oder lokal starten: `python -m derwesten_mcp.server` (benötigt `mcp<2`, `httpx`).

## Werkzeuge

| Werkzeug | Beschreibung |
|------|-------------|
| `derwesten_latest` | Neueste Meldungen von derwesten.de (offizieller RSS-Feed, 49 Einträge), neueste zuerst — `limit` 1..40. Jeder Eintrag hat Titel, Artikel-Link, Teaser, Rubrik (aus dem Linkpfad), Themen (die `<category>`-Werte des Feeds), Autor (dc:creator — bei allen geprüften Einträgen vorhanden), Bild-URL (Enclosure, www.derwesten.de/wp-content/uploads) und Veröffentlichungszeit |
| `derwesten_by_topic` | Neueste Meldungen von derwesten.de zu einem Thema (die `<category>`-Werte des Feeds) — `topic`: `Politik`, `Region`, `BVB`, `S04`, `Verbraucher`, `Deals`, ... (exakte Übereinstimmung, Groß-/Kleinschreibung egal); `limit` 1..40 |
| `derwesten_search_news` | Nachrichtensuche nach Stichwort (Titel + Teaser + Rubrik + Themen + Autor) im offiziellen RSS-Feed (49 Einträge) — `query` (z. B. „BVB" oder „NRW"), `limit` 1..40. Neueste zuerst, nach Link dedupliziert |
| `derwesten_by_author` | Neueste Meldungen von derwesten.de von einem Autor (das dc:creator-Feld des Feeds) — `author` (z. B. „Daniel Sobolewski", Teilstring, Groß-/Kleinschreibung egal), `limit` 1..40 |
| `derwesten_topics` | Die Themen von derwesten.de (die `<category>`-Werte des Feeds) mit Anzahl der Einträge, häufigste zuerst — Politik, Region, BVB, S04, Verbraucher, Deals, ... |
| `derwesten_get_article` | Volltext einer derwesten.de-Artikelseite (die serverseitig gerenderten `<article>`-Absätze) — `url`: eine derwesten.de-Artikel-URL (/politik/<slug>-id<Ziffern>.html). Liefert Titel, Veröffentlichungszeit, Autor ("" bei Agenturmeldungen ohne Byline), Rubrik, Artikeltext und Wortzahl. Eine Bezahlseite (JSON-LD isAccessibleForFree=false + kein nutzbarer Text) liefert `paywalled: true` nur mit dem Teaser. Feed-URLs, Startseite und externe Links werden abgelehnt |
| `derwesten_health` | Erreichbarkeitsprüfung (ok / blocked / error) — eine höfliche Anfrage |

Hinweise:
- Der Server liest den offiziellen **RSS-Feed** — `https://www.derwesten.de/feed` (49 Einträge, Kanal-Titel „- DerWesten.de", live geprüft am 2026-12-11; `/rss/` leitet per 301 dorthin weiter).
- **Es gibt KEINE Rubrik-Feeds** — `/rss/politik`, `/rss/sport` und `/rss/region` liefern HTTP 200, aber die Rubrik-Startseite als HTML, keinen Feed. Der einzige Feed ist der Hauptfeed. Themen kommen aus den `<category>`-Werten des Feeds (Politik 9, Region 11, BVB 4, S04 6, Verbraucher 3, Deals 6, ... im geprüften Feed); die Rubrik ergibt sich aus dem Linkpfad (/politik/, /region/, /sport/, /staedte/, /verbraucher/, ...). Suche und Autorensuche laufen nur über den Hauptfeed, der alles abdeckt.
- **Feed-Einträge haben Autor, Bild und Themen, aber kein Bezahl-Flag** — der Autor ist `dc:creator` (49/49 im geprüften Feed), das Bild die `<enclosure>`-URL (image/jpeg, www.derwesten.de/wp-content/uploads), der Teaser die `<description>` als Klartext. Es gibt kein `content:encoded`. Alle 49 geprüften Feed-Links liegen auf derwesten.de — keine externen Links gesehen, die Prüfung bleibt trotzdem. DER-WESTEN-Artikel-URLs enden auf `-id<Ziffern>.html` (WordPress); der Artikel-Fetcher erzwingt das.
- **Artikeltext, ehrlich:** derwesten.de-Seiten tragen **einen JSON-LD-Block — ein @graph mit einem NewsArticle** (Headline, datePublished, articleSection, wordCount; KEIN articleBody, KEINE description, KEIN isAccessibleForFree auf den geprüften Seiten) plus Person-Knoten, gegen die die Autoren-@id aufgelöst wird. Geprüft: ein Politik-Artikel 431 Wörter, ein Wetter-Artikel 408 Wörter, ein BVB-Artikel 523 Wörter. Der Text sind die serverseitig gerenderten `<article>`-Absätze — `<p>`-Text in Dokumentenreihenfolge plus `<h2>`-Zwischenüberschriften (als Abschnittszeilen übernommen, manche mit führendem 📌) und `<blockquote>`-Absätze — ohne den „Folge DER WESTEN auf Social Media:"-Hinweis, den „>> Auch interessant: ..."-Teaser und die abschließende „Mehr Nachrichten:"-Überschrift. Der JSON-LD-Autor ist eine Liste von @id-Verweisen, die gegen die Person-Knoten des @graph aufgelöst werden („Svenja Brüning", „Lorenzo Gammuto", „Daniel Sobolewski"). Das Datum kommt aus dem JSON-LD datePublished („2026-12-11T10:16:20Z"), ersatzweise aus dem `<time datetime="…">`-Tag.
- **Paywall (defensiv, ungeprüft):** Auf keiner geprüften Seite wurde ein Paywall-Merkmal gefunden (0 Treffer für „Paywall", „DER WESTEN+", „isAccessibleForFree" oder „contentAccessBlocked" in den Politik-, Wetter- und BVB-Beispielen), und der Feed trägt kein Premium-Flag — es gibt also keinen merkmalbasierten Paywall-Zweig. Das einzige beachtete Paywall-Signal ist das JSON-LD-Flag `isAccessibleForFree=false`: Eine Seite damit und ohne nutzbaren Text liefert `paywalled: true` nur mit dem Teaser, niemals erfundenen Text (mit synthetischem Fixture getestet).
- **Keine Videoseiten:** Im 49 Einträge umfassenden Hauptfeed wurden keine „/video/"-Links gefunden — es gibt keinen Video-Zweig.
- **Namenshinweis:** `derwesten-mcp` ist auf PyPI und npm frei (beide 404), und das offizielle MCP-Register listet keinen derwesten.de-Server — eine völlig freie Spur.
- Daten: Öffentlicher RSS-Feed und Artikelseiten von derwesten.de — kein Schlüssel, kein Login, nur lesend.

## Entwicklung

```bash
python3 -m venv .venv && .venv/bin/pip install "mcp<2" httpx pytest
.venv/bin/pip install -e .
.venv/bin/python -m pytest tests/ -q
```

- `tests/test_domain.py` — offline, parst den echten aufgezeichneten Feed (5 Einträge) plus drei echte Artikelseiten (Politik, Wetter, BVB) und synthetische Paywall- / Ohne-JSON-LD-Fixtures
- `tests/test_live.py` — vorsichtige Live-Anfragen an derwesten.de

Tests: 22/22 grün (14 offline + 8 live, 2026-12-11).

## Lizenz

[PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0/) — kostenlos für private und nicht-kommerzielle Nutzung; kommerzielle Nutzung braucht eine separate Lizenz (siehe LICENSE).

---

Built by [Mohammad Abbasi](https://github.com/mohammad-abbasi-sh) — [Almanibama](https://almanibama.ir) · [mabbasi.ir](https://mabbasi.ir)
