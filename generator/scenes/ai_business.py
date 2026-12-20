"""Column 3: AI Commercial Product Teardown & Playbook for Chinese Builders
(`biz_1..K.png` + `biz_ai_meta.json`, 1 to 5 pages max).

Combines live global AI news + breakout GitHub AI ecosystems to analyze ONE real
AI commercial product / monetization pattern and lay out concrete, grounded
execution paths for Chinese indie hackers & small teams (both domestic & overseas).
If no worthy new case arises (or API fails), preserves the previous edition intact.
"""

from datetime import datetime
from pathlib import Path
from typing import Any

from generator.ai_client import AIClient
from generator.github_trending import fetch_trending_ai_repos
from generator.news import fetch_trending_news
from generator.scenes.deep_read import (
    existing_serial_pages,
    load_serial_meta,
    render_and_save_serial,
    sanitize_serial_article,
    should_skip_serial_refresh,
)

META_FILENAME = "biz_ai_meta.json"


def _curate_ai_business(
    ai: AIClient,
    now: datetime,
    raw_news: list[dict],
    repos: list[dict],
    prev_product: str,
    history: list[str],
) -> tuple[dict[str, Any] | None, str]:
    if not ai.api_key:
        return None, ""

    news_lines = "\n".join(f"- [{n['source']}] {n['title']}" for n in raw_news[:25])
    repo_lines = "\n".join(
        f"- {r['full_name']} (★{r['stars']}): {r['description']}" for r in repos[:10]
    )

    covered = list(history[-10:])
    if prev_product and prev_product not in covered:
        covered.append(prev_product)
    prev_hint = (
        f"最近几期已经分析过的 AI 商业产品/赛道有：{', '.join(covered)}。请务必切入一个**全新的真实 AI 商业产品或垂直变现模式**；"
        "如果结合今日资讯没有发现足够有新意的商业切入点，且距离上期很近，可返回 `{\"has_new_topic\": false}` 维持上一期。"
        if covered
        else "这是首期「AI 商业产品拆解与国人落地方案」专栏，请务必精选一个高共鸣、可验证、小团队真正能赚到钱的 AI 商业产品/垂直赛道进行深度拆解。"
    )

    payload = ai.generate_json(
        system_prompt=(
            "你是拥有成功 AI 出海与国内商业化实战经验的产品合伙人兼独立开发者导师。"
            "你不讲空洞的大厂宏大叙事，只拆解真实的 AI 商业产品如何让用户掏钱（定价、留存、获客、毛利账），"
            "并专门给出**国人个人开发者 / 2-5 人小团队可实操落地的方案**（包括国内合规/微信生态、出海 Stripe/SEO/社媒冷启动、避坑指南）。"
            "因为画报展示在 Kindle 上无法点击，所有句子必须精炼完整，严禁省略号。"
        ),
        user_prompt=(
            f"当前时间：{now.strftime('%Y年%m月%d日 %H:%M')}。\n"
            f"{prev_hint}\n\n"
            f"今日 AI 与科技商业风向参考：\n{news_lines}\n\n"
            f"今日 GitHub 热门 AI 工具灵感参考：\n{repo_lines}\n\n"
            "请精选 **1 个** 极具启发性的 AI 商业产品案例或垂直变现赛道（可以是当红 AI 工具、垂类 Agent SaaS、AI 内容工作流、AI 效率插件或软硬件结合），"
            "拆解其商业闭环并给出国人可落地的实操路径，输出 **2 到 4 页（最多不超过 5 页）**，严格返回 JSON：\n"
            "{\n"
            '  "has_new_topic": true,\n'
            '  "product_key": "案例/赛道简短标识（如：AI垂类简历与面试SaaS / AI游戏资产工作流）",\n'
            '  "category": "AI商业化 / 出海SaaS / 垂类变现 / 独立开发（4字内）",\n'
            '  "title": "主标题：产品/模式 + 商业核心洞察（严格 12-22 字，无省略号）",\n'
            '  "short_title": "页眉短标题（6-12字）",\n'
            '  "sub_badge": "模式：订阅/按次 · 路径：出海/国内 · 门槛：1-3人（严格32字内）",\n'
            '  "lead_summary": "一句话讲清这个 AI 产品凭什么让人持续付费，以及对国人团队的启发（严格 52-78 字，完整句号收尾）",\n'
            '  "bullet_heading": "国人小团队 3 步 MVP 落地清单",\n'
            '  "pages": [\n'
            "    {\n"
            '      "section_title": "01 · 商业模式拆解：为什么用户愿买单（6-16字）",\n'
            '      "paragraphs": ["第1段（68-94字，核心痛点、目标付费人群与定价结构）", "第2段（68-94字，为什么不是一次性玩具，如何做留存与复购）"],\n'
            '      "expert_box": null,\n'
            '      "bullets": []\n'
            "    },\n"
            "    {\n"
            '      "section_title": "02 · 护城河、成本账与增长飞轮（6-16字）",\n'
            '      "paragraphs": ["第1段（78-110字，API 成本控制、工作流壁垒与数据沉淀）", "第2段（78-110字，海外或国内真实冷启动获客路径与转化技巧）"],\n'
            '      "expert_box": {\n'
            '        "role": "一线 AI 商业化操盘手视角",\n'
            '        "quote": "直击要害的反常识商业提醒或常见死法避坑（52-78字，完整句号收尾）"\n'
            "      },\n"
            '      "bullets": []\n'
            "    },\n"
            "    {\n"
            '      "section_title": "03 · 国人团队可落地的差异化方案（6-16字）",\n'
            '      "paragraphs": ["1段具体讲国人如何结合供应链/运营/工程优势切入（出海收款与合规，或国内小红书/微信生态垂直变现，82-112字）"],\n'
            '      "expert_box": null,\n'
            '      "bullets": [\n'
            '        "切入点：2周内能做出的极简MVP功能（24-38字）",\n'
            '        "冷启动：首批100个种子付费用户从哪来（24-38字）",\n'
            '        "变现与避坑：定价策略与合规/成本红线（24-38字）"\n'
            "      ]\n"
            "    }\n"
            "  ],\n"
            '  "closing_note": "尾页商业金句（严格 18-38 字，完整句号收尾）"\n'
            "}\n"
            "注意：pages 长度必须为 2~5（推荐 3 页，复杂商业拆解可 4~5 页，绝不超过 5 页）。"
        ),
    )

    if not payload or not isinstance(payload, dict):
        return None, ""
    if payload.get("has_new_topic") is False:
        return {"keep_previous": True}, ""

    product_key = str(payload.get("product_key") or "").strip()
    article = sanitize_serial_article(
        payload,
        default_category="AI商业化",
        default_title="AI 商业产品拆解与落地",
        default_short="AI 商业落地",
        default_closing="技术红利只是入场券，把工作流嵌入真实付费场景才是护城河。",
    )
    return article, product_key


def generate_ai_business_deck(
    now: datetime,
    ai: AIClient,
    out_dir: Path,
) -> list[str]:
    prev_meta = load_serial_meta(out_dir, META_FILENAME)
    prev_pages = existing_serial_pages(out_dir, "biz", prev_meta)
    prev_product = str(prev_meta.get("product_key") or prev_meta.get("title") or "").strip()
    history = prev_meta.get("history") if isinstance(prev_meta.get("history"), list) else []

    skip, reason = should_skip_serial_refresh(now, prev_meta, prev_pages)
    if skip:
        print(f"[AI 商业落地] Cooldown active ({reason}); reusing {len(prev_pages)} pages (0 tokens).")
        return prev_pages

    raw_news = fetch_trending_news(max_items=25)
    repos = fetch_trending_ai_repos(now, max_items=10)
    article, product_key = _curate_ai_business(
        ai, now, raw_news, repos, prev_product=prev_product, history=history
    )

    if article is None or article.get("keep_previous"):
        if prev_pages:
            print(f"[AI 商业落地] Preserved previous edition ({len(prev_pages)} pages): {prev_product or prev_pages}")
            return prev_pages
        print("[AI 商业落地] No new case and no previous edition cached; skipping.")
        return []

    return render_and_save_serial(
        now=now,
        article=article,
        out_dir=out_dir,
        prefix="biz",
        meta_filename=META_FILENAME,
        series_label="AI 商业落地",
        prev_meta=prev_meta,
        history_key=product_key or article["title"],
        extra_meta={"product_key": product_key},
    )
