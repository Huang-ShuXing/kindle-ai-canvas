"""Scene 3 / Deck Page 4: AI Literary Clock (Modern E-Ink Editorial Poster Edition)."""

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
from generator.news_curation import fit_complete_text
from generator.weather import WeatherInfo

WEEKDAYS_ZH = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]


def _compose_clock_text(ai: AIClient, now: datetime, weather: WeatherInfo) -> dict:
    time_str = now.strftime("%H:%M")
    payload = ai.generate_json(
        system_prompt="你是一位擅长用极简文字营造电影感与诗意的中文散文家。",
        user_prompt=(
            f"现在是 {now.strftime('%Y年%m月%d日')} {WEEKDAYS_ZH[now.weekday()]} {time_str}，"
            f"城市：{weather.city}，天气：{weather.condition}（{weather.temp_c:.0f}°C）。\n"
            "请以当前这个具体时刻为灵感，创作一段适合印在黑白墨水屏海报上的“文学时钟”，严格返回 JSON：\n"
            '1. "tag": 4-8字的氛围标签（例如：午后茶歇 / 骤雨初歇 / 晨光微熹 / 深夜书房）\n'
            '2. "passage": 55-95字的中文散文诗或微小说片段，意境优雅、有画面感，自然融入此刻时间与天气\n'
            '3. "epigraph": 12-24字的极短尾声或时间格言'
        ),
    )
    if payload and all(k in payload for k in ("passage", "tag")):
        return {
            "tag": fit_complete_text(str(payload.get("tag", "静谧时刻")), 9.0) or "静谧时刻",
            "passage": fit_complete_text(str(payload.get("passage", "")), 105.0, is_sentence=True),
            "epigraph": fit_complete_text(str(payload.get("epigraph", "")), 22.0, is_sentence=True)
            or "慢下来，才听得见时间落纸的声音。",
        }

    return {
        "tag": "静谧时刻",
        "passage": (
            f"指针轻轻停在 {time_str}。窗外的{weather.city}正值{weather.condition}，"
            "世界安静得像翻开了一页刚印好的书。此刻不必急着赶路，只需给自己留出一杯茶的空白，"
            "听一听风与时间的回声。"
        ),
        "epigraph": "慢下来，才听得见时间落纸的声音。",
    }


def _build_clock_html(now: datetime, weather: WeatherInfo, content: dict) -> str:
    esc = html_lib.escape
    weekday = WEEKDAYS_ZH[now.weekday()]
    time_str = now.strftime("%H:%M")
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
    font-family: "Noto Serif CJK SC", "Source Han Serif SC", "Songti SC", "Noto Sans CJK SC", serif;
    -webkit-font-smoothing: antialiased;
  }}

  .page {{
    width: 600px;
    height: 800px;
    padding: 42px 20px 18px 20px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }}

  .hero-card {{
    background: #ffffff;
    border: 2px solid #111;
    border-top: 7px solid #111;
    border-radius: 14px;
    padding: 18px 22px 20px 22px;
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    flex-shrink: 0;
  }}
  .hero-top {{
    width: 100%;
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-family: "Noto Sans CJK SC", "PingFang SC", "Microsoft YaHei", sans-serif;
    margin-bottom: 10px;
  }}
  .tag-pill {{
    background: #f5f5f5;
    border: 1.8px solid #000;
    border-radius: 6px;
    padding: 4px 12px;
    font-size: 13.5px;
    font-weight: 900;
    letter-spacing: 1.5px;
    color: #000;
  }}
  .page-badge {{
    font-size: 12.5px;
    font-weight: 800;
    color: #2c2c2c;
    letter-spacing: 1px;
  }}

  .clock-big {{
    font-family: "Liberation Serif", "Noto Serif", Georgia, serif;
    font-variant-numeric: lining-nums;
    font-size: 124px;
    font-weight: 700;
    line-height: 0.94;
    letter-spacing: -2px;
    color: #0b0b0b;
    margin: 6px 0 12px 0;
  }}
  .clock-sub {{
    font-family: "Noto Sans CJK SC", "PingFang SC", "Microsoft YaHei", sans-serif;
    font-size: 15.5px;
    font-weight: 800;
    color: #1a1a1a;
    letter-spacing: 1px;
    padding-top: 10px;
    border-top: 1px solid #b5b5b5;
    width: 100%;
  }}

  .passage-card {{
    flex: 1;
    background: #ffffff;
    border: 2px solid #111;
    border-radius: 14px;
    padding: 26px 28px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    position: relative;
  }}
  .quote-glyph {{
    font-family: Georgia, "Liberation Serif", serif;
    font-size: 64px;
    line-height: 0.6;
    color: #c8c8c8;
    margin-bottom: 14px;
  }}
  .passage-txt {{
    font-size: 25px;
    font-weight: 600;
    line-height: 1.68;
    color: #111111;
    letter-spacing: 0.5px;
    text-align: justify;
  }}

  .foot-card {{
    background: #f5f5f5;
    border: 2px solid #000;
    border-radius: 12px;
    padding: 12px 18px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    flex-shrink: 0;
    font-family: "Noto Sans CJK SC", "PingFang SC", "Microsoft YaHei", sans-serif;
  }}
  .epigraph {{
    font-size: 14.5px;
    font-weight: 800;
    color: #000;
    white-space: nowrap;
  }}
  .brand {{
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1.2px;
    color: #444;
    flex-shrink: 0;
  }}
</style>
</head>
<body>
  <main class="page">
    <section class="hero-card">
      <div class="hero-top">
        <span class="tag-pill">◆ {esc(content['tag'])}</span>
        <span class="page-badge">LITERARY CLOCK · 4 / 5</span>
      </div>
      <div class="clock-big">{time_str}</div>
      <div class="clock-sub">{now.strftime('%Y.%m.%d')} · {weekday} · {esc(weather.city)} {esc(weather.condition)} {weather.temp_c:.0f}°C</div>
    </section>

    <section class="passage-card">
      <div class="quote-glyph">“</div>
      <div class="passage-txt">{esc(content['passage'])}</div>
    </section>

    <footer class="foot-card">
      <div class="epigraph">{esc(content['epigraph'])}</div>
      <div class="brand">AI CANVAS</div>
    </footer>
  </main>
</body>
</html>
"""


def _pillow_fallback_clock(now: datetime, weather: WeatherInfo, content: dict) -> Image.Image:
    img, draw = new_canvas(bg=255)
    draw.rectangle([28, 44, KINDLE_WIDTH - 28, 776], outline=25, width=2)
    f_tag = load_font(18, bold=True)
    f_clock = load_font(114, bold=True)
    f_date = load_font(22)
    f_passage = load_font(26)
    f_footer = load_font(15)

    tag_text = f"  {content['tag']}  "
    tb = draw.textbbox((0, 0), tag_text, font=f_tag)
    tw = tb[2] - tb[0] + 16
    draw.rectangle([48, 66, 48 + tw, 102], fill=20)
    draw.text((56, 73), tag_text, font=f_tag, fill=255)

    time_str = now.strftime("%H:%M")
    cb = draw.textbbox((0, 0), time_str, font=f_clock)
    draw.text(((KINDLE_WIDTH - (cb[2] - cb[0])) // 2, 142), time_str, font=f_clock, fill=10)

    sub_str = f"{now.strftime('%Y.%m.%d')} · {weather.city} {weather.condition} {weather.temp_c:.0f}°C"
    sb = draw.textbbox((0, 0), sub_str, font=f_date)
    draw.text(((KINDLE_WIDTH - (sb[2] - sb[0])) // 2, 282), sub_str, font=f_date, fill=90)
    draw.line([(68, 336), (KINDLE_WIDTH - 68, 336)], fill=30, width=2)

    draw_wrapped_text(draw, content["passage"], (60, 382), font=f_passage, max_width=KINDLE_WIDTH - 120, fill=20, line_spacing=18, max_lines=7)
    draw.line([(68, 718), (KINDLE_WIDTH - 68, 718)], fill=180, width=1)
    draw.text((68, 734), "LITERARY CLOCK · 4 / 5", font=f_footer, fill=120)
    return img


def render_literary_clock(now: datetime, weather: WeatherInfo, ai: AIClient) -> Image.Image:
    content = _compose_clock_text(ai, now, weather)
    html_doc = _build_clock_html(now, weather, content)
    rendered = render_html_to_kindle_image(html_doc)
    if rendered is not None:
        return rendered
    return _pillow_fallback_clock(now, weather, content)
