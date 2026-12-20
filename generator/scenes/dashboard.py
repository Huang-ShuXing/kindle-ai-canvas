"""Scene 1 (Style C Pro — Modern High-Contrast Bento Card Edition):
- Dedicated 40px white top safe-zone for Kindle's native status bar (clock + battery)
- Top Bento Row: Crisp White Date Card (12.19) + Inverted Jet-Black Weather Card (10° + SVG icon + tip)
- Center Full-Density News Card: 5 curated hot stories (Story #1 highlighted in soft-gray feature band,
  Stories #2-#5 tightly and evenly balanced with bold 19px titles + 2-line 14.5px summaries — zero wasted gap!)
- Bottom Editorial Quote Card with oversized serif quote mark
"""

from datetime import datetime
import html as html_lib
from PIL import Image

from generator.ai_client import AIClient
from generator.eink_render import (
    KINDLE_WIDTH,
    draw_wrapped_text,
    load_font,
    new_canvas,
)
from generator.html_render import render_html_to_kindle_image
from generator.news_curation import display_units, get_curated_daily_brief
from generator.weather import WeatherInfo

WEEKDAYS_ZH = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]


def _edition_label(hour: int) -> str:
    if hour < 11:
        return "早刊"
    if hour < 18:
        return "午刊"
    return "夜刊"


def _curate_bento_content(
    ai: AIClient,
    now: datetime,
    weather: WeatherInfo,
    raw_news: list[dict],
) -> dict:
    news_lines = (
        "\n".join(f"- [{n['source']}] {n['title']}" for n in raw_news)
        if raw_news
        else "（暂未抓取到外部新闻，请基于今日日期生成 5 条科技与商业热点观察）"
    )

    payload = ai.generate_json(
        system_prompt="你是顶级中文科技与商业早报主编，擅长提炼信息密度高、可读性强、字数饱满的每日资讯卡片。",
        user_prompt=(
            f"当前时间：{now.strftime('%Y年%m月%d日')} {WEEKDAYS_ZH[now.weekday()]} {now.strftime('%H:%M')}。\n"
            f"城市：{weather.city}，天气：{weather.condition}，当前 {weather.temp_c:.0f}°C"
            f"（{weather.min_c:.0f}°C ~ {weather.max_c:.0f}°C），湿度 {weather.humidity}%。\n\n"
            f"以下是刚刚抓取的实时热点原始标题：\n{news_lines}\n\n"
            "请精选最值得关注的 5 条重磅热点（第 1 条为今日最重要头条；英文请地道翻译成中文，去重），严格返回 JSON：\n"
            '1. "weather_tip": 结合天气的贴心穿衣/出行建议（严格 12-20 字，一行说完）\n'
            '2. "quote": 报尾有力量的一句话金句或洞察（严格 18-34 字）\n'
            '3. "stories": 长度为 5 的数组，每项包含：\n'
            '   - "tag": 2字分类标签（如 AI / 科技 / 行业 / 安全 / 国际 / 数码 / 商业）\n'
            '   - "headline": 醒目精炼中文标题（严格 12-19 字，单行完整显示）\n'
            '   - "summary": 信息量充实的要点解读（严格 28-44 字，刚好铺满 2 行，不要太短！）'
        ),
    )

    if payload and isinstance(payload.get("stories"), list) and len(payload["stories"]) >= 3:
        stories = [
            {
                "tag": str(item.get("tag", "热点")).strip()[:4],
                "headline": str(item.get("headline", "")).strip(),
                "summary": str(item.get("summary", "")).strip(),
            }
            for item in payload["stories"][:5]
        ]
        return {
            "weather_tip": str(payload.get("weather_tip", "")).strip()
            or f"{weather.condition}微凉，适时添衣",
            "quote": str(payload.get("quote", "")).strip()
            or "在信息喧嚣的时代，把注意力留给真正值得的事。",
            "stories": stories,
            "ai_powered": True,
        }

    fallback_stories = [
        {
            "tag": n["source"][:4],
            "headline": n["title"][:20],
            "summary": f"来源：{n['source']} · 实时抓取的今日关注焦点，稍后将由 AI 主编自动生成深度要点提炼。",
        }
        for n in raw_news[:5]
    ]
    if not fallback_stories:
        fallback_stories = [
            {"tag": "科技", "headline": "云端 Bento 智能早报系统已上线", "summary": "每小时自动抓取实时气象与全球精选热点，以高对比度黑白模块卡片呈现在墨水屏上。"},
            {"tag": "气象", "headline": f"{weather.city}今日{weather.condition}，当前 {weather.temp_c:.0f}°C", "summary": f"全天气温区间 {weather.min_c:.0f}°C 至 {weather.max_c:.0f}°C，相对湿度 {weather.humidity}%，请适时增减衣物。"},
        ]

    return {
        "weather_tip": f"{weather.condition} · 温差 {weather.min_c:.0f}°~{weather.max_c:.0f}°C，注意添衣",
        "quote": "在信息喧嚣的时代，把注意力留给真正值得的事。",
        "stories": fallback_stories,
        "ai_powered": False,
    }


def _svg_weather_icon_dark(condition: str) -> str:
    """Minimalist crisp black stroke SVG icon for the light-gray E-Ink weather card."""
    if "雷" in condition:
        return (
            '<svg width="28" height="28" viewBox="0 0 36 36" fill="none" stroke="#111" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M9 22h17a5 5 0 0 0 1-9.9A7 7 0 0 0 13.5 10 5.5 5.5 0 0 0 9 22z"/>'
            '<polyline points="19 22 15 28 19 28 16 34"/>'
            "</svg>"
        )
    if "雨" in condition:
        return (
            '<svg width="28" height="28" viewBox="0 0 36 36" fill="none" stroke="#111" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M9 21h17a5 5 0 0 0 1-9.9A7 7 0 0 0 13.5 9 5.5 5.5 0 0 0 9 21z"/>'
            '<line x1="13" y1="25" x2="11" y2="31"/><line x1="19" y1="25" x2="17" y2="31"/><line x1="25" y1="25" x2="23" y2="31"/>'
            "</svg>"
        )
    if "雪" in condition:
        return (
            '<svg width="28" height="28" viewBox="0 0 36 36" fill="none" stroke="#111" stroke-width="2.2" stroke-linecap="round">'
            '<path d="M9 21h17a5 5 0 0 0 1-9.9A7 7 0 0 0 13.5 9 5.5 5.5 0 0 0 9 21z"/>'
            '<circle cx="13" cy="27" r="1.6" fill="#111"/><circle cx="19" cy="30" r="1.6" fill="#111"/><circle cx="25" cy="27" r="1.6" fill="#111"/>'
            "</svg>"
        )
    if "云" in condition or "阴" in condition:
        return (
            '<svg width="28" height="28" viewBox="0 0 36 36" fill="none" stroke="#111" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
            '<circle cx="23" cy="12" r="4.5"/><path d="M23 4v2M31 12h-2M28.6 6.4l-1.4 1.4"/>'
            '<path d="M8 25h17a5 5 0 0 0 .8-9.9A6.5 6.5 0 0 0 13 13.5 5 5 0 0 0 8 25z" fill="#ebebeb"/>'
            "</svg>"
        )
    return (
        '<svg width="28" height="28" viewBox="0 0 36 36" fill="none" stroke="#111" stroke-width="2.2" stroke-linecap="round">'
        '<circle cx="18" cy="18" r="6"/>'
        '<path d="M18 5v3M18 28v3M5 18h3M28 18h3M8.8 8.8l2.1 2.1M25.1 25.1l2.1 2.1M27.2 8.8l-2.1 2.1M10.9 25.1l-2.1 2.1"/>'
        "</svg>"
    )


def _build_bento_html(now: datetime, weather: WeatherInfo, data: dict) -> str:
    esc = html_lib.escape
    edition = _edition_label(now.hour)
    weekday = WEEKDAYS_ZH[now.weekday()]
    w_icon = _svg_weather_icon_dark(weather.condition)

    stories = data["stories"][:5]
    rows_html_parts = []
    for idx, st in enumerate(stories):
        hl = st["headline"]
        if idx == 0:
            compact_cls = " r-h-sm" if display_units(hl) > 16.0 else ""
            rows_html_parts.append(
                f"""
                <div class="lead-row">
                  <div class="r-top">
                    <span class="pill lead-pill">头条 · {esc(st['tag'])}</span>
                    <div class="r-h lead-h{compact_cls}">{esc(hl)}</div>
                  </div>
                  <div class="r-p lead-p">{esc(st['summary'])}</div>
                </div>
                """
            )
        else:
            compact_cls = " r-h-sm" if display_units(hl) > 17.5 else ""
            rows_html_parts.append(
                f"""
                <div class="row">
                  <div class="r-top">
                    <span class="pill">{esc(st['tag'])}</span>
                    <div class="r-h{compact_cls}">{esc(hl)}</div>
                  </div>
                  <div class="r-p">{esc(st['summary'])}</div>
                </div>
                """
            )
    rows_html = "\n".join(rows_html_parts)
    wtip_cls = " w-tip-sm" if display_units(data["weather_tip"]) > 17.0 else ""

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
    color: #000000;
    font-family: "Noto Sans CJK SC", "Source Han Sans SC", "PingFang SC", "Microsoft YaHei", sans-serif;
    -webkit-font-smoothing: antialiased;
  }}

  .page {{
    width: 600px;
    height: 800px;
    /* Dedicated 40px clean top safe-zone for Kindle native clock + battery bar */
    padding: 40px 18px 16px 18px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }}

  /* 1. Top Bento Row (height: 136px) */
  .grid-top {{
    display: grid;
    grid-template-columns: 1.02fr 1.28fr;
    gap: 10px;
    height: 136px;
    flex-shrink: 0;
  }}
  .card {{
    background: #ffffff;
    border: 2px solid #000000;
    border-radius: 12px;
    padding: 12px 15px;
  }}
  .card-dark {{
    background: #f5f5f5;
    color: #000000;
    border: 2px solid #000000;
    border-top: 6px solid #000000;
    border-radius: 12px;
    padding: 10px 15px 12px 15px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}

  .date-card {{
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}
  .d-top {{
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1.4px;
    color: #555;
  }}
  .d-big {{
    font-family: "Liberation Serif", "Noto Serif", Georgia, serif;
    font-variant-numeric: lining-nums;
    font-size: 62px;
    font-weight: 700;
    line-height: 0.86;
    letter-spacing: -1.5px;
    color: #0b0b0b;
  }}
  .d-bot {{
    font-size: 14.5px;
    font-weight: 700;
    display: flex;
    justify-content: space-between;
    color: #111;
  }}

  .w-top {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 6px;
  }}
  .w-temp-group {{
    display: flex;
    align-items: center;
    gap: 7px;
  }}
  .w-temp {{
    font-family: "Liberation Serif", "Noto Serif", Georgia, serif;
    font-variant-numeric: lining-nums;
    font-size: 52px;
    font-weight: 700;
    line-height: 0.88;
  }}
  .w-right {{
    text-align: right;
  }}
  .w-city {{
    font-size: 17px;
    font-weight: 700;
    line-height: 1.2;
  }}
  .w-sub {{
    font-size: 13px;
    color: #222222;
    font-weight: 700;
    margin-top: 4px;
  }}
  .w-tip {{
    font-size: 13.5px;
    font-weight: 700;
    color: #000000;
    border-top: 1px solid #999999;
    padding-top: 7px;
    white-space: nowrap;
  }}
  .w-tip-sm {{
    font-size: 12.2px;
  }}

  /* 2. Center Full-Density 5-Story News Card (fills cleanly with ZERO dead space!) */
  .news-card {{
    flex: 1;
    display: flex;
    flex-direction: column;
    padding: 11px 15px 10px 15px;
    min-height: 0;
  }}
  .sec-head {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-bottom: 7px;
    margin-bottom: 8px;
    border-bottom: 2px solid #111;
    flex-shrink: 0;
  }}
  .sec-title {{
    font-size: 14px;
    font-weight: 900;
    letter-spacing: 1.5px;
  }}
  .sec-upd {{
    font-size: 11.5px;
    color: #555;
    font-weight: 700;
    letter-spacing: 0.8px;
  }}

  .rows-wrap {{
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}

  /* Featured #1 Story Band */
  .lead-row {{
    background: #f7f7f7;
    border-left: 5px solid #000;
    border-radius: 0 7px 7px 0;
    padding: 8px 11px;
    margin-bottom: 4px;
  }}
  .lead-pill {{
    background: #000 !important;
    color: #fff !important;
  }}
  .lead-h {{
    font-size: 19.5px !important;
  }}
  .lead-p {{
    color: #1c1c1c !important;
  }}

  /* Secondary Stories #2-#5 */
  .row {{
    padding: 6px 2px 7px 2px;
    border-bottom: 1px solid #d4d4d4;
  }}
  .row:last-child {{
    border-bottom: none;
    padding-bottom: 1px;
  }}
  .r-top {{
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 4px;
  }}
  .pill {{
    font-size: 11.5px;
    font-weight: 700;
    background: #111;
    color: #fff;
    border-radius: 4px;
    padding: 2px 7px;
    flex-shrink: 0;
  }}
  .r-h {{
    font-size: 18.5px;
    font-weight: 900;
    line-height: 1.25;
    color: #0b0b0b;
    white-space: nowrap;
  }}
  .r-h-sm {{
    font-size: 16.5px !important;
  }}
  .r-p {{
    font-size: 14px;
    font-weight: 400;
    color: #242424;
    line-height: 1.44;
  }}

  /* 3. Bottom Editorial Quote Card (height: ~68px) */
  .q-card {{
    background: #ffffff;
    border: 2px solid #111111;
    border-radius: 12px;
    padding: 10px 15px;
    display: flex;
    align-items: center;
    gap: 11px;
    flex-shrink: 0;
  }}
  .q-mark {{
    font-family: Georgia, "Liberation Serif", serif;
    font-size: 46px;
    line-height: 0.55;
    font-weight: 700;
    padding-top: 15px;
    color: #111;
  }}
  .q-txt {{
    font-size: 15px;
    font-weight: 700;
    line-height: 1.42;
    color: #111;
  }}
</style>
</head>
<body>
  <main class="page">
    <section class="grid-top">
      <div class="card date-card">
        <div class="d-top">DAILY BRIEF · {now.year}</div>
        <div class="d-big">{now.strftime('%m.%d')}</div>
        <div class="d-bot"><span>{weekday}</span><span>{edition} {now.strftime('%H:%M')}</span></div>
      </div>
      <div class="card-dark">
        <div class="w-top">
          <div class="w-temp-group">
            <div class="w-temp">{weather.temp_c:.0f}°</div>
            {w_icon}
          </div>
          <div class="w-right">
            <div class="w-city">{esc(weather.city)} · {esc(weather.condition)}</div>
            <div class="w-sub">{weather.min_c:.0f}°~{weather.max_c:.0f}°C · 湿度{weather.humidity}%</div>
          </div>
        </div>
        <div class="w-tip{wtip_cls}">{esc(data['weather_tip'])}</div>
      </div>
    </section>

    <section class="card news-card">
      <div class="sec-head">
        <span class="sec-title">● 今日精选热点</span>
        <span class="sec-upd">{"AI CURATED · 1 / 5" if data["ai_powered"] else "LIVE FEED · 1 / 5"}</span>
      </div>
      <div class="rows-wrap">
        {rows_html}
      </div>
    </section>

    <footer class="q-card">
      <div class="q-mark">“</div>
      <div class="q-txt">{esc(data['quote'].strip('“”" '))}</div>
    </footer>
  </main>
</body>
</html>
"""


def _pillow_fallback_dashboard(now: datetime, weather: WeatherInfo, data: dict) -> Image.Image:
    """Fallback only if no headless Chrome/Edge is available."""
    img, draw = new_canvas(bg=255)
    draw.rectangle([20, 42, KINDLE_WIDTH - 20, 780], outline=20, width=2)
    draw.text((36, 56), f"DAILY BRIEF · {now.strftime('%m.%d')} {WEEKDAYS_ZH[now.weekday()]}", font=load_font(24, bold=True), fill=10)
    draw.text((36, 94), f"{weather.city} · {weather.condition} {weather.temp_c:.0f}°C ({weather.min_c:.0f}°~{weather.max_c:.0f}°C)", font=load_font(18), fill=40)
    y = 140
    for st in data["stories"][:5]:
        draw.text((36, y), f"[{st['tag']}] {st['headline']}", font=load_font(18, bold=True), fill=10)
        y = draw_wrapped_text(draw, st["summary"], (36, y + 28), font=load_font(14), max_width=528, fill=60, max_lines=2) + 14
    draw_wrapped_text(draw, f"“{data['quote']}”", (36, 700), font=load_font(16, bold=True), max_width=528, fill=20, max_lines=2)
    return img


def render_dashboard(now: datetime, weather: WeatherInfo, ai: AIClient) -> Image.Image:
    brief = get_curated_daily_brief(ai, now, weather)
    data = {
        "weather_tip": brief["weather_tip"],
        "quote": brief["quote"],
        "stories": brief["page1_stories"],
        "ai_powered": brief["ai_powered"],
    }
    html_doc = _build_bento_html(now, weather, data)
    rendered = render_html_to_kindle_image(html_doc)
    if rendered is not None:
        return rendered
    return _pillow_fallback_dashboard(now, weather, data)
