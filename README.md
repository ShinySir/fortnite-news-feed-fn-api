# Fortnite News Feed

Automatically generates an RSS feed combining official [fortnite.com/news](https://www.fortnite.com/news) articles with in-game news from the [FN Api](https://fn-api.cc).

**Live feed:** `https://shinysir.github.io/fortnite-news-feed-fn-api/rss.xml`

## Features

- **Current news:** Full articles from fortnite.com/news — title, publication date, body text, thumbnail, and category tags — newest first.
- **In-game news:** Current season info plus Battle Royale, Save the World, and Creative message feeds from FN Api.
- **Automatic updates:** A GitHub Action runs every hour, regenerates `rss.xml`, and commits it only when something changed.
- **No dependencies:** Pure Python standard library; nothing to install.
- **For Millennium External Data Sources Plugin:** Items carry unique GUIDs, real permalinks, RFC 822 dates, and `<enclosure type="image/*">` thumbnails, matching what the [Millennium](https://github.com/tsukasa/millennium-external-data-sources) external data sources plugin expects.

## How it works

1. `update_feed.py` scrapes the fortnite.com news listing via the site's Remix `.data` endpoints (`https://www.fortnite.com/news.data?lang=en-US`), which are not behind Cloudflare's browser challenge, using a full browser header set to get past Cloudflare's header checks.
2. Each article's own `.data` endpoint is fetched for its `publishedDate` and full body text (rich-text sections rendered to plain text).
3. Season data (`/v1/seasons/current`) and in-game news feeds (`/v1/news`) are pulled from FN Api.
4. Everything is merged, sorted newest first, and written to `rss.xml`.
5. The GitHub Actions workflow (hourly cron + manual dispatch) runs the script and commits changes with `stefanzweifel/git-auto-commit-action`.

## Usage

Point your RSS reader — or the Millennium plugin's feed source — at:

```
https://shinysir.github.io/fortnite-news-feed-fn-api/rss.xml
```

To force an update, run the **Update News Feed** workflow manually from the Actions tab.
