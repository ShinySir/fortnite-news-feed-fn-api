# Fortnite News Feed (FN Api)

This repository automatically fetches news feeds from the [FN Api](https://fn-api.cc) and generates an RSS feed.

## Features
- **Automatic Updates:** A GitHub Action runs every hour to fetch the latest news.
- **Multi-Mode Coverage:** Includes news from Battle Royale, Save the World, Creative, and more.
- **RSS Format:** Provides a standard `rss.xml` file for use in feed readers or websites.

## How it works
1. `update_feed.py` fetches JSON data from `https://prod.fn-api.cc/v1/news`.
2. The script parses the JSON and generates an `rss.xml` file.
3. GitHub Actions commits the updated `rss.xml` back to the repository.

## Usage
You can point your RSS reader to the raw URL of the `rss.xml` file in this repository.
