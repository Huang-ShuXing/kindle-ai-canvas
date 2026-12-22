"""Column 2: Concise 2-Page GitHub AI Hot & High-Star Project Briefing
(`gh_1..K.png` + `gh_ai_meta.json`, 2 pages default, max 5).

Upgrades in v2:
- Pulls from 3 tiers: breakout newcomers (<35d), rising mid-term (<180d), AND evergreen
  blockbusters (10,000+ stars, actively maintained).
- Hard-filters ALL previously covered repos in Python BEFORE sending candidates to AI
  so repeats are impossible.
- Razor-sharp 2-page format: cuts all filler and explains ONLY what matters most.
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
) -> tuple[dict[str, Any] | None, str]:
    if not ai.api_key or not repos:
        return None, ""

    def _fmt_repo_line(r: dict) -> str:
        prio = r.get("priority", 1)
        tag = "优先·近10天热门" if prio == 1 else ("次选·近3月热点" if prio == 2 else "兜底·高星顶流")
        gain = f" ({r['stars_period']})" if r.get("stars_period") else ""
        return (
            f"- [{tag} | {r['tier']}] {r['full_name']} | ★{_fmt_stars(r['stars'])}{gain} | "
            f"{r['language']} | {r['description']}"
        )

    repo_lines = "\n".join(_fmt_repo_line(r) for r in repos[:18])

    payload = ai.generate_json(
        system_prompt=(
            "你是极度惜字如金的资深开源架构师。读者在 6 寸 Kindle 墨水屏上只有 1 分钟阅读时间，"
            "因此严禁任何假大空铺垫、官话套话（如'标志着''赋能''生态闭环'等），"
            "必须用最直白精炼的大白话把项目的核心原理、真正价值和最大局限讲透，绝不编造仓库不存在的功能，绝不出现省略号。"
        ),
        user_prompt=(
            f"当前时间：{now.strftime('%Y年%m月%d日 %H:%M')}。\n"
            "以下候选仓库已经自动排除了历史写过的所有旧项目，并按时间热度分为三档：\n"
            f"{repo_lines}\n\n"
            "【选品铁律】：\n"
            "1. 严格优先从【优先·近10天热门】中挑选本周上升最快、讨论度高且真正有技术或实用看点的 1 个 AI 项目（跳过纯 awesome 列表/搬运文档/水项目）；\n"
            "2. 只有当【优先·近10天热门】为空或确实没有值得细讲的硬核项目时，才退而求其次从【次选·近3月热点】或【兜底·高星顶流】中选 1 个！\n"
            "请严格精炼为 **2 页** 说透（绝不凑字数），返回 JSON：\n"
            "{\n"
            '  "has_new_topic": true,\n'
            '  "repo_full_name": "严格从上面列表选一个 owner/repo",\n'
            '  "category": "开源AI / Agent / 效率工具 / 大模型（4字内）",\n'
            '  "title": "项目名：一句话直说它是什么（严格 12-20 字，无省略号）",\n'
            '  "short_title": "页眉短名（6-12字）",\n'
            '  "lead_summary": "一句话讲透它干嘛用、凭什么拿到这么多星（严格 45-70 字，句号收尾）",\n'
            '  "bullet_heading": "3 句话看懂上手与避坑",\n'
            '  "pages": [\n'
            "    {\n"
            '      "section_title": "01 · 解决什么痛点 & 核心原理（6-14字）",\n'
            '      "paragraphs": [\n'
            '        "第1段（65-95字）：直白说清以前怎么做很麻烦，它用什么具体方式解决了。",\n'
            '        "第2段（65-95字）：拆解它最硬核的技术/架构亮点（用了什么核心技术、为什么比竞品好用）。"\n'
            "      ],\n"
            '      "expert_box": null,\n'
            '      "bullets": []\n'
            "    },\n"
            "    {\n"
            '      "section_title": "02 · 真实适用场景与局限（6-14字）",\n'
            '      "paragraphs": [\n'
            '        "1段干货（75-108字）：明确指出哪类人/项目用它最省事，以及它当前的明显短板或别踩的坑。"\n'
            "      ],\n"
            '      "expert_box": {\n'
            '        "role": "工程师直白锐评",\n'
            '        "quote": "一句不客气的含金量判断：值不值得学/上生产、跟主流方案比赢在哪（45-72字，句号收尾）"\n'
            "      },\n"
            '      "bullets": [\n'
            '        "最适合：具体1个高频实用场景（20-34字）",\n'
            '        "怎么用：最快体验或二开切入点（20-34字）",\n'
            '        "局限坑点：明确指出1个真实限制（20-34字）"\n'
            "      ]\n"
            "    }\n"
            "  ],\n"
            '  "closing_note": "一句浓缩结论（16-34字，句号收尾）"\n'
            "}"
        ),
    )

    if not payload or not isinstance(payload, dict):
        return None, ""
    if payload.get("has_new_topic") is False:
        return {"keep_previous": True}, ""

    chosen_repo = str(payload.get("repo_full_name") or "").strip()
    matched = next((r for r in repos if r["full_name"].lower() == chosen_repo.lower()), None)
    if matched:
        gain = f"({matched['stars_period']})" if matched.get("stars_period") else ""
        payload["sub_badge"] = (
            f"★{_fmt_stars(matched['stars'])}{gain} · {matched['language']} · {matched['tier']} · {matched['full_name']}"
        )
        chosen_repo = matched["full_name"]

    article = sanitize_serial_article(
        payload,
        default_category="开源AI",
        default_title="GitHub AI 热门项目速读",
        default_short="GitHub AI 项目",
        default_closing="好工具不在概念多炫，而在能不能直接省掉你每天半小时重复劳动。",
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

    exclude_list = list(history)
    if prev_repo and prev_repo not in exclude_list:
        exclude_list.append(prev_repo)

    repos = fetch_trending_ai_repos(now, max_items=20, exclude_repos=exclude_list)
    if not repos:
        if prev_pages:
            print("[GitHub AI] All fetched repos already covered; preserving previous edition.")
            return prev_pages
        return []

    article, chosen_repo = _curate_github_ai(ai, now, repos)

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
