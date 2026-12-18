"""Kindle 8 (600x800) E-Ink Photo Beautifier: 6 Artistic Filters + 5 Designer Poster Templates."""

import argparse
from datetime import datetime
from io import BytesIO
from pathlib import Path
import random
import sys
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from generator.eink_render import (
    KINDLE_HEIGHT,
    KINDLE_WIDTH,
    draw_wrapped_text,
    load_font,
    save_kindle_png,
)


def _quantize_16_dither(gray: Image.Image) -> Image.Image:
    palette_img = Image.new("P", (1, 1))
    palette: list[int] = []
    for i in range(16):
        v = int(round(i * 255 / 15))
        palette.extend([v, v, v])
    palette.extend([0] * (768 - len(palette)))
    palette_img.putpalette(palette)
    return gray.convert("RGB").quantize(palette=palette_img, dither=Image.Dither.FLOYDSTEINBERG).convert("L")


def _s_curve_lut(strength: float = 1.0) -> list[int]:
    """Classic film S-curve lookup table for dramatic Leica monochrome tones."""
    import math

    lut: list[int] = []
    for i in range(256):
        x = i / 255.0
        # Logistic S-curve blended with linear
        k = 6.0 * strength
        s = 1.0 / (1.0 + math.exp(-k * (x - 0.5)))
        s_min = 1.0 / (1.0 + math.exp(0.5 * k))
        s_max = 1.0 / (1.0 + math.exp(-0.5 * k))
        norm = (s - s_min) / (s_max - s_min)
        lut.append(max(0, min(255, int(round(norm * 255)))))
    return lut


def _apply_halftone(gray: Image.Image, cell: int = 6) -> Image.Image:
    """Convert grayscale image into retro newspaper / pop-art halftone dot matrix."""
    w, h = gray.size
    out = Image.new("L", (w, h), color=255)
    draw = ImageDraw.Draw(out)
    small_w = max(1, w // cell)
    small_h = max(1, h // cell)
    sampled = gray.resize((small_w, small_h), Image.Resampling.BOX)
    px = sampled.load()
    max_r = cell * 0.52

    for gy in range(small_h):
        for gx in range(small_w):
            val = px[gx, gy]
            darkness = 1.0 - (val / 255.0)
            r = darkness * max_r
            if r >= 0.65:
                cx = gx * cell + cell / 2.0
                cy = gy * cell + cell / 2.0
                draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=15)
    return out


def _apply_sketch(gray: Image.Image) -> Image.Image:
    """Color-dodge pencil/manga sketch effect: crisp line art on clean paper white."""
    inverted = ImageOps.invert(gray)
    blurred = inverted.filter(ImageFilter.GaussianBlur(radius=6))
    # Color dodge approximation: min(255, gray * 256 / (256 - blurred))
    g_px = gray.load()
    b_px = blurred.load()
    w, h = gray.size
    out = Image.new("L", (w, h), color=255)
    o_px = out.load()
    for y in range(h):
        for x in range(w):
            denom = max(1, 255 - b_px[x, y])
            v = min(255, (g_px[x, y] * 255) // denom)
            # Push highlights to crisp white, darken pencil strokes
            if v > 235:
                v = 255
            elif v < 195:
                v = max(0, int(v * 0.72))
            o_px[x, y] = v
    edges = ImageOps.invert(gray.filter(ImageFilter.FIND_EDGES))
    blended = Image.blend(out, ImageChops.multiply(out, edges), 0.35)
    return ImageOps.autocontrast(blended, cutoff=1)


def apply_eink_filter(
    img_rgb: Image.Image,
    filter_name: str = "natural",
    contrast: float = 1.25,
    brightness: float = 1.0,
    dither: bool = True,
) -> Image.Image:
    """Apply E-Ink optimized artistic filter and return an 8-bit grayscale Image."""
    gray = ImageOps.grayscale(img_rgb)
    if abs(brightness - 1.0) > 0.01:
        gray = ImageEnhance.Brightness(gray).enhance(brightness)

    if filter_name == "leica":
        # High-drama monochrome film: S-curve + crisp contrast + subtle organic grain
        gray = ImageOps.autocontrast(gray, cutoff=2)
        gray = gray.point(_s_curve_lut(1.15))
        gray = ImageEnhance.Contrast(gray).enhance(contrast * 1.15)
        gray = ImageEnhance.Sharpness(gray).enhance(1.5)
        rng = random.Random(42)
        noise = Image.effect_noise(gray.size, 14)
        gray = Image.blend(gray, noise, 0.06)
        return _quantize_16_dither(gray) if dither else gray

    if filter_name == "sketch":
        sketch = _apply_sketch(gray)
        sketch = ImageEnhance.Contrast(sketch).enhance(contrast * 1.15)
        return _quantize_16_dither(sketch) if dither else sketch

    if filter_name == "woodcut":
        # Bold linocut / woodblock print aesthetic
        gray = ImageOps.autocontrast(gray, cutoff=3)
        gray = gray.filter(ImageFilter.UnsharpMask(radius=2, percent=180, threshold=3))
        gray = ImageEnhance.Contrast(gray).enhance(contrast * 1.9)
        # Posterize to 3 dramatic tones (ink black, mid-gray shadow, paper white)
        lut = [15 if i < 95 else (150 if i < 165 else 255) for i in range(256)]
        return gray.point(lut)

    if filter_name == "halftone":
        gray = ImageOps.autocontrast(gray, cutoff=2)
        gray = ImageEnhance.Contrast(gray).enhance(contrast * 1.1)
        return _apply_halftone(gray, cell=6)

    if filter_name == "ink_wash":
        # Soft misty midtones + generous white space + deep ink blacks
        gray = gray.filter(ImageFilter.SMOOTH_MORE)
        gray = ImageOps.autocontrast(gray, cutoff=2)
        gray = ImageEnhance.Contrast(gray).enhance(contrast * 1.2)
        lut = [
            255 if i > 215 else max(10, int((i / 215.0) ** 1.25 * 245))
            for i in range(256)
        ]
        gray = gray.point(lut)
        return _quantize_16_dither(gray) if dither else gray

    # Default: natural high-clarity E-Ink dither
    gray = ImageOps.autocontrast(gray, cutoff=1)
    gray = ImageEnhance.Contrast(gray).enhance(contrast)
    gray = ImageEnhance.Sharpness(gray).enhance(1.3)
    return _quantize_16_dither(gray) if dither else gray


def _render_fitted_art(
    img: Image.Image,
    size: tuple[int, int],
    crop: bool,
    filter_name: str,
    contrast: float,
    brightness: float,
    dither: bool,
) -> Image.Image:
    if crop:
        resized = ImageOps.fit(img, size, method=Image.Resampling.LANCZOS)
        return apply_eink_filter(resized, filter_name, contrast, brightness, dither)
    contained = ImageOps.contain(img, size, method=Image.Resampling.LANCZOS)
    filtered = apply_eink_filter(contained, filter_name, contrast, brightness, dither)
    bg = Image.new("L", size, color=255)
    bg.paste(filtered, ((size[0] - filtered.width) // 2, (size[1] - filtered.height) // 2))
    return bg


def convert_image_bytes(
    raw_bytes: bytes,
    template: str = "gallery",
    filter_name: str = "natural",
    contrast: float = 1.25,
    brightness: float = 1.0,
    dither: bool = True,
    auto_rotate: bool = False,
    title: str = "",
    caption: str = "",
) -> Image.Image:
    """Beautify any photo into a 600x800 Kindle 8 masterpiece."""
    img = Image.open(BytesIO(raw_bytes))
    img = ImageOps.exif_transpose(img).convert("RGB")
    if auto_rotate and img.width > img.height:
        img = img.rotate(90, expand=True)

    title = (title or "").strip()
    caption = (caption or "").strip()
    today = datetime.now().strftime("%Y.%m.%d")

    # 1. Full Bleed (pure edge-to-edge art)
    if template == "cover":
        return _render_fitted_art(img, (KINDLE_WIDTH, KINDLE_HEIGHT), True, filter_name, contrast, brightness, dither)

    # 2. Contain (full uncropped photo with clean white margin)
    if template == "contain":
        return _render_fitted_art(img, (KINDLE_WIDTH, KINDLE_HEIGHT), False, filter_name, contrast, brightness, dither)

    # 3. Museum Gallery Print (double border + title + placard + seal)
    if template == "gallery":
        canvas = Image.new("L", (KINDLE_WIDTH, KINDLE_HEIGHT), color=255)
        draw = ImageDraw.Draw(canvas)
        pad = 30
        box_w = KINDLE_WIDTH - pad * 2
        box_h = 590
        art = _render_fitted_art(img, (box_w - 10, box_h - 10), True, filter_name, contrast, brightness, dither)
        draw.rectangle([pad, pad, pad + box_w, pad + box_h], outline=20, width=3)
        draw.rectangle([pad + 4, pad + 4, pad + box_w - 4, pad + box_h - 4], outline=160, width=1)
        canvas.paste(art, (pad + 5, pad + 5))

        f_title = load_font(28, bold=True)
        f_meta = load_font(15)
        f_cap = load_font(20)

        display_title = title or "MOMENT IN MONOCHROME"
        draw.text((34, 638), display_title, font=f_title, fill=15)
        tb = draw.textbbox((0, 0), today, font=f_meta)
        draw.text((KINDLE_WIDTH - 34 - (tb[2] - tb[0]), 648), today, font=f_meta, fill=100)
        draw.line([(34, 678), (KINDLE_WIDTH - 34, 678)], fill=140, width=1)

        if caption:
            draw_wrapped_text(draw, caption, (34, 692), font=f_cap, max_width=KINDLE_WIDTH - 68, fill=35, line_spacing=8, max_lines=3)
        else:
            draw.text((34, 696), "COLLECTION · KINDLE E-INK GALLERY", font=load_font(15), fill=115)
        return canvas

    # 4. Polaroid Instant Film (classic wide chin + centered caption)
    if template == "polaroid":
        canvas = Image.new("L", (KINDLE_WIDTH, KINDLE_HEIGHT), color=244)
        draw = ImageDraw.Draw(canvas)
        # Paper card with crisp shadow
        draw.rectangle([38, 36, KINDLE_WIDTH - 30, KINDLE_HEIGHT - 30], fill=190)
        draw.rectangle([30, 28, KINDLE_WIDTH - 38, KINDLE_HEIGHT - 38], fill=255, outline=40, width=2)
        art_w, art_h = KINDLE_WIDTH - 108, 520
        art = _render_fitted_art(img, (art_w, art_h), True, filter_name, contrast, brightness, dither)
        draw.rectangle([50, 50, 50 + art_w + 2, 50 + art_h + 2], outline=60, width=1)
        canvas.paste(art, (51, 51))

        f_cap = load_font(24, bold=True)
        f_sub = load_font(16)
        main_line = caption or title or "记录此刻的光影与安静"
        draw_wrapped_text(draw, main_line, (54, 598), font=f_cap, max_width=KINDLE_WIDTH - 108, fill=20, line_spacing=10, align="center", max_lines=2)
        date_str = f"—  {today}  —"
        db = draw.textbbox((0, 0), date_str, font=f_sub)
        draw.text(((KINDLE_WIDTH - (db[2] - db[0])) // 2, 708), date_str, font=f_sub, fill=110)
        return canvas

    # 5. Cinema Poster (dramatic dark letterbox widescreen + movie subtitles!)
    if template == "cinema":
        canvas = Image.new("L", (KINDLE_WIDTH, KINDLE_HEIGHT), color=12)
        draw = ImageDraw.Draw(canvas)
        # Subtle white outer hairline
        draw.rectangle([18, 18, KINDLE_WIDTH - 18, KINDLE_HEIGHT - 18], outline=85, width=1)
        # Top film header
        hdr = title.upper() if title else "A FILM BY YOU"
        f_hdr = load_font(16, bold=True)
        hb = draw.textbbox((0, 0), hdr, font=f_hdr)
        draw.text(((KINDLE_WIDTH - (hb[2] - hb[0])) // 2, 46), hdr, font=f_hdr, fill=190)

        # Widescreen 16:10 / cinematic still frame in center
        still_w, still_h = KINDLE_WIDTH - 56, 380
        art = _render_fitted_art(img, (still_w, still_h), True, filter_name, contrast, brightness, dither)
        draw.rectangle([27, 139, 29 + still_w, 141 + still_h], outline=120, width=1)
        canvas.paste(art, (28, 140))

        # Movie subtitle underneath the frame
        sub = caption or "“有些瞬间，值得被时间温柔定格。”"
        draw_wrapped_text(
            draw,
            sub,
            (46, 560),
            font=load_font(24),
            max_width=KINDLE_WIDTH - 92,
            fill=245,
            line_spacing=12,
            align="center",
            max_lines=3,
        )
        # Classic cinema billing credit footer
        credit = f"MONOCHROME EDITION  ·  {today}  ·  KINDLE 8"
        cb = draw.textbbox((0, 0), credit, font=load_font(13))
        draw.text(((KINDLE_WIDTH - (cb[2] - cb[0])) // 2, 738), credit, font=load_font(13), fill=145)
        return canvas

    # 6. Magazine Cover (bold editorial masthead + issue number + cover lines)
    if template == "magazine":
        canvas = Image.new("L", (KINDLE_WIDTH, KINDLE_HEIGHT), color=255)
        draw = ImageDraw.Draw(canvas)
        masthead = (title or "MONOCHROME").upper()
        f_mast = load_font(56, bold=True)
        mb = draw.textbbox((0, 0), masthead, font=f_mast)
        draw.text(((KINDLE_WIDTH - (mb[2] - mb[0])) // 2, 20), masthead, font=f_mast, fill=10)
        draw.line([(28, 92), (KINDLE_WIDTH - 28, 92)], fill=15, width=3)
        draw.text((30, 99), f"ISSUE NO. {datetime.now().strftime('%m%d')}", font=load_font(14, bold=True), fill=60)
        tag = f"E-INK EDITION · {today}"
        tb = draw.textbbox((0, 0), tag, font=load_font(14))
        draw.text((KINDLE_WIDTH - 30 - (tb[2] - tb[0]), 99), tag, font=load_font(14), fill=60)
        draw.line([(28, 122), (KINDLE_WIDTH - 28, 122)], fill=15, width=1)

        art_w, art_h = KINDLE_WIDTH - 56, 558
        art = _render_fitted_art(img, (art_w, art_h), True, filter_name, contrast, brightness, dither)
        canvas.paste(art, (28, 134))

        # Editorial bottom headline strip
        draw.rectangle([28, 704, KINDLE_WIDTH - 28, 774], fill=18)
        cover_line = caption or "静谧视界：当光影落于纸墨之上"
        draw_wrapped_text(
            draw,
            cover_line,
            (40, 724),
            font=load_font(22, bold=True),
            max_width=KINDLE_WIDTH - 80,
            fill=255,
            align="center",
            max_lines=2,
        )
        return canvas

    return _render_fitted_art(img, (KINDLE_WIDTH, KINDLE_HEIGHT), True, filter_name, contrast, brightness, dither)


def convert_file(
    src_path: Path,
    dst_path: Path,
    template: str = "gallery",
    filter_name: str = "natural",
    contrast: float = 1.25,
    brightness: float = 1.0,
    dither: bool = True,
    auto_rotate: bool = False,
    title: str = "",
    caption: str = "",
) -> Path:
    img = convert_image_bytes(
        src_path.read_bytes(),
        template=template,
        filter_name=filter_name,
        contrast=contrast,
        brightness=brightness,
        dither=dither,
        auto_rotate=auto_rotate,
        title=title,
        caption=caption,
    )
    return save_kindle_png(img, dst_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Kindle 8 (600x800) 艺术滤镜与海报美化转换工具")
    parser.add_argument("input", help="输入图片路径，或包含多张图片的文件夹")
    parser.add_argument("-o", "--output", help="输出 PNG 路径或输出文件夹")
    parser.add_argument(
        "--template",
        "--mode",
        dest="template",
        choices=["cover", "contain", "gallery", "polaroid", "cinema", "magazine"],
        default="gallery",
        help="装裱模板",
    )
    parser.add_argument(
        "--filter",
        dest="filter_name",
        choices=["natural", "leica", "sketch", "woodcut", "halftone", "ink_wash"],
        default="natural",
        help="墨水屏艺术滤镜",
    )
    parser.add_argument("--contrast", type=float, default=1.25, help="对比度增强")
    parser.add_argument("--brightness", type=float, default=1.0, help="亮度调节")
    parser.add_argument("--no-dither", action="store_true", help="关闭 16 级灰度抖动")
    parser.add_argument("--auto-rotate", action="store_true", help="横屏照片自动旋转 90°")
    parser.add_argument("--title", default="", help="标题（用于美术馆/电影海报/杂志刊头）")
    parser.add_argument("--caption", default="", help="副标题/底部题字/电影台词")
    args = parser.parse_args()

    src = Path(args.input)
    exts = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

    if src.is_dir():
        out_dir = Path(args.output) if args.output else src / "kindle_png"
        out_dir.mkdir(parents=True, exist_ok=True)
        count = 0
        for item in sorted(src.iterdir()):
            if item.is_file() and item.suffix.lower() in exts:
                dst = out_dir / f"{item.stem}.png"
                convert_file(
                    item, dst, args.template, args.filter_name, args.contrast,
                    args.brightness, not args.no_dither, args.auto_rotate, args.title, args.caption,
                )
                print(f"[OK] {item.name} -> {dst}")
                count += 1
        print(f"批量转换完成：共 {count} 张 -> {out_dir}")
    else:
        dst = Path(args.output) if args.output else (ROOT_DIR / "docs" / "display.png")
        saved = convert_file(
            src, dst, args.template, args.filter_name, args.contrast,
            args.brightness, not args.no_dither, args.auto_rotate, args.title, args.caption,
        )
        print(f"[OK] 已生成 Kindle 8 专属 600x800 PNG -> {saved}")


if __name__ == "__main__":
    main()
