"""Free, zero-dependency cascading GitHub AI hot-project fetcher.

Cascade priority (strictly excludes all previously covered repos):
1. Priority 1 (Primary): Surging & high-discussion AI projects from the last 7-10 days
   (GitHub Trending weekly + Search API created within 10 days, stars > 150).
2. Priority 2 (Widen window): Rising AI projects from the last 30-90 days
   (Search API created within 90 days, stars > 800 + GitHub Trending monthly).
3. Priority 3 (Evergreen fallback): High-star blockbuster AI projects (stars > 10,000,
   actively maintained in last 45 days) only when Priority 1 & 2 lack fresh standouts.
"""

from datetime import datetime, timedelta
import html
import json
import os
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen

_REPOS_CACHE: dict[int, list[dict]] | None = None

_AI_KEYWORDS = (
    "ai", "llm", "agent", "mcp", "rag", "gpt", "claude", "gemini", "model",
    "diffusion", "transformer", "inference", "embedding", "copilot", "neural",
    "whisper", "vllm", "ollama", "comfyui", "langchain", "autogen", "openai",
    "anthropic", "deepseek", "qwen", "vision", "speech", "tts", "ocr", "prompt",
)


def _github_headers() -> dict[str, str]:
    headers = {
        "User-Agent": "KindleAICanvas/3.7",
        "Accept": "application/vnd.github+json",
    }
    token = (os.getenv("GITHUB_TOKEN") or "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _search_repos(
    query: str,
    per_page: int = 12,
    page: int = 1,
    tier: str = "近10天飙升",
    priority: int = 1,
) -> list[dict]:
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
                "stars_period": "",
                "forks": int(item.get("forks_count") or 0),
                "language": item.get("language") or "Multi",
                "license": (item.get("license") or {}).get("spdx_id") or "Open",
                "topics": (item.get("topics") or [])[:6],
                "created_at": (item.get("created_at") or "")[:10],
                "pushed_at": (item.get("pushed_at") or "")[:10],
                "tier": tier,
                "priority": priority,
            }
        )
    return repos


def _fetch_trending_html(since: str = "weekly", tier: str = "本周飙升", priority: int = 1) -> list[dict]:
    """Parse GitHub Trending HTML (zero Search API quota) and filter AI-related surging repos."""
    found: list[dict] = []
    seen: set[str] = set()
    try:
        url = f"https://github.com/trending?since={since}"
        req = Request(url, headers={"User-Agent": "Mozilla/5.0 (KindleAICanvas/3.7)"})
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
            is_ai = any(re.search(rf"\b{kw}\b", hay) for kw in _AI_KEYWORDS) or any(
                tok in hay
                for tok in ("llm", "agent", "mcp", "openai", "claude", "gemini", "deepseek", "qwen", "copilot", "rag", "ollama", "vllm", "diffusion")
            )
            if not is_ai:
                continue
            m_lang = re.search(r"itemprop=\"programmingLanguage\"[^>]*>([^<]+)<", art)
            lang = m_lang.group(1).strip() if m_lang else "Multi"
            m_stars = re.search(r"href=\"/[^\"]+/stargazers\"[^>]*>[\s\S]*?([0-9,]+)\s*</a>", art)
            stars = int(m_stars.group(1).replace(",", "")) if m_stars else 0
            m_gain = re.search(r"([0-9,]+)\s+stars\s+(?:this\s+week|this\s+month|today)", art, re.IGNORECASE)
            gain_str = f"+{m_gain.group(1)}/{'周' if since == 'weekly' else '月'}" if m_gain else ""
            seen.add(key)
            found.append(
                {
                    "full_name": full_name,
                    "name": full_name.split("/")[-1],
                    "description": desc[:240],
                    "stars": stars,
                    "stars_period": gain_str,
                    "forks": 0,
                    "language": lang,
                    "license": "Open",
                    "topics": [],
                    "created_at": "",
                    "pushed_at": "",
                    "tier": tier,
                    "priority": priority,
                }
            )
    except Exception as exc:
        print(f"[GitHub AI WARN] Trending HTML ({since}) failed: {exc}")
    return found


def fetch_trending_ai_repos(
    now: datetime,
    max_items: int = 18,
    exclude_repos: list[str] | None = None,
) -> list[dict]:
    """Cascade fetch: Priority 1 (7-10d hot/surging) -> Priority 2 (30-90d rising) -> Priority 3 (10k+ evergreen)."""
    global _REPOS_CACHE
    excluded = {r.strip().lower() for r in (exclude_repos or []) if r and r.strip()}

    if _REPOS_CACHE is None:
        since_10d = (now - timedelta(days=10)).strftime("%Y-%m-%d")
        since_90d = (now - timedelta(days=90)).strftime("%Y-%m-%d")
        since_active = (now - timedelta(days=45)).strftime("%Y-%m-%d")

        day_seed = int(now.strftime("%Y%m%d"))
        evergreen_topics = ["ai-agent", "llm", "mcp", "rag", "generative-ai", "ai"]
        pick_topic = evergreen_topics[day_seed % len(evergreen_topics)]
        evergreen_page = (day_seed % 3) + 1

        tiers: dict[int, list[dict]] = {1: [], 2: [], 3: []}
        seen_all: set[str] = set()

        def _add_rows(prio: int, rows: list[dict]) -> None:
            for r in rows:
                key = r["full_name"].lower()
                if key in seen_all:
                    continue
                seen_all.add(key)
                tiers[prio].append(r)

        # --- Priority 1: Last 7-10 days surging & high-discussion AI projects ---
        _add_rows(1, _fetch_trending_html(since="weekly", tier="本周飙升", priority=1))
        for q in (
            f"ai agent created:>{since_10d} stars:>150",
            f"llm created:>{since_10d} stars:>150",
        ):
            try:
                _add_rows(1, _search_repos(q, per_page=10, page=1, tier="近10天新星", priority=1))
            except Exception as exc:
                print(f"[GitHub AI WARN] Query (近10天新星) failed: {exc}")

        # --- Priority 2: Widen to 30-90 days rising AI projects (backup if P1 lacks standouts) ---
        try:
            _add_rows(2, _search_repos(f"ai agent created:>{since_90d} stars:>800", per_page=12, page=1, tier="近3月爆款", priority=2))
        except Exception as exc:
            print(f"[GitHub AI WARN] Query (近3月爆款) failed: {exc}")
        _add_rows(2, _fetch_trending_html(since="monthly", tier="月榜热推", priority=2))

        # --- Priority 3: Evergreen 10k+ star blockbusters (fallback when P1 & P2 are quiet) ---
        try:
            _add_rows(
                3,
                _search_repos(
                    f"topic:{pick_topic} pushed:>{since_active} stars:>10000",
                    per_page=10,
                    page=evergreen_page,
                    tier="高星顶流",
                    priority=3,
                ),
            )
        except Exception as exc:
            print(f"[GitHub AI WARN] Query (高星顶流) failed: {exc}")

        if any(tiers.values()):
            _REPOS_CACHE = tiers
        print(
            f"[GitHub AI] Collected repos by priority: "
            f"P1(7-10d)={len(tiers[1])}, P2(30-90d)={len(tiers[2])}, P3(10k+)={len(tiers[3])}"
        )

    cache = _REPOS_CACHE or {1: [], 2: [], 3: []}
    p1 = [r for r in cache[1] if r["full_name"].lower() not in excluded]
    p2 = [r for r in cache[2] if r["full_name"].lower() not in excluded]
    p3 = [r for r in cache[3] if r["full_name"].lower() not in excluded]

    # Always put P1 (7-10d) first; include limited P2 & P3 backups ONLY in case P1 has weak/list-only repos
    selected: list[dict] = []
    selected.extend(p1[:10])
    if len(selected) < max_items:
        selected.extend(p2[: max(4, max_items - len(selected) - 3)])
    if len(selected) < max_items:
        selected.extend(p3[: max(3, max_items - len(selected))])
    return selected[:max_items]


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
