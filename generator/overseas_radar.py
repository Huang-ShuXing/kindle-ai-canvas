"""Live, free, zero-key overseas AI web-tool & paying-demand signal radar.

Fetches 4 live overseas sources in parallel (~2s total):
1. Product Hunt official Atom feed (newly launched overseas tools & taglines)
2. Hacker News Algolia API (recent high-upvote Show HN web/AI tools)
3. Google US Autocomplete (real live English long-tail search queries users type)
4. Google News US RSS (indie AI web-tool / micro-SaaS launches & revenue coverage)
"""

from concurrent.futures import ThreadPoolExecutor
import html
import json
import re
from urllib.parse import quote
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

_AI_TOOL_HINTS = (
    "ai", "generator", "converter", "editor", "maker", "builder", "tool", "web",
    "pdf", "video", "audio", "image", "photo", "seo", "saas", "resume", "email",
    "design", "code", "chart", "slide", "deck", "voice", "subtitle", "summary",
    "caption", "logo", "sketch", "3d", "transcrib", "translate", "prompt", "agent",
)


def _clean_text(raw: str, max_len: int = 160) -> str:
    txt = html.unescape(re.sub(r"<[^>]+>", " ", raw or ""))
    txt = re.sub(r"\bDiscussion\s*\|\s*Link\b", "", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt[:max_len]


def fetch_product_hunt_launches(limit: int = 18) -> list[dict]:
    """Fetch live newly launched overseas products from Product Hunt official Atom feed."""
    items: list[dict] = []
    try:
        req = Request("https://www.producthunt.com/feed", headers={"User-Agent": _UA})
        with urlopen(req, timeout=8) as resp:
            root = ET.fromstring(resp.read())
        ns = {"a": "http://www.w3.org/2005/Atom"}
        ai_first: list[dict] = []
        others: list[dict] = []
        for entry in root.findall("a:entry", ns):
            title = _clean_text(entry.findtext("a:title", "", ns), 60)
            tagline = _clean_text(entry.findtext("a:content", "", ns), 140)
            if not title or not tagline:
                continue
            row = {"title": title, "tagline": tagline}
            hay = f"{title} {tagline}".lower()
            if any(k in hay for k in _AI_TOOL_HINTS):
                ai_first.append(row)
            else:
                others.append(row)
        items = (ai_first + others)[:limit]
    except Exception as exc:
        print(f"[OverseasRadar WARN] Product Hunt feed failed: {exc}")
    return items


def fetch_hn_web_tools(limit: int = 12) -> list[dict]:
    """Fetch recent upvoted Show HN AI/web tools via official HN Algolia API."""
    items: list[dict] = []
    seen: set[str] = set()
    urls = [
        "https://hn.algolia.com/api/v1/search_by_date?tags=show_hn&numericFilters=points>12&hitsPerPage=16",
        "https://hn.algolia.com/api/v1/search?tags=show_hn&query=AI+tool+OR+generator+OR+converter&numericFilters=points>15&hitsPerPage=10",
    ]
    for url in urls:
        try:
            req = Request(url, headers={"User-Agent": _UA, "Accept": "application/json"})
            with urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            for hit in data.get("hits", []):
                title = (hit.get("title") or "").strip()
                if not title:
                    continue
                key = title.lower()
                if key in seen:
                    continue
                seen.add(key)
                items.append(
                    {
                        "title": title[:130],
                        "points": int(hit.get("points") or 0),
                        "url": (hit.get("url") or "").strip()[:100],
                    }
                )
        except Exception as exc:
            print(f"[OverseasRadar WARN] HN Algolia failed: {exc}")
    items.sort(key=lambda x: x["points"], reverse=True)
    return items[:limit]


def fetch_google_us_keywords(seed_prefixes: list[str], limit: int = 18) -> list[str]:
    """Fetch live real English search suggestions from Google US autocomplete."""
    results: list[str] = []
    seen: set[str] = set()
    for prefix in seed_prefixes[:4]:
        try:
            url = (
                "https://suggestqueries.google.com/complete/search"
                f"?client=firefox&hl=en&gl=us&q={quote(prefix)}"
            )
            req = Request(url, headers={"User-Agent": _UA})
            with urlopen(req, timeout=6) as resp:
                payload = json.loads(resp.read().decode("utf-8", errors="ignore"))
            suggestions = payload[1] if isinstance(payload, list) and len(payload) > 1 else []
            for kw in suggestions:
                kw_clean = str(kw).strip()
                low = kw_clean.lower()
                if not kw_clean or low in seen or low == prefix.strip().lower():
                    continue
                # Skip ultra-generic single-word or pure "free" filler when better terms exist
                if low.endswith(" free") and len(low.split()) <= 3:
                    continue
                seen.add(low)
                results.append(kw_clean)
                if len(results) >= limit:
                    return results
        except Exception as exc:
            print(f"[OverseasRadar WARN] Google Suggest ({prefix}) failed: {exc}")
    return results


def fetch_indie_tool_news(limit: int = 10) -> list[str]:
    """Fetch recent US English coverage of indie AI web tools & bootstrapped micro-SaaS."""
    headlines: list[str] = []
    seen: set[str] = set()
    q = '("AI tool" OR "AI website" OR "micro-SaaS" OR "indie hacker") (launched OR MRR OR revenue OR bootstrapped)'
    url = f"https://news.google.com/rss/search?q={quote(q)}&hl=en-US&gl=US&ceid=US:en"
    try:
        req = Request(url, headers={"User-Agent": _UA})
        with urlopen(req, timeout=8) as resp:
            root = ET.fromstring(resp.read())
        for item in root.findall(".//item"):
            title = _clean_text(item.findtext("title", ""), 130)
            if not title or title.lower() in seen:
                continue
            seen.add(title.lower())
            headlines.append(title)
            if len(headlines) >= limit:
                break
    except Exception as exc:
        print(f"[OverseasRadar WARN] Google News indie feed failed: {exc}")
    return headlines


def collect_overseas_radar(seed_prefixes: list[str]) -> dict:
    """Concurrently gather all 4 live overseas tool & demand signals."""
    with ThreadPoolExecutor(max_workers=4) as pool:
        f_ph = pool.submit(fetch_product_hunt_launches, 18)
        f_hn = pool.submit(fetch_hn_web_tools, 12)
        f_kw = pool.submit(fetch_google_us_keywords, seed_prefixes, 18)
        f_gn = pool.submit(fetch_indie_tool_news, 10)

        ph = f_ph.result()
        hn = f_hn.result()
        kws = f_kw.result()
        gn = f_gn.result()

    print(
        f"[OverseasRadar] Live signals collected: "
        f"ProductHunt={len(ph)}, ShowHN={len(hn)}, GoogleUS_KW={len(kws)}, IndieNews={len(gn)}"
    )
    return {
        "product_hunt": ph,
        "show_hn": hn,
        "google_keywords": kws,
        "indie_news": gn,
    }
