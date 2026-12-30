"""Column 3: Overseas Self-Serve AI Web Tool Radar & Execution Playbook
(`biz_1..K.png` + `biz_ai_meta.json`, 2 pages default, max 5).

100% focused on overseas self-serve AI web tools (websites users land on, try in 30s,
and pay directly via credits / one-time pass / light subscription):
- Designed as a solo indie-maker's daily direction radar for picking & validating an
  overseas paid AI website idea.
- Covers 8 rotating web-tool categories (visual, PDF/doc/data, audio/video, vertical pro,
  marketing/SEO, dev/design, lifestyle/study, and real profitable indie web-tool teardowns).
- Always provides concrete English Google search keywords, try-before-buy paywall hook,
  1-2 week solo stack + MoR checkout (Creem/LemonSqueezy/Paddle), and 3-step validation.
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

# 8 rotating tracks — 100% overseas self-serve Web AI tools (open URL -> try -> pay directly)
WEB_TOOL_TRACKS = [
    (
        "海外图像/视觉单点工具站",
        "用户打开网页上传照片或输入描述，30秒出带水印预览图、付费解锁高清下载：如护照/签证/领英证件照、庭院/室内/外立面翻新、户型图转3D效果图、纹身/Logo/填色画/贴纸/刺绣图案生成、商品白底换场景与高清无损放大（靠视觉“哇塞时刻”实现高冲动转化，适合 $9-$29 积分包或一次性买断）",
    ),
    (
        "海外文档/PDF/表格刚需工具站",
        "海外搜索意图极强的浏览器文件处理站：上传PDF/扫描件一键输出结构化成品——如银行流水/发票/收据PDF转Excel/CSV、租房/劳动/NDA合同风险条款高亮审查、论文/教材PDF转思维导图或Anki记忆卡、简历ATS关键词匹配改写、保险/签证/税务表格白话解读（用户为省几小时枯燥劳动爽快买单）",
    ),
    (
        "海外音视频/播客在线处理站",
        "粘贴YouTube链接或上传音视频文件直接在网页出结果：播客自动生成节目单/时间戳/社媒金句、短视频自动加高转化字幕与多语种配音、人声/背景杂音/乐器分离、网课或会议录音转结构化纪要与待办、不露脸短视频脚本+分镜+配音一键生成（算力成本清晰，天然适合按分钟/积分阶梯付费）",
    ),
    (
        "海外细分职业在线小工具",
        "服务欧美高时薪垂直职业的单点网页工具，客户搜Google进来直接刷卡报销：房产经纪房源文案+虚拟软装站、中小学老师出题/教案/评分表生成器、独立水电装修工报价单/合同生成器、Etsy/Amazon卖家选品关键词与Mockup图站、心理咨询师/HR面试记录整理工具（客单价 $15-$49/月 且不敏感）",
    ),
    (
        "海外营销/社媒/SEO成品工具站",
        "粘贴网址或主题直接产出能发出去赚钱的成品素材：YouTube高点击缩略图与标题AB测试站、LinkedIn轮播图/X长推/Newsletter一键改写站、落地页转化率毒舌诊断与文案重写工具、长尾SEO博客+FAQ结构化数据批量生成、广告投放钩子与素材变体生成器",
    ),
    (
        "海外开发者/设计师在线轻工具",
        "极客与设计师高频搜索的轻量Web工具：截图/草图转Tailwind/React代码、SQL/正则/Cron/JSON可视化生成与排错、OpenAPI文档与Mock数据生成器、SVG图标/Favicon/OG分享图AI成套生成、网站无障碍/配色对比度/UI文案审查（天然适合 Product Hunt / Hacker News / Reddit 冷启动）",
    ),
    (
        "海外生活/学习/兴趣高搜索工具站",
        "欧美日韩搜索量巨大的生活与备考网页工具：雅思/托福/SAT/JLPT作文与口语AI打分批改、拍冰箱食材生成一周减脂食谱与采购清单、按预算生成可编辑旅行路线图、婚礼致辞/演讲稿/悼词等高情感文书定制、宠物/植物/穿搭/家谱在线分析工具（长尾词极多、社媒易传播）",
    ),
    (
        "海外已验证赚钱工具站拆解与微创新",
        "只拆解真实已跑通月入数千至数万美元的海外独立AI工具站（如 HeadshotPro、InteriorAI、PDF.ai、FormulaBot、Submagic、Tattoo/ColoringPage AI、LogoAI、Remove.bg细分替代），讲透它的核心SEO关键词、首页免费试用→付费墙钩子、定价结构，并指出 1 个还没卷透、1人现在就能切入的子方向",
    ),
]


def _pick_track(now: datetime, history: list[str]) -> tuple[str, str]:
    idx = (int(now.strftime("%Y%m%d")) + len(history)) % len(WEB_TOOL_TRACKS)
    return WEB_TOOL_TRACKS[idx]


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
    news_lines = "\n".join(f"- [{n['source']}] {n['title']}" for n in raw_news[:15])
    hn_lines = "\n".join(f"- [ShowHN ▲{p['score']}] {p['title']}" for p in show_hn[:10])
    covered_str = "、".join(history[-45:]) if history else "无"

    payload = ai.generate_json(
        system_prompt=(
            "你是一位专门做海外独立 AI 工具站（Web Micro-SaaS）并跑通美元现金流的实战派独立开发者导师。"
            "你的读者正准备做一个面向海外用户的【在线 AI 工具网站】，目前正在寻找靠谱方向，核心诉求是："
            "让海外用户通过搜索或社媒点进网页，几十秒内直接体验到价值，满意就直接刷卡付费（无需人工销售、无需线下交付）。"
            "【绝对铁律】：\n"
            "1. 100% 必须是【海外自助付费的网页工具站（Web Tool）】！严禁推荐国内项目、严禁推荐线下小B代运营/外包服务、严禁推荐纯原生手机App或需要销售团队谈单的重型企业软件！\n"
            "2. 拒绝空泛大概念（如“通用AI写作/AI聊天助手”），必须聚焦单一清晰痛点：说清用户进来上传/输入什么、30秒拿到什么结果、给出 1-2 个老外真实在 Google 搜的英文关键词（方便读者直接去查搜索量），以及首页怎么设计“免费预览/水印→付费解锁”的转化钩子。\n"
            "3. 落地必须贴合 1 人独立开发：明确 1-2 周 MVP 技术栈（如 Next.js/Cloudflare + 具体模型API）、个人可直接接入的海外收款 MoR（如 Creem / LemonSqueezy / Paddle，无需先注册美国公司）、具体冷启动渠道（长尾SEO落地页/AI导航站/Reddit/Product Hunt/TikTok对比视频）与致命避坑点。\n"
            "4. 极致精炼，严格 2 页说透，绝不凑废话，绝不出现省略号。"
        ),
        user_prompt=(
            f"当前时间：{now.strftime('%Y年%m月%d日 %H:%M')}。\n"
            f"本期指定方向：【{track_name}】—— {track_desc}\n"
            f"历史已写过的案例（严禁重复或高度雷同）：{covered_str}\n\n"
            f"可参考的今日 Show HN / 科技动态（贴合网页工具方向可借鉴，不贴合则直接从本期方向里精选最适合 1 人做的海外 AI 工具站，切勿硬凑）：\n"
            f"{hn_lines}\n{news_lines}\n\n"
            "请围绕本期方向，挑选 **1 个具体、细分、海外用户打开网页就愿意直接付费的 AI 工具站方向**，严格精炼为 **2 页** 选品与落地蓝图，返回 JSON：\n"
            "{\n"
            '  "has_new_topic": true,\n'
            '  "product_key": "简短唯一中文标识（如：银行流水PDF一键转Excel在线工具站）",\n'
            '  "category": "4字标签（如：视觉工具 / 文档工具 / 音视频站 / 职业工具 / 营销工具 / 开发工具 / 生活工具 / 标杆拆解）",\n'
            '  "title": "直白具体的工具站名/方向（严格 12-20 字，一看就懂是什么网站，无省略号）",\n'
            '  "short_title": "页眉短名（6-12字）",\n'
            '  "sub_badge": "定价：$9.9积分包 · 流量：Google SEO · 1人2周MVP（严格28字内，简短精准）",\n'
            '  "lead_summary": "一句话讲透这个网站让老外输入什么、拿到什么成品，以及为何搜索进来就愿刷卡付费（严格 48-74 字，句号收尾）",\n'
            '  "bullet_heading": "本周验证这个方向的 3 步动作",\n'
            '  "pages": [\n'
            "    {\n"
            '      "section_title": "01 · 网站干嘛用 & 老外为何直接付钱（6-16字）",\n'
            '      "paragraphs": [\n'
            '        "第1段（68-96字）：说清具体工具形态（用户打开网页输入/上传X，30秒得Y）、附1-2个真实英文Google搜索词（用引号标出），以及为什么老外不自己用ChatGPT而愿用你的单点网站。",\n'
            '        "第2段（68-96字）：写明首页付费墙转化钩子（如免费生成1次带水印/限3页预览，解锁高清或批量导出收费）与最合理的定价（按次积分/一次性Pass/轻订阅及大致API成本毛利）。"\n'
            "      ],\n"
            '      "expert_box": null,\n'
            '      "bullets": []\n'
            "    },\n"
            "    {\n"
            '      "section_title": "02 · 1人2周建站：技术栈、收款与获客（6-16字）",\n'
            '      "paragraphs": [\n'
            '        "1段实操干货（80-112字）：具体写清前端与AI接口栈（如Next.js/Cloudflare Pages + 具体模型API/开源库）、海外个人收款接入（Creem/LemonSqueezy/Paddle免美司），以及第一批精准海外流量怎么来（具体SEO功能页/AI工具导航站/Reddit板块/Product Hunt）。"\n'
            "      ],\n"
            '      "expert_box": {\n'
            '        "role": "选型避坑 · 致命死穴",\n'
            '        "quote": "一针见血点出做这个工具站最容易踩的坑（如大词SEO卷不动/低频工具硬做月订阅导致高退订/算力成本倒挂/同质化）及破局写法（48-76字，句号收尾）"\n'
            "      },\n"
            '      "bullets": [\n'
            '        "查需求：写码前怎么用搜索量/竞品验证（22-36字）",\n'
            '        "搭MVP：只做哪1个核心页+付费墙就上线（22-36字）",\n'
            '        "测首单：去哪发帖/投目录拿前500精准访客（22-36字）"\n'
            "      ]\n"
            "    }\n"
            "  ],\n"
            '  "closing_note": "一句帮你做方向判断的犀利结论（16-34字，句号收尾）"\n'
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
        default_category="海外工具站",
        default_title="海外可付费 AI 工具站选品拆解",
        default_short="海外AI工具站",
        default_closing="好工具站不靠大而全，只靠把老外一个具体麻烦做成打开网页30秒解决。",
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
        print(f"[AI 工具站] Cooldown active ({reason}); reusing {len(prev_pages)} pages (0 tokens).")
        return prev_pages

    raw_news = fetch_trending_news(max_items=15)
    show_hn = fetch_show_hn_products(limit=10)
    article, product_key = _curate_ai_business(ai, now, raw_news, show_hn, history=history)

    if article is None or article.get("keep_previous"):
        if prev_pages:
            print(f"[AI 工具站] Preserved previous edition ({len(prev_pages)} pages): {prev_product or prev_pages}")
            return prev_pages
        print("[AI 工具站] No new case and no previous edition cached; skipping.")
        return []

    return render_and_save_serial(
        now=now,
        article=article,
        out_dir=out_dir,
        prefix="biz",
        meta_filename=META_FILENAME,
        series_label="海外AI工具站",
        prev_meta=prev_meta,
        history_key=product_key or article["title"],
        extra_meta={"product_key": product_key},
    )
