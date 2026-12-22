"""Column 3: Grounded 2-Page AI Commercialization & China-Executable Playbook
(`biz_1..K.png` + `biz_ai_meta.json`, 2 pages default, max 5).

Upgrades in v2:
- Completely decouples from raw GitHub dev toys (no more forcing a Rust 3D engine into a fake "$49 SaaS").
- Uses real commercial news + Show HN real products + rotating concrete China-executable tracks
  (domestic B2B micro-services, WeChat/Xiaohongshu vertical tools, cross-border e-commerce AI,
  and teardowns of REAL proven revenue-generating AI products).
- Strictly bans vague boilerplate ("Stripe subscription + control API cost") and forces concrete:
  who pays, exact price point, exact first-100-customer channel, 2-week build stack, and fatal trap.
- Crisp 2-page briefing format!
"""

from datetime import datetime
from pathlib import Path
from typing import Any

from generator.ai_client import AIClient
from generator.github_trending import fetch_show_hn_products
from generator.news import fetch_trending_news
from generator.scenes.deep_read import (
    existing_serial_pages,
    load_serial_meta,
    render_and_save_serial,
    sanitize_serial_article,
    should_skip_serial_refresh,
)

META_FILENAME = "biz_ai_meta.json"

# Concrete, proven monetization tracks that Chinese indie builders / 1-3 person teams can actually execute
CHINA_EXECUTABLE_TRACKS = [
    (
        "国内小B代部署",
        "给外贸工厂/律所/教培/电商小公司用 Dify/Coze/飞书/企微搭建私有知识库或AI客服，按项目收 5000–30000 元实施费 + 年维护费（不拼融资、现金流极好）",
    ),
    (
        "小红书与抖音电商提效",
        "聚焦中小淘宝/拼多多/抖店卖家：AI 服装模特换装商拍、高转化详情页批量生成、带货口播脚本与数字人混剪（按张/按月低客单高频收款，闲鱼/小红书即可获客）",
    ),
    (
        "微信生态垂直轻工具",
        "微信小程序/公众号闭环：如体检报告白话解读、求职简历针对性改写+模拟面试、娃的错题本/个性绘本、婚恋/装修避坑合同审查（微信支付天然转化率高）",
    ),
    (
        "外贸与跨境AI获客",
        "帮助中国出海工厂与亚马逊/独立站卖家做：多语种产品短视频本地化配音、海外社媒自动矩阵、英文询盘自动跟进与报价单生成（直击外贸老板刚需，客单价高）",
    ),
    (
        "真实海外高收入标杆拆解",
        "只拆解真实存在且已验证赚大钱的 AI 产品（如 Cal AI 拍照算热量、Plaud AI 录音卡片、PhotoAI、Gamma PPT、Cursor、ElevenLabs、Perplexity、Lovable 等），讲清国人如何切细分市场复刻",
    ),
    (
        "垂直行业AI信息差/报告",
        "利用 AI 每天自动抓研报/招投标/专利/行业政策，做成垂直付费社群、飞书多维表格知识库或定制周报（如招投标信息筛选、跨境选品雷达、A股公告提炼，1人即可运营）",
    ),
    (
        "个人副业与技能变现",
        "用现成 AI 工具把传统高价外包变快：如帮小红书博主做视觉模板、帮传统企业做宣传片/配音、帮毕业生/职场人做定制PPT与数据分析，用交付结果收费而非卖软件",
    ),
    (
        "出海垂直小工具(SEO/痛点)",
        "避开大厂正面战场，专攻海外极细分长尾需求（如 PDF/音频转格式、特定职业文书/报价单、小语种配音字幕、Shopify/Chrome 极简插件），靠 SEO + 一次性买断或低价订阅稳定躺赚",
    ),
]


def _pick_track(now: datetime, history: list[str]) -> tuple[str, str]:
    idx = (int(now.strftime("%Y%m%d")) + len(history)) % len(CHINA_EXECUTABLE_TRACKS)
    return CHINA_EXECUTABLE_TRACKS[idx]


def _curate_ai_business(
    ai: AIClient,
    now: datetime,
    raw_news: list[dict],
    show_hn: list[dict],
    history: list[str],
) -> tuple[dict[str, Any] | None, str]:
    if not ai.api_key:
        return None, ""

    track_name, track_desc = _pick_track(now, history)
    news_lines = "\n".join(f"- [{n['source']}] {n['title']}" for n in raw_news[:18])
    hn_lines = "\n".join(f"- [ShowHN ▲{p['score']}] {p['title']}" for p in show_hn[:8])
    covered_str = "、".join(history[-20:]) if history else "无"

    payload = ai.generate_json(
        system_prompt=(
            "你是一位真刀真枪赚过钱的中国独立开发者与 AI 商业化实战顾问。"
            "你的读者是想真正靠 AI 赚到第一桶金的国人（个人/1-3人小团队），极度讨厌假大空的咨询报告和万金油套话。"
            "【绝对禁令】：\n"
            "1. 严禁虚构不存在的极客玩具 SaaS，严禁把每期都写成'每月19美元订阅+Stripe出海+控API成本'的套路模板！\n"
            "2. 必须说人话、讲实操：具体谁掏钱、收多少钱（人民币/美元）、用什么现成工具7-14天做出来、第一批客户去哪个具体平台怎么拉、最容易死在哪一步！\n"
            "3. 极致精炼，2页讲透最核心的商业逻辑与落地打法，严禁废话，严禁省略号。"
        ),
        user_prompt=(
            f"当前时间：{now.strftime('%Y年%m月%d日 %H:%M')}。\n"
            f"本期指定切入方向：【{track_name}】—— {track_desc}\n"
            f"历史已写过的案例（绝对禁止重复）：{covered_str}\n\n"
            f"可结合参考的今日真实商业/产品动态（有相关就借势，不相关则专注本期方向里的真实成熟案例，切勿硬凑）：\n"
            f"{news_lines}\n{hn_lines}\n\n"
            "请围绕本期切入方向，挑选 **1 个具体、真实可验证、国人个人或小团队真能落地的细分业务/产品**，严格精炼为 **2 页** 硬核指南，返回 JSON：\n"
            "{\n"
            '  "has_new_topic": true,\n'
            '  "product_key": "简短唯一标识（中文，如：外贸工厂AI询盘与多语种建站代运营）",\n'
            '  "category": "4字标签（如：国内落地 / 副业变现 / 小B服务 / 标杆拆解 / 跨境提效）",\n'
            '  "title": "直白有力的主标题（严格 12-20 字，一看就懂赚什么钱，无省略号）",\n'
            '  "short_title": "页眉短名（6-12字）",\n'
            '  "sub_badge": "客单价：xxx · 获客：xxx · 团队：1-2人（严格32字内，给具体数字和平台名！）",\n'
            '  "lead_summary": "一句话讲透这个生意卖什么、谁刚需买单、为什么国人小团队能做（严格 48-74 字，句号收尾）",\n'
            '  "bullet_heading": "本周就能动手的 3 步实操",\n'
            '  "pages": [\n'
            "    {\n"
            '      "section_title": "01 · 生意怎么跑通：谁掏钱 & 怎么定价（6-16字）",\n'
            '      "paragraphs": [\n'
            '        "第1段（65-95字）：讲清具体目标客户是谁、交付什么成品（不是卖AI聊天框）、单价收多少（具体金额区间）以及毛利空间。",\n'
            '        "第2段（65-95字）：为什么客户愿意花这个钱而不是自己用豆包/ChatGPT？点出真正的溢价来源（省时间/懂行业/包结果/合规交付）。"\n'
            "      ],\n"
            '      "expert_box": null,\n'
            '      "bullets": []\n'
            "    },\n"
            "    {\n"
            '      "section_title": "02 · 国人落地路径：怎么拼产品 & 找客户（6-16字）",\n'
            '      "paragraphs": [\n'
            '        "1段实操干货（78-110字）：具体说清用什么现成开源/低代码工具（如Dify/Coze/小程序/飞书/ComfyUI等）快速拼出交付能力，以及第一批种子客户去哪找（如小红书/闲鱼/行业群/外贸展/SEO）。"\n'
            "      ],\n"
            '      "expert_box": {\n'
            '        "role": "实战避坑 · 最大死穴",\n'
            '        "quote": "一针见血点出做这个方向90%新手死在哪一步（如获客贵/只买一次/售后重/合规红线），怎么绕开（48-76字，句号收尾）"\n'
            "      },\n"
            '      "bullets": [\n'
            '        "第1步验证：零代码先卖3单的方法（22-36字）",\n'
            '        "第2步交付：低成本固化工作流（22-36字）",\n'
            '        "第3步放大：从单次收费转复购/转介绍（22-36字）"\n'
            "      ]\n"
            "    }\n"
            "  ],\n"
            '  "closing_note": "一句狠话总结（16-34字，句号收尾）"\n'
            "}"
        ),
    )

    if not payload or not isinstance(payload, dict):
        return None, ""
    if payload.get("has_new_topic") is False:
        return {"keep_previous": True}, ""

    product_key = str(payload.get("product_key") or "").strip()
    article = sanitize_serial_article(
        payload,
        default_category="AI落地",
        default_title="AI 实战变现与落地方案",
        default_short="AI 商业落地",
        default_closing="别卖AI概念，直接把客户省下的时间或赚到的钱打包成成品去卖。",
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

    raw_news = fetch_trending_news(max_items=20)
    show_hn = fetch_show_hn_products(limit=8)
    article, product_key = _curate_ai_business(ai, now, raw_news, show_hn, history=history)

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
