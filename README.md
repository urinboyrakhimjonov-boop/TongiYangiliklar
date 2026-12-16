# Tongi Yangiliklar

Bugungi va kechagi asosiy **iqtisodiy, moliyaviy va siyosiy** yangiliklar — [Kun.uz](https://kun.uz), [Daryo.uz](https://daryo.uz) va [Kursiv.uz](https://kursiv.uz) dan.

## How it works
- `scripts/fetch_news.py` (Python stdlib only) reads each site's RSS feed and section pages, keeps only
  today's and yesterday's posts (Tashkent time), classifies them as politics / economy / finance
  and writes `data/news.json`.
- `index.html` + `assets/` is a static page that renders that JSON with day, topic and source filters.
- `.github/workflows/update-news.yml` refreshes the data every 30 minutes.

## Run locally
```bash
python3 scripts/fetch_news.py
python3 -m http.server 8000   # open http://localhost:8000
```

## Publish
Settings → Pages → Deploy from branch `main` / root.

Only headlines and short summaries are shown, each linking to the original article.
