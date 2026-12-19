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


def _load_ttc_sc(path: str, size: int) -> ImageFont.FreeTypeFont:
    # Noto CJK .ttc bundles JP(0), KR(1), SC(2), TC(3), HK(4) — pick SC(2) so Chinese glyphs never look Japanese!
    if "Noto" in path and path.endswith(".ttc"):
        try:
            return ImageFont.truetype(path, size=size, index=2)
        except Exception:
            pass
    return ImageFont.truetype(path, size=size)


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    custom_font = os.getenv("CUSTOM_FONT_PATH", "").strip()
    if custom_font and Path(custom_font).exists():
        try:
            return _load_ttc_sc(custom_font, size=size)
        except Exception:
            pass

    candidates = _FONT_CANDIDATES_BOLD if bold else _FONT_CANDIDATES_REGULAR
    for path in candidates:
        if Path(path).exists():
            try:
                return _load_ttc_sc(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def new_canvas(bg: int = 255) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    """Create a fresh 600x800 8-bit grayscale canvas."""
    img = Image.new("L", (KINDLE_WIDTH, KINDLE_HEIGHT), color=bg)
    draw = ImageDraw.Draw(img)
    return img, draw


import re

_NO_LINE_START = set("，。！？；：、）》」』”’,.!?;:)]}")
_TOKEN_RE = re.compile(r"[A-Za-z0-9_.\-+%°:/]+|\s+|.")


def wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: int,
) -> list[str]:
    """Mixed Chinese/English wrapper: keeps ASCII words intact and avoids line-start punctuation."""
    lines: list[str] = []
    for paragraph in text.splitlines():
        if not paragraph.strip():
            lines.append("")
            continue
        tokens = _TOKEN_RE.findall(paragraph)
        current = ""
        for tok in tokens:
            if not current and tok.isspace():
                continue
            test = current + tok
            bbox = draw.textbbox((0, 0), test, font=font)
            if bbox[2] - bbox[0] <= max_width or (tok in _NO_LINE_START and current):
                current = test
            else:
                if current:
                    lines.append(current.rstrip())
                if tok.isspace():
                    current = ""
                else:
                    # If a single long ASCII token exceeds max_width on its own, split char-by-char
                    tb = draw.textbbox((0, 0), tok, font=font)
                    if tb[2] - tb[0] > max_width:
                        sub = ""
                        for ch in tok:
                            if draw.textbbox((0, 0), sub + ch, font=font)[2] <= max_width or not sub:
                                sub += ch
                            else:
                                lines.append(sub)
                                sub = ch
                        current = sub
                    else:
                        current = tok
        if current.strip():
            lines.append(current.rstrip())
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
    """Draw wrapped text using consistent font metrics and return the bottom Y coordinate."""
    lines = wrap_text(draw, text, font, max_width)
    if max_lines is not None and len(lines) > max_lines:
        lines = lines[:max_lines]
        if lines[-1]:
            lines[-1] = lines[-1].rstrip("，。、；： ")[:-1] + "…"

    # Use a fixed reference glyph height so Linux NotoCJK and Windows fonts never drift vertically
    ref_bbox = draw.textbbox((0, 0), "国Ag", font=font)
    fixed_line_h = max(12, ref_bbox[3] - ref_bbox[1])

    x, y = xy
    for line in lines:
        bbox = draw.textbbox((0, 0), line or "国", font=font)
        line_w = bbox[2] - bbox[0]
        if align == "center":
            draw_x = x + (max_width - line_w) // 2
        elif align == "right":
            draw_x = x + (max_width - line_w)
        else:
            draw_x = x
        draw.text((draw_x, y), line, font=font, fill=fill)
        y += fixed_line_h + line_spacing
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
