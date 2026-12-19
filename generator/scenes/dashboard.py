"""Scene 1: Vintage Newspaper Front Page — Live Weather + AI Curated Trending News.

Layout includes a dedicated 42px top safe-zone so Kindle's native status bar
(clock + battery icon) sits cleanly above the frame without overlapping any content.
"""

from datetime import datetime
from PIL import Image

from generator.ai_client import AIClient
from generator.eink_render import (
    KINDLE_WIDTH,
    draw_wrapped_text,
    load_font,
    new_canvas,
)
from generator.news import fetch_trending_news
from generator.weather import WeatherInfo

WEEKDAYS_ZH = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]


def _curate_news_and_weather(
    ai: AIClient,
    now: datetime,
    weather: WeatherInfo,
    raw_news: list[dict],
) -> dict:
    news_lines = (
        "\n".join(f"- [{n['source']}] {n['title']}" for n in raw_news)
        if raw_news
        else "（暂未抓取到外部新闻，请基于今日日期生成 5 条科技与生活微百科简讯）"
    )

    payload = ai.generate_json(
        system_prompt="你是顶级中文纸媒与科技早报主编，擅长把繁杂新闻浓缩成极简、有洞察、适合墨水屏一眼扫读的中文早报。",
        user_prompt=(
            f"当前时间：{now.strftime('%Y年%m月%d日')} {WEEKDAYS_ZH[now.weekday()]} {now.strftime('%H:%M')}。\n"
            f"城市：{weather.city}，天气：{weather.condition}，当前 {weather.temp_c:.0f}°C"
            f"（{weather.min_c:.0f}°C ~ {weather.max_c:.0f}°C），湿度 {weather.humidity}%。\n\n"
            f"以下是刚刚抓取的实时热点原始标题：\n{news_lines}\n\n"
            "请精选其中最值得关注的 5 条（若为英文请地道翻译成中文，去重并兼顾科技/财经/社会热点），严格返回 JSON：\n"
            '1. "weather_tip": 结合天气的穿衣/出行超精简建议（严格 14-24 字，确保两行内显示完）\n'
            '2. "quote": 今日报尾一句话金句或思考（严格 14-28 字，确保两行内显示完）\n'
            '3. "stories": 长度为 5 的数组，每项包含：\n'
            '   - "tag": 2字分类标签（如 AI / 科技 / 国际 / 商业 / 数码 / 社会）\n'
            '   - "headline": 精炼中文标题（严格 11-18 字，确保单行完整显示）\n'
            '   - "summary": 一句话要点或锐评（严格 18-32 字）'
        ),
    )

    if payload and isinstance(payload.get("stories"), list) and len(payload["stories"]) >= 3:
        stories = []
        for item in payload["stories"][:5]:
            stories.append(
                {
                    "tag": str(item.get("tag", "热点")).strip()[:4],
                    "headline": str(item.get("headline", "")).strip(),
                    "summary": str(item.get("summary", "")).strip(),
                }
            )
        return {
            "weather_tip": str(payload.get("weather_tip", "")).strip()
            or f"{weather.city}今日{weather.condition}，气温 {weather.min_c:.0f}°~{weather.max_c:.0f}°C，注意适时增减衣物。",
            "quote": str(payload.get("quote", "")).strip() or "保持好奇，慢下来看清正在发生的世界。",
            "stories": stories,
            "ai_powered": True,
        }

    fallback_stories = []
    for n in raw_news[:5]:
        fallback_stories.append(
            {
                "tag": n["source"][:4],
                "headline": n["title"][:22],
                "summary": f"来源：{n['source']} · 实时抓取热点资讯",
            }
        )
    if not fallback_stories:
        fallback_stories = [
            {"tag": "提示", "headline": "云端定时同步已就绪，等待拉取热点", "summary": "配置 GitHub Actions 后每小时自动更新最新资讯。"},
            {"tag": "天气", "headline": f"{weather.city}当前 {weather.condition} {weather.temp_c:.0f}°C", "summary": f"今日温度区间 {weather.min_c:.0f}°C ~ {weather.max_c:.0f}°C，湿度 {weather.humidity}%。"},
        ]

    return {
        "weather_tip": f"{weather.city}今日{weather.condition}，{weather.min_c:.0f}°~{weather.max_c:.0f}°C，注意保暖。",
        "quote": "在信息喧嚣的时代，把注意力留给真正值得的事。",
        "stories": fallback_stories,
        "ai_powered": False,
    }


def _fit_single_line(draw, text: str, font, max_width: int) -> str:
    """Guarantee a single-line headline never overflows horizontally."""
    if draw.textbbox((0, 0), text, font=font)[2] <= max_width:
        return text
    out = text
    while len(out) > 2 and draw.textbbox((0, 0), out + "…", font=font)[2] > max_width:
        out = out[:-1]
    return out.rstrip("，。、；： ") + "…"


def render_dashboard(now: datetime, weather: WeatherInfo, ai: AIClient) -> Image.Image:
    img, draw = new_canvas(bg=255)
    raw_news = fetch_trending_news(max_items=16)
    data = _curate_news_and_weather(ai, now, weather, raw_news)

    # Dedicated 42px white top safe-zone for Kindle native status bar (time + battery)
    top_y = 42
    draw.rectangle([16, top_y, KINDLE_WIDTH - 16, 784], outline=20, width=2)

    f_mast = load_font(24, bold=True)
    f_meta = load_font(15)
    f_temp = load_font(46, bold=True)
    f_city = load_font(19, bold=True)
    f_wsub = load_font(14)
    f_wtip = load_font(15)
    f_bar = load_font(15, bold=True)
    f_tag = load_font(13, bold=True)
    f_head = load_font(18, bold=True)
    f_sum = load_font(14)

    # 1. Newspaper Masthead (y: 42..86) — completely clear of Kindle top bar!
    draw.text((30, top_y + 8), "今日墨报 · DAILY INK", font=f_mast, fill=10)
    date_right = f"{now.strftime('%m.%d')} {WEEKDAYS_ZH[now.weekday()]}  {now.strftime('%H:%M')}"
    db = draw.textbbox((0, 0), date_right, font=f_meta)
    draw.text((KINDLE_WIDTH - 30 - (db[2] - db[0]), top_y + 15), date_right, font=f_meta, fill=55)
    draw.line([(28, top_y + 42), (KINDLE_WIDTH - 28, top_y + 42)], fill=15, width=3)
    draw.line([(28, top_y + 47), (KINDLE_WIDTH - 28, top_y + 47)], fill=15, width=1)

    # 2. Live Weather Strip (y: 94..154)
    wy = top_y + 54  # 96
    draw.text((30, wy - 2), f"{weather.temp_c:.0f}°", font=f_temp, fill=10)
    draw.text((126, wy + 2), f"{weather.city} · {weather.condition}", font=f_city, fill=15)
    draw.text(
        (126, wy + 30),
        f"{weather.min_c:.0f}°~{weather.max_c:.0f}°C  湿度 {weather.humidity}%",
        font=f_wsub,
        fill=75,
    )

    draw.line([(312, wy + 2), (312, wy + 52)], fill=160, width=1)
    draw_wrapped_text(
        draw,
        data["weather_tip"],
        (326, wy + 4),
        font=f_wtip,
        max_width=KINDLE_WIDTH - 356,
        fill=35,
        line_spacing=6,
        max_lines=2,
    )

    # 3. Section Banner (y: 158..188) — high-contrast white text on dark bar
    bar_y = 158
    draw.rectangle([28, bar_y, KINDLE_WIDTH - 28, bar_y + 30], fill=20)
    draw.text((38, bar_y + 6), "■ 实时热点新闻精选", font=f_bar, fill=255)
    banner_right = "AI 主编提炼" if data["ai_powered"] else "实时资讯直出"
    rb = draw.textbbox((0, 0), banner_right, font=f_bar)
    draw.text((KINDLE_WIDTH - 38 - (rb[2] - rb[0]), bar_y + 6), banner_right, font=f_bar, fill=255)

    # 4. Top 5 Curated Hot News Items (strictly bounded inside y: 198..664)
    y = 198
    news_bottom_limit = 662
    stories = data["stories"][:5]
    for idx, story in enumerate(stories):
        if y + 72 > news_bottom_limit:
            break
        num = f"0{idx + 1}"
        tag_text = f" {num} {story['tag']} "
        tb = draw.textbbox((0, 0), tag_text, font=f_tag)
        tag_w = tb[2] - tb[0] + 6

        # Tag pill
        draw.rectangle([30, y + 2, 30 + tag_w, y + 23], fill=25)
        draw.text((33, y + 4), tag_text, font=f_tag, fill=255)

        # Single-line crisp headline beside tag pill (never causes unpredictable vertical drift)
        head_x = 30 + tag_w + 10
        head_max_w = KINDLE_WIDTH - head_x - 30
        fitted_headline = _fit_single_line(draw, story["headline"], f_head, head_max_w)
        draw.text((head_x, y + 1), fitted_headline, font=f_head, fill=10)

        # Summary (strictly max 2 lines, consistent spacing)
        next_y = draw_wrapped_text(
            draw,
            story["summary"],
            (30, y + 30),
            font=f_sum,
            max_width=KINDLE_WIDTH - 60,
            fill=70,
            line_spacing=5,
            max_lines=2,
        )

        # Enforce neat slot rhythm (~88-92px max per story)
        y = max(next_y + 8, y + 76)
        if idx < len(stories) - 1 and y + 10 < news_bottom_limit:
            draw.line([(30, y - 3), (KINDLE_WIDTH - 30, y - 3)], fill=200, width=1)
            y += 7

    # 5. Fixed-Height Editorial DAILY NOTE Box (y: 668..748 — GUARANTEED 80px, never overlaps footer!)
    q_top = 668
    q_bottom = 748
    quote_text = data.get("quote") or "保持好奇，慢下来看清正在发生的世界。"
    draw.rectangle([28, q_top, KINDLE_WIDTH - 28, q_bottom], fill=244, outline=110, width=1)
    draw.text((40, q_top + 8), "DAILY NOTE", font=load_font(12, bold=True), fill=95)
    draw_wrapped_text(
        draw,
        quote_text,
        (40, q_top + 28),
        font=load_font(16, bold=True),
        max_width=KINDLE_WIDTH - 80,
        fill=20,
        line_spacing=6,
        max_lines=2,
    )

    # 6. Clean Footer (y: 754..780)
    draw.line([(28, 755), (KINDLE_WIDTH - 28, 755)], fill=140, width=1)
    footer_mode = "Cloud AI Edition" if data["ai_powered"] else "Live Feed Edition"
    draw.text((30, 761), f"Kindle AI Canvas · {footer_mode}", font=load_font(13), fill=95)
    upd = f"Updated {now.strftime('%m-%d %H:%M')}"
    ub = draw.textbbox((0, 0), upd, font=load_font(13))
    draw.text((KINDLE_WIDTH - 30 - (ub[2] - ub[0]), 761), upd, font=load_font(13), fill=95)
    return img
