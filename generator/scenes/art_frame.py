"""Scene 2: AI Real-Time Art Frame (Live Weather/Time -> AI Artwork + Short Poem)."""

import math
import os
import random
from datetime import datetime
from PIL import Image, ImageDraw

from generator.ai_client import AIClient
from generator.eink_render import (
    KINDLE_WIDTH,
    draw_wrapped_text,
    load_font,
    new_canvas,
    prepare_eink_artwork,
)
from generator.weather import WeatherInfo


def _compose_art_brief(ai: AIClient, now: datetime, weather: WeatherInfo) -> dict:
    style = (os.getenv("ART_STYLE") or "").strip() or (
        "中国传统黑白水墨画与木刻版画结合，留白优雅，高对比度，适合墨水屏展示"
    )
    payload = ai.generate_json(
        system_prompt="你是专为黑白墨水屏画框创作的 AI 艺术总监。",
        user_prompt=(
            f"当前时刻：{now.strftime('%Y年%m月%d日 %H:%M')}，地点：{weather.city}，"
            f"天气：{weather.condition}，温度：{weather.temp_c:.0f}°C。\n"
            f"艺术风格偏好：{style}\n"
            "请返回 JSON，包含：\n"
            '1. "title": 作品中文标题（4-8字，富有诗意）\n'
            '2. "poem": 与画面呼应的极简中文短诗/题跋（16-32字，可分两句）\n'
            '3. "image_prompt": 英文绘画提示词（60-100词，务必强调 monochrome black and white ink wash and woodblock engraving, high contrast, clean white negative space, minimalist composition, no text, no watermark）'
        ),
    )
    if payload and all(k in payload for k in ("title", "poem", "image_prompt")):
        return payload

    return {
        "title": f"{weather.city} · {weather.condition}时分",
        "poem": f"风过{weather.city}烟波静，一盏墨色寄浮生。",
        "image_prompt": (
            f"Minimalist monochrome black and white Chinese ink wash painting and woodcut engraving "
            f"depicting a peaceful {weather.condition} landscape with misty mountains, pine tree silhouette, "
            f"and subtle sunlight, high contrast, generous white negative space, gallery print aesthetic, "
            f"no text, no letters, no watermark"
        ),
    }


def _procedural_ink_landscape(size: tuple[int, int], seed: int, is_night: bool) -> Image.Image:
    """Elegant built-in ink-wash mountain artwork when AI_IMAGE_MODEL is not configured yet."""
    w, h = size
    rng = random.Random(seed)
    canvas = Image.new("L", (w, h), color=248 if not is_night else 235)
    draw = ImageDraw.Draw(canvas)

    # Subtle sky mist gradient
    for y in range(h // 2):
        shade = int((232 if not is_night else 185) + (y / (h // 2)) * 20)
        draw.line([(0, y), (w, y)], fill=min(252, shade))

    # Sun or Moon (blend crescent seamlessly with exact sky shade at cy)
    cx = int(w * rng.uniform(0.64, 0.78))
    cy = int(h * rng.uniform(0.18, 0.26))
    r = 34
    sky_at_cy = min(252, int((232 if not is_night else 185) + (cy / (h // 2)) * 20))
    if is_night:
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=252)
        draw.ellipse([cx - r + 15, cy - r - 6, cx + r + 15, cy + r - 6], fill=sky_at_cy)
    else:
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=175)

    # Layered ink mountain ridges
    layers = [
        (0.46, 75, 198, 0.011),
        (0.58, 90, 148, 0.014),
        (0.71, 80, 92, 0.018),
        (0.84, 55, 38, 0.022),
    ]
    for base_ratio, amp, shade, freq in layers:
        phase = rng.uniform(0, 6.28)
        phase2 = rng.uniform(0, 6.28)
        pts = [(0, h)]
        for x in range(0, w + 4, 4):
            ny = (
                h * base_ratio
                - math.sin(x * freq + phase) * amp * 0.65
                - math.cos(x * freq * 2.1 + phase2) * amp * 0.35
            )
            pts.append((x, int(ny)))
        pts.append((w, h))
        draw.polygon(pts, fill=shade)

    # Minimalist small boat silhouette on water
    bx, by = int(w * 0.28), int(h * 0.87)
    draw.polygon([(bx - 28, by), (bx + 28, by), (bx + 18, by + 9), (bx - 18, by + 9)], fill=15)
    draw.line([(bx - 6, by), (bx - 2, by - 14)], fill=15, width=2)

    return canvas


def render_art_frame(now: datetime, weather: WeatherInfo, ai: AIClient) -> Image.Image:
    img, draw = new_canvas(bg=255)
    brief = _compose_art_brief(ai, now, weather)

    # Gallery frame box (44px top safe-zone avoids Kindle native top status bar)
    frame_box = (30, 44, KINDLE_WIDTH - 30, 614)
    art_w = frame_box[2] - frame_box[0] - 8
    art_h = frame_box[3] - frame_box[1] - 8

    raw_bytes = None
    try:
        raw_bytes = ai.generate_image(brief["image_prompt"], size="768x1024")
    except Exception as exc:
        print(f"[Art Frame WARN] AI image generation failed, falling back to built-in ink art: {exc}")

    artwork = None
    art_source = "Built-in Ink Art"
    if raw_bytes:
        try:
            artwork = prepare_eink_artwork(raw_bytes, (art_w, art_h), contrast=1.28, dither_16_levels=True)
            art_source = "AI Generated Art"
        except Exception as exc:
            print(f"[Art Frame WARN] Invalid AI image payload, falling back to built-in ink art: {exc}")

    if artwork is None:
        seed = int(now.strftime("%Y%m%d%H"))
        artwork = _procedural_ink_landscape((art_w, art_h), seed=seed, is_night=(now.hour >= 19 or now.hour < 6))
        art_source = "Built-in Ink Art"

    # Double museum mat border
    draw.rectangle(frame_box, outline=20, width=3)
    img.paste(artwork, (frame_box[0] + 4, frame_box[1] + 4))

    # Exhibition placard below the artwork
    f_title = load_font(28, bold=True)
    f_poem = load_font(20)
    f_meta = load_font(15)

    draw.text((34, 628), brief["title"], font=f_title, fill=15)
    meta_right = f"{weather.city} · {weather.condition} {weather.temp_c:.0f}°C · {now.strftime('%m/%d %H:%M')}"
    meta_bbox = draw.textbbox((0, 0), meta_right, font=f_meta)
    draw.text((KINDLE_WIDTH - 34 - (meta_bbox[2] - meta_bbox[0]), 638), meta_right, font=f_meta, fill=95)

    draw.line([(34, 668), (KINDLE_WIDTH - 34, 668)], fill=150, width=1)

    draw_wrapped_text(
        draw,
        brief["poem"],
        (34, 682),
        font=f_poem,
        max_width=KINDLE_WIDTH - 68,
        fill=35,
        line_spacing=10,
        max_lines=3,
    )

    draw.text((34, 764), f"Kindle AI Canvas · {art_source}", font=load_font(13), fill=135)
    pg_text = "3 / 5"
    pg_bbox = draw.textbbox((0, 0), pg_text, font=load_font(13, bold=True))
    draw.text((KINDLE_WIDTH - 34 - (pg_bbox[2] - pg_bbox[0]), 764), pg_text, font=load_font(13, bold=True), fill=95)
    return img
