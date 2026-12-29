import urllib.request
import json
import xml.etree.ElementTree as ET
from datetime import datetime
import hashlib
import mimetypes

FEED_BASE_URL = "https://fn-api.cc"


HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
}


def fetch_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req) as response:
            return json.loads(response.read().decode())
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return None


def fetch_news():
    return fetch_json("https://prod.fn-api.cc/v1/news")


def format_rss_date(date_str):
    if not date_str:
        return None
    try:
        # The API returns strings like "2021-09-12T17:34:19.796Z"
        # Convert to RFC 822: "Sun, 12 Sep 2021 17:34:19 GMT"
        clean_date = date_str.replace("T", " ").replace("Z", "")
        if "." in clean_date:
            clean_date = clean_date.split(".")[0]
        dt = datetime.strptime(clean_date, "%Y-%m-%d %H:%M:%S")
        return dt.strftime("%a, %d %b %Y %H:%M:%S GMT")
    except Exception as e:
        print(f"Date parsing error for {date_str}: {e}")
        return None


def item_guid(title, body, category_id, date_str):
    key = f"{category_id}|{date_str}|{title}|{body}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]


def image_mime(url):
    guessed, _ = mimetypes.guess_type(url)
    if guessed and guessed.startswith("image/"):
        return guessed
    return "image/jpeg"


def add_item(channel, title, body, image=None, date_str=None, key=None):
    """Append one fully-formed RSS item (link, guid, enclosure)."""
    title = (title or "").strip()
    body = (body or "").strip()
    if not title and not body:
        return
    gid = item_guid(title, body, key or "", date_str or "")
    item = ET.SubElement(channel, "item")
    ET.SubElement(item, "title").text = title or "Untitled"
    ET.SubElement(item, "guid", attrib={"isPermaLink": "false"}).text = gid
    ET.SubElement(item, "link").text = f"{FEED_BASE_URL}/#{gid}"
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


def create_rss(data, season=None):
    rss = ET.Element("rss", version="2.0", attrib={
        "xmlns:media": "http://search.yahoo.com/mrss/"
    })
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = "FN Api News Feed"
    ET.SubElement(channel, "link").text = FEED_BASE_URL
    ET.SubElement(channel, "description").text = "Automatically updated news from FN Api"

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
    if news_data or season:
        create_rss(news_data, season)