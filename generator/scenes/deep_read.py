"""Shared Dynamic Multi-Page Magazine Renderer + Hot Topic Deep Read Scene (1 to 5 pages max).

Reused by three independent serial columns:
1. Hot Topic Deep Read      (`deep_1..K.png` + `deep_read_meta.json`)
2. GitHub AI Hot Repo       (`gh_1..K.png`   + `gh_ai_meta.json`)
3. AI Commercial & Playbook (`biz_1..K.png`  + `biz_ai_meta.json`)

Every column strictly guarantees:
- 1 to 5 pages max (`MAX_SERIAL_PAGES = 5`).
- If no worthy new topic is available (or AI/network fails), keeps the PREVIOUS
  edition's PNGs completely untouched!
- Pure white #ffffff background + 40px Kindle status-bar safe-zone + zero ellipsis.
"""

from datetime import datetime
import html as html_lib
import json
import os
from pathlib import Path
from typing import Any
from PIL import Image

from generator.ai_client import AIClient
from generator.eink_render import (
    KINDLE_WIDTH,
    draw_wrapped_text,
    load_font,
    new_canvas,
    save_kindle_png,
)
from generator.html_render import render_html_to_kindle_image
from generator.news import fetch_trending_news
from generator.news_curation import fit_complete_text
from generator.weather import WeatherInfo

MAX_SERIAL_PAGES = 5
META_FILENAME = "deep_read_meta.json"


# ============================================================================
# Shared Persistence, Sanitization & E-Ink Magazine HTML Renderer
# ============================================================================

def load_serial_meta(out_dir: Path, meta_filename: str) -> dict[str, Any]:
    meta_path = out_dir / meta_filename
    if not meta_path.exists():
        return {}
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {}


def existing_serial_pages(
    out_dir: Path,
    prefix: str,
    meta: dict[str, Any],
    max_pages: int = MAX_SERIAL_PAGES,
) -> list[str]:
    pages = meta.get("pages")
    if isinstance(pages, list):
        valid = [p for p in pages[:max_pages] if isinstance(p, str) and (out_dir / p).is_file()]
        if valid:
            return valid
    found = sorted(p.name for p in out_dir.glob(f"{prefix}_*.png"))
    return found[:max_pages]


def should_skip_serial_refresh(
    now: datetime,
    prev_meta: dict[str, Any],
    prev_pages: list[str],
    default_hours: float = 3.5,
) -> tuple[bool, str]:
    """Skip calling AI/APIs if previous serial pages exist and are younger than SERIAL_REFRESH_HOURS."""
    if not prev_pages:
        return False, "no previous pages"
    if (os.getenv("FORCE_REFRESH_SERIALS") or "").strip().lower() in ("1", "true", "yes"):
        return False, "forced refresh"

    try:
        min_hours = float((os.getenv("SERIAL_REFRESH_HOURS") or str(default_hours)).strip())
    except ValueError:
        min_hours = default_hours
    if min_hours <= 0:
        return False, "cooldown disabled"

    updated_raw = str(prev_meta.get("updated_at") or "").strip()
    if not updated_raw:
        return False, "no timestamp"
    try:
        prev_dt = datetime.strptime(updated_raw, "%Y-%m-%d %H:%M")
    except ValueError:
        return False, "invalid timestamp"

    now_naive = now.replace(tzinfo=None)
    elapsed_hours = (now_naive - prev_dt).total_seconds() / 3600.0
    if 0 <= elapsed_hours < min_hours:
        return True, f"updated {elapsed_hours:.1f}h ago (< {min_hours:.1f}h cooldown)"
    return False, f"elapsed {elapsed_hours:.1f}h >= {min_hours:.1f}h"


def sanitize_serial_article(
    payload: Any,
    default_category: str,
    default_title: str,
    default_short: str,
    default_closing: str,
    max_pages: int = MAX_SERIAL_PAGES,
) -> dict[str, Any] | None:
    if not payload or not isinstance(payload, dict):
        return None
    if payload.get("has_new_topic") is False:
        return {"keep_previous": True}

    raw_pages = payload.get("pages")
    if not isinstance(raw_pages, list) or len(raw_pages) < 1:
        return None

    clean_pages: list[dict[str, Any]] = []
    for idx, pg in enumerate(raw_pages[:max_pages]):
        if not isinstance(pg, dict):
            continue
        is_first = idx == 0
        max_para_units = 104.0 if is_first else 124.0
        raw_paras = pg.get("paragraphs") or []
        paras = [
            fit_complete_text(str(p), max_para_units, is_sentence=True)
            for p in raw_paras[:2]
            if str(p).strip()
        ]
        if not paras:
            continue

        eb = pg.get("expert_box")
        expert_box = None
        if isinstance(eb, dict) and str(eb.get("quote", "")).strip():
            expert_box = {
                "role": fit_complete_text(str(eb.get("role", "深度视角")), 18.0) or "深度视角",
                "quote": fit_complete_text(str(eb.get("quote", "")), 88.0, is_sentence=True),
            }

        raw_bullets = pg.get("bullets") or []
        bullets = [
            fit_complete_text(str(b), 44.0, is_sentence=True)
            for b in raw_bullets[:3]
            if str(b).strip()
        ]

        clean_pages.append(
            {
                "section_title": fit_complete_text(
                    str(pg.get("section_title", f"0{idx + 1} · 深度拆解")), 22.0
                ),
                "paragraphs": paras,
                "expert_box": expert_box,
                "bullets": bullets,
            }
        )

    if not clean_pages:
        return None

    return {
        "keep_previous": False,
        "category": fit_complete_text(str(payload.get("category", default_category)), 9.0) or default_category,
        "title": fit_complete_text(str(payload.get("title", default_title)), 25.0),
        "short_title": fit_complete_text(str(payload.get("short_title", default_short)), 15.0),
        "sub_badge": fit_complete_text(str(payload.get("sub_badge", "")), 42.0),
        "lead_summary": fit_complete_text(str(payload.get("lead_summary", "")), 90.0, is_sentence=True),
        "pages": clean_pages[:max_pages],
        "closing_note": fit_complete_text(
            str(payload.get("closing_note", "")).strip('“”" '), 42.0, is_sentence=True
        )
        or default_closing,
        "bullet_heading": fit_complete_text(str(payload.get("bullet_heading", "")), 24.0)
        or "核心看点与要点提炼",
    }


def _build_serial_page_html(
    now: datetime,
    article: dict[str, Any],
    page_idx: int,
    total_pages: int,
    series_label: str,
) -> str:
    esc = html_lib.escape
    pg = article["pages"][page_idx]
    is_first = page_idx == 0
    is_last = page_idx == total_pages - 1

    paras_html = "\n".join(f'<p class="para">{esc(p)}</p>' for p in pg["paragraphs"])

    expert_html = ""
    if pg.get("expert_box"):
        eb = pg["expert_box"]
        expert_html = f"""
        <div class="expert-box">
          <div class="eb-head">◆ {esc(eb['role'])}</div>
          <div class="eb-quote">{esc(eb['quote'])}</div>
        </div>
        """

    bullets_html = ""
    if pg.get("bullets"):
        items = "\n".join(
            f'<div class="b-item"><span class="b-num">{i + 1}</span><span class="b-txt">{esc(b)}</span></div>'
            for i, b in enumerate(pg["bullets"])
        )
        bullets_html = f"""
        <div class="bullet-box">
          <div class="bb-head">● {esc(article.get('bullet_heading', '核心看点与要点提炼'))}</div>
          {items}
        </div>
        """

    sub_badge_html = ""
    if is_first and article.get("sub_badge"):
        sub_badge_html = f'<div class="sub-badge">{esc(article["sub_badge"])}</div>'

    if is_first:
        header_html = f"""
        <header class="cover-card">
          <div class="top-meta">
            <span class="cat-pill">◆ {esc(article['category'])}</span>
            <span class="pg-tag">{esc(series_label)} · {page_idx + 1} / {total_pages}</span>
          </div>
          <h1 class="main-title">{esc(article['title'])}</h1>
          {sub_badge_html}
          <div class="lead-box">
            <div class="lead-label">核心导读 · {now.strftime('%m.%d %H:%M')}</div>
            <div class="lead-txt">{esc(article['lead_summary'])}</div>
          </div>
        </header>
        """
    else:
        header_html = f"""
        <header class="run-head">
          <span class="rh-left">◆ {esc(series_label)} · {esc(article['short_title'])}</span>
          <span class="rh-right">{page_idx + 1} / {total_pages}</span>
        </header>
        """

    if is_last:
        footer_html = f"""
        <footer class="close-card">
          <div class="close-badge">编者<br/>思考</div>
          <div class="close-txt">{esc(article['closing_note'])}</div>
        </footer>
        """
    else:
        footer_html = f"""
        <footer class="cont-bar">
          <span>{esc(series_label)}未完待续 · 第 {page_idx + 1} / {total_pages} 页</span>
          <span class="cont-next">右翻继续阅读 →</span>
        </footer>
        """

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
    padding: 40px 20px 16px 20px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }}

  /* Cover Header (Page 1 only) */
  .cover-card {{
    background: #ffffff;
    border: 2px solid #000;
    border-top: 6px solid #000;
    border-radius: 12px;
    padding: 11px 16px 12px 16px;
    flex-shrink: 0;
  }}
  .top-meta {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
  }}
  .cat-pill {{
    background: #000;
    color: #fff;
    font-size: 12px;
    font-weight: 800;
    padding: 3px 9px;
    border-radius: 5px;
    letter-spacing: 0.8px;
  }}
  .pg-tag {{
    font-size: 12px;
    font-weight: 800;
    color: #333;
    letter-spacing: 0.5px;
  }}
  .main-title {{
    font-family: "Noto Serif CJK SC", "Source Han Serif SC", "Noto Sans CJK SC", serif;
    font-size: 24px;
    font-weight: 900;
    line-height: 1.26;
    color: #000;
    margin-bottom: 8px;
  }}
  .sub-badge {{
    display: inline-block;
    font-size: 12px;
    font-weight: 800;
    color: #111;
    background: #f2f2f2;
    border: 1.5px solid #222;
    border-radius: 5px;
    padding: 3px 9px;
    margin-bottom: 8px;
    font-variant-numeric: tabular-nums;
  }}
  .lead-box {{
    background: #f5f5f5;
    border-left: 5px solid #000;
    border-radius: 0 7px 7px 0;
    padding: 8px 12px;
  }}
  .lead-label {{
    font-size: 11px;
    font-weight: 800;
    color: #444;
    letter-spacing: 0.8px;
    margin-bottom: 3px;
  }}
  .lead-txt {{
    font-size: 14px;
    font-weight: 600;
    line-height: 1.48;
    color: #111;
  }}

  /* Running Header (Pages 2..K) */
  .run-head {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-bottom: 2.5px solid #000;
    padding-bottom: 8px;
    flex-shrink: 0;
  }}
  .rh-left {{
    font-size: 14px;
    font-weight: 900;
    color: #000;
    letter-spacing: 0.4px;
  }}
  .rh-right {{
    font-size: 13px;
    font-weight: 900;
    background: #f5f5f5;
    border: 1.5px solid #000;
    border-radius: 5px;
    padding: 2px 8px;
  }}

  /* Main Reading Body Card */
  .body-card {{
    flex: 1;
    background: #ffffff;
    border: 2px solid #000;
    border-radius: 12px;
    padding: 14px 18px;
    display: flex;
    flex-direction: column;
    justify-content: flex-start;
    gap: 12px;
    min-height: 0;
  }}
  .sec-title {{
    font-size: 18px;
    font-weight: 900;
    color: #000;
    padding-bottom: 6px;
    border-bottom: 1.5px solid #cccccc;
    letter-spacing: 0.3px;
  }}
  .para {{
    font-family: "Noto Serif CJK SC", "Source Han Serif SC", "Noto Sans CJK SC", serif;
    font-size: 18px;
    font-weight: 500;
    line-height: 1.68;
    color: #111111;
    text-align: justify;
    text-indent: 2em;
  }}

  /* Expert / Perspective Callout */
  .expert-box {{
    background: #f5f5f5;
    border: 2px solid #000;
    border-left: 6px solid #000;
    border-radius: 8px;
    padding: 11px 14px;
    margin-top: auto;
  }}
  .eb-head {{
    font-size: 13px;
    font-weight: 900;
    color: #000;
    letter-spacing: 0.5px;
    margin-bottom: 5px;
  }}
  .eb-quote {{
    font-size: 16px;
    font-weight: 600;
    line-height: 1.56;
    color: #111;
    text-align: justify;
  }}

  /* Key Takeaways / MVP Checklist Box */
  .bullet-box {{
    background: #f7f7f7;
    border: 1.8px solid #000;
    border-radius: 9px;
    padding: 11px 14px;
    display: flex;
    flex-direction: column;
    gap: 9px;
    margin-top: auto;
  }}
  .bb-head {{
    font-size: 13.5px;
    font-weight: 900;
    color: #000;
    padding-bottom: 5px;
    border-bottom: 1px solid #bdbdbd;
  }}
  .b-item {{
    display: flex;
    align-items: flex-start;
    gap: 9px;
  }}
  .b-num {{
    width: 21px;
    height: 21px;
    border-radius: 5px;
    background: #000;
    color: #fff;
    font-size: 12px;
    font-weight: 900;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    margin-top: 2px;
  }}
  .b-txt {{
    font-size: 14.8px;
    font-weight: 600;
    line-height: 1.46;
    color: #111;
  }}

  /* Footer */
  .cont-bar {{
    background: #f5f5f5;
    border: 2px solid #000;
    border-radius: 10px;
    padding: 9px 15px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 13px;
    font-weight: 700;
    color: #222;
    flex-shrink: 0;
  }}
  .cont-next {{
    font-weight: 900;
    color: #000;
  }}

  .close-card {{
    background: #f5f5f5;
    border: 2px solid #000;
    border-radius: 12px;
    padding: 9px 15px;
    display: flex;
    align-items: center;
    gap: 12px;
    flex-shrink: 0;
  }}
  .close-badge {{
    font-size: 11.5px;
    font-weight: 900;
    background: #fff;
    border: 1.8px solid #000;
    border-radius: 6px;
    padding: 5px 8px;
    line-height: 1.15;
    text-align: center;
    flex-shrink: 0;
  }}
  .close-txt {{
    font-size: 14.5px;
    font-weight: 800;
    line-height: 1.44;
    color: #000;
  }}
</style>
</head>
<body>
  <main class="page">
    {header_html}
    <section class="body-card">
      <div class="sec-title">{esc(pg['section_title'])}</div>
      {paras_html}
      {expert_html}
      {bullets_html}
    </section>
    {footer_html}
  </main>
</body>
</html>
"""


def _pillow_fallback_serial(
    article: dict[str, Any],
    page_idx: int,
    total_pages: int,
    series_label: str,
) -> Image.Image:
    img, draw = new_canvas(bg=255)
    pg = article["pages"][page_idx]
    draw.rectangle([20, 42, KINDLE_WIDTH - 20, 780], outline=10, width=2)
    draw.text((36, 58), f"{series_label} ({page_idx + 1}/{total_pages}) · {article['short_title']}", font=load_font(20, bold=True), fill=0)
    y = 104
    draw.text((36, y), pg["section_title"], font=load_font(22, bold=True), fill=0)
    y += 42
    for p in pg["paragraphs"]:
        y = draw_wrapped_text(draw, p, (36, y), font=load_font(17), max_width=528, fill=20, line_spacing=10, max_lines=7) + 16
    return img


def render_and_save_serial(
    now: datetime,
    article: dict[str, Any],
    out_dir: Path,
    prefix: str,
    meta_filename: str,
    series_label: str,
    prev_meta: dict[str, Any],
    history_key: str,
    extra_meta: dict[str, Any] | None = None,
) -> list[str]:
    """Render 1..5 pages of a serial article, clean stale PNGs, and persist JSON metadata."""
    out_dir.mkdir(parents=True, exist_ok=True)
    pages_data = article["pages"][:MAX_SERIAL_PAGES]
    total_pages = len(pages_data)

    saved_names: list[str] = []
    for idx in range(total_pages):
        html_doc = _build_serial_page_html(now, article, idx, total_pages, series_label)
        img = render_html_to_kindle_image(html_doc)
        if img is None:
            img = _pillow_fallback_serial(article, idx, total_pages, series_label)
        fname = f"{prefix}_{idx + 1}.png"
        save_kindle_png(img, out_dir / fname)
        saved_names.append(fname)
        print(f"[{series_label}] Saved page {idx + 1}/{total_pages} -> {out_dir / fname}")

    # Clean up stale excess pages if prior edition had more pages
    for stale in out_dir.glob(f"{prefix}_*.png"):
        if stale.name not in saved_names:
            try:
                stale.unlink()
                print(f"[{series_label}] Removed stale page -> {stale.name}")
            except OSError:
                pass

    history = prev_meta.get("history")
    if not isinstance(history, list):
        history = []
    if history_key and history_key not in history:
        history.append(history_key)
    history = history[-80:]

    meta_payload: dict[str, Any] = {
        "title": article["title"],
        "short_title": article["short_title"],
        "category": article["category"],
        "sub_badge": article.get("sub_badge", ""),
        "updated_at": now.strftime("%Y-%m-%d %H:%M"),
        "pages": saved_names,
        "history": history,
    }
    if extra_meta:
        meta_payload.update(extra_meta)

    (out_dir / meta_filename).write_text(
        json.dumps(meta_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"[{series_label}] Updated '{article['title']}' ({len(saved_names)} pages)")
    return saved_names


# ============================================================================
# Column 1: Hot Topic Deep Read (`deep_1..K.png`)
# ============================================================================

def _curate_deep_read(
    ai: AIClient,
    now: datetime,
    raw_news: list[dict],
    prev_topic: str,
    history: list[str],
) -> dict[str, Any] | None:
    if not ai.api_key or not raw_news:
        return None

    news_lines = "\n".join(f"- [{n['source']}] {n['title']}" for n in raw_news[:45])
    hist_str = "、".join(history[-6:]) if history else prev_topic
    prev_hint = (
        f"最近几期已经深度解读过的话题有：「{hist_str}」。请挑选一个**全新的、不同事件**的高价值热点；"
        "如果当前新闻池里确实没有比上一期更值得展开的新重磅话题，请直接返回 `{\"has_new_topic\": false}` 以维持上一期展示。"
        if hist_str
        else "这是首期深度解读，请务必挑选一个最值得展开的热门话题并产出完整多页解读。"
    )

    payload = ai.generate_json(
        system_prompt=(
            "你是《经济学人》与《三联生活周刊》水准的中文深度专栏主编，"
            "擅长把当下最热门的科技、财经、商业或国际大事件，拆解成通俗深刻、逻辑严密、"
            "自带专家多维视角与独特洞察的墨水屏长文连载。"
            "因为画报展示在 Kindle 墨水屏上无法点击，所有句子必须完整精炼，严禁出现省略号。"
        ),
        user_prompt=(
            f"当前时间：{now.strftime('%Y年%m月%d日 %H:%M')}。\n"
            f"{prev_hint}\n\n"
            f"以下是刚刚抓取的多平台实时热点候选池：\n{news_lines}\n\n"
            "请精选 **1 个** 最值得做深度讲解的热门大事件，按内容充实度动态规划 **2 到 4 页（最多不超过 5 页）** 的连续画报，"
            "严格返回 JSON：\n"
            "{\n"
            '  "has_new_topic": true,\n'
            '  "category": "4字专题分类（如：前沿AI / 宏观财经 / 产业博弈 / 科技观察 / 国际纵深）",\n'
            '  "title": "主标题（严格 12-22 字，有洞察力、无省略号）",\n'
            '  "short_title": "页眉短标题（严格 6-12 字）",\n'
            '  "lead_summary": "封面核心导读（严格 55-80 字，完整句号收尾）",\n'
            '  "bullet_heading": "核心看点与要点提炼",\n'
            '  "pages": [\n'
            "    {\n"
            '      "section_title": "01 · 发生了什么（6-12字）",\n'
            '      "paragraphs": ["第1段（68-96字）", "第2段（68-96字）"],\n'
            '      "expert_box": null,\n'
            '      "bullets": []\n'
            "    },\n"
            "    {\n"
            '      "section_title": "02 · 底层逻辑与关键拆解（6-14字）",\n'
            '      "paragraphs": ["第1段（78-112字）", "第2段（78-112字）"],\n'
            '      "expert_box": {\n'
            '        "role": "专家/业内视角标签",\n'
            '        "quote": "极具启发性的独特观点或反常识判断（52-80字，完整句号收尾）"\n'
            "      },\n"
            '      "bullets": []\n'
            "    },\n"
            "    {\n"
            '      "section_title": "03 · 后续影响与核心启示（6-14字）",\n'
            '      "paragraphs": ["1段总结研判（82-116字）"],\n'
            '      "expert_box": null,\n'
            '      "bullets": ["看点一（24-38字）", "看点二（24-38字）", "看点三（24-38字）"]\n'
            "    }\n"
            "  ],\n"
            '  "closing_note": "尾页编者按/一句留白思考（严格 18-38 字，完整句号收尾）"\n'
            "}\n"
            "注意：pages 长度必须为 2~5（推荐 3 页，复杂大事件可用 4~5 页，绝不超过 5 页）。"
        ),
    )

    return sanitize_serial_article(
        payload,
        default_category="深度专题",
        default_title="今日热点深度解读",
        default_short="热点深度解读",
        default_closing="穿透表象看清结构，才算真正读懂一个时代的新闻。",
    )


def generate_deep_read_deck(
    now: datetime,
    weather: WeatherInfo,
    ai: AIClient,
    out_dir: Path,
) -> list[str]:
    _ = weather
    prev_meta = load_serial_meta(out_dir, META_FILENAME)
    prev_pages = existing_serial_pages(out_dir, "deep", prev_meta)
    prev_topic = str(prev_meta.get("title") or "").strip()
    history = prev_meta.get("history") if isinstance(prev_meta.get("history"), list) else []

    skip, reason = should_skip_serial_refresh(now, prev_meta, prev_pages)
    if skip:
        print(f"[深度专题] Cooldown active ({reason}); reusing {len(prev_pages)} pages (0 tokens).")
        return prev_pages

    raw_news = fetch_trending_news(max_items=45)
    article = _curate_deep_read(ai, now, raw_news, prev_topic=prev_topic, history=history)

    if article is None or article.get("keep_previous"):
        if prev_pages:
            print(f"[深度专题] Preserved previous edition ({len(prev_pages)} pages): {prev_topic or prev_pages}")
            return prev_pages
        print("[深度专题] No new topic and no previous edition cached; skipping.")
        return []

    return render_and_save_serial(
        now=now,
        article=article,
        out_dir=out_dir,
        prefix="deep",
        meta_filename=META_FILENAME,
        series_label="深度专题",
        prev_meta=prev_meta,
        history_key=article["title"],
    )
