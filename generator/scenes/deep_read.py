"""Dynamic Multi-Page Deep Read Scene (1 to 5 pages max):
Picks ONE high-value trending topic per refresh and generates an in-depth,
magazine-grade E-Ink explainer with expert perspectives & counter-intuitive insights.

Key guarantees:
- 1 to 5 pages per topic (never exceeds MAX_DEEP_PAGES = 5).
- Persists `deep_read_meta.json` in the output directory (`docs/`):
  if no worthy new topic is available (or AI fails), keeps the PREVIOUS edition's
  `deep_1.png .. deep_N.png` untouched!
- Pure white #ffffff background + 40px Kindle status-bar safe-zone + zero ellipsis.
"""

from datetime import datetime
import html as html_lib
import json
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

MAX_DEEP_PAGES = 5
META_FILENAME = "deep_read_meta.json"


def _load_prev_meta(out_dir: Path) -> dict[str, Any]:
    meta_path = out_dir / META_FILENAME
    if not meta_path.exists():
        return {}
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {}


def _existing_deep_pages(out_dir: Path, meta: dict[str, Any]) -> list[str]:
    """Return verified existing deep_*.png filenames from previous run."""
    pages = meta.get("pages")
    if isinstance(pages, list):
        valid = [p for p in pages[:MAX_DEEP_PAGES] if isinstance(p, str) and (out_dir / p).is_file()]
        if valid:
            return valid
    # Fallback: scan directory in sorted order
    found = sorted(p.name for p in out_dir.glob("deep_*.png"))
    return found[:MAX_DEEP_PAGES]


def _curate_deep_read(
    ai: AIClient,
    now: datetime,
    raw_news: list[dict],
    prev_topic: str,
) -> dict[str, Any] | None:
    if not ai.api_key or not raw_news:
        return None

    news_lines = "\n".join(f"- [{n['source']}] {n['title']}" for n in raw_news[:45])
    prev_hint = (
        f"上一期已经深度解读过的话题是：「{prev_topic}」。请优先挑选一个**全新的、不同事件**的高价值热点；"
        "如果当前新闻池里确实没有比上一期更值得展开的新重磅话题，请直接返回 `{\"has_new_topic\": false}` 以维持上一期展示。"
        if prev_topic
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
            '  "title": "主标题（严格 12-22 字，有洞察力、不标题党，无省略号）",\n'
            '  "short_title": "页眉短标题（严格 6-12 字）",\n'
            '  "lead_summary": "封面核心导读（严格 55-82 字，点出事件核心与为何重要，完整句号收尾）",\n'
            '  "pages": [\n'
            "    // 第 1 页（放在封面主标题和核心导读下方，篇幅稍紧凑，只写 1 个小节）：\n"
            "    {\n"
            '      "section_title": "01 · 发生了什么（6-12字）",\n'
            '      "paragraphs": ["第1段（70-100字，交代来龙去脉）", "第2段（70-100字，点出核心矛盾或引爆点）"],\n'
            '      "expert_box": null,\n'
            '      "bullets": []\n'
            "    },\n"
            "    // 第 2 页（核心机制拆解 + 专家/一线独特观点，篇幅充实）：\n"
            "    {\n"
            '      "section_title": "02 · 底层逻辑与关键拆解（6-14字）",\n'
            '      "paragraphs": ["第1段（80-115字，深度剖析背后机制或利益格局）", "第2段（80-115字，结合行业规律或历史参照讲解）"],\n'
            '      "expert_box": {\n'
            '        "role": "专家/业内视角标签（如：一线芯片架构师视角 / 华尔街策略师观点 / 反方冷思考）",\n'
            '        "quote": "极具启发性的独特观点或反常识判断（55-85字，完整句号收尾）"\n'
            "      },\n"
            '      "bullets": []\n'
            "    },\n"
            "    // 最后一页（可为第 3 页或第 4 页，总结格局影响 + 3 条关键看点 + 延伸思考）：\n"
            "    {\n"
            '      "section_title": "03 · 后续影响与核心启示（6-14字）",\n'
            '      "paragraphs": ["1段总结研判（85-120字，对行业或普通人的真实影响）"],\n'
            '      "expert_box": null,\n'
            '      "bullets": [\n'
            '        "看点一：精炼判断（24-40字，完整句）",\n'
            '        "看点二：精炼判断（24-40字，完整句）",\n'
            '        "看点三：精炼判断（24-40字，完整句）"\n'
            "      ]\n"
            "    }\n"
            "  ],\n"
            '  "closing_note": "尾页编者按/一句留白思考（严格 18-38 字，完整句号收尾）"\n'
            "}\n"
            "注意：\n"
            "- pages 长度必须为 2~5（推荐 3 页，复杂大事件可用 4~5 页，绝对不超过 5 页）。\n"
            "- 如果有 4 或 5 页，中间页可以像第 2 页那样继续从不同维度（如国际对比、资本市场反应、反方质疑）深度展开。\n"
            "- 严格控制每段字数在建议区间内，确保单页排版美观完整、不溢出不截断。"
        ),
    )

    if not payload or not isinstance(payload, dict):
        return None
    if payload.get("has_new_topic") is False:
        print("[Deep Read] AI judged no worthy new topic right now; keeping previous edition.")
        return {"keep_previous": True}

    raw_pages = payload.get("pages")
    if not isinstance(raw_pages, list) or len(raw_pages) < 1:
        return None

    # Sanitize & enforce strict character budgets so zero text ever clips or shows "..."
    clean_pages: list[dict[str, Any]] = []
    for idx, pg in enumerate(raw_pages[:MAX_DEEP_PAGES]):
        if not isinstance(pg, dict):
            continue
        is_first = idx == 0
        max_para_units = 108.0 if is_first else 128.0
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
                "role": fit_complete_text(str(eb.get("role", "深度视角")), 16.0) or "深度视角",
                "quote": fit_complete_text(str(eb.get("quote", "")), 92.0, is_sentence=True),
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
                    str(pg.get("section_title", f"0{idx + 1} · 深度拆解")), 20.0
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
        "category": fit_complete_text(str(payload.get("category", "深度专题")), 8.0) or "深度专题",
        "title": fit_complete_text(str(payload.get("title", "今日热点深度解读")), 24.0),
        "short_title": fit_complete_text(str(payload.get("short_title", "热点深度解读")), 14.0),
        "lead_summary": fit_complete_text(str(payload.get("lead_summary", "")), 92.0, is_sentence=True),
        "pages": clean_pages[:MAX_DEEP_PAGES],
        "closing_note": fit_complete_text(
            str(payload.get("closing_note", "")).strip('“”" '), 42.0, is_sentence=True
        )
        or "穿透表象看清结构，才算真正读懂一个时代的新闻。",
    }


def _build_deep_page_html(
    now: datetime,
    article: dict[str, Any],
    page_idx: int,
    total_pages: int,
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
          <div class="bb-head">● 核心看点与要点提炼</div>
          {items}
        </div>
        """

    if is_first:
        header_html = f"""
        <header class="cover-card">
          <div class="top-meta">
            <span class="cat-pill">◆ {esc(article['category'])}</span>
            <span class="pg-tag">深度专题 · {page_idx + 1} / {total_pages}</span>
          </div>
          <h1 class="main-title">{esc(article['title'])}</h1>
          <div class="lead-box">
            <div class="lead-label">核心导读 · {now.strftime('%m.%d %H:%M')}</div>
            <div class="lead-txt">{esc(article['lead_summary'])}</div>
          </div>
        </header>
        """
    else:
        header_html = f"""
        <header class="run-head">
          <span class="rh-left">◆ 深度专题 · {esc(article['short_title'])}</span>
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
          <span>专题未完待续 · 深度解读第 {page_idx + 1} / {total_pages} 页</span>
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
    gap: 11px;
  }}

  /* Cover Header (Page 1 only) */
  .cover-card {{
    background: #ffffff;
    border: 2px solid #000;
    border-top: 6px solid #000;
    border-radius: 12px;
    padding: 12px 16px 13px 16px;
    flex-shrink: 0;
  }}
  .top-meta {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 9px;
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
    letter-spacing: 0.6px;
  }}
  .main-title {{
    font-family: "Noto Serif CJK SC", "Source Han Serif SC", "Noto Sans CJK SC", serif;
    font-size: 25px;
    font-weight: 900;
    line-height: 1.28;
    color: #000;
    margin-bottom: 10px;
  }}
  .lead-box {{
    background: #f5f5f5;
    border-left: 5px solid #000;
    border-radius: 0 7px 7px 0;
    padding: 9px 12px;
  }}
  .lead-label {{
    font-size: 11px;
    font-weight: 800;
    color: #444;
    letter-spacing: 0.8px;
    margin-bottom: 4px;
  }}
  .lead-txt {{
    font-size: 14.5px;
    font-weight: 600;
    line-height: 1.5;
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
    letter-spacing: 0.5px;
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
    padding: 15px 18px;
    display: flex;
    flex-direction: column;
    justify-content: flex-start;
    gap: 13px;
    min-height: 0;
  }}
  .sec-title {{
    font-size: 18px;
    font-weight: 900;
    color: #000;
    padding-bottom: 7px;
    border-bottom: 1.5px solid #cccccc;
    letter-spacing: 0.4px;
  }}
  .para {{
    font-family: "Noto Serif CJK SC", "Source Han Serif SC", "Noto Sans CJK SC", serif;
    font-size: 18.5px;
    font-weight: 500;
    line-height: 1.72;
    color: #111111;
    text-align: justify;
    text-indent: 2em;
  }}

  /* Expert / Unique Perspective Callout */
  .expert-box {{
    background: #f5f5f5;
    border: 2px solid #000;
    border-left: 6px solid #000;
    border-radius: 8px;
    padding: 12px 14px;
    margin-top: auto;
  }}
  .eb-head {{
    font-size: 13px;
    font-weight: 900;
    color: #000;
    letter-spacing: 0.6px;
    margin-bottom: 6px;
  }}
  .eb-quote {{
    font-size: 16.5px;
    font-weight: 600;
    line-height: 1.6;
    color: #111;
    text-align: justify;
  }}

  /* Key Takeaways Box (Final Page) */
  .bullet-box {{
    background: #f7f7f7;
    border: 1.8px solid #000;
    border-radius: 9px;
    padding: 12px 14px;
    display: flex;
    flex-direction: column;
    gap: 10px;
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
    font-size: 15px;
    font-weight: 600;
    line-height: 1.48;
    color: #111;
  }}

  /* Footer */
  .cont-bar {{
    background: #f5f5f5;
    border: 2px solid #000;
    border-radius: 10px;
    padding: 10px 15px;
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
    padding: 10px 15px;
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
    line-height: 1.45;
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


def _pillow_fallback_deep_page(article: dict[str, Any], page_idx: int, total_pages: int) -> Image.Image:
    img, draw = new_canvas(bg=255)
    pg = article["pages"][page_idx]
    draw.rectangle([20, 42, KINDLE_WIDTH - 20, 780], outline=10, width=2)
    draw.text((36, 58), f"深度专题 ({page_idx + 1}/{total_pages}) · {article['short_title']}", font=load_font(20, bold=True), fill=0)
    y = 104
    draw.text((36, y), pg["section_title"], font=load_font(22, bold=True), fill=0)
    y += 42
    for p in pg["paragraphs"]:
        y = draw_wrapped_text(draw, p, (36, y), font=load_font(17), max_width=528, fill=20, line_spacing=10, max_lines=7) + 16
    return img


def generate_deep_read_deck(
    now: datetime,
    weather: WeatherInfo,
    ai: AIClient,
    out_dir: Path,
) -> list[str]:
    """Generate 1..5 deep-read PNGs into out_dir (deep_1.png .. deep_K.png).

    If no worthy new topic is found or AI is unavailable, preserves the previous
    edition's PNGs and returns their filenames!
    """
    _ = weather
    out_dir.mkdir(parents=True, exist_ok=True)
    prev_meta = _load_prev_meta(out_dir)
    prev_pages = _existing_deep_pages(out_dir, prev_meta)
    prev_topic = str(prev_meta.get("title") or "").strip()

    raw_news = fetch_trending_news(max_items=45)
    article = _curate_deep_read(ai, now, raw_news, prev_topic=prev_topic)

    if article is None or article.get("keep_previous"):
        if prev_pages:
            print(f"[Deep Read] Preserved previous edition ({len(prev_pages)} pages): {prev_topic or prev_pages}")
            return prev_pages
        print("[Deep Read] No new topic and no previous edition cached; skipping deep read pages.")
        return []

    pages_data = article["pages"][:MAX_DEEP_PAGES]
    total_pages = len(pages_data)
    rendered_imgs: list[Image.Image] = []

    for idx in range(total_pages):
        html_doc = _build_deep_page_html(now, article, idx, total_pages)
        img = render_html_to_kindle_image(html_doc)
        if img is None:
            img = _pillow_fallback_deep_page(article, idx, total_pages)
        rendered_imgs.append(img)

    # Save new deep_1.png .. deep_K.png and remove any stale excess deep_*.png from a longer prior edition
    saved_names: list[str] = []
    for idx, img in enumerate(rendered_imgs, start=1):
        fname = f"deep_{idx}.png"
        save_kindle_png(img, out_dir / fname)
        saved_names.append(fname)
        print(f"[Deep Read] Saved page {idx}/{total_pages} -> {out_dir / fname}")

    for stale in out_dir.glob("deep_*.png"):
        if stale.name not in saved_names:
            try:
                stale.unlink()
                print(f"[Deep Read] Removed stale page -> {stale.name}")
            except OSError:
                pass

    meta_payload = {
        "title": article["title"],
        "short_title": article["short_title"],
        "category": article["category"],
        "updated_at": now.strftime("%Y-%m-%d %H:%M"),
        "pages": saved_names,
    }
    (out_dir / META_FILENAME).write_text(
        json.dumps(meta_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"[Deep Read] Updated topic '{article['title']}' ({len(saved_names)} pages)")
    return saved_names
