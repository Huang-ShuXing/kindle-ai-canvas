"""Free, zero-dependency GitHub AI hot/breakout repository fetcher."""

from datetime import datetime, timedelta
import json
import os
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def _github_headers() -> dict[str, str]:
    headers = {
        "User-Agent": "KindleAICanvas/3.4",
        "Accept": "application/vnd.github+json",
    }
    token = (os.getenv("GITHUB_TOKEN") or "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _search_repos(query: str, per_page: int = 12) -> list[dict]:
    params = urlencode({"q": query, "sort": "stars", "order": "desc", "per_page": per_page})
    url = f"https://api.github.com/search/repositories?{params}"
    req = Request(url, headers=_github_headers())
    with urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="ignore"))
    repos: list[dict] = []
    for item in data.get("items", []):
        full_name = item.get("full_name", "").strip()
        desc = (item.get("description") or "").strip()
        if not full_name or not desc:
            continue
        repos.append(
            {
                "full_name": full_name,
                "name": item.get("name", ""),
                "description": desc[:220],
                "stars": int(item.get("stargazers_count") or 0),
                "forks": int(item.get("forks_count") or 0),
                "language": item.get("language") or "Multi",
                "license": (item.get("license") or {}).get("spdx_id") or "Open",
                "topics": (item.get("topics") or [])[:6],
                "created_at": (item.get("created_at") or "")[:10],
                "pushed_at": (item.get("pushed_at") or "")[:10],
            }
        )
    return repos


_REPOS_CACHE: list[dict] | None = None


def fetch_trending_ai_repos(now: datetime, max_items: int = 18) -> list[dict]:
    """Fetch breakout newly-created & actively-surging GitHub AI/LLM/Agent repos."""
    global _REPOS_CACHE
    if _REPOS_CACHE is not None and len(_REPOS_CACHE) >= min(max_items, 5):
        return _REPOS_CACHE[:max_items]

    since_new = (now - timedelta(days=45)).strftime("%Y-%m-%d")
    since_active = (now - timedelta(days=14)).strftime("%Y-%m-%d")

    queries = [
        # Newly created fast-rising AI Agent & LLM repos in the last 45 days
        f"ai agent created:>{since_new} stars:>200",
        f"llm created:>{since_new} stars:>200",
        f"mcp created:>{since_new} stars:>150",
        # Actively updated blockbuster AI repos
        f"topic:ai-agent pushed:>{since_active} stars:>3000",
        f"topic:llm pushed:>{since_active} stars:>5000",
    ]

    collected: list[dict] = []
    seen: set[str] = set()
    for q in queries:
        try:
            for r in _search_repos(q, per_page=12):
                key = r["full_name"].lower()
                if key not in seen:
                    seen.add(key)
                    collected.append(r)
        except Exception as exc:
            print(f"[GitHub AI WARN] Query failed: {exc}")

    print(f"[GitHub AI] Collected {len(collected)} hot AI repositories")
    if collected:
        _REPOS_CACHE = collected
    return collected[:max_items]
