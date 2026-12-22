"""Free, zero-dependency 3-tier GitHub AI hot & high-star repository fetcher.

Tiers:
1. Breakout new AI/Agent/LLM repos (created within 35 days, stars > 300)
2. Rising mid-term AI repos (created within 180 days, stars > 2,000)
3. Evergreen blockbuster AI repos (stars > 10,000, pushed within 45 days)

Supports strict Python-side exclusion (`exclude_repos`) so previously covered
projects can NEVER be repeated.
"""

from datetime import datetime, timedelta
import html
import json
import os
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen

_REPOS_CACHE: list[dict] | None = None

_AI_KEYWORDS = (
    "ai", "llm", "agent", "mcp", "rag", "gpt", "claude", "gemini", "model",
    "diffusion", "transformer", "inference", "embedding", "copilot", "neural",
    "whisper", "vllm", "ollama", "comfyui", "langchain", "autogen", "openai",
    "anthropic", "deepseek", "qwen", "vision", "speech", "tts", "ocr", "prompt",
)


def _github_headers() -> dict[str, str]:
    headers = {
        "User-Agent": "KindleAICanvas/3.6",
        "Accept": "application/vnd.github+json",
    }
    token = (os.getenv("GITHUB_TOKEN") or "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _search_repos(query: str, per_page: int = 12, page: int = 1, tier: str = "rising") -> list[dict]:
    params = urlencode(
        {"q": query, "sort": "stars", "order": "desc", "per_page": per_page, "page": page}
    )
    url = f"https://api.github.com/search/repositories?{params}"
    req = Request(url, headers=_github_headers())
    with urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="ignore"))
    repos: list[dict] = []
    for item in data.get("items", []):
        full_name = (item.get("full_name") or "").strip()
        desc = (item.get("description") or "").strip()
        if not full_name or not desc:
            continue
        repos.append(
            {
                "full_name": full_name,
                "name": item.get("name", ""),
                "description": desc[:240],
                "stars": int(item.get("stargazers_count") or 0),
                "forks": int(item.get("forks_count") or 0),
                "language": item.get("language") or "Multi",
                "license": (item.get("license") or {}).get("spdx_id") or "Open",
                "topics": (item.get("topics") or [])[:6],
                "created_at": (item.get("created_at") or "")[:10],
                "pushed_at": (item.get("pushed_at") or "")[:10],
                "tier": tier,
            }
        )
    return repos


def _fetch_trending_html_fallback() -> list[dict]:
    """Rate-limit-free fallback: parse GitHub Trending HTML (weekly + monthly) and keep AI repos."""
    found: list[dict] = []
    seen: set[str] = set()
    for since, tier in (("weekly", "周榜热推"), ("monthly", "月榜高星")):
        try:
            url = f"https://github.com/trending?since={since}"
            req = Request(url, headers={"User-Agent": "Mozilla/5.0 (KindleAICanvas/3.6)"})
            with urlopen(req, timeout=10) as resp:
                page = resp.read().decode("utf-8", errors="ignore")
            articles = re.findall(r"<article class=\"Box-row\"[\s\S]*?</article>", page)
            for art in articles:
                m_repo = re.search(r"<h2[^>]*>[\s\S]*?href=\"/([^/\"\s]+/[^/\"\s]+)\"", art)
                if not m_repo:
                    continue
                full_name = m_repo.group(1).strip()
                key = full_name.lower()
                if key in seen:
                    continue
                m_desc = re.search(r"<p[^>]*>([\s\S]*?)</p>", art)
                desc = html.unescape(re.sub(r"<[^>]+>", "", m_desc.group(1))).strip() if m_desc else ""
                desc = re.sub(r"\s+", " ", desc)
                if not desc:
                    continue
                hay = f"{full_name} {desc}".lower()
                if not any(re.search(rf"\b{kw}\b", hay) or kw in ("ai", "llm", "mcp", "rag") and f" {kw} " in f" {hay} " for kw in _AI_KEYWORDS):
                    if not any(tok in hay for tok in ("llm", "agent", "mcp", "openai", "claude", "gemini", "deepseek", "qwen", "copilot", "rag", "ollama", "vllm", "diffusion")):
                        continue
                m_lang = re.search(r"itemprop=\"programmingLanguage\"[^>]*>([^<]+)<", art)
                lang = m_lang.group(1).strip() if m_lang else "Multi"
                m_stars = re.search(r"href=\"/[^\"]+/stargazers\"[^>]*>[\s\S]*?([0-9,]+)\s*</a>", art)
                stars = int(m_stars.group(1).replace(",", "")) if m_stars else 0
                seen.add(key)
                found.append(
                    {
                        "full_name": full_name,
                        "name": full_name.split("/")[-1],
                        "description": desc[:240],
                        "stars": stars,
                        "forks": 0,
                        "language": lang,
                        "license": "Open",
                        "topics": [],
                        "created_at": "",
                        "pushed_at": "",
                        "tier": "高星顶流" if stars >= 10000 else tier,
                    }
                )
        except Exception as exc:
            print(f"[GitHub AI WARN] Trending HTML fallback ({since}) failed: {exc}")
    return found


def fetch_trending_ai_repos(
    now: datetime,
    max_items: int = 24,
    exclude_repos: list[str] | None = None,
) -> list[dict]:
    """Fetch a diverse, deduplicated mix of breakout new AI repos AND evergreen high-star AI projects."""
    global _REPOS_CACHE
    excluded = {r.strip().lower() for r in (exclude_repos or []) if r and r.strip()}

    if _REPOS_CACHE is None:
        since_35d = (now - timedelta(days=35)).strftime("%Y-%m-%d")
        since_180d = (now - timedelta(days=180)).strftime("%Y-%m-%d")
        since_active = (now - timedelta(days=45)).strftime("%Y-%m-%d")

        # Rotate high-star topics & page number by day so evergreen gems keep discovering fresh winners
        day_seed = int(now.strftime("%Y%m%d"))
        evergreen_topics = ["ai-agent", "llm", "mcp", "rag", "generative-ai", "ai"]
        pick_topic = evergreen_topics[day_seed % len(evergreen_topics)]
        evergreen_page = (day_seed % 3) + 1

        query_specs = [
            # Tier 1: Brand-new breakout AI repos (last 35 days)
            (f"ai agent created:>{since_35d} stars:>300", 15, 1, "近期新星"),
            # Tier 2: Half-year high-momentum AI repos
            (f"topic:ai-agent created:>{since_180d} stars:>2000", 15, 1, "半年爆款"),
            # Tier 3: Evergreen blockbuster high-star AI projects (10k+ stars, actively maintained)
            (f"topic:{pick_topic} pushed:>{since_active} stars:>10000", 15, evergreen_page, "高星顶流"),
        ]

        buckets: list[list[dict]] = []
        for q, per_p, pg, tier in query_specs:
            try:
                rows = _search_repos(q, per_page=per_p, page=pg, tier=tier)
                if rows:
                    buckets.append(rows)
            except Exception as exc:
                print(f"[GitHub AI WARN] Query ({tier}) failed: {exc}")

        if not buckets:
            fallback_rows = _fetch_trending_html_fallback()
            if fallback_rows:
                buckets.append(fallback_rows)
                print(f"[GitHub AI] Used Trending HTML fallback ({len(fallback_rows)} AI repos)")

        # Interleave across tiers so both breakout newcomers AND 10k+ star blockbusters appear together
        merged: list[dict] = []
        seen: set[str] = set()
        idx = 0
        while True:
            added = False
            for b in buckets:
                if idx < len(b):
                    r = b[idx]
                    key = r["full_name"].lower()
                    if key not in seen:
                        seen.add(key)
                        merged.append(r)
                    added = True
            if not added:
                break
            idx += 1

        if merged:
            _REPOS_CACHE = merged
        print(f"[GitHub AI] Collected {len(merged)} repos across {len(buckets)} tiers")

    pool = _REPOS_CACHE or []
    fresh = [r for r in pool if r["full_name"].lower() not in excluded]
    if not fresh:
        return []
    # Slight deterministic-ish variety among top candidates while preserving quality
    top_slice = fresh[:max_items]
    return top_slice


def fetch_show_hn_products(limit: int = 10) -> list[dict]:
    """Fetch real recently-launched Show HN products (actual indie/startup tools, not raw libraries)."""
    items: list[dict] = []
    try:
        req = Request(
            "https://hacker-news.firebaseio.com/v0/showstories.json",
            headers={"User-Agent": "KindleAICanvas/3.6"},
        )
        with urlopen(req, timeout=6) as resp:
            ids = json.loads(resp.read().decode("utf-8"))[: limit + 6]
        for sid in ids:
            if len(items) >= limit:
                break
            s_req = Request(
                f"https://hacker-news.firebaseio.com/v0/item/{sid}.json",
                headers={"User-Agent": "KindleAICanvas/3.6"},
            )
            with urlopen(s_req, timeout=5) as s_resp:
                story = json.loads(s_resp.read().decode("utf-8"))
                title = (story.get("title") or "").strip()
                score = int(story.get("score") or 0)
                if title and score >= 10:
                    items.append({"title": title, "score": score, "url": story.get("url") or ""})
    except Exception as exc:
        print(f"[Show HN WARN] Skip Show HN: {exc}")
    return items
