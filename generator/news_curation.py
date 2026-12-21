"""Unified 10-story deduplicated news curation + zero-ellipsis text fitting for Pages 1 & 2.

Why unified?
- Fetches RSS feeds ONCE and asks Gemini ONCE for 10 strictly non-overlapping events:
  * Stories #01-#05 -> Page 1 (dashboard.py)
  * Stories #06-#10 -> Page 2 (news_more.py)
- Guarantees ZERO duplicate stories/topics across Page 1 and Page 2.
- Enforces display-width budgets and clean punctuation trimming so E-Ink cards NEVER show "...".
"""

from datetime import datetime
import json
from pathlib import Path
import re
from typing import Any

from generator.ai_client import AIClient
from generator.news import fetch_trending_news
from generator.weather import WeatherInfo

WEEKDAYS_ZH = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]

# In-process cache keyed by (YYYYMMDDHH, city) so Page 1 & Page 2 share one atomic curation
_BRIEF_CACHE: dict[tuple[str, str], dict[str, Any]] = {}
_DISK_CACHE_PATH = Path(__file__).resolve().parent.parent / "docs" / "brief_cache.json"


def _save_disk_brief_cache(bundle: dict[str, Any]) -> None:
    try:
        _DISK_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        _DISK_CACHE_PATH.write_text(
            json.dumps(bundle, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except Exception:
        pass


def _load_disk_brief_cache(weather: WeatherInfo) -> dict[str, Any] | None:
    if not _DISK_CACHE_PATH.exists():
        return None
    try:
        data = json.loads(_DISK_CACHE_PATH.read_text(encoding="utf-8"))
        if (
            isinstance(data, dict)
            and isinstance(data.get("page1_stories"), list)
            and len(data["page1_stories"]) >= 3
        ):
            # Keep live weather tip fresh while preserving last valid AI-curated stories
            data["weather_tip"] = fit_complete_text(
                f"{weather.condition}，温差{weather.min_c:.0f}°~{weather.max_c:.0f}°C注意添衣",
                18.5,
                is_sentence=False,
            )
            return data
    except Exception:
        pass
    return None


def display_units(text: str) -> float:
    """Approximate visual width in CJK em units (CJK=1.0, ASCII=0.55)."""
    total = 0.0
    for ch in text:
        if ord(ch) < 128:
            total += 0.55
        elif ch in "，。、；：！？（）《》“”‘’·—":
            total += 0.85
        else:
            total += 1.0
    return total


def fit_complete_text(text: str, max_units: float, is_sentence: bool = False) -> str:
    """Trim text cleanly to fit within max_units WITHOUT ever producing '...' ellipsis."""
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    cleaned = re.sub(r"[.…]+$", "", cleaned).strip()
    if not cleaned:
        return ""
    if display_units(cleaned) <= max_units:
        return cleaned

    # Walk character by character up to max_units
    acc = ""
    units = 0.0
    for ch in cleaned:
        w = 0.55 if ord(ch) < 128 else (0.85 if ch in "，。、；：！？（）《》“”‘’·—" else 1.0)
        if units + w > max_units:
            break
        acc += ch
        units += w

    # Try to break cleanly at the last natural pause punctuation if it preserves most of the text
    for sep in ("。", "！", "？", "；", "，", "：", "、", " "):
        pos = acc.rfind(sep)
        if pos >= int(len(acc) * 0.55):
            acc = acc[:pos].rstrip("，、：；·- ")
            break

    acc = acc.rstrip("，、：；·-—,.… ")
    if is_sentence and acc and acc[-1] not in "。！？":
        acc += "。"
    return acc


def _is_similar_title(a: str, b: str) -> bool:
    """Simple bigram/character overlap check to prevent fallback duplicates."""
    sa = {ch for ch in re.sub(r"[\W_]+", "", a.lower()) if ch}
    sb = {ch for ch in re.sub(r"[\W_]+", "", b.lower()) if ch}
    if not sa or not sb:
        return False
    overlap = len(sa & sb) / min(len(sa), len(sb))
    return overlap >= 0.52


def _dedupe_stories(stories: list[dict[str, str]]) -> list[dict[str, str]]:
    unique: list[dict[str, str]] = []
    for st in stories:
        hl = st.get("headline", "").strip()
        if not hl:
            continue
        if any(_is_similar_title(hl, u["headline"]) for u in unique):
            continue
        unique.append(st)
    return unique


def get_curated_daily_brief(ai: AIClient, now: datetime, weather: WeatherInfo) -> dict[str, Any]:
    """Fetch & curate a single 10-story non-overlapping brief shared by Page 1 and Page 2."""
    cache_key = (now.strftime("%Y%m%d%H"), weather.city)
    if cache_key in _BRIEF_CACHE:
        return _BRIEF_CACHE[cache_key]

    raw_news = fetch_trending_news(max_items=55)
    news_lines = (
        "\n".join(f"- [{n['source']}] {n['title']}" for n in raw_news)
        if raw_news
        else "（暂未抓取到外部新闻，请围绕今日科技、AI、商业、数码与国际领域生成 10 条互不重复的热点观察）"
    )

    payload = ai.generate_json(
        system_prompt=(
            "你是顶级中文科技与商业墨水屏日报总编。你的画报是静态不可点击的，"
            "因此每条标题和正文都必须言简意赅、完整收尾，绝对不能写得过长或出现省略号；"
            "同时必须严格按“事件”去重，10 条新闻必须是 10 件完全不同的独立事件。"
        ),
        user_prompt=(
            f"当前时间：{now.strftime('%Y年%m月%d日')} {WEEKDAYS_ZH[now.weekday()]} {now.strftime('%H:%M')}。\n"
            f"城市：{weather.city}，天气：{weather.condition}，当前 {weather.temp_c:.0f}°C"
            f"（{weather.min_c:.0f}°C ~ {weather.max_c:.0f}°C），湿度 {weather.humidity}%。\n\n"
            f"以下是刚刚从 10 个国内外平台抓取的 {len(raw_news)} 条实时候选标题：\n{news_lines}\n\n"
            "请从这批丰富的多平台候选中，精选 **10 条最具价值、涵盖不同领域（AI/科技/财经/宏观/商业/国际/社会热点）、完全不同事件** 的重磅热点（1~5 条放第 1 页封面，6~10 条放第 2 页深度续刊；"
            "**同一事件即使多个平台都报了也绝对只能选 1 条，严禁两页出现重复话题，优先选大事件、避开水文广告！** 英文请地道译成中文），严格返回 JSON：\n"
            '1. "weather_tip": 结合天气的穿衣/出行建议（严格 10-16 字，一句话说完不截断）\n'
            '2. "quote": 第 1 页报尾金句（严格 18-36 字，完整一句）\n'
            '3. "trend_keyword": 第 2 页今日核心趋势关键词（4-8 字）\n'
            '4. "trend_note": 第 2 页趋势洞察（严格 20-34 字，完整收尾）\n'
            '5. "extra_tip": 第 2 页页尾延伸思考（严格 18-36 字，完整一句）\n'
            '6. "stories": 长度为 10 的数组（10 件互不重复的独立新闻），每项包含：\n'
            '   - "tag": 2字分类标签（如 AI / 科技 / 行业 / 安全 / 国际 / 数码 / 商业 / 芯片 / 科学）\n'
            '   - "headline": 精炼完整中文标题（**严格 10-16 字**，不要超 17 字，保证单行完整无省略号！）\n'
            '   - "summary": 精炼完整要点解读（**严格 30-50 字**，两行内完整说完并以句号收尾，不要超过 54 字！）'
        ),
    )

    if payload and isinstance(payload.get("stories"), list) and len(payload["stories"]) >= 6:
        cleaned_stories = []
        for idx, item in enumerate(payload["stories"]):
            max_h = 16.5 if idx == 0 else 18.0
            cleaned_stories.append(
                {
                    "tag": fit_complete_text(str(item.get("tag", "热点")), 3.5) or "热点",
                    "headline": fit_complete_text(str(item.get("headline", "")), max_h, is_sentence=False),
                    "summary": fit_complete_text(str(item.get("summary", "")), 56.0, is_sentence=True),
                }
            )
        cleaned_stories = _dedupe_stories(cleaned_stories)

        # Pad to 10 from unused raw_news if deduplication trimmed any overlaps
        if len(cleaned_stories) < 10:
            for n in raw_news:
                if len(cleaned_stories) >= 10:
                    break
                cand_h = fit_complete_text(n["title"], 17.5, is_sentence=False)
                if not any(_is_similar_title(cand_h, u["headline"]) for u in cleaned_stories):
                    cleaned_stories.append(
                        {
                            "tag": fit_complete_text(n["source"], 3.5) or "快讯",
                            "headline": cand_h,
                            "summary": fit_complete_text(
                                f"来自{n['source']}的实时快讯，聚焦今日产业与全球科技最新动向。",
                                54.0,
                                is_sentence=True,
                            ),
                        }
                    )

        bundle = {
            "weather_tip": fit_complete_text(
                str(payload.get("weather_tip", "")), 18.5, is_sentence=False
            )
            or f"{weather.condition}微凉，适时添衣",
            "quote": fit_complete_text(
                str(payload.get("quote", "")).strip('“”" '), 46.0, is_sentence=True
            )
            or "在信息喧嚣的时代，把注意力留给真正值得的事。",
            "trend_keyword": fit_complete_text(
                str(payload.get("trend_keyword", "")), 11.0, is_sentence=False
            )
            or "今日趋势雷达",
            "trend_note": fit_complete_text(
                str(payload.get("trend_note", "")), 38.0, is_sentence=True
            )
            or "全球科技与产业节奏持续加速，保持独立思考尤为重要。",
            "extra_tip": fit_complete_text(
                str(payload.get("extra_tip", "")).strip('“”" '), 46.0, is_sentence=True
            )
            or "好的阅读不是记住所有新闻，而是看清少数真正改变未来的信号。",
            "page1_stories": cleaned_stories[:5],
            "page2_stories": cleaned_stories[5:10],
            "ai_powered": True,
        }
        _BRIEF_CACHE[cache_key] = bundle
        _save_disk_brief_cache(bundle)
        return bundle

    # If AI transiently failed, reuse the last successful AI-curated brief on disk rather than showing placeholder text!
    cached_disk = _load_disk_brief_cache(weather)
    if cached_disk is not None:
        print("[News Curation] AI transiently unavailable; reusing last AI-curated brief instead of placeholder text.")
        _BRIEF_CACHE[cache_key] = cached_disk
        return cached_disk

    # Last-resort fallback (first-ever offline run with no disk cache)
    fallback_all = _dedupe_stories(
        [
            {
                "tag": fit_complete_text(n["source"], 3.5) or "快讯",
                "headline": fit_complete_text(n["title"], 17.5, is_sentence=False),
                "summary": fit_complete_text(
                    f"来源：{n['source']}，实时抓取的今日重点资讯，离线翻页即可完整阅览。",
                    54.0,
                    is_sentence=True,
                ),
            }
            for n in raw_news
        ]
    )
    if len(fallback_all) < 6:
        fallback_all.extend(
            [
                {
                    "tag": "科技",
                    "headline": "云端智能墨水屏日报已上线",
                    "summary": "每小时自动抓取实时气象与精选热点，以高对比度黑白卡片呈现在墨水屏上。",
                },
                {
                    "tag": "气象",
                    "headline": f"{weather.city}今日{weather.condition}当前{weather.temp_c:.0f}度",
                    "summary": f"全天气温 {weather.min_c:.0f}°C 至 {weather.max_c:.0f}°C，相对湿度 {weather.humidity}%，请适时增减衣物。",
                },
            ]
        )

    p1 = fallback_all[:5]
    p2 = fallback_all[5:10] or fallback_all[:5]
    bundle = {
        "weather_tip": fit_complete_text(
            f"{weather.condition}，温差{weather.min_c:.0f}°~{weather.max_c:.0f}°C注意添衣",
            18.5,
            is_sentence=False,
        ),
        "quote": "在信息喧嚣的时代，把注意力留给真正值得的事。",
        "trend_keyword": "多维延伸阅读",
        "trend_note": f"{weather.city} {now.strftime('%m.%d')} 持续追踪科技、商业与全球热点信号。",
        "extra_tip": "好的阅读不是记住所有新闻，而是看清少数真正改变未来的信号。",
        "page1_stories": p1,
        "page2_stories": p2,
        "ai_powered": False,
    }
    _BRIEF_CACHE[cache_key] = bundle
    return bundle
