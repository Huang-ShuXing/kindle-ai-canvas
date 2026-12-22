"""Column 3: Grounded 2-Page Global-First AI Commercialization Playbook
(`biz_1..K.png` + `biz_ai_meta.json`, 2 pages default, max 5).

Focus (~75% overseas high-WTP markets + ~25% cross-border / high-margin domestic B2B):
- Explains WHAT overseas users genuinely pay for (high human-labor cost, strong software WTP),
  HOW AI creates an unfair 10x speed/cost edge, and HOW a 1-3 person Chinese team can build,
  monetize (Paddle/LemonSqueezy/Creem/App Store IAP), and acquire first paying users
  (SEO / TikTok UGC / Reddit / App Store ASO / Shopify & Chrome marketplaces).
- Completely decoupled from raw GitHub dev toys; strictly bans generic filler.
- Crisp 2-page briefing format with zero ellipsis.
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

# 8 rotating commercialization tracks: 6 global/overseas high-WTP + 1 cross-border + 1 domestic high-margin B2B
COMMERCIAL_TRACKS = [
    (
        "海外高付费小B替人工",
        "瞄准欧美人工极贵的细分小微企业（房产经纪虚拟软装/房源文案、牙科诊所/美容院AI电话预约、装修水电工报价单与发票、Airbnb房东自动客服、小律所/会计文档抽取），客户原本雇人月花数千美元，用AI工具收 $49–$299/月 极易成单且留存高",
    ),
    (
        "海外爆款AI产品拆解与切分",
        "拆解海外已跑通高ARR的真实赚钱AI产品（如 Cal AI 拍照算热量、PhotoAI/HeadshotPro 职业照、Gamma PPT、Plaud 录音卡、TurboLearn AI 学习笔记、InteriorAI 室内翻新、Remini），讲清国外用户为何爽快付 $9.9/周 或 $29/月，以及国人如何切垂直子市场用 TikTok UGC/ASO 复刻",
    ),
    (
        "海外长尾SEO刚需小工具",
        "避开大厂正面竞争，专攻 Google 英文/小语种高购买意图长尾词（如特定格式 PDF/音视频处理、特定职业合同/简历/求职信/商业计划书、庭院/纹身/Logo/填色画AI生成、老照片/商品图精修），靠长尾 SEO 免费流量 + 按次积分/一次性买断（LemonSqueezy/Paddle/Creem收款）稳定变现",
    ),
    (
        "出海消费级AI App（欧美日韩）",
        "针对欧美/日韩 App Store 与 Google Play 强订阅习惯（拍照识别食物热量/皮肤/植物/古董/错题、AI口语外教/面试陪练、AI宠物/婚纱/写真、情绪陪伴与睡眠冥想），靠 TikTok/Reels 短视频 UGC 挂钩痛点冷启动，走苹果/谷歌内购（IAP）解决收款难题",
    ),
    (
        "海外平台生态插件（自带流量）",
        "不从零买量，直接寄生在成熟商业平台应用商店里收钱：Shopify 卖家 AI 商品详情/客服/转化插件、Chrome 浏览器插件（针对 LinkedIn 获客/Gmail 自动回信/Amazon 选品评分析/YouTube 摘要）、WordPress/Notion/Figma 垂直效率插件，靠平台搜索自然出单",
    ),
    (
        "海外创作者与广告素材AI",
        "服务欧美 YouTuber、播客主、DTC 独立站与广告投手（直接帮客户省外包费或提 ROI）：AI UGC 口播带货视频、不露脸 YouTube/TikTok 自动切片成片、多语种口型同步配音出海、高转化广告图批量生成，靠分销联盟（Affiliate 30%分佣）裂变获客",
    ),
    (
        "中国供应链×海外跨境AI",
        "发挥国人懂电商和供应链的优势服务出海卖家/外贸工厂：多语种产品短视频与独立站本地化、外贸英文询盘自动跟进与报价单、Etsy/Shopify AI 定制文创/POD 印花选品出图，客单价高且需求极其真实",
    ),
    (
        "国内高毛利小B交付（避卷C端）",
        "避开国内免费的卷王 C 端，专做企业/垂直商家按结果付费的交付：用 Dify/Coze/ComfyUI 给外贸/律所/教培/电商卖家搭建私有知识库、AI 商拍工作流或行业情报雷达，按项目收 5000–30000 元实施费 + 年维护费",
    ),
]


def _pick_track(now: datetime, history: list[str]) -> tuple[str, str]:
    idx = (int(now.strftime("%Y%m%d")) + len(history)) % len(COMMERCIAL_TRACKS)
    return COMMERCIAL_TRACKS[idx]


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
    covered_str = "、".join(history[-25:]) if history else "无"

    payload = ai.generate_json(
        system_prompt=(
            "你是一位既做过欧美出海产品、又懂中国独立开发者优势的实战派 AI 商业化操盘手。"
            "你的读者想跳出国内低价内卷，看清【国外哪些真实需求用户愿意爽快掏钱】、结合【AI 带来的降维优势】，找到 1-3 人团队真能跑通的商业落地方案。"
            "【核心铁律】：\n"
            "1. 严禁拿晦涩极客开源库硬凑虚构 SaaS，严禁堆砌空洞咨询词（如'赋能''生态闭环'）或千篇一律的套话！\n"
            "2. 必须讲透三个关键：第一，目标市场（尤其是欧美/日韩）用户现在为这个痛点花多少钱、为什么愿意付费；第二，AI 具体怎么把原来贵/慢的流程变成一键结果；第三，国人小团队具体怎么落地（用什么API/开源栈2周出MVP、走什么收款通道如 Paddle/LemonSqueezy/Creem/App Store IAP、去哪个具体海外渠道拿前100个付费用户、最容易踩什么坑）。\n"
            "3. 极致精炼，严格 2 页讲透最核心的赚钱逻辑与实操打法，绝不凑字数，绝不出现省略号。"
        ),
        user_prompt=(
            f"当前时间：{now.strftime('%Y年%m月%d日 %H:%M')}。\n"
            f"本期指定切入方向：【{track_name}】—— {track_desc}\n"
            f"历史已写过的案例（绝对禁止重复）：{covered_str}\n\n"
            f"可参考的今日真实商业/Show HN 动态（若贴合本期方向可借势，不贴合则直接选本期方向里最真实成熟的细分生意，切勿硬凑）：\n"
            f"{news_lines}\n{hn_lines}\n\n"
            "请围绕本期切入方向，挑选 **1 个具体、付费意愿经验证、国人 1-3 人团队可落地的细分 AI 商业机会**，严格精炼为 **2 页** 硬核拆解，返回 JSON：\n"
            "{\n"
            '  "has_new_topic": true,\n'
            '  "product_key": "简短唯一中文标识（如：欧美房产经纪AI虚拟软装与房源图工具）",\n'
            '  "category": "4字标签（如：出海小B / 出海App / 出海SEO / 爆款拆解 / 生态插件 / 跨境提效 / 小B服务）",\n'
            '  "title": "直白有力的主标题（严格 12-20 字，一看就懂赚谁的钱，无省略号）",\n'
            '  "short_title": "页眉短名（6-12字）",\n'
            '  "sub_badge": "市场：欧美等 · 定价：$29/月 · 渠道：SEO/Reddit（严格26字内，简短精准）",\n'
            '  "lead_summary": "一句话讲透国外/目标客户为什么愿为这事掏钱、AI 怎么解决痛点以及为何适合小团队切入（严格 48-74 字，句号收尾）",\n'
            '  "bullet_heading": "从 0 到前 100 付费用户 3 步打法",\n'
            '  "pages": [\n'
            "    {\n"
            '      "section_title": "01 · 为什么愿意付费 & AI 降维优势（6-16字）",\n'
            '      "paragraphs": [\n'
            '        "第1段（68-96字）：交代目标客户是谁、在海外原本花多少钱雇人或买旧方案，以及具体的产品定价策略（如周订阅/按次积分/月费及毛利）。",\n'
            '        "第2段（68-96字）：讲清结合 AI 的核心优势——不是给个聊天框，而是用 AI 直接交付什么成品结果，比传统方式快/便宜多少倍，为什么客户不自己用 ChatGPT。"\n'
            "      ],\n"
            '      "expert_box": null,\n'
            '      "bullets": []\n'
            "    },\n"
            "    {\n"
            '      "section_title": "02 · 国人出海落地：搭产品、收款与冷启动（6-16字）",\n'
            '      "paragraphs": [\n'
            '        "1段实操干货（80-112字）：具体写清用什么现成模型API/框架2周拼出MVP、用什么渠道合规收款（如App Store IAP/Paddle/LemonSqueezy/Creem或微信支付），以及前100个种子用户去哪抓（具体到 Reddit 板块/TikTok UGC/Google长尾词/Shopify商店等）。"\n'
            "      ],\n"
            '      "expert_box": {\n'
            '        "role": "落地避坑 · 致命死穴",\n'
            '        "quote": "一针见血点出做这个方向最容易死在哪一步（如获客CAC过高/只用一次就退订/套壳无壁垒/合规拒付风险）及应对解法（48-76字，句号收尾）"\n'
            "      },\n"
            '      "bullets": [\n'
            '        "第1步验证：低成本测需求与收首单（22-36字）",\n'
            '        "第2步产品：MVP核心工作流与付费墙设计（22-36字）",\n'
            '        "第3步获客：低成本放大自然流量与复购（22-36字）"\n'
            "      ]\n"
            "    }\n"
            "  ],\n"
            '  "closing_note": "一句犀利总结（16-34字，句号收尾）"\n'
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
