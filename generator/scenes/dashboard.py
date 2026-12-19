"""Scene 1 (v4.0 Illustrated Editorial Magazine Edition):
Inspired by The New Yorker / Kinfolk / 单向历 / 单读:
- True HTML/CSS/SVG magazine typography via Headless Chrome (authentic Simplified Chinese Serif)
- Dedicated 38px white top safe-zone for Kindle's native status bar (clock + battery)
- Large 544x246 editorial black-and-white cover illustration (AI-generated or handcrafted weather SVG)
- Giant serif date numeral + crisp SVG weather anchor bar
- Top 3 curated stories (generous breathing room, zero cramped text-wall feel!)
- Refined minimalist quote footer
"""

import base64
from datetime import datetime
import html as html_lib
from io import BytesIO
from typing import Optional
from PIL import Image

from generator.ai_client import AIClient
from generator.eink_render import (
    KINDLE_WIDTH,
    draw_wrapped_text,
    load_font,
    new_canvas,
    prepare_eink_artwork,
)
from generator.html_render import render_html_to_kindle_image
from generator.news import fetch_trending_news
from generator.weather import WeatherInfo

WEEKDAYS_ZH = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
MONTHS_EN = ["", "JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
MONTHS_ZH = ["", "一月", "二月", "三月", "四月", "五月", "六月", "七月", "八月", "九月", "十月", "十一月", "十二月"]


def _edition_label(hour: int) -> str:
    if hour < 11:
        return "早刊"
    if hour < 18:
        return "午刊"
    return "夜刊"


def _curate_magazine_content(
    ai: AIClient,
    now: datetime,
    weather: WeatherInfo,
    raw_news: list[dict],
) -> dict:
    news_lines = (
        "\n".join(f"- [{n['source']}] {n['title']}" for n in raw_news)
        if raw_news
        else "（暂未抓取到外部新闻，请基于今日日期生成 3 条科技与文化精选观察）"
    )

    payload = ai.generate_json(
        system_prompt="你是《单读》与《纽约客》级别的中文画报主编，文字克制、有质感、绝不臃肿。",
        user_prompt=(
            f"当前时间：{now.strftime('%Y年%m月%d日')} {WEEKDAYS_ZH[now.weekday()]} {now.strftime('%H:%M')}。\n"
            f"城市：{weather.city}，天气：{weather.condition}，当前 {weather.temp_c:.0f}°C"
            f"（{weather.min_c:.0f}°C ~ {weather.max_c:.0f}°C），湿度 {weather.humidity}%。\n\n"
            f"实时热点原始标题：\n{news_lines}\n\n"
            "请只精选最重磅、最具话题性的 3 条（英文请地道译成中文，去重），并构思一幅呼应今日天气与时代氛围的画报封面插画提示词，严格返回 JSON：\n"
            '1. "weather_tip": 极简诗意穿衣/气象短语（严格 10-18 字，一行说完）\n'
            '2. "quote": 报尾优雅金句（严格 14-28 字，有文学与思想质感）\n'
            '3. "cover_prompt": 英文黑白版画/水墨插画提示词（40-65词，描绘结合今日天气的静谧艺术场景，强调 monochrome black and white woodcut and ink illustration, editorial New Yorker magazine cover art, high contrast, generous clean composition, no text, no letters）\n'
            '4. "stories": 长度为 3 的数组，每项包含：\n'
            '   - "tag": 2字分类（如 科技 / AI / 商业 / 国际 / 数码 / 文化）\n'
            '   - "headline": 大气杂志体中文标题（严格 11-18 字）\n'
            '   - "summary": 一句话精辟洞察（严格 18-34 字）'
        ),
    )

    if payload and isinstance(payload.get("stories"), list) and len(payload["stories"]) >= 3:
        stories = [
            {
                "tag": str(item.get("tag", "要闻")).strip()[:4],
                "headline": str(item.get("headline", "")).strip(),
                "summary": str(item.get("summary", "")).strip(),
            }
            for item in payload["stories"][:3]
        ]
        return {
            "weather_tip": str(payload.get("weather_tip", "")).strip()
            or f"{weather.condition}微凉，适时添衣",
            "quote": str(payload.get("quote", "")).strip()
            or "在喧嚣的讯息里，保持独立而缓慢的目光。",
            "cover_prompt": str(payload.get("cover_prompt", "")).strip(),
            "stories": stories,
            "ai_powered": True,
        }

    fallback_stories = [
        {
            "tag": n["source"][:4],
            "headline": n["title"][:20],
            "summary": f"来自 {n['source']} 的今日实时热点追踪。",
        }
        for n in raw_news[:3]
    ]
    if not fallback_stories:
        fallback_stories = [
            {"tag": "科技", "headline": "云端画报引擎已就绪", "summary": "每小时自动采集实时天气与全球热点，为你排版成纸书质感早报。"},
            {"tag": "气象", "headline": f"{weather.city}今日{weather.condition} {weather.temp_c:.0f}°C", "summary": f"全天气温 {weather.min_c:.0f}°C 至 {weather.max_c:.0f}°C，相对湿度 {weather.humidity}%。"},
            {"tag": "生活", "headline": "把屏幕还给安静与阅读", "summary": "在墨水屏的黑白光影之间，留出片刻属于自己的慢时间。"},
        ]

    return {
        "weather_tip": f"{weather.condition} · 温差 {weather.min_c:.0f}°~{weather.max_c:.0f}°C，注意添衣",
        "quote": "在喧嚣的讯息里，保持独立而缓慢的目光。",
        "cover_prompt": (
            f"Minimalist monochrome black and white woodcut print editorial magazine cover illustration "
            f"of a peaceful {weather.condition} architectural cityscape with mist, trees and dramatic light, "
            f"New Yorker magazine art style, crisp high contrast, no text, no letters"
        ),
        "stories": fallback_stories,
        "ai_powered": False,
    }


def _svg_weather_icon(condition: str) -> str:
    """Clean editorial stroke SVG icon."""
    if "雷" in condition:
        return (
            '<svg width="34" height="34" viewBox="0 0 36 36" fill="none" stroke="#111" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M9 22h17a5 5 0 0 0 1-9.9A7 7 0 0 0 13.5 10 5.5 5.5 0 0 0 9 22z"/>'
            '<polyline points="19 22 15 28 19 28 16 34"/>'
            "</svg>"
        )
    if "雨" in condition:
        return (
            '<svg width="34" height="34" viewBox="0 0 36 36" fill="none" stroke="#111" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M9 21h17a5 5 0 0 0 1-9.9A7 7 0 0 0 13.5 9 5.5 5.5 0 0 0 9 21z"/>'
            '<line x1="13" y1="25" x2="11" y2="31"/><line x1="19" y1="25" x2="17" y2="31"/><line x1="25" y1="25" x2="23" y2="31"/>'
            "</svg>"
        )
    if "雪" in condition:
        return (
            '<svg width="34" height="34" viewBox="0 0 36 36" fill="none" stroke="#111" stroke-width="2" stroke-linecap="round">'
            '<path d="M9 21h17a5 5 0 0 0 1-9.9A7 7 0 0 0 13.5 9 5.5 5.5 0 0 0 9 21z"/>'
            '<circle cx="13" cy="27" r="1.4" fill="#111"/><circle cx="19" cy="30" r="1.4" fill="#111"/><circle cx="25" cy="27" r="1.4" fill="#111"/>'
            "</svg>"
        )
    if "云" in condition or "阴" in condition:
        return (
            '<svg width="34" height="34" viewBox="0 0 36 36" fill="none" stroke="#111" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            '<circle cx="23" cy="12" r="4.5"/><path d="M23 4v2M31 12h-2M28.6 6.4l-1.4 1.4"/>'
            '<path d="M8 25h17a5 5 0 0 0 .8-9.9A6.5 6.5 0 0 0 13 13.5 5 5 0 0 0 8 25z" fill="#fff"/>'
            "</svg>"
        )
    return (
        '<svg width="34" height="34" viewBox="0 0 36 36" fill="none" stroke="#111" stroke-width="2" stroke-linecap="round">'
        '<circle cx="18" cy="18" r="6"/>'
        '<path d="M18 5v3M18 28v3M5 18h3M28 18h3M8.8 8.8l2.1 2.1M25.1 25.1l2.1 2.1M27.2 8.8l-2.1 2.1M10.9 25.1l-2.1 2.1"/>'
        "</svg>"
    )


def _editorial_fallback_svg(condition: str, is_night: bool) -> str:
    """Art-directed monochrome woodcut/architectural SVG cover when AI image is unavailable."""
    sky = "#e8e8e8" if not is_night else "#222222"
    moon_fill = "#111111" if not is_night else "#f5f5f5"
    rain_lines = ""
    if "雨" in condition or "雷" in condition:
        lines = []
        for idx, x in enumerate(range(24, 540, 24)):
            y1 = 18 + (idx * 29) % 55
            y2 = 105 + (idx * 37) % 65
            stroke = "#333" if not is_night else "#ccc"
            lines.append(f'<line x1="{x}" y1="{y1}" x2="{x-9}" y2="{y1+24}" stroke="{stroke}" stroke-width="1.1" opacity="0.35"/>')
            lines.append(f'<line x1="{x+10}" y1="{y2}" x2="{x+1}" y2="{y2+26}" stroke="{stroke}" stroke-width="1.1" opacity="0.32"/>')
        rain_lines = "".join(lines)

    return f"""
    <svg viewBox="0 0 544 236" width="544" height="236" xmlns="http://www.w3.org/2000/svg">
      <rect width="544" height="236" fill="{sky}"/>
      <!-- Graphic Sun / Moon -->
      <circle cx="426" cy="64" r="30" fill="{moon_fill}"/>
      {"<circle cx='438' cy='58' r='26' fill='#222222'/>" if is_night else "<circle cx='426' cy='64' r='40' fill='none' stroke='#111' stroke-width='1' stroke-dasharray='3 4'/>"}
      <!-- Layered Editorial Mountain & Mist Woodcut -->
      <path d="M0 165 Q 85 95, 175 138 T 360 112 T 544 148 L 544 236 L 0 236 Z" fill="#bcbcbc"/>
      <path d="M0 185 Q 115 128, 220 168 T 435 135 T 544 172 L 544 236 L 0 236 Z" fill="#6f6f6f"/>
      <path d="M0 206 Q 150 164, 290 198 T 544 176 L 544 236 L 0 236 Z" fill="#1c1c1c"/>
      <!-- Minimalist Pavilion / Roofline Silhouette & Pine -->
      <path d="M105 186 L138 172 L171 186 Z" fill="#111"/>
      <rect x="118" y="186" width="40" height="22" fill="#111"/>
      <rect x="132" y="191" width="12" height="12" fill="#f3f3f3"/>
      <!-- Subtle Water Reflection Lines -->
      <line x1="250" y1="216" x2="365" y2="216" stroke="#f0f0f0" stroke-width="1.5" opacity="0.7"/>
      <line x1="280" y1="224" x2="345" y2="224" stroke="#f0f0f0" stroke-width="1.2" opacity="0.5"/>
      {rain_lines}
    </svg>
    """


def _build_cover_visual_html(ai: AIClient, cover_prompt: str, condition: str, is_night: bool) -> str:
    """Try generating a crisp 16-level E-Ink dithered editorial cover illustration; fall back to bespoke SVG."""
    if cover_prompt and ai.has_image:
        try:
            raw_bytes = ai.generate_image(cover_prompt, size="1024x576")
            if raw_bytes:
                dithered = prepare_eink_artwork(raw_bytes, (544, 236), contrast=1.32, dither_16_levels=True)
                buf = BytesIO()
                dithered.save(buf, format="PNG")
                b64 = base64.b64encode(buf.getvalue()).decode("ascii")
                return f'<img class="cover-img" src="data:image/png;base64,{b64}" alt="Cover Illustration" />'
        except Exception as exc:
            print(f"[Magazine Cover WARN] Using editorial SVG cover fallback: {exc}")
    return _editorial_fallback_svg(condition, is_night)


def _build_magazine_html(now: datetime, weather: WeatherInfo, data: dict, cover_html: str) -> str:
    esc = html_lib.escape
    edition = _edition_label(now.hour)
    weekday = WEEKDAYS_ZH[now.weekday()]
    month_zh = MONTHS_ZH[now.month]
    month_en = MONTHS_EN[now.month]
    day_num = f"{now.day:02d}"

    stories_html_parts = []
    for idx, st in enumerate(data["stories"][:3], start=1):
        stories_html_parts.append(
            f"""
            <article class="story">
              <div class="story-num">0{idx}</div>
              <div class="story-body">
                <div class="story-head-row">
                  <span class="story-tag">{esc(st['tag'])}</span>
                  <h2 class="story-title">{esc(st['headline'])}</h2>
                </div>
                <p class="story-summary">{esc(st['summary'])}</p>
              </div>
            </article>
            """
        )
    stories_html = "\n".join(stories_html_parts)
    weather_icon_svg = _svg_weather_icon(weather.condition)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 600px;
    height: 800px;
    overflow: hidden;
    background: #ffffff;
    color: #111111;
    font-family: "Noto Serif CJK SC", "Source Han Serif SC", "Songti SC", "STSong", "SimSun", "Liberation Serif", Georgia, serif;
    -webkit-font-smoothing: antialiased;
  }}

  .page {{
    width: 600px;
    height: 800px;
    /* Dedicated 38px white top safe-zone for Kindle native clock + battery bar */
    padding: 38px 28px 18px 28px;
    display: flex;
    flex-direction: column;
  }}

  /* 1. Editorial Masthead */
  .masthead {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-top: 2.5px solid #111;
    border-bottom: 1px solid #111;
    padding: 8px 0 7px 0;
    margin-bottom: 12px;
  }}
  .mast-side {{
    font-family: "Noto Sans CJK SC", "PingFang SC", "Microsoft YaHei", sans-serif;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1.5px;
    color: #444;
    text-transform: uppercase;
    min-width: 115px;
  }}
  .mast-side.right {{ text-align: right; }}
  .mast-title {{
    font-size: 25px;
    font-weight: 900;
    letter-spacing: 8px;
    padding-left: 8px;
    color: #0d0d0d;
  }}

  /* 2. Hero Editorial Cover Illustration */
  .cover-frame {{
    width: 544px;
    height: 236px;
    border: 1.5px solid #111;
    overflow: hidden;
    position: relative;
    margin-bottom: 12px;
    background: #f5f5f5;
  }}
  .cover-img {{
    width: 544px;
    height: 236px;
    object-fit: cover;
    display: block;
  }}

  /* 3. Big Editorial Date + Live Weather Anchor Strip */
  .date-weather {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 2px solid #111;
    padding-bottom: 11px;
    margin-bottom: 14px;
  }}
  .date-block {{
    display: flex;
    align-items: baseline;
    gap: 11px;
  }}
  .big-day {{
    font-family: Georgia, "Liberation Serif", "Noto Serif", "Times New Roman", serif;
    font-size: 56px;
    font-weight: 700;
    line-height: 0.88;
    letter-spacing: -1.5px;
    color: #0d0d0d;
  }}
  .date-meta {{
    display: flex;
    flex-direction: column;
    gap: 3px;
  }}
  .date-wk {{
    font-size: 16px;
    font-weight: 700;
    color: #111;
  }}
  .date-ym {{
    font-family: Georgia, serif;
    font-size: 12px;
    letter-spacing: 1.2px;
    color: #555;
  }}

  .weather-block {{
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    gap: 4px;
    max-width: 325px;
  }}
  .weather-top {{
    display: flex;
    align-items: center;
    gap: 8px;
  }}
  .temp-num {{
    font-family: Georgia, "Liberation Serif", "Noto Serif", "Times New Roman", serif;
    font-size: 36px;
    font-weight: 700;
    line-height: 1;
    color: #0d0d0d;
  }}
  .weather-city-wrap {{
    display: flex;
    flex-direction: column;
    align-items: flex-start;
  }}
  .weather-city {{
    font-size: 16px;
    font-weight: 700;
    color: #111;
  }}
  .weather-range {{
    font-family: "Noto Sans CJK SC", "Microsoft YaHei", sans-serif;
    font-size: 11.5px;
    color: #555;
  }}
  .weather-tip {{
    font-size: 13px;
    color: #333;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    max-width: 320px;
  }}

  /* 4. Curated Top 3 Stories — Airy Magazine Rhythm */
  .stories {{
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 2px 0 10px 0;
  }}
  .story {{
    display: flex;
    gap: 14px;
    align-items: flex-start;
    padding-bottom: 10px;
    border-bottom: 1px solid #d4d4d4;
  }}
  .story:last-child {{
    border-bottom: none;
    padding-bottom: 0;
  }}
  .story-num {{
    font-family: Georgia, "Liberation Serif", "Noto Serif", "Times New Roman", serif;
    font-size: 24px;
    font-weight: 700;
    line-height: 1.05;
    color: #222;
    min-width: 32px;
    padding-top: 2px;
  }}
  .story-body {{
    flex: 1;
    min-width: 0;
  }}
  .story-head-row {{
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 5px;
  }}
  .story-tag {{
    font-family: "Noto Sans CJK SC", "Microsoft YaHei", sans-serif;
    font-size: 11px;
    font-weight: 700;
    padding: 2px 6px;
    border: 1.2px solid #111;
    color: #111;
    white-space: nowrap;
    flex-shrink: 0;
  }}
  .story-title {{
    font-size: 19px;
    font-weight: 900;
    line-height: 1.25;
    color: #0d0d0d;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .story-summary {{
    font-size: 14.5px;
    line-height: 1.5;
    color: #3f3f3f;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }}

  /* 5. Minimalist Poetic Footer Quote (No clunky black box!) */
  .quote-footer {{
    border-top: 2px solid #111;
    padding-top: 10px;
    margin-top: 4px;
    text-align: center;
  }}
  .quote-text {{
    font-size: 16px;
    font-weight: 700;
    letter-spacing: 0.6px;
    line-height: 1.45;
    color: #141414;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
    margin-bottom: 6px;
  }}
  .colophon {{
    font-family: "Noto Sans CJK SC", "Microsoft YaHei", sans-serif;
    font-size: 10.5px;
    letter-spacing: 1.6px;
    color: #666;
    text-transform: uppercase;
  }}
</style>
</head>
<body>
  <main class="page">
    <header class="masthead">
      <div class="mast-side">NO.{now.strftime('%m%d')} · {edition}</div>
      <div class="mast-title">今日画报</div>
      <div class="mast-side right">{now.year} · {month_en}</div>
    </header>

    <section class="cover-frame">
      {cover_html}
    </section>

    <section class="date-weather">
      <div class="date-block">
        <div class="big-day">{day_num}</div>
        <div class="date-meta">
          <div class="date-wk">{weekday}</div>
          <div class="date-ym">{month_zh} · {now.year}</div>
        </div>
      </div>
      <div class="weather-block">
        <div class="weather-top">
          {weather_icon_svg}
          <div class="temp-num">{weather.temp_c:.0f}°</div>
          <div class="weather-city-wrap">
            <div class="weather-city">{esc(weather.city)} · {esc(weather.condition)}</div>
            <div class="weather-range">{weather.min_c:.0f}°~{weather.max_c:.0f}°C · 湿度 {weather.humidity}%</div>
          </div>
        </div>
        <div class="weather-tip">{esc(data['weather_tip'])}</div>
      </div>
    </section>

    <section class="stories">
      {stories_html}
    </section>

    <footer class="quote-footer">
      <div class="quote-text">“{esc(data['quote'].strip('“”" '))}”</div>
      <div class="colophon">THE DAILY INK · {"AI EDITION" if data["ai_powered"] else "LIVE EDITION"} · UPDATED {now.strftime('%H:%M')}</div>
    </footer>
  </main>
</body>
</html>
"""


def _pillow_fallback_dashboard(now: datetime, weather: WeatherInfo, data: dict) -> Image.Image:
    """Clean fallback only when no headless Chrome/Edge is available."""
    img, draw = new_canvas(bg=255)
    draw.rectangle([20, 42, KINDLE_WIDTH - 20, 780], outline=20, width=2)
    draw.text((36, 56), "今日画报 · THE DAILY INK", font=load_font(26, bold=True), fill=10)
    draw.text((36, 104), f"{now.strftime('%m.%d')} {WEEKDAYS_ZH[now.weekday()]} · {weather.city} {weather.condition} {weather.temp_c:.0f}°C", font=load_font(20), fill=40)
    y = 160
    for idx, st in enumerate(data["stories"][:3], start=1):
        draw.text((36, y), f"0{idx} [{st['tag']}] {st['headline']}", font=load_font(20, bold=True), fill=10)
        y = draw_wrapped_text(draw, st["summary"], (36, y + 32), font=load_font(16), max_width=528, fill=60, max_lines=2) + 22
    draw_wrapped_text(draw, f"“{data['quote']}”", (36, 680), font=load_font(18, bold=True), max_width=528, fill=20, align="center", max_lines=2)
    return img


def render_dashboard(now: datetime, weather: WeatherInfo, ai: AIClient) -> Image.Image:
    raw_news = fetch_trending_news(max_items=16)
    data = _curate_magazine_content(ai, now, weather, raw_news)
    is_night = now.hour >= 19 or now.hour < 6
    cover_html = _build_cover_visual_html(ai, data.get("cover_prompt", ""), weather.condition, is_night)
    html_doc = _build_magazine_html(now, weather, data, cover_html)

    rendered = render_html_to_kindle_image(html_doc)
    if rendered is not None:
        return rendered
    return _pillow_fallback_dashboard(now, weather, data)
