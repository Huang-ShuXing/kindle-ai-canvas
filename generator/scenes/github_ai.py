"""Column 2: GitHub AI Hot Project Deep-Dive (`gh_1..K.png` + `gh_ai_meta.json`, 1 to 5 pages max).

Fetches live breakout GitHub AI/LLM/Agent repositories and renders a multi-page
technical & product teardown. If no worthy new repo appears (or API fails), keeps
the previous edition intact.
"""

from datetime import datetime
from pathlib import Path
from typing import Any

from generator.ai_client import AIClient
from generator.github_trending import fetch_trending_ai_repos
from generator.scenes.deep_read import (
    existing_serial_pages,
    load_serial_meta,
    render_and_save_serial,
    sanitize_serial_article,
    should_skip_serial_refresh,
)

META_FILENAME = "gh_ai_meta.json"


def _fmt_stars(stars: int) -> str:
    if stars >= 1000:
        return f"{stars / 1000:.1f}k"
    return str(stars)


def _curate_github_ai(
    ai: AIClient,
    now: datetime,
    repos: list[dict],
    prev_repo: str,
    history: list[str],
) -> tuple[dict[str, Any] | None, str]:
    if not ai.api_key or not repos:
        return None, ""

    repo_lines = "\n".join(
        f"- {r['full_name']} | ★{_fmt_stars(r['stars'])} | {r['language']} | {r['license']} | 创建:{r['created_at']} | {r['description']}"
        for r in repos[:16]
    )
    covered = list(history[-8:])
    if prev_repo and prev_repo not in covered:
        covered.append(prev_repo)
    prev_hint = (
        f"最近几期已经解读过的 GitHub 项目有：{', '.join(covered)}。请务必挑选一个**未解读过的、近期最火或最具技术启发性的新 AI 开源项目**；"
        "如果候选列表里全是已解读过的旧项目或没有值得深度剖析的新亮点，请直接返回 `{\"has_new_topic\": false}` 以维持上一期展示。"
        if covered
        else "这是首期 GitHub AI 热门项目专栏，请务必从候选列表中挑选最爆火或最具启发性的 1 个项目进行深度解读。"
    )

    payload = ai.generate_json(
        system_prompt=(
            "你是顶级开源架构师与 AI 工程专栏主编，擅长从 GitHub 热门 AI 开源项目中看穿其真正解决的工程痛点、"
            "底层架构巧妙之处、适用边界与二次开发价值。所有句子必须精炼完整，严禁省略号，不要编造仓库里不存在的虚假版本号。"
        ),
        user_prompt=(
            f"当前时间：{now.strftime('%Y年%m月%d日 %H:%M')}。\n"
            f"{prev_hint}\n\n"
            f"以下是实时抓取的 GitHub AI 热门/飙升项目列表：\n{repo_lines}\n\n"
            "请从中精选 **1 个** 最值得开发者与产品人了解的 AI 热门开源项目，输出 **2 到 4 页（最多不超过 5 页）** 深度解读，严格返回 JSON：\n"
            "{\n"
            '  "has_new_topic": true,\n'
            '  "repo_full_name": "所选仓库完整名，如 owner/repo（必须严格来自上面列表）",\n'
            '  "category": "开源AI / Agent / 开发工具 / 多模态（4字内）",\n'
            '  "title": "主标题：项目名 + 一句话核心定位（严格 12-22 字，无省略号）",\n'
            '  "short_title": "页眉短标题（如项目短名，6-12字）",\n'
            '  "sub_badge": "★星标 · 语言 · 协议 · owner/repo（严格32字内）",\n'
            '  "lead_summary": "一句话讲清它为什么在 GitHub 爆火及核心价值（严格 52-78 字，完整句号收尾）",\n'
            '  "bullet_heading": "实操上手与二开建议",\n'
            '  "pages": [\n'
            "    {\n"
            '      "section_title": "01 · 它到底解决了什么痛点（6-14字）",\n'
            '      "paragraphs": ["第1段（68-94字，交代痛点与传统方案局限）", "第2段（68-94字，该项目如何破局）"],\n'
            '      "expert_box": null,\n'
            '      "bullets": []\n'
            "    },\n"
            "    {\n"
            '      "section_title": "02 · 核心架构与技术亮点（6-14字）",\n'
            '      "paragraphs": ["第1段（78-110字，拆解技术路线、语言选型与设计哲学）", "第2段（78-110字，分析优势与当前的局限/坑点）"],\n'
            '      "expert_box": {\n'
            '        "role": "开源架构师视角 / 一线开发者锐评",\n'
            '        "quote": "客观犀利的技术含金量判断与选型建议（52-78字，完整句号收尾）"\n'
            "      },\n"
            '      "bullets": []\n'
            "    },\n"
            "    {\n"
            '      "section_title": "03 · 落地场景与二次开发机会（6-14字）",\n'
            '      "paragraphs": ["1段分析谁最适合用它、能衍生出什么实用工具或工作流（80-112字）"],\n'
            '      "expert_box": null,\n'
            '      "bullets": [\n'
            '        "适用场景：精炼描述（24-38字）",\n'
            '        "二开方向：精炼描述（24-38字）",\n'
            '        "避坑提示：精炼描述（24-38字）"\n'
            "      ]\n"
            "    }\n"
            "  ],\n"
            '  "closing_note": "尾页编者点评（严格 18-38 字，完整句号收尾）"\n'
            "}\n"
            "注意：pages 长度必须为 2~5（推荐 3 页，复杂项目可 4~5 页，绝不超过 5 页）。"
        ),
    )

    if not payload or not isinstance(payload, dict):
        return None, ""
    if payload.get("has_new_topic") is False:
        return {"keep_previous": True}, ""

    chosen_repo = str(payload.get("repo_full_name") or "").strip()
    # Match exact live star/lang metadata if available so sub_badge is 100% factual
    matched = next((r for r in repos if r["full_name"].lower() == chosen_repo.lower()), None)
    if matched:
        payload["sub_badge"] = (
            f"★{_fmt_stars(matched['stars'])} · {matched['language']} · {matched['license']} · {matched['full_name']}"
        )
        chosen_repo = matched["full_name"]

    article = sanitize_serial_article(
        payload,
        default_category="开源AI",
        default_title="GitHub AI 热门项目解读",
        default_short="GitHub AI 项目",
        default_closing="看懂开源社区的星标流向，往往能提前半年看见下一代产品形态。",
    )
    return article, chosen_repo


def generate_github_ai_deck(
    now: datetime,
    ai: AIClient,
    out_dir: Path,
) -> list[str]:
    prev_meta = load_serial_meta(out_dir, META_FILENAME)
    prev_pages = existing_serial_pages(out_dir, "gh", prev_meta)
    prev_repo = str(prev_meta.get("repo") or "").strip()
    history = prev_meta.get("history") if isinstance(prev_meta.get("history"), list) else []

    skip, reason = should_skip_serial_refresh(now, prev_meta, prev_pages)
    if skip:
        print(f"[GitHub AI] Cooldown active ({reason}); reusing {len(prev_pages)} pages (0 tokens).")
        return prev_pages

    repos = fetch_trending_ai_repos(now, max_items=18)
    article, chosen_repo = _curate_github_ai(ai, now, repos, prev_repo=prev_repo, history=history)

    if article is None or article.get("keep_previous"):
        if prev_pages:
            print(f"[GitHub AI] Preserved previous edition ({len(prev_pages)} pages): {prev_repo or prev_pages}")
            return prev_pages
        print("[GitHub AI] No new repo and no previous edition cached; skipping.")
        return []

    return render_and_save_serial(
        now=now,
        article=article,
        out_dir=out_dir,
        prefix="gh",
        meta_filename=META_FILENAME,
        series_label="GitHub AI",
        prev_meta=prev_meta,
        history_key=chosen_repo or article["title"],
        extra_meta={"repo": chosen_repo},
    )
