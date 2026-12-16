#!/usr/bin/env python3
"""Collect today's and yesterday's key financial, economic and political news
from kun.uz, daryo.uz and kursiv.uz and write data/news.json.

Standard library only. Usage: python3 scripts/fetch_news.py
"""
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.request import Request, urlopen

TZ = timezone(timedelta(hours=5))  # Asia/Tashkent
UA = {"User-Agent": "Mozilla/5.0 (compatible; TongiYangiliklarBot/1.0)"}
OUT = Path(__file__).resolve().parent.parent / "data" / "news.json"

NOW = datetime.now(TZ)
DAYS = {NOW.date(), (NOW - timedelta(days=1)).date()}

# ---- topic rules -----------------------------------------------------------
# Sections that are already financial/economic by themselves.
SECTION_TOPIC = {
    "iqtisodiyot": "economy", "biznes": "economy", "daryo-biznes": "economy",
    "kripto": "finance", "moliya": "finance",
    "банки и финансы": "finance", "инвестиции": "finance",
}
# Keyword rules for general sections (stems, lower-case).
KEYWORDS = {
    "politics": [
        "prezident", "hukumat", "vazirlar mahkamasi", "vazir", "parlament", "senat",
        "qonunchilik palata", "oliy majlis", "saylov", "farmon", "qaror", "qonun",
        "sanksiya", "diplomat", "muzokara", "tashqi ishlar", "bmt", "nato", "yevropa ittifoq",
        "mudofaa", "hokim", "deputat", "siyosat", "kelishuv", "shartnoma", "sammit",
        "президент", "правительств", "министр", "парламент", "сенат", "закон", "указ",
        "постановлени", "выбор", "санкци", "переговор", "дипломат", "саммит", "депутат", "хоким",
    ],
    "economy": [
        "iqtisod", "inflyatsiya", "eksport", "import", "bojxona", "soliq", "byudjet", "tarif",
        "narx", "gaz", "elektr", "energetika", "sanoat", "qishloq xo‘jalik", "investitsiya",
        "ish haqi", "pensiya", "ishsizlik", "yalpi ichki mahsulot", "yim",
        "экономик", "инфляц", "экспорт", "импорт", "таможн", "налог", "бюджет", "тариф",
        "цен", "газ", "электро", "энергет", "промышленн", "инвестиц", "зарплат", "пенси",
        "ввп", "рост", "торговл",
    ],
    "finance": [
        "bank", "valyuta", "dollar", "so‘m", "kurs", "kredit", "foiz", "stavka", "aksiya",
        "obligatsiya", "birja", "moliya", "depozit", "to‘lov", "kripto", "bitcoin",
        "банк", "валют", "доллар", "сум", "курс", "кредит", "ставк", "акци", "облигаци",
        "бирж", "финанс", "депозит", "платеж", "платёж", "крипт", "биткоин",
    ],
}
# Words that mark a story as not key news (sport, gossip, crime, entertainment).
EXCLUDE = [
    "futbol", "футбол", "transfermarkt", "защитник", "чемпионат", "матч", "uefa", "fifa",
    "kontsert", "концерт", "певиц", "певец", "актёр", "актер", "актрис", "сериал", "шоу",
    "собчак", "bloger", "блогер", "jinoiy", "преступн", "убийств", "qotillik", "halok bo",
    "yong‘in", "пожар", "дтп", "yo‘l-transport", "motam",
]

# Sections that are never key news for this site.
SKIP_SECTIONS = {
    "sport", "avto", "kino", "madaniyat", "layfstayl", "lifestyle", "авто", "кино и сериалы",
    "гаджеты", "спорт", "истории", "ayollar-dunyosi", "soglom-hayot", "turizm", "show-business",
}

# ---- sources ---------------------------------------------------------------
SOURCES = {
    "kun": {
        "name": "Kun.uz", "lang": "uz",
        "rss": ["https://kun.uz/news/rss?lang=uz"],
        "pages": [f"https://kun.uz/news/category/{c}" for c in
                  ("iqtisodiyot", "moliya", "biznes", "uzbekiston", "jahon")],
        "base": "https://kun.uz",
        "date_re": r'href="(/news/(\d{4})/(\d{2})/(\d{2})/[^"?#]+)"',
    },
    "daryo": {
        "name": "Daryo.uz", "lang": "uz",
        "rss": ["https://daryo.uz/oz/rss-full/"],
        "pages": [f"https://daryo.uz/category/{c}/" for c in
                  ("iqtisodiyot", "moliya", "daryo-biznes", "kripto", "dunyo")]
                 + ["https://daryo.uz/country/uzbekistan/"],
        "base": "https://daryo.uz",
        "date_re": r'href="((?:https://daryo\.uz)?/(\d{4})/(\d{2})/(\d{2})/[^"?#]+)"',
    },
    "kursiv": {
        "name": "Kursiv.uz", "lang": "ru",
        "rss": ["https://uz.kursiv.media/feed/"],
        "pages": [], "base": "https://uz.kursiv.media", "date_re": None,
    },
}

# kun.uz uses odd letters for Uzbek Latin; normalise them.
KUN_FIX = str.maketrans({"ö": "oʻ", "Ö": "Oʻ", "ş": "sh", "Ş": "Sh", "ç": "ch", "Ç": "Ch",
                         "ğ": "gʻ", "Ğ": "Gʻ", "ñ": "ng", "Ñ": "Ng"})


def get(url, timeout=30):
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers=UA), timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            if attempt == 2:
                print(f"  ! {url}: {e}", file=sys.stderr)
    return ""


def clean(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    return re.sub(r"\s+", " ", s).strip()


def meta(page, prop):
    k = re.escape(prop)
    m = (re.search(r'<meta[^>]+(?:property|name)="%s"[^>]+content="([^"]*)"' % k, page)
         or re.search(r'<meta[^>]+content="([^"]*)"[^>]+(?:property|name)="%s"' % k, page))
    return html.unescape(m.group(1)).strip() if m else ""


def topic_for(section, title, text):
    sec = (section or "").strip().lower()
    if sec in SKIP_SECTIONS:
        return None
    if sec in SECTION_TOPIC:
        return SECTION_TOPIC[sec]
    hay = f"{title} {text}".lower()
    if any(x in title.lower() for x in EXCLUDE):
        return None
    scores = {t: sum(hay.count(k) for k in kws) for t, kws in KEYWORDS.items()}
    # titles weigh more than body snippets
    for t, kws in KEYWORDS.items():
        scores[t] += 2 * sum(title.lower().count(k) for k in kws)
    best = max(scores, key=scores.get)
    return best if scores[best] >= 3 else None


def parse_rss(src_id, url):
    out = []
    xml = get(url)
    if not xml:
        return out
    root = ET.fromstring(xml)
    for it in root.iter("item"):
        link = (it.findtext("link") or "").strip()
        link = re.sub(r"[?&]utm_[^#]*", "", link)
        try:
            dt = parsedate_to_datetime(it.findtext("pubDate")).astimezone(TZ)
        except Exception:  # noqa: BLE001
            continue
        out.append({
            "source": src_id, "url": link, "dt": dt,
            "title": clean(it.findtext("title")),
            "summary": clean(it.findtext("description"))[:400],
            "section": (it.findtext("category") or "").strip(),
        })
    return out


def scan_page(src_id, url, section):
    cfg = SOURCES[src_id]
    page = get(url)
    seen, out = set(), []
    for m in re.finditer(cfg["date_re"], page):
        href, y, mo, d = m.groups()
        if datetime(int(y), int(mo), int(d)).date() not in DAYS:
            continue
        full = href if href.startswith("http") else cfg["base"] + href
        if full not in seen:
            seen.add(full)
            out.append({"source": src_id, "url": full, "section": section, "dt": None,
                        "title": "", "summary": ""})
    return out


def enrich(item):
    page = get(item["url"])
    if not page:
        return item
    t = meta(page, "og:title")
    if t and not item["title"]:
        item["title"] = re.sub(r"\s*\|\s*Daryo\s*$", "", t)
    if not item["summary"]:
        item["summary"] = meta(page, "og:description")
    item["image"] = meta(page, "og:image")
    if item["dt"] is None:
        p = meta(page, "article:published_time")
        if p:
            item["dt"] = datetime.fromisoformat(p).astimezone(TZ)
    if not item["section"]:
        item["section"] = meta(page, "article:section")
    return item


def main():
    cands = {}
    jobs = []
    with ThreadPoolExecutor(8) as ex:
        for sid, cfg in SOURCES.items():
            for u in cfg["rss"]:
                jobs.append(ex.submit(parse_rss, sid, u))
            for u in cfg["pages"]:
                jobs.append(ex.submit(scan_page, sid, u, u.rstrip("/").split("/")[-1]))
        for j in jobs:
            for it in j.result():
                cands.setdefault(it["url"].rstrip("/"), it)
    print(f"candidates: {len(cands)}")

    # keep only today/yesterday where date is already known; others get dated in enrich()
    items = [c for c in cands.values() if c["dt"] is None or c["dt"].date() in DAYS]
    with ThreadPoolExecutor(8) as ex:
        items = list(ex.map(enrich, items))

    result = []
    for it in items:
        if not it["dt"] or it["dt"].date() not in DAYS or not it["title"]:
            continue
        if it["source"] == "kun":
            for k in ("title", "summary", "section"):
                it[k] = it[k].translate(KUN_FIX)
        topic = topic_for(it["section"], it["title"], it["summary"])
        if not topic:
            continue
        result.append({
            "source": it["source"], "title": it["title"], "summary": it["summary"][:300],
            "url": it["url"], "image": it.get("image", ""), "section": it["section"],
            "topic": topic, "lang": SOURCES[it["source"]]["lang"],
            "published": it["dt"].isoformat(timespec="minutes"),
        })
    result.sort(key=lambda x: x["published"], reverse=True)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({
        "generated": NOW.isoformat(timespec="minutes"),
        "days": sorted(d.isoformat() for d in DAYS),
        "sources": {k: {"name": v["name"], "lang": v["lang"]} for k, v in SOURCES.items()},
        "items": result,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    from collections import Counter
    print("kept:", len(result), Counter(r["source"] for r in result), Counter(r["topic"] for r in result))


if __name__ == "__main__":
    main()
