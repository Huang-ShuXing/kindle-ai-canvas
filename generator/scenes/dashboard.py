"""Scene 1 (v3.0 Magazine Gazette Edition):
High-impact editorial front page inspired by Monocle / NYT / 单向历:
- Dedicated 40px top safe-zone for Kindle native status bar (time + battery)
- Bold Gazette Masthead + Edition Badge (晨报/午报/晚报)
- Custom E-Ink vector weather illustration + giant temperature + 2-line advice
- Featured Lead Cover Story (24px bold headline + thick black accent pillar)
- 4 Editorial Drop-Numbered Stories (26px numerals + 20px bold titles + 16px summaries)
- Dramatic inverted black pull-quote banner anchoring the bottom
"""

from datetime import datetime
import math
from PIL import Image, ImageDraw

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
        system_prompt="你是顶级中文纸媒与画报主编，擅长把繁杂资讯提炼成极具视觉冲击力和阅读质感的头版早报。",
        user_prompt=(
            f"当前时间：{now.strftime('%Y年%m月%d日')} {WEEKDAYS_ZH[now.weekday()]} {now.strftime('%H:%M')}。\n"
            f"城市：{weather.city}，天气：{weather.condition}，当前 {weather.temp_c:.0f}°C"
            f"（{weather.min_c:.0f}°C ~ {weather.max_c:.0f}°C），湿度 {weather.humidity}%。\n\n"
            f"以下是刚刚抓取的实时热点原始标题：\n{news_lines}\n\n"
            "请精选最值得关注的 5 条（第 1 条作为最重磅的头版头条，若为英文请地道翻译成中文，去重并兼顾科技/财经/社会），严格返回 JSON：\n"
            '1. "weather_tip": 结合天气与气温的穿衣/出行建议（严格 18-28 字，2行内展示完）\n'
            '2. "quote": 今日报尾极具质感的一句话金句或思考（严格 18-32 字，2行内展示完）\n'
            '3. "stories": 长度为 5 的数组（第 1 条为重磅头条），每项包含：\n'
            '   - "tag": 2字分类标签（如 AI / 科技 / 国际 / 商业 / 数码 / 行业）\n'
            '   - "headline": 精炼有力中文标题（第 1 条可 14-24 字，第 2-5 条严格 10-16 字以确保大字号单行完整显示）\n'
            '   - "summary": 精辟要点或锐评（第 1 条 28-44 字，第 2-5 条 20-34 字）'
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
                "summary": f"来源：{n['source']} · 实时抓取今日热点资讯，等待 AI 深度提炼。",
            }
        )
    if not fallback_stories:
        fallback_stories = [
            {"tag": "头条", "headline": "云端定时同步已就绪，等待拉取今日热点", "summary": "配置 GitHub Actions 后将在白天每小时自动更新最新天气与 AI 精选新闻。"},
            {"tag": "天气", "headline": f"{weather.city}当前 {weather.condition} {weather.temp_c:.0f}°C", "summary": f"今日温度区间 {weather.min_c:.0f}°C ~ {weather.max_c:.0f}°C，湿度 {weather.humidity}%。"},
        ]

    return {
        "weather_tip": f"{weather.city}今日{weather.condition}，{weather.min_c:.0f}°~{weather.max_c:.0f}°C，注意适时增减衣物。",
        "quote": "在信息喧嚣的时代，把注意力留给真正值得的事。",
        "stories": fallback_stories,
        "ai_powered": False,
    }


def _fit_single_line(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> str:
    if draw.textbbox((0, 0), text, font=font)[2] <= max_width:
        return text
    out = text
    while len(out) > 2 and draw.textbbox((0, 0), out + "…", font=font)[2] > max_width:
        out = out[:-1]
    return out.rstrip("，。、；： ") + "…"


def _draw_weather_icon(draw: ImageDraw.ImageDraw, condition: str, x: int, y: int, size: int = 56) -> None:
    """Draw a crisp, high-contrast minimalist editorial ink weather icon."""
    cx = x + size // 2
    cy = y + size // 2

    def _cloud(ox: int, oy: int, scale: float = 1.0, fill: int = 255, outline: int = 18) -> None:
        r1 = int(12 * scale)
        r2 = int(15 * scale)
        r3 = int(10 * scale)
        draw.ellipse([ox - r1 - int(10 * scale), oy - r1 + 4, ox + r1 - int(10 * scale), oy + r1 + 4], fill=fill, outline=outline, width=2)
        draw.ellipse([ox - r2, oy - r2 - 3, ox + r2, oy + r2 - 3], fill=fill, outline=outline, width=2)
        draw.ellipse([ox - r3 + int(12 * scale), oy - r3 + 5, ox + r3 + int(12 * scale), oy + r3 + 5], fill=fill, outline=outline, width=2)
        draw.rectangle([ox - int(18 * scale), oy + 1, ox + int(17 * scale), oy + int(13 * scale)], fill=fill)
        draw.line([(ox - int(18 * scale), oy + int(13 * scale)), (ox + int(17 * scale), oy + int(13 * scale))], fill=outline, width=2)

    if "雷" in condition:
        _cloud(cx, cy - 8, scale=0.95, fill=235, outline=15)
        draw.polygon([(cx + 1, cy + 4), (cx - 7, cy + 18), (cx - 1, cy + 18), (cx - 5, cy + 29), (cx + 9, cy + 13), (cx + 2, cy + 13)], fill=15)
    elif "雨" in condition:
        _cloud(cx, cy - 8, scale=0.95, fill=255, outline=15)
        for dx in (-11, 0, 11):
            draw.line([(cx + dx, cy + 9), (cx + dx - 4, cy + 21)], fill=20, width=3)
    elif "雪" in condition:
        _cloud(cx, cy - 9, scale=0.95, fill=255, outline=15)
        for dx, dy in [(-11, 14), (0, 19), (11, 14)]:
            draw.ellipse([cx + dx - 3, cy + dy - 3, cx + dx + 3, cy + dy + 3], fill=20)
    elif "雾" in condition or "霾" in condition:
        for i, dy in enumerate((-12, -2, 8, 18)):
            w_line = 22 if i % 2 == 0 else 17
            draw.line([(cx - w_line, cy + dy), (cx + w_line, cy + dy)], fill=30, width=3)
    elif "多云" in condition or "阴" in condition:
        # Sun peeking behind cloud
        sx, sy = cx + 11, cy - 12
        draw.ellipse([sx - 9, sy - 9, sx + 9, sy + 9], fill=255, outline=20, width=2)
        for deg in range(0, 360, 45):
            rad = math.radians(deg)
            draw.line(
                [(sx + math.cos(rad) * 12, sy + math.sin(rad) * 12), (sx + math.cos(rad) * 16, sy + math.sin(rad) * 16)],
                fill=20,
                width=2,
            )
        _cloud(cx - 3, cy + 2, scale=0.95, fill=255, outline=15)
    else:
        # Clear crisp editorial sun
        r = 13
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255, outline=15, width=3)
        for deg in range(0, 360, 30):
            rad = math.radians(deg)
            draw.line(
                [(cx + math.cos(rad) * 17, cy + math.sin(rad) * 17), (cx + math.cos(rad) * 24, cy + math.sin(rad) * 24)],
                fill=15,
                width=2,
            )


def _edition_label(hour: int) -> str:
    if hour < 11:
        return "早报"
    if hour < 18:
        return "午报"
    return "晚报"


def render_dashboard(now: datetime, weather: WeatherInfo, ai: AIClient) -> Image.Image:
    img, draw = new_canvas(bg=255)
    raw_news = fetch_trending_news(max_items=16)
    data = _curate_news_and_weather(ai, now, weather, raw_news)
    stories = data["stories"][:5]

    # Top safe-zone: 0..40px pure white for Kindle's native clock + battery status bar
    top_y = 40
    left_m = 22
    right_m = KINDLE_WIDTH - 22

    # 1. Magazine Gazette Masthead (y: 40..102)
    draw.line([(left_m, top_y), (right_m, top_y)], fill=10, width=4)
    draw.line([(left_m, top_y + 6), (right_m, top_y + 6)], fill=10, width=1)

    f_mast = load_font(34, bold=True)
    f_ed = load_font(15, bold=True)
    f_submeta = load_font(14)

    draw.text((left_m, top_y + 13), "今日墨报", font=f_mast, fill=10)
    # Small editorial subtitle beside masthead
    draw.line([(174, top_y + 16), (174, top_y + 52)], fill=150, width=1)
    draw.text((186, top_y + 15), "THE DAILY INK GAZETTE", font=load_font(13, bold=True), fill=65)
    draw.text(
        (186, top_y + 34),
        f"{now.strftime('%Y.%m.%d')} · {WEEKDAYS_ZH[now.weekday()]}",
        font=f_submeta,
        fill=55,
    )

    # Right black edition pill badge (早报 / 午报 / 晚报 + HH:MM)
    ed_text = f" {_edition_label(now.hour)} {now.strftime('%H:%M')} "
    eb = draw.textbbox((0, 0), ed_text, font=f_ed)
    ew = eb[2] - eb[0] + 12
    draw.rectangle([right_m - ew, top_y + 18, right_m, top_y + 49], fill=15)
    draw.text((right_m - ew + 6, top_y + 24), ed_text, font=f_ed, fill=255)

    draw.line([(left_m, top_y + 60), (right_m, top_y + 60)], fill=15, width=2)

    # 2. Illustrated Weather Gazette Band (y: 108..198, height 90px)
    wy = 108
    draw.rectangle([left_m, wy, right_m, wy + 90], fill=246, outline=30, width=2)
    _draw_weather_icon(draw, weather.condition, left_m + 10, wy + 17, size=56)

    f_temp = load_font(54, bold=True)
    draw.text((left_m + 74, wy + 13), f"{weather.temp_c:.0f}°", font=f_temp, fill=10)

    # Divider between icon+temp and city+advice
    draw.line([(208, wy + 14), (208, wy + 76)], fill=165, width=1)

    draw.text((222, wy + 12), f"{weather.city} · {weather.condition}", font=load_font(20, bold=True), fill=10)
    stats_text = f"{weather.min_c:.0f}°~{weather.max_c:.0f}°C  湿度 {weather.humidity}%"
    sb = draw.textbbox((0, 0), stats_text, font=load_font(14))
    draw.text((right_m - 12 - (sb[2] - sb[0]), wy + 17), stats_text, font=load_font(14), fill=75)

    draw_wrapped_text(
        draw,
        data["weather_tip"],
        (222, wy + 42),
        font=load_font(15),
        max_width=right_m - 234,
        fill=35,
        line_spacing=5,
        max_lines=2,
    )

    # 3. Lead Cover Story Feature Box (y: 208..336, height 128px)
    lead_top = 208
    lead_bottom = 336
    if stories:
        lead = stories[0]
        # Thick black left pillar + crisp hairline border (Monocle feature card style)
        draw.rectangle([left_m, lead_top, right_m, lead_bottom], fill=255, outline=30, width=1)
        draw.rectangle([left_m, lead_top, left_m + 7, lead_bottom], fill=15)

        lead_tag = f" ★ 头版头条 · {lead['tag']} "
        ltb = draw.textbbox((0, 0), lead_tag, font=load_font(14, bold=True))
        ltw = ltb[2] - ltb[0] + 8
        draw.rectangle([left_m + 18, lead_top + 11, left_m + 18 + ltw, lead_top + 34], fill=15)
        draw.text((left_m + 22, lead_top + 13), lead_tag, font=load_font(14, bold=True), fill=255)

        ai_badge = "AI 主编精选" if data["ai_powered"] else "实时快讯"
        ab = draw.textbbox((0, 0), ai_badge, font=load_font(13, bold=True))
        draw.text((right_m - 14 - (ab[2] - ab[0]), lead_top + 14), ai_badge, font=load_font(13, bold=True), fill=95)

        # Big bold Lead Headline (23px bold, 1 line or clean 2 lines)
        f_lead_head = load_font(23, bold=True)
        lead_head_w = right_m - (left_m + 18) - 14
        lead_h_bottom = draw_wrapped_text(
            draw,
            lead["headline"],
            (left_m + 18, lead_top + 42),
            font=f_lead_head,
            max_width=lead_head_w,
            fill=10,
            line_spacing=4,
            max_lines=1,
        )

        # Rich 2-line Lead Summary (17px!)
        draw_wrapped_text(
            draw,
            lead["summary"],
            (left_m + 18, lead_h_bottom + 6),
            font=load_font(17),
            max_width=lead_head_w,
            fill=55,
            line_spacing=6,
            max_lines=2,
        )

    # 4. Four Editorial Drop-Numbered Secondary Stories (y: 348..668, 4 exact 80px slots!)
    slot_start = 348
    slot_h = 80
    f_num = load_font(28, bold=True)
    f_tag = load_font(13, bold=True)
    f_head = load_font(20, bold=True)
    f_sum = load_font(16)

    for idx, story in enumerate(stories[1:5], start=2):
        sy = slot_start + (idx - 2) * slot_h

        # Big bold editorial numeral on the left
        draw.text((left_m + 2, sy + 4), f"0{idx}", font=f_num, fill=20)
        # Small category tag pill neatly stacked under numeral
        tag_str = story["tag"][:3]
        tb = draw.textbbox((0, 0), tag_str, font=f_tag)
        tw = tb[2] - tb[0] + 10
        draw.rectangle([left_m + 2, sy + 40, left_m + 2 + max(tw, 36), sy + 60], fill=235, outline=80, width=1)
        draw.text((left_m + 2 + (max(tw, 36) - (tb[2] - tb[0])) // 2, sy + 42), tag_str, font=f_tag, fill=20)

        # Right content column (bold 20px title + generous 16px 2-line summary)
        cx = left_m + 52
        cw = right_m - cx
        fitted_title = _fit_single_line(draw, story["headline"], f_head, cw)
        draw.text((cx, sy + 2), fitted_title, font=f_head, fill=10)

        draw_wrapped_text(
            draw,
            story["summary"],
            (cx, sy + 30),
            font=f_sum,
            max_width=cw,
            fill=65,
            line_spacing=4,
            max_lines=2,
        )

        # Clean hairline divider between stories
        if idx < len(stories):
            div_y = sy + slot_h - 4
            draw.line([(left_m, div_y), (right_m, div_y)], fill=185, width=1)

    # 5. Dramatic Inverted Black Pull-Quote Band (y: 672..756 — 单向历/画报风格！)
    q_top = 672
    q_bottom = 756
    quote_text = data.get("quote") or "保持好奇，慢下来看清正在发生的世界。"
    draw.rectangle([left_m, q_top, right_m, q_bottom], fill=20)
    # Decorative quote mark + vertical white accent bar
    draw.rectangle([left_m + 12, q_top + 14, left_m + 16, q_bottom - 14], fill=255)
    draw.text((left_m + 26, q_top + 10), "DAILY QUOTE · 今日一言", font=load_font(12, bold=True), fill=185)
    draw_wrapped_text(
        draw,
        quote_text,
        (left_m + 26, q_top + 30),
        font=load_font(18, bold=True),
        max_width=right_m - (left_m + 42),
        fill=255,
        line_spacing=6,
        max_lines=2,
    )

    # 6. Clean Editorial Footer (y: 763..786)
    footer_mode = "CLOUD AI GAZETTE" if data["ai_powered"] else "LIVE FEED GAZETTE"
    draw.text((left_m, 764), f"KINDLE AI CANVAS · {footer_mode}", font=load_font(13, bold=True), fill=90)
    upd = f"UPDATED {now.strftime('%m.%d %H:%M')}"
    ub = draw.textbbox((0, 0), upd, font=load_font(13, bold=True))
    draw.text((right_m - (ub[2] - ub[0]), 764), upd, font=load_font(13, bold=True), fill=90)
    return img
