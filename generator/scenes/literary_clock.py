"""Scene 3: AI Literary Clock (Current Time + AI Micro-Poem / Story)."""

from datetime import datetime
from PIL import Image

from generator.ai_client import AIClient
from generator.eink_render import (
    KINDLE_WIDTH,
    draw_wrapped_text,
    load_font,
    new_canvas,
)
from generator.weather import WeatherInfo


def _compose_clock_text(ai: AIClient, now: datetime, weather: WeatherInfo) -> dict:
    time_str = now.strftime("%H:%M")
    payload = ai.generate_json(
        system_prompt="你是一位擅长用极简文字营造电影感与诗意的作家。",
        user_prompt=(
            f"现在是 {time_str}，{weather.city}，天气{weather.condition}（{weather.temp_c:.0f}°C）。\n"
            "请以当前这个具体时刻为灵感，创作一段“文学时钟”文字，返回 JSON：\n"
            '1. "passage": 40-75字的散文诗或微小说片段，自然融入此刻的时间氛围\n'
            '2. "tag": 4-8字的氛围标签（例如：深夜书房 / 骤雨初歇 / 晨光微熹）'
        ),
    )
    if payload and all(k in payload for k in ("passage", "tag")):
        return payload

    return {
        "passage": (
            f"指针轻轻停在 {time_str}。窗外的{weather.city}正值{weather.condition}，"
            "世界安静得像翻开了一页刚印好的书。此刻不必急着赶路，只需听一听时间的回声。"
        ),
        "tag": "静谧时刻",
    }


def render_literary_clock(now: datetime, weather: WeatherInfo, ai: AIClient) -> Image.Image:
    img, draw = new_canvas(bg=255)
    content = _compose_clock_text(ai, now, weather)

    # Minimalist Swiss poster frame (44px top safe-zone avoids Kindle native top status bar)
    draw.rectangle([28, 44, KINDLE_WIDTH - 28, 776], outline=25, width=2)

    f_tag = load_font(18, bold=True)
    f_clock = load_font(114, bold=True)
    f_date = load_font(22)
    f_passage = load_font(27)
    f_footer = load_font(15)

    # Top tag pill
    tag_text = f"  {content['tag']}  "
    tb = draw.textbbox((0, 0), tag_text, font=f_tag)
    tw = tb[2] - tb[0] + 16
    draw.rectangle([48, 66, 48 + tw, 102], fill=20)
    draw.text((56, 73), tag_text, font=f_tag, fill=255)

    # Giant time display
    time_str = now.strftime("%H:%M")
    cb = draw.textbbox((0, 0), time_str, font=f_clock)
    cw = cb[2] - cb[0]
    draw.text(((KINDLE_WIDTH - cw) // 2, 142), time_str, font=f_clock, fill=10)

    sub_str = f"{now.strftime('%Y.%m.%d')}  ·  {weather.city}  {weather.condition} {weather.temp_c:.0f}°C"
    sb = draw.textbbox((0, 0), sub_str, font=f_date)
    draw.text(((KINDLE_WIDTH - (sb[2] - sb[0])) // 2, 282), sub_str, font=f_date, fill=90)

    draw.line([(68, 336), (KINDLE_WIDTH - 68, 336)], fill=30, width=2)

    # Main poetic passage
    draw_wrapped_text(
        draw,
        content["passage"],
        (60, 382),
        font=f_passage,
        max_width=KINDLE_WIDTH - 120,
        fill=20,
        line_spacing=18,
        max_lines=7,
    )

    draw.line([(68, 718), (KINDLE_WIDTH - 68, 718)], fill=180, width=1)
    draw.text((68, 734), "LITERARY CLOCK · KINDLE AI CANVAS", font=f_footer, fill=120)
    return img
