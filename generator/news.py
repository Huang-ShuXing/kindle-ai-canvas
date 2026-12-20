"""Free, zero-dependency multi-platform live trending news fetcher (10 parallel Chinese & global sources)."""

from concurrent.futures import ThreadPoolExecutor
import json
import re
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET


HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 KindleAICanvas/3.3"
}

RSS_SOURCES = [
    ("爱范儿", "https://www.ifanr.com/feed", 8),
    ("BBC中文", "https://feeds.bbci.co.uk/zhongwen/simp/rss.xml", 8),
    ("少数派", "https://sspai.com/feed", 6),
    ("IT之家", "https://www.ithome.com/rss/", 8),
    ("TechCrunch", "https://techcrunch.com/feed/", 6),
    ("TheVerge", "https://www.theverge.com/rss/index.xml", 6),
]


def _clean_text(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _fetch_rss(source_name: str, url: str, limit: int = 8) -> list[dict]:
    items: list[dict] = []
    try:
        req = Request(url, headers=HEADERS)
        with urlopen(req, timeout=8) as resp:
            raw = resp.read()
        # Strip invalid XML control chars so strict parsers never fail unnecessarily
        xml_str = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", raw.decode("utf-8", errors="ignore"))
        root = ET.fromstring(xml_str.encode("utf-8"))
        nodes = root.findall(".//item")
        if not nodes:
            nodes = root.findall(".//{http://www.w3.org/2005/Atom}entry")
        for node in nodes[:limit]:
            title_el = node.find("title")
            if title_el is None:
                title_el = node.find("{http://www.w3.org/2005/Atom}title")
            title = _clean_text(title_el.text if title_el is not None and title_el.text else "")
            if title and len(title) >= 6:
                items.append({"source": source_name, "title": title})
    except Exception as exc:
        print(f"[News WARN] Skip {source_name}: {exc}")
    return items


def _fetch_wallstreetcn(limit: int = 10) -> list[dict]:
    """WallstreetCN (华尔街见闻) live global finance & macro newsflash."""
    items: list[dict] = []
    try:
        url = f"https://api-one-wscn.awtmt.com/apiv1/content/lives?channel=global-channel&limit={limit + 4}"
        req = Request(url, headers=HEADERS)
        with urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        for entry in data.get("data", {}).get("items", []):
            title = _clean_text(entry.get("title") or entry.get("content_text") or "")
            if title and len(title) >= 8:
                items.append({"source": "华尔街见闻", "title": title[:90]})
                if len(items) >= limit:
                    break
    except Exception as exc:
        print(f"[News WARN] Skip 华尔街见闻: {exc}")
    return items


def _fetch_baidu_hot(limit: int = 8) -> list[dict]:
    """Baidu Realtime Hot Search (百度热搜) breaking domestic & world topics."""
    items: list[dict] = []
    try:
        url = "https://top.baidu.com/api/board?platform=wise&tab=realtime"
        req = Request(url, headers=HEADERS)
        with urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))

        def walk(obj) -> None:
            if len(items) >= limit:
                return
            if isinstance(obj, dict):
                word = _clean_text(str(obj.get("word") or ""))
                desc = _clean_text(str(obj.get("desc") or ""))
                if word and len(word) >= 4 and not obj.get("isTop"):
                    full = f"{word}：{desc[:45]}" if desc and desc != word else word
                    items.append({"source": "百度热搜", "title": full})
                    return
                for v in obj.values():
                    walk(v)
            elif isinstance(obj, list):
                for el in obj:
                    walk(el)

        walk(data.get("data", {}).get("cards", []))
    except Exception as exc:
        print(f"[News WARN] Skip 百度热搜: {exc}")
    return items[:limit]


def _fetch_v2ex_hot(limit: int = 5) -> list[dict]:
    """V2EX Hot Topics (开发者与科技社区热议)."""
    items: list[dict] = []
    try:
        req = Request("https://www.v2ex.com/api/topics/hot.json", headers=HEADERS)
        with urlopen(req, timeout=8) as resp:
            rows = json.loads(resp.read().decode("utf-8", errors="ignore"))
        for r in rows[:limit]:
            title = _clean_text(r.get("title", ""))
            if title and len(title) >= 6:
                items.append({"source": "V2EX", "title": title})
    except Exception as exc:
        print(f"[News WARN] Skip V2EX: {exc}")
    return items


def _fetch_hacker_news(limit: int = 6) -> list[dict]:
    """Hacker News Top Stories (全球前沿科技与开源动态)."""
    items: list[dict] = []
    try:
        req = Request("https://hacker-news.firebaseio.com/v0/topstories.json", headers=HEADERS)
        with urlopen(req, timeout=6) as resp:
            ids = json.loads(resp.read().decode("utf-8"))[:limit]
        for story_id in ids:
            s_req = Request(f"https://hacker-news.firebaseio.com/v0/item/{story_id}.json", headers=HEADERS)
            with urlopen(s_req, timeout=5) as s_resp:
                story = json.loads(s_resp.read().decode("utf-8"))
                title = _clean_text(story.get("title", ""))
                if title:
                    items.append({"source": "HackerNews", "title": title})
    except Exception as exc:
        print(f"[News WARN] Skip HackerNews: {exc}")
    return items


_NEWS_POOL_CACHE: list[dict] | None = None


def fetch_trending_news(max_items: int = 55) -> list[dict]:
    """Fetch & round-robin interleave live headlines from 10 free Chinese & global platforms in parallel."""
    global _NEWS_POOL_CACHE
    if _NEWS_POOL_CACHE is not None and len(_NEWS_POOL_CACHE) >= min(max_items, 10):
        return _NEWS_POOL_CACHE[:max_items]

    tasks = [
        lambda: _fetch_wallstreetcn(limit=10),
        lambda: _fetch_baidu_hot(limit=8),
        *[
            (lambda n=name, u=url, l=lim: _fetch_rss(n, u, limit=l))
            for name, url, lim in RSS_SOURCES
        ],
        lambda: _fetch_v2ex_hot(limit=5),
        lambda: _fetch_hacker_news(limit=6),
    ]

    buckets: list[list[dict]] = []
    with ThreadPoolExecutor(max_workers=10) as pool:
        futs = [pool.submit(fn) for fn in tasks]
        for fut in futs:
            try:
                res = fut.result()
                if res:
                    buckets.append(res)
            except Exception:
                pass

    # Round-robin interleave across all platforms for maximum topical diversity
    collected: list[dict] = []
    seen: set[str] = set()
    idx = 0
    while len(collected) < max_items:
        added_any = False
        for bucket in buckets:
            if idx < len(bucket):
                item = bucket[idx]
                key = re.sub(r"[\W_]+", "", item["title"].lower())[:28]
                if key and key not in seen:
                    seen.add(key)
                    collected.append(item)
                    if len(collected) >= max_items:
                        break
                added_any = True
        if not added_any:
            break
        idx += 1

    print(f"[News] Collected {len(collected)} candidates from {len(buckets)} platforms")
    if collected:
        _NEWS_POOL_CACHE = collected
    return collected[:max_items]
