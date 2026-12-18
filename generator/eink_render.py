"""Kindle 8 (KT3, 600x800, 16-level grayscale) E-Ink rendering helpers."""

import os
from io import BytesIO
from pathlib import Path
from typing import Optional
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps


KINDLE_WIDTH = 600
KINDLE_HEIGHT = 800

_FONT_CANDIDATES_REGULAR = [
    # Linux (GitHub Actions Ubuntu with fonts-noto-cjk / fonts-wqy-zenhei)
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    # Windows
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "C:/Windows/Fonts/simsun.ttc",
    "C:/Windows/Fonts/Deng.ttf",
    # macOS
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
]

_FONT_CANDIDATES_BOLD = [
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "C:/Windows/Fonts/Dengb.ttf",
    "/System/Library/Fonts/PingFang.ttc",
]


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    custom_font = os.getenv("CUSTOM_FONT_PATH", "").strip()
    if custom_font and Path(custom_font).exists():
        try:
            return ImageFont.truetype(custom_font, size=size)
        except Exception:
            pass

    candidates = _FONT_CANDIDATES_BOLD if bold else _FONT_CANDIDATES_REGULAR
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def new_canvas(bg: int = 255) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    """Create a fresh 600x800 8-bit grayscale canvas."""
    img = Image.new("L", (KINDLE_WIDTH, KINDLE_HEIGHT), color=bg)
    draw = ImageDraw.Draw(img)
    return img, draw


_NO_LINE_START = set("，。！？；：、）》」』”’,.!?;:)]}")


def wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: int,
) -> list[str]:
    """Character-aware line wrapper with Chinese punctuation line-start avoidance."""
    lines: list[str] = []
    for paragraph in text.splitlines():
        if not paragraph.strip():
            lines.append("")
            continue
        current = ""
        for ch in paragraph:
            test = current + ch
            bbox = draw.textbbox((0, 0), test, font=font)
            if bbox[2] - bbox[0] <= max_width or (ch in _NO_LINE_START and current):
                current = test
            else:
                if current:
                    lines.append(current)
                current = ch
        if current:
            lines.append(current)
    return lines


def draw_wrapped_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    xy: tuple[int, int],
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: int,
    fill: int = 20,
    line_spacing: int = 10,
    align: str = "left",
    max_lines: Optional[int] = None,
) -> int:
    """Draw wrapped text and return the bottom Y coordinate."""
    lines = wrap_text(draw, text, font, max_width)
    if max_lines is not None and len(lines) > max_lines:
        lines = lines[:max_lines]
        if lines[-1]:
            lines[-1] = lines[-1][:-1] + "…"

    x, y = xy
    for line in lines:
        bbox = draw.textbbox((0, 0), line or "字", font=font)
        line_w = bbox[2] - bbox[0]
        line_h = bbox[3] - bbox[1]
        if align == "center":
            draw_x = x + (max_width - line_w) // 2
        elif align == "right":
            draw_x = x + (max_width - line_w)
        else:
            draw_x = x
        draw.text((draw_x, y), line, font=font, fill=fill)
        y += line_h + line_spacing
    return y


def prepare_eink_artwork(
    raw_image_bytes: bytes,
    target_size: tuple[int, int],
    contrast: float = 1.25,
    dither_16_levels: bool = True,
) -> Image.Image:
    """Convert any color image into a crisp, high-contrast E-Ink grayscale image."""
    src = Image.open(BytesIO(raw_image_bytes)).convert("RGB")
    fitted = ImageOps.fit(src, target_size, method=Image.Resampling.LANCZOS)
    gray = ImageOps.grayscale(fitted)
    gray = ImageOps.autocontrast(gray, cutoff=1)
    gray = ImageEnhance.Contrast(gray).enhance(contrast)
    gray = ImageEnhance.Sharpness(gray).enhance(1.3)

    if dither_16_levels:
        # Quantize to 16 grayscale levels with Floyd-Steinberg dithering, then convert back to 8-bit 'L'
        palette_img = Image.new("P", (1, 1))
        palette: list[int] = []
        for i in range(16):
            v = int(round(i * 255 / 15))
            palette.extend([v, v, v])
        palette.extend([0] * (768 - len(palette)))
        palette_img.putpalette(palette)
        dithered = gray.convert("RGB").quantize(palette=palette_img, dither=Image.Dither.FLOYDSTEINBERG)
        gray = dithered.convert("L")

    return gray


def save_kindle_png(img: Image.Image, output_path: str | Path) -> Path:
    """Save strictly as 600x800, 8-bit grayscale, non-interlaced PNG for Kindle eips -g."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    if img.size != (KINDLE_WIDTH, KINDLE_HEIGHT):
        img = ImageOps.fit(img, (KINDLE_WIDTH, KINDLE_HEIGHT), method=Image.Resampling.LANCZOS)
    gray = img.convert("L")
    gray.save(out, format="PNG", optimize=True)
    return out
