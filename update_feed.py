import urllib.request
import json
import xml.etree.ElementTree as ET
from datetime import datetime
import hashlib
import mimetypes

FEED_BASE_URL = "https://fn-api.cc"


def fetch_news():
    url = "https://prod.fn-api.cc/v1/news"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req) as response:
            return json.loads(response.read().decode())
    except Exception as e:
        print(f"Error fetching news: {e}")
        return None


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


def create_rss(data):
    rss = ET.Element("rss", version="2.0", attrib={
        "xmlns:media": "http://search.yahoo.com/mrss/"
    })
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = "FN Api News Feed"
    ET.SubElement(channel, "link").text = FEED_BASE_URL
    ET.SubElement(channel, "description").text = "Automatically updated news from FN Api"

    if not data or "data" not in data:
        return

    for category in data["data"]:
        cat_id = category.get("id", "")
        for msg in category.get("messages", []):
            if msg.get("hidden", False):
                continue

            title = (msg.get("title") or "").strip()
            body = (msg.get("body") or "").strip()

            # Skip empty/junk messages (e.g. category placeholders with no content)
            if not title and not body:
                continue

            item = ET.SubElement(channel, "item")

            ET.SubElement(item, "title").text = title or "Untitled"

            # guid: unique per item
            gid = item_guid(title, body, cat_id, msg.get("lastModified") or category.get("lastModified", ""))
            ET.SubElement(item, "guid", attrib={
                "isPermaLink": "false"
            }).text = gid

            # link: REQUIRED by the Millennium parser - items without a valid
            # http(s) link are silently dropped. Use a unique fragment per item
            # so deduplication doesn't collapse items sharing a base URL.
            ET.SubElement(item, "link").text = f"{FEED_BASE_URL}/#{gid}"

            if body:
                ET.SubElement(item, "description").text = body

            # Image: the parser only recognizes <enclosure type="image/*"> or
            # media:content/media:thumbnail. Custom <image> tags are ignored.
            image = msg.get("image")
            if image:
                ET.SubElement(item, "enclosure", attrib={
                    "url": image,
                    "type": image_mime(image),
                    "length": "0",
                })

            pub_date = msg.get("lastModified") or category.get("lastModified")
            formatted = format_rss_date(pub_date)
            if formatted:
                ET.SubElement(item, "pubDate").text = formatted

    tree = ET.ElementTree(rss)
    ET.indent(tree, space="  ")
    with open("rss.xml", "wb") as f:
        f.write(b'<?xml version="1.0" encoding="UTF-8"?>\n')
        tree.write(f, encoding="utf-8", xml_declaration=False)
    print("Successfully updated rss.xml")


if __name__ == "__main__":
    news_data = fetch_news()
    if news_data:
        create_rss(news_data)