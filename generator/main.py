"""Main entry point for Kindle AI Canvas generator."""

import argparse
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Allow running directly via `python generator/main.py`
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def _load_dotenv_file(env_path: Path) -> None:
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


_load_dotenv_file(ROOT_DIR / ".env")

from generator.ai_client import AIClient
from generator.eink_render import save_kindle_png
from generator.scenes import SCENES, pick_scene_by_time
from generator.scenes.ai_business import generate_ai_business_deck
from generator.scenes.deep_read import generate_deep_read_deck
from generator.scenes.github_ai import generate_github_ai_deck
from generator.scenes.stock_board import render_stock_board, should_refresh_stock_board
from generator.weather import fetch_weather

SCENE_OUTPUT_FILENAMES = {
    "dashboard": "dashboard.png",
    "news_more": "news2.png",
    "art_frame": "art.png",
    "literary_clock": "clock.png",
    "stock_board": "stock.png",
}

# Ordered 5-page deck for Kindle local cache, touch page-flipping & offline slideshow
DECK_ORDER = [
    ("dashboard", "deck_1.png"),
    ("news_more", "deck_2.png"),
    ("art_frame", "deck_3.png"),
    ("literary_clock", "deck_4.png"),
    ("stock_board", "deck_5.png"),
]


def get_local_now() -> datetime:
    offset_hours = int(os.getenv("TZ_OFFSET_HOURS", "8"))
    tz = timezone(timedelta(hours=offset_hours))
    return datetime.now(tz)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate 600x800 E-Ink PNG(s) for Kindle 8.")
    parser.add_argument(
        "--scene",
        default=(os.getenv("SCENE") or "auto").strip() or "auto",
        choices=["auto", *SCENES.keys()],
        help="Primary scene to render into display.png (default: auto based on time of day)",
    )
    parser.add_argument(
        "--all-scenes",
        action="store_true",
        help="Also generate art.png, dashboard.png, clock.png alongside display.png so Kindle can switch scenes anytime",
    )
    parser.add_argument(
        "--city",
        default=(os.getenv("CITY") or "上海").strip() or "上海",
        help="City name for live weather",
    )
    parser.add_argument(
        "--output",
        default=str(ROOT_DIR / "docs" / "display.png"),
        help="Primary output PNG path (default: docs/display.png)",
    )
    args = parser.parse_args()

    now = get_local_now()
    primary_scene = pick_scene_by_time(now) if args.scene == "auto" else args.scene
    out_path = Path(args.output)
    out_dir = out_path.parent

    print(f"[Kindle AI Canvas] Time={now.strftime('%Y-%m-%d %H:%M')} | City={args.city} | Primary={primary_scene}")
    weather = fetch_weather(args.city)
    ai = AIClient()

    if args.all_scenes:
        rendered_images = {}
        reused_files: set[str] = set()
        for name, render_fn in SCENES.items():
            try:
                if name == "stock_board":
                    do_refresh, reason = should_refresh_stock_board(now, out_dir)
                    if not do_refresh and (out_dir / "deck_5.png").is_file():
                        print(f"[Kindle AI Canvas] Stock board skipped ({reason}); reusing docs/deck_5.png (0 tokens)")
                        reused_files.add("stock_board")
                        continue
                    print(f"[Kindle AI Canvas] Refreshing stock board ({reason})")
                    img = render_stock_board(now, weather, ai, out_dir=out_dir)
                else:
                    img = render_fn(now, weather, ai)
                rendered_images[name] = img
                fname = SCENE_OUTPUT_FILENAMES.get(name, f"{name}.png")
                saved = save_kindle_png(img, out_dir / fname)
                print(f"[Kindle AI Canvas] Saved {name} -> {saved}")
            except Exception as exc:
                print(f"[Kindle AI Canvas WARN] Scene '{name}' failed, continuing: {exc}")
        if primary_scene in rendered_images:
            saved_primary = save_kindle_png(rendered_images[primary_scene], out_path)
            print(f"[Kindle AI Canvas] Saved primary ({primary_scene}) -> {saved_primary}")
        elif rendered_images:
            fallback_name, fallback_img = next(iter(rendered_images.items()))
            saved_primary = save_kindle_png(fallback_img, out_path)
            print(f"[Kindle AI Canvas] Saved fallback primary ({fallback_name}) -> {saved_primary}")
        else:
            raise RuntimeError("All scenes failed to render.")

        # Export ordered multi-page deck (deck_1.png .. deck_5.png + dynamic 1..5 serial columns)
        deck_files: list[str] = []
        for scene_name, deck_fname in DECK_ORDER:
            if scene_name in rendered_images:
                saved_deck = save_kindle_png(rendered_images[scene_name], out_dir / deck_fname)
                deck_files.append(deck_fname)
                print(f"[Kindle AI Canvas] Saved deck page -> {saved_deck}")
            elif scene_name in reused_files and (out_dir / deck_fname).is_file():
                deck_files.append(deck_fname)
                print(f"[Kindle AI Canvas] Kept cached deck page -> {out_dir / deck_fname}")

        try:
            deep_pages = generate_deep_read_deck(now, weather, ai, out_dir)
            deck_files.extend(deep_pages)
        except Exception as exc:
            print(f"[Kindle AI Canvas WARN] Deep Read failed, keeping prior deep pages if any: {exc}")
            for existing in sorted(p.name for p in out_dir.glob("deep_*.png"))[:5]:
                deck_files.append(existing)

        try:
            gh_pages = generate_github_ai_deck(now, ai, out_dir)
            deck_files.extend(gh_pages)
        except Exception as exc:
            print(f"[Kindle AI Canvas WARN] GitHub AI failed, keeping prior gh pages if any: {exc}")
            for existing in sorted(p.name for p in out_dir.glob("gh_*.png"))[:5]:
                deck_files.append(existing)

        try:
            biz_pages = generate_ai_business_deck(now, ai, out_dir)
            deck_files.extend(biz_pages)
        except Exception as exc:
            print(f"[Kindle AI Canvas WARN] AI Business failed, keeping prior biz pages if any: {exc}")
            for existing in sorted(p.name for p in out_dir.glob("biz_*.png"))[:5]:
                deck_files.append(existing)

        if deck_files:
            manifest_path = out_dir / "deck.txt"
            manifest_path.write_bytes(("\n".join(deck_files) + "\n").encode("utf-8"))
            print(f"[Kindle AI Canvas] Wrote deck manifest ({len(deck_files)} pages) -> {manifest_path}")
    else:
        img = SCENES[primary_scene](now, weather, ai)
        saved = save_kindle_png(img, out_path)
        print(f"[Kindle AI Canvas] Saved 600x800 grayscale PNG -> {saved}")


if __name__ == "__main__":
    main()
