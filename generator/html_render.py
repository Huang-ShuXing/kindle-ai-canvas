"""Render crisp HTML/CSS/SVG layouts into exact 600x800 8-bit grayscale Kindle PNGs via Headless Chrome/Edge."""

from io import BytesIO
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Optional
from PIL import Image, ImageOps

from generator.eink_render import KINDLE_HEIGHT, KINDLE_WIDTH


def find_headless_browser() -> Optional[str]:
    candidates = [
        # Linux (GitHub Actions ubuntu-latest has google-chrome preinstalled)
        "google-chrome",
        "google-chrome-stable",
        "chromium",
        "chromium-browser",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium-browser",
        "/usr/bin/chromium",
        # Windows
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        # macOS
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ]
    for c in candidates:
        if Path(c).exists():
            return c
        found = shutil.which(c)
        if found:
            return found
    return None


def render_html_to_kindle_image(html: str) -> Optional[Image.Image]:
    """Render an HTML document to an exact 600x800 8-bit grayscale PIL Image, or None if unavailable."""
    browser = find_headless_browser()
    if not browser:
        return None

    with tempfile.TemporaryDirectory(prefix="kindle_html_") as tmpdir:
        tmp = Path(tmpdir)
        html_path = tmp / "page.html"
        png_path = tmp / "out.png"
        html_path.write_text(html, encoding="utf-8")

        file_url = html_path.resolve().as_uri()
        cmd = [
            browser,
            "--headless",
            "--disable-gpu",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--hide-scrollbars",
            "--force-device-scale-factor=2",
            f"--window-size={KINDLE_WIDTH},{KINDLE_HEIGHT}",
            f"--screenshot={png_path}",
            file_url,
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, timeout=30, check=False)
            if proc.returncode != 0 or not png_path.exists():
                print(f"[HTML Render WARN] Browser exited {proc.returncode}: {proc.stderr.decode('utf-8', 'ignore')[:200]}")
                return None

            raw = Image.open(BytesIO(png_path.read_bytes())).convert("RGB")
            # Downsample cleanly from 2x retina (1200x1600) to exact 600x800 grayscale for ultra-crisp CJK strokes
            if raw.size != (KINDLE_WIDTH, KINDLE_HEIGHT):
                raw = raw.resize((KINDLE_WIDTH, KINDLE_HEIGHT), Image.Resampling.LANCZOS)
            return ImageOps.grayscale(raw)
        except Exception as exc:
            print(f"[HTML Render WARN] Failed: {exc}")
            return None
