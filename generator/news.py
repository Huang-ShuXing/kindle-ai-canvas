"""Free, zero-dependency live trending news fetcher (Chinese tech/world RSS + Hacker News)."""

import json
import re
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET


RSS_SOURCES = [
    ("36氪", "https://36kr.com/feed"),
    ("少数派", "https://sspai.com/feed"),
    ("BBC中文", "https://feeds.bbci.co.uk/zhongwen/simp/rss.xml"),
    ("IT之家", "https://www.ithome.com/rss/"),
]


def _clean_text(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _fetch_rss(source_name: str, url: str, limit: int = 6) -> list[dict]:
    items: list[dict] = []
    try:
        req = Request(url, headers={"User-Agent": "Mozilla/5.0 KindleAICanvas/2.2"})
        with urlopen(req, timeout=10) as resp:
            raw = resp.read()
        root = ET.fromstring(raw)
        # Support both RSS <item> and Atom <entry>
        nodes = root.findall(".//item")
        if not nodes:
            nodes = root.findall(".//{http://www.w3.org/2005/Atom}entry")
        for node in nodes[:limit]:
            title_el = node.find("title")
            if title_el is None:
                title_el = node.find("{http://www.w3.org/2005/Atom}title")
            title = _clean_text(title_el.text if title_el is not None and title_el.text else "")
            if title:
                items.append({"source": source_name, "title": title})
    except Exception as exc:
        print(f"[News WARN] Skip {source_name}: {exc}")
    return items


def _fetch_hacker_news(limit: int = 6) -> list[dict]:
    items: list[dict] = []
    try:
        req = Request(
            "https://hacker-news.firebaseio.com/v0/topstories.json",
            headers={"User-Agent": "KindleAICanvas/2.2"},
        )
        with urlopen(req, timeout=8) as resp:
            ids = json.loads(resp.read().decode("utf-8"))[:limit]
        for story_id in ids:
            s_req = Request(
                f"https://hacker-news.firebaseio.com/v0/item/{story_id}.json",
                headers={"User-Agent": "KindleAICanvas/2.2"},
            )
            with urlopen(s_req, timeout=6) as s_resp:
                story = json.loads(s_resp.read().decode("utf-8"))
                title = _clean_text(story.get("title", ""))
                if title:
                    items.append({"source": "HackerNews", "title": title})
    except Exception as exc:
        print(f"[News WARN] Skip HackerNews: {exc}")
    return items


def fetch_trending_news(max_items: int = 16) -> list[dict]:
    """Fetch live trending headlines interleaved across multiple free public feeds."""
    per_source_limit = 8 if max_items > 16 else 5
    buckets: list[list[dict]] = []

    for name, url in RSS_SOURCES:
        items = _fetch_rss(name, url, limit=per_source_limit)
        if items:
            buckets.append(items)

    if sum(len(b) for b in buckets) < max_items:
        hn_items = _fetch_hacker_news(limit=8)
        if hn_items:
            buckets.append(hn_items)

    # Round-robin interleave across sources so both Page 1 and Page 2 get balanced diversity
    collected: list[dict] = []
    seen: set[str] = set()
    idx = 0
    while len(collected) < max_items:
        added_any = False
        for bucket in buckets:
            if idx < len(bucket):
                item = bucket[idx]
                if item["title"] not in seen:
                    seen.add(item["title"])
                    collected.append(item)
                    if len(collected) >= max_items:
                        break
                added_any = True
        if not added_any:
            break
        idx += 1

    return collected[:max_items]
