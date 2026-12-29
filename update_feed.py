import urllib.request
import urllib.error
import json
import time
import xml.etree.ElementTree as ET
from datetime import datetime
import hashlib
import mimetypes

FEED_BASE_URL = "https://fn-api.cc"
FORTNITE_BASE = "https://www.fortnite.com"
MAX_FORTNITE_ARTICLES = 20


# fortnite.com sits behind Cloudflare which 403s minimal requests; a full
# browser header set (Referer + Sec-Fetch + Accept) passes reliably.
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-origin",
    "Referer": "https://www.fortnite.com/news?lang=en-US",
}


def fetch_json(url, retries=2):
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(req) as response:
                return json.loads(response.read().decode())
        except urllib.error.HTTPError as e:
            print(f"Error fetching {url}: {e} (attempt {attempt + 1}/{retries + 1})")
            if attempt < retries:
                time.sleep(10 * (attempt + 1))
        except Exception as e:
            print(f"Error fetching {url}: {e}")
            return None
    return None


def fetch_news():
    return fetch_json("https://prod.fn-api.cc/v1/news")


def format_rss_date(date_str):
    if not date_str:
        return None
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%b %d, %Y"):
        try:
            dt = datetime.strptime(date_str.replace("Z", "").split(".")[0], fmt)
            if fmt in ("%Y-%m-%d", "%b %d, %Y"):
                return dt.strftime("%a, %d %b %Y 12:00:00 GMT")
            return dt.strftime("%a, %d %b %Y %H:%M:%S GMT")
        except ValueError:
            continue
    print(f"Date parsing error for {date_str}")
    return None


def item_guid(title, body, category_id, date_str):
    key = f"{category_id}|{date_str}|{title}|{body}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]


def image_mime(url):
    guessed, _ = mimetypes.guess_type(url)
    if guessed and guessed.startswith("image/"):
        return guessed
    return "image/jpeg"


def add_item(channel, title, body, image=None, date_str=None, key=None, link=None, categories=None):
    """Append one fully-formed RSS item (link, guid, enclosure)."""
    title = (title or "").strip()
    body = (body or "").strip()
    if not title and not body:
        return
    gid = item_guid(title, body, key or "", date_str or "")
    item = ET.SubElement(channel, "item")
    ET.SubElement(item, "title").text = title or "Untitled"
    ET.SubElement(item, "guid", attrib={"isPermaLink": "false"}).text = gid
    ET.SubElement(item, "link").text = link or f"{FEED_BASE_URL}/#{gid}"
    for cat in categories or []:
        ET.SubElement(item, "category").text = cat
    if body:
        ET.SubElement(item, "description").text = body
    if image:
        ET.SubElement(item, "enclosure", attrib={
            "url": image,
            "type": image_mime(image),
            "length": "0",
        })
    formatted = format_rss_date(date_str)
    if formatted:
        ET.SubElement(item, "pubDate").text = formatted


def resolve_remix_flat(values):
    """Expand a Remix `.data` flat-array payload (entries reference each other
    by `_N` index keys) into plain nested dicts/lists. Same algorithm as
    RSSHub's fortnite/news route."""
    def is_index_object(v):
        return (
            isinstance(v, dict) and v
            and all(isinstance(k, str) and k.startswith("_") and k[1:].lstrip("-").isdigit() for k in v)
        )

    def resolve(v):
        if isinstance(v, list):
            return [resolve(values[e]) if isinstance(e, int) else resolve(e) for e in v]
        if is_index_object(v):
            return {str(values[int(k[1:])]): resolve(values[idx]) for k, idx in v.items()}
        return v

    return resolve(values[0])


def fetch_remix_json(url):
    raw = fetch_json(url)
    if not isinstance(raw, list):
        return None
    try:
        return resolve_remix_flat(raw)
    except Exception as e:
        print(f"Error resolving {url}: {e}")
        return None


def render_rich_text(raw):
    """Render a Hygraph rich-text tree to plain text."""
    parts = []
    for child in (raw or {}).get("children", []) or []:
        if isinstance(child.get("text"), str):
            parts.append(child["text"])
        elif "children" in child:
            inner = render_rich_text(child)
            if inner:
                parts.append(inner)
    return " ".join(p.strip() for p in parts if p.strip())


def fetch_fortnite_article(link):
    """Fetch one fortnite.com article's publishedDate + body text via its
    `.data` endpoint (not behind the Cloudflare challenge that blocks the
    HTML pages). Returns (published_date, description) or (None, None)."""
    data = fetch_remix_json(f"{FORTNITE_BASE}{link}.data?lang=en-US")
    try:
        article = data["routes/news.$"]["data"]["newsArticle"]
    except (TypeError, KeyError):
        return None, None
    paragraphs = []
    for section in article.get("sections") or []:
        if section.get("__typename") == "ElementRichText":
            text = render_rich_text((section.get("text") or {}).get("raw"))
            if text:
                paragraphs.append(text)
    return article.get("publishedDate"), "\n\n".join(paragraphs)


def fetch_fortnite_news():
    """Scrape the fortnite.com news listing via the Remix `.data` endpoints.
    Returns a list of card dicts, newest first, deduped by link."""
    cards = []
    seen = set()
    for page in (1, 2):
        data = fetch_remix_json(f"{FORTNITE_BASE}/news.data?lang=en-US&page={page}")
        try:
            page_data = data["routes/news._index"]["data"]
        except (TypeError, KeyError):
            continue
        page_cards = list(page_data.get("featuredNewsItems") or [])
        page_cards += list((page_data.get("recentNewsItems") or {}).get("newsItems") or [])
        for card in page_cards:
            if not isinstance(card, dict):
                continue
            link = card.get("link")
            if not link or link in seen:
                continue
            seen.add(link)
            cards.append(card)
    def sort_key(card):
        try:
            return datetime.strptime(card.get("date") or "", "%b %d, %Y")
        except ValueError:
            return datetime.min

    cards.sort(key=sort_key, reverse=True)
    return cards[:MAX_FORTNITE_ARTICLES]


def create_rss(data, season=None, fortnite_cards=None):
    rss = ET.Element("rss", version="2.0", attrib={
        "xmlns:media": "http://search.yahoo.com/mrss/"
    })
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = "FN Api News Feed"
    ET.SubElement(channel, "link").text = FEED_BASE_URL
    ET.SubElement(channel, "description").text = "Automatically updated news from FN Api and fortnite.com/news"

    # Official fortnite.com news articles (freshest source; scraped via the
    # site's Remix .data endpoints which are not Cloudflare-challenged).
    for card in fortnite_cards or []:
        link = card.get("link") or ""
        url = link if link.startswith("http") else f"{FORTNITE_BASE}{link}"
        tags = [t.get("label") for t in card.get("tags") or [] if t.get("label")]
        published, body = None, ""
        if link.startswith("/"):
            try:
                published, body = fetch_fortnite_article(link)
                time.sleep(2)  # be polite to the origin
            except Exception as e:
                print(f"Article fetch failed for {link}: {e}")
        if not body:
            body = f"{card.get('heading', '')} ({card.get('date', '')})"
        add_item(
            channel,
            title=card.get("heading"),
            body=body,
            image=card.get("imgSrc"),
            date_str=published or card.get("date"),
            key=link,
            link=url,
            categories=tags,
        )

    # Current season news (freshest content; the in-game MOTD feeds are archival)
    if season and season.get("current"):
        display = season.get("displayName") or f"Season {season.get('season')}"
        name = season.get("name")
        title = f"{display}: {name}" if name else display
        lines = []
        if season.get("start"):
            lines.append(f"Season started {season['start'][:10]}.")
        if season.get("end"):
            lines.append(f"Ends {season['end'][:10]} ({season.get('daysRemaining', '?')} days remaining).")
        if season.get("trailer"):
            lines.append(f"Trailer: {season['trailer']}")
        images = season.get("images") or {}
        add_item(
            channel,
            title=title,
            body=" ".join(lines),
            image=images.get("icon") or images.get("background"),
            date_str=season.get("start"),
            key="season",
        )

    if not data or "data" not in data:
        return

    for category in data["data"]:
        cat_id = category.get("id", "")
        for msg in category.get("messages", []):
            if msg.get("hidden", False):
                continue

            # The MOTD messages have no per-message date; fall back to the
            # feed's lastModified. Skip empty/junk messages.
            add_item(
                channel,
                title=(msg.get("title") or "").strip(),
                body=(msg.get("body") or "").strip(),
                image=msg.get("image"),
                date_str=msg.get("lastModified") or category.get("lastModified"),
                key=cat_id,
            )

    tree = ET.ElementTree(rss)
    ET.indent(tree, space="  ")
    with open("rss.xml", "wb") as f:
        f.write(b'<?xml version="1.0" encoding="UTF-8"?>\n')
        tree.write(f, encoding="utf-8", xml_declaration=False)
    print("Successfully updated rss.xml")


if __name__ == "__main__":
    news_data = fetch_news()
    season = (fetch_json("https://prod.fn-api.cc/v1/seasons/current") or {}).get("data")
    fortnite_cards = fetch_fortnite_news()
    print(f"Fetched {len(fortnite_cards)} fortnite.com articles")
    if news_data or season or fortnite_cards:
        create_rss(news_data, season, fortnite_cards)