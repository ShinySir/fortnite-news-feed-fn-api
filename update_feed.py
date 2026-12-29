import urllib.request
import json
import xml.etree.ElementTree as ET
from datetime import datetime
import os

def fetch_news():
    url = "https://prod.fn-api.cc/v1/news"
    try:
        with urllib.request.urlopen(url) as response:
            return json.loads(response.read().decode())
    except Exception as e:
        print(f"Error fetching news: {e}")
        return None

def create_rss(data):
    # Create the root RSS element
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = "FN Api News Feed"
    ET.SubElement(channel, "link").text = "https://prod.fn-api.cc"
    ET.SubElement(channel, "description").text = "Automatically updated news from FN Api"

    if not data or "data" not in data:
        return

    for category in data["data"]:
        messages = category.get("messages", [])
        for msg in messages:
            # Skip hidden messages
            if msg.get("hidden", False):
                continue
            
            item = ET.SubElement(channel, "item")
            ET.SubElement(item, "title").text = msg.get("title") or f"News - {category.get('id')}"
            ET.SubElement(item, "description").text = msg.get("body")
            
            # Add image if available
            if msg.get("image"):
                ET.SubElement(item, "image").text = msg.get("image")
            
            # Set publication date (using lastModified from category or msg)
            pub_date = msg.get("lastModified") or category.get("lastModified")
            if pub_date:
                # Simple date conversion
                ET.SubElement(item, "pubDate").text = pub_date.replace("T", " ").replace(".", "").replace("-", " ")

    # Save to file
    tree = ET.ElementTree(rss)
    with open("rss.xml", "wb") as f:
        tree.write(f, encoding="utf-8", xml_declaration=True)
    print("Successfully updated rss.xml")

if __name__ == "__main__":
    news_data = fetch_news()
    if news_data:
        create_rss(news_data)
