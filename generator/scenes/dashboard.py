"""Scene 1: Vintage Newspaper Front Page — Live Weather + AI Curated Trending News."""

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
    news_lines = "\n".join(f"- [{n['source']}] {n['title']}" for n in raw_news) if raw_news else "（暂未抓取到外部新闻，请基于今日日期生成 5 条科技与生活微百科简讯）"

    payload = ai.generate_json(
        system_prompt="你是顶级中文纸媒与科技早报主编，擅长把繁杂新闻浓缩成极简、有洞察、适合墨水屏一眼扫读的中文早报。",
        user_prompt=(
            f"当前时间：{now.strftime('%Y年%m月%d日')} {WEEKDAYS_ZH[now.weekday()]} {now.strftime('%H:%M')}。\n"
            f"城市：{weather.city}，天气：{weather.condition}，当前 {weather.temp_c:.0f}°C"
            f"（{weather.min_c:.0f}°C ~ {weather.max_c:.0f}°C），湿度 {weather.humidity}%。\n\n"
            f"以下是刚刚抓取的实时热点原始标题：\n{news_lines}\n\n"
            "请精选其中最值得关注的 5 条（若为英文请地道翻译成中文，去重并兼顾科技/财经/社会热点），严格返回 JSON：\n"
            '1. "weather_tip": 结合天气和时段的穿衣/出行一句话建议（18-32字）\n'
            '2. "quote": 今日报尾一句话金句或思考（16-34字）\n'
            '3. "stories": 长度为 5 的数组，每项包含：\n'
            '   - "tag": 2-4字分类标签（如 AI / 科技 / 国际 / 商业 / 社会）\n'
            '   - "headline": 精炼中文标题（14-24字，绝不超长）\n'
            '   - "summary": 一句话要点或锐评（18-32字）'
        ),
    )

    if payload and isinstance(payload.get("stories"), list) and len(payload["stories"]) >= 3:
        stories = []
        for item in payload["stories"][:5]:
            stories.append(
                {
                    "tag": str(item.get("tag", "热点")).strip()[:5],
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

    # Graceful fallback: directly display live fetched headlines even if AI is offline/rate-limited
    fallback_stories = []
    for n in raw_news[:5]:
        fallback_stories.append(
            {
                "tag": n["source"][:5],
                "headline": n["title"][:34],
                "summary": f"来源：{n['source']} · 实时抓取热点资讯",
            }
        )
    if not fallback_stories:
        fallback_stories = [
            {"tag": "提示", "headline": "云端定时同步已就绪，等待联网拉取今日热点", "summary": "配置 GitHub Actions 后每小时自动更新最新资讯。"},
            {"tag": "天气", "headline": f"{weather.city}当前 {weather.condition} {weather.temp_c:.0f}°C", "summary": f"今日温度区间 {weather.min_c:.0f}°C ~ {weather.max_c:.0f}°C，湿度 {weather.humidity}%。"},
        ]

    return {
        "weather_tip": f"{weather.city}今日{weather.condition}，{weather.min_c:.0f}°~{weather.max_c:.0f}°C，湿度 {weather.humidity}%，出行愉快。",
        "quote": "“在信息喧嚣的时代，把注意力留给真正值得的事。”",
        "stories": fallback_stories,
        "ai_powered": False,
    }


def render_dashboard(now: datetime, weather: WeatherInfo, ai: AIClient) -> Image.Image:
    img, draw = new_canvas(bg=255)
    raw_news = fetch_trending_news(max_items=16)
    data = _curate_news_and_weather(ai, now, weather, raw_news)

    # Outer classic newspaper frame
    draw.rectangle([16, 16, KINDLE_WIDTH - 16, 784], outline=20, width=2)

    f_mast = load_font(26, bold=True)
    f_meta = load_font(15)
    f_temp = load_font(50, bold=True)
    f_city = load_font(20, bold=True)
    f_wsub = load_font(15)
    f_wtip = load_font(16)
    f_bar = load_font(16, bold=True)
    f_tag = load_font(13, bold=True)
    f_head = load_font(19, bold=True)
    f_sum = load_font(15)

    # 1. Newspaper Masthead
    draw.text((30, 26), "今日墨报 · DAILY INK", font=f_mast, fill=10)
    date_right = f"{now.strftime('%m.%d')} {WEEKDAYS_ZH[now.weekday()]}  {now.strftime('%H:%M')}"
    db = draw.textbbox((0, 0), date_right, font=f_meta)
    draw.text((KINDLE_WIDTH - 30 - (db[2] - db[0]), 35), date_right, font=f_meta, fill=60)
    draw.line([(28, 62), (KINDLE_WIDTH - 28, 62)], fill=15, width=3)
    draw.line([(28, 67), (KINDLE_WIDTH - 28, 67)], fill=15, width=1)

    # 2. Live Weather Strip (Left: Temp + Stats | Right: AI Weather Advice)
    draw.text((30, 74), f"{weather.temp_c:.0f}°", font=f_temp, fill=10)
    draw.text((130, 78), f"{weather.city} · {weather.condition}", font=f_city, fill=15)
    draw.text(
        (130, 108),
        f"{weather.min_c:.0f}°~{weather.max_c:.0f}°C  湿度 {weather.humidity}%",
        font=f_wsub,
        fill=75,
    )

    draw.line([(312, 76), (312, 134)], fill=160, width=1)
    draw_wrapped_text(
        draw,
        data["weather_tip"],
        (326, 78),
        font=f_wtip,
        max_width=KINDLE_WIDTH - 356,
        fill=35,
        line_spacing=7,
        max_lines=3,
    )

    # 3. Section Banner
    draw.rectangle([28, 146, KINDLE_WIDTH - 28, 178], fill=20)
    banner_left = "■ 实时热点新闻精选"
    banner_right = "AI 主编提炼" if data["ai_powered"] else "实时资讯直出"
    draw.text((38, 153), banner_left, font=f_bar, fill=255)
    rb = draw.textbbox((0, 0), banner_right, font=f_meta)
    draw.text((KINDLE_WIDTH - 38 - (rb[2] - rb[0]), 154), banner_right, font=f_meta, fill=220)

    # 4. Top 5 Curated Hot News Items
    y = 194
    stories = data["stories"][:5]
    for idx, story in enumerate(stories):
        if y > 630:
            break
        num = f"0{idx + 1}"
        tag_text = f" {num} {story['tag']} "
        tb = draw.textbbox((0, 0), tag_text, font=f_tag)
        tag_w = tb[2] - tb[0] + 6

        # Tag pill
        draw.rectangle([30, y + 2, 30 + tag_w, y + 23], fill=30)
        draw.text((33, y + 4), tag_text, font=f_tag, fill=255)

        # Headline beside/wrapping cleanly
        head_x = 30 + tag_w + 10
        head_max_w = KINDLE_WIDTH - head_x - 30
        hb = draw.textbbox((0, 0), story["headline"], font=f_head)
        if hb[2] - hb[0] <= head_max_w:
            draw.text((head_x, y), story["headline"], font=f_head, fill=10)
            sum_y = y + 32
        else:
            sum_y = draw_wrapped_text(
                draw,
                story["headline"],
                (30, y + 28),
                font=f_head,
                max_width=KINDLE_WIDTH - 60,
                fill=10,
                line_spacing=6,
                max_lines=2,
            )

        # AI 1-line insight / summary
        next_y = draw_wrapped_text(
            draw,
            story["summary"],
            (30, sum_y + 3),
            font=f_sum,
            max_width=KINDLE_WIDTH - 60,
            fill=75,
            line_spacing=6,
            max_lines=2,
        )

        y = next_y + 14
        if idx < len(stories) - 1 and y < 635:
            draw.line([(30, y - 6), (KINDLE_WIDTH - 30, y - 6)], fill=200, width=1)
            y += 8

    # 5. Bottom Editorial Quote Box (balances page beautifully)
    quote_text = data.get("quote") or "“保持好奇，慢下来看清正在发生的世界。”"
    q_top = max(y + 6, 652)
    if q_top < 712:
        draw.rectangle([28, q_top, KINDLE_WIDTH - 28, 740], fill=245, outline=120, width=1)
        draw.text((42, q_top + 10), "DAILY NOTE", font=load_font(12, bold=True), fill=110)
        draw_wrapped_text(
            draw,
            quote_text,
            (42, q_top + 30),
            font=load_font(17, bold=True),
            max_width=KINDLE_WIDTH - 84,
            fill=25,
            line_spacing=6,
            max_lines=2,
        )

    # 6. Footer
    draw.line([(28, 750), (KINDLE_WIDTH - 28, 750)], fill=120, width=1)
    footer_mode = "Cloud AI Edition" if data["ai_powered"] else "Live Feed Edition"
    draw.text((30, 757), f"Kindle AI Canvas · {footer_mode}", font=load_font(13), fill=100)
    upd = f"Updated {now.strftime('%Y-%m-%d %H:%M')}"
    ub = draw.textbbox((0, 0), upd, font=load_font(13))
    draw.text((KINDLE_WIDTH - 30 - (ub[2] - ub[0]), 757), upd, font=load_font(13), fill=100)
    return img
