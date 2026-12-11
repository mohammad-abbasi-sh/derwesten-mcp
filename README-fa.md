# derwesten-mcp 📰

mcp-name: io.github.mohammad-abbasi-sh/derwesten-mcp

سرور MCP غیررسمی و **فقط‌خواندنی** برای **[derwesten.de](https://www.derwesten.de)** (در وستن) — برند خبری دیجیتال فونکه برای نوردراین-وستفالن و منطقهٔ روهر، خانهٔ آنلاین WAZ — از طریق فید رسمی RSS (بدون کلید، بدون ورود) و صفحه‌های مقاله که متن کامل آن‌ها از پاراگراف‌های `<article>` رندرشده در سرور می‌آید. تازه‌ترین خبرها، خبرها بر اساس موضوع، جست‌وجوی کلیدواژه، خبرها بر اساس نویسنده، فهرست موضوع‌ها و متن کامل مقالات. بدون کلید، بدون ورود.

> ساختهٔ محمد عباسی در چارچوب «کارخانهٔ MCP آلمان». وابسته به derwesten.de نیست.

## برای ایجنت‌های هوش مصنوعی

به پیکربندی MCP Client اضافه کنید (stdio):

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

یا به‌صورت محلی اجرا کنید: `python -m derwesten_mcp.server` (نیازمند `mcp<2` و `httpx`).

## ابزارها

| ابزار | توضیح |
|------|-------|
| `derwesten_latest` | تازه‌ترین خبرهای derwesten.de (فید رسمی RSS، ۴۹ مورد)، جدیدترین اول — `limit` بین ۱ تا ۴۰. هر مورد عنوان، لینک مقاله، تیزر، بخش (از مسیر لینک)، موضوع‌ها (مقادیر `<category>` فید)، نویسنده (dc:creator — در همهٔ موارد بررسی‌شده موجود است)، آدرس تصویر (enclosure، ‏www.derwesten.de/wp-content/uploads) و زمان انتشار دارد |
| `derwesten_by_topic` | تازه‌ترین خبرهای derwesten.de دربارهٔ یک موضوع (مقادیر `<category>` فید) — `topic`: ‏`Politik`، ‏`Region`، ‏`BVB`، ‏`S04`، ‏`Verbraucher`، ‏`Deals` و… (تطابق دقیق، بدون حساسیت به بزرگی و کوچکی حروف)؛ `limit` بین ۱ تا ۴۰ |
| `derwesten_search_news` | جست‌وجوی خبرهای derwesten.de با کلیدواژه (عنوان + تیزر + بخش + موضوع‌ها + نویسنده) در فید رسمی RSS (۴۹ مورد) — `query` (مثلاً «BVB» یا «NRW»)، `limit` بین ۱ تا ۴۰. جدیدترین اول، بدون تکرار لینک |
| `derwesten_by_author` | تازه‌ترین خبرهای derwesten.de از یک نویسنده (فیلد dc:creator فید) — `author` (مثلاً «Daniel Sobolewski»، تطابق زیررشته‌ای، بدون حساسیت به بزرگی و کوچکی حروف)، `limit` بین ۱ تا ۴۰ |
| `derwesten_topics` | موضوع‌های derwesten.de (مقادیر `<category>` فید) با تعداد موردها، پرتکرارترین اول — Politik، Region، BVB، S04، Verbraucher، Deals و… |
| `derwesten_get_article` | متن کامل یک صفحهٔ مقالهٔ derwesten.de (پاراگراف‌های `<article>` رندرشده در سرور) — `url`: آدرس مقالهٔ derwesten.de (‎/politik/‎<slug>‎-id<digits>.html). عنوان، زمان انتشار، نویسنده (در خبرهای خبرگزاری بدون بای‌لاین خالی است)، بخش، متن و تعداد کلمات را برمی‌گرداند. صفحهٔ پولی (JSON-LD ‏isAccessibleForFree=false + بدون متن قابل استفاده) فقط تیزر را با `paywalled: true` برمی‌گرداند. آدرس‌های فید، صفحهٔ اصلی و لینک‌های خارجی رد می‌شوند |
| `derwesten_health` | بررسی دسترسی (ok / blocked / error) — یک درخواست مؤدبانه |

نکته‌ها:
- سرور فید رسمی **RSS** را می‌خواند — `https://www.derwesten.de/feed` (۴۹ مورد، عنوان کانال «- DerWesten.de»، بررسی زنده در ۲۰۲۶-۱۲-۱۱؛ ‎/rss/‎ با ۳۰۱ به آن هدایت می‌شود).
- **فید بخش وجود ندارد** — آدرس‌های `/rss/politik` و `/rss/sport` و `/rss/region` با HTTP 200 صفحهٔ اصلی بخش را به‌صورت HTML برمی‌گردانند، نه فید. تنها فید، فید اصلی است. موضوع‌ها از مقادیر `<category>` فید می‌آیند (در فید بررسی‌شده: Politik ‏۹، Region ‏۱۱، BVB ‏۴، S04 ‏۶، Verbraucher ‏۳، Deals ‏۶ و…)؛ بخش از مسیر لینک به دست می‌آید (‎/politik/‎، ‎/region/‎، ‎/sport/‎، ‎/staedte/‎، ‎/verbraucher/‎ و…). جست‌وجو و جست‌وجو بر اساس نویسنده فقط روی فید اصلی انجام می‌شود که همه‌چیز را پوشش می‌دهد.
- **موردهای فید نویسنده، تصویر و موضوع دارند، اما پرچم پولی ندارند** — نویسنده `dc:creator` است (۴۹ از ۴۹ در فید بررسی‌شده)، تصویر آدرس `<enclosure>` است (image/jpeg، ‏www.derwesten.de/wp-content/uploads)، تیزر `<description>` به‌صورت متن ساده است. `content:encoded` وجود ندارد. هر ۴۹ لینک بررسی‌شدهٔ فید روی derwesten.de هستند — لینک خارجی دیده نشد، اما محافظ باقی است. آدرس مقاله‌های در وستن به `-id<digits>.html` ختم می‌شود (وردپرس)؛ واکش مقاله این را اجبار می‌کند.
- **متن مقاله، صادقانه:** صفحه‌های derwesten.de **یک بلوک JSON-LD دارند — یک @graph با NewsArticle** (headline، datePublished، articleSection، wordCount؛ بدون articleBody، بدون description، بدون isAccessibleForFree در صفحه‌های بررسی‌شده) به‌علاوهٔ گره‌های Person که @id نویسنده به آن‌ها وصل می‌شود. بررسی‌شده: مقالهٔ سیاست ۴۳۱ کلمه، مقالهٔ آب‌وهوا ۴۰۸ کلمه، مقالهٔ BVB ‏۵۲۳ کلمه. متن، پاراگراف‌های `<article>` رندرشده در سرور است — متن `<p>` به ترتیب سند به‌علاوهٔ تیترهای فرعی `<h2>` (به‌عنوان خط بخش نگه داشته می‌شوند، بعضی با 📌 در ابتدا) و پاراگراف‌های `<blockquote>` — بدون پیام «Folge DER WESTEN auf Social Media:» و تیزر «>> Auch interessant: ...» و سربرگ پایانی «Mehr Nachrichten:». نویسندهٔ JSON-LD فهرستی از ارجاع‌های @id است که به گره‌های Person در @graph وصل می‌شوند («Svenja Brüning»، «Lorenzo Gammuto»، «Daniel Sobolewski»). تاریخ از datePublished در JSON-LD می‌آید («2026-12-11T10:16:20Z») و در نبود آن از برچسب `<time datetime="…">`.
- **پی‌وال (دفاعی، تأییدنشده):** در هیچ صفحهٔ بررسی‌شده نشانهٔ پی‌وال پیدا نشد (۰ مورد برای «Paywall» و «DER WESTEN+» و «isAccessibleForFree» و «contentAccessBlocked» در نمونه‌های سیاست، آب‌وهوا و BVB) و فید هم پرچم پریمیوم ندارد — پس شاخهٔ پی‌وال مبتنی بر نشانگر وجود ندارد. تنها سیگنال پی‌وال که رعایت می‌شود پرچم `isAccessibleForFree=false` در JSON-LD است: صفحه‌ای که این پرچم را داشته باشد و متن قابل استفاده نداشته باشد، فقط تیزر را با `paywalled: true` برمی‌گرداند، هرگز متن ساختگی (با فیکسچر مصنوعی تست شده است).
- **صفحهٔ ویدیویی نیست:** در فید اصلی ۴۹ موردی هیچ لینک «/video/» پیدا نشد — شاخهٔ ویدیو وجود ندارد.
- **یادداشت نام:** `derwesten-mcp` در PyPI و npm آزاد است (هر دو ۴۰۴) و رجیستری رسمی MCP هیچ سروری برای derwesten.de ندارد — مسیری کاملاً آزاد.
- داده‌ها: فید عمومی RSS و صفحه‌های مقالهٔ derwesten.de — بدون کلید، بدون ورود، فقط‌خواندنی.

## توسعه

```bash
python3 -m venv .venv && .venv/bin/pip install "mcp<2" httpx pytest
.venv/bin/pip install -e .
.venv/bin/python -m pytest tests/ -q
```

- `tests/test_domain.py` — آفلاین، فید واقعی ضبط‌شده (۵ مورد) به‌علاوهٔ سه صفحهٔ مقالهٔ واقعی (سیاست، آب‌وهوا، BVB) و فیکسچرهای مصنوعی پی‌وال / بدون JSON-LD را تجزیه می‌کند
- `tests/test_live.py` — درخواست‌های زندهٔ محتاطانه به derwesten.de

تست‌ها: ۲۲/۲۲ سبز (۱۴ آفلاین + ۸ زنده، ۲۰۲۶-۱۲-۱۱).

## مجوز

[PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0/) — رایگان برای استفادهٔ شخصی و غیرتجاری؛ استفادهٔ تجاری نیازمند مجوز جداگانه است (به LICENSE مراجعه کنید).

---

Built by [Mohammad Abbasi](https://github.com/mohammad-abbasi-sh) — [Almanibama](https://almanibama.ir) · [mabbasi.ir](https://mabbasi.ir)
