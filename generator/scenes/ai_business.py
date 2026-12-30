"""Column 3: Overseas Self-Serve AI Web Tool Radar & Execution Playbook
(`biz_1..K.png` + `biz_ai_meta.json`, flexible 2-4 pages, max 5).

100% focused on overseas self-serve AI web tools (websites users land on, try in 30s,
and pay directly via credits / one-time pass / light subscription):
- Powered by 4 live overseas signals (Product Hunt, Show HN, Google US Suggest, IndieNews).
- Covers 8 rotating web-tool categories (visual, PDF/doc/data, audio/video, vertical pro,
  marketing/SEO, dev/design, lifestyle/study, and real profitable indie web-tool teardowns).
- Flexibly uses 2-4 pages (up to 5) so rich keywords, paywall design, competitor wedge,
  solo tech stack, MoR payment, cold-start channels & validation steps are explained cleanly
  without cramming or filler. Zero ellipsis.
"""

from datetime import datetime
from pathlib import Path
from typing import Any

from generator.ai_client import AIClient
from generator.overseas_radar import collect_overseas_radar
from generator.scenes.deep_read import (
    existing_serial_pages,
    load_serial_meta,
    render_and_save_serial,
    sanitize_serial_article,
    should_skip_serial_refresh,
)

META_FILENAME = "biz_ai_meta.json"

# 8 rotating tracks — 100% overseas self-serve Web AI tools + live Google US autocomplete seed prefixes
WEB_TOOL_TRACKS = [
    (
        "海外图像/视觉单点工具站",
        "用户打开网页上传照片或输入描述，30秒出带水印预览图、付费解锁高清下载：如护照/签证/领英证件照、庭院/室内/外立面翻新、户型图转3D效果图、纹身/Logo/填色画/贴纸/刺绣图案生成、商品白底换场景与高清无损放大（适合 $9-$29 积分包或一次性买断）",
        ["ai photo generator for ", "ai room redesign ", "ai tattoo generator ", "ai product photo "],
    ),
    (
        "海外文档/PDF/表格刚需工具站",
        "海外搜索意图极强的浏览器文件处理站：上传PDF/扫描件一键输出结构化成品——如银行流水/发票/收据PDF转Excel/CSV、租房/劳动/NDA合同风险条款高亮审查、论文/教材PDF转思维导图或Anki记忆卡、简历ATS关键词匹配改写、保险/签证/税务表格白话解读",
        ["convert pdf to excel ", "ai pdf ", "ai contract review ", "ai resume "],
    ),
    (
        "海外音视频/播客在线处理站",
        "粘贴YouTube链接或上传音视频文件直接在网页出结果：播客自动生成节目单/时间戳/社媒金句、短视频自动加高转化字幕与多语种配音、人声/背景杂音/乐器分离、网课或会议录音转结构化纪要与待办、不露脸短视频脚本+分镜+配音一键生成",
        ["ai video subtitle ", "ai podcast ", "ai voice remover ", "youtube to "],
    ),
    (
        "海外细分职业在线小工具",
        "服务欧美高时薪垂直职业的单点网页工具，客户搜Google进来直接刷卡报销：房产经纪房源文案+虚拟软装站、中小学老师出题/教案/评分表生成器、独立水电装修工报价单/合同生成器、Etsy/Amazon卖家选品关键词与Mockup图站、心理咨询师/HR面试记录整理工具",
        ["ai tool for real estate ", "ai worksheet generator for ", "ai invoice generator ", "ai tool for etsy "],
    ),
    (
        "海外营销/社媒/SEO成品工具站",
        "粘贴网址或主题直接产出能发出去赚钱的成品素材：YouTube高点击缩略图与标题AB测试站、LinkedIn轮播图/X长推/Newsletter一键改写站、落地页转化率毒舌诊断与文案重写工具、长尾SEO博客+FAQ结构化数据批量生成、广告投放钩子与素材变体生成器",
        ["ai youtube thumbnail ", "ai linkedin ", "ai landing page ", "ai ad creative "],
    ),
    (
        "海外开发者/设计师在线轻工具",
        "极客与设计师高频搜索的轻量Web工具：截图/草图转Tailwind/React代码、SQL/正则/Cron/JSON可视化生成与排错、OpenAPI文档与Mock数据生成器、SVG图标/Favicon/OG分享图AI成套生成、网站无障碍/配色对比度/UI文案审查",
        ["screenshot to code ", "ai svg generator ", "ai sql generator ", "ai ui "],
    ),
    (
        "海外生活/学习/兴趣高搜索工具站",
        "欧美日韩搜索量巨大的生活与备考网页工具：雅思/托福/SAT/JLPT作文与口语AI打分批改、拍冰箱食材生成一周减脂食谱与采购清单、按预算生成可编辑旅行路线图、婚礼致辞/演讲稿/悼词等高情感文书定制、宠物/植物/穿搭/家谱在线分析工具",
        ["ai flashcard generator ", "ai meal planner ", "ai itinerary generator ", "ai wedding speech "],
    ),
    (
        "海外已验证赚钱工具站拆解与微创新",
        "优先结合今日 Product Hunt / Show HN 真实上线的海外工具站或已验证赚钱的独立AI工具站，讲透它的核心SEO关键词、首页免费试用→付费墙钩子、定价结构，并指出 1 个还没卷透、1人现在就能切入的子方向",
        ["best ai tool for ", "ai generator online ", "ai converter ", "ai maker "],
    ),
]


def _pick_track(now: datetime, history: list[str]) -> tuple[str, str, list[str]]:
    idx = (int(now.strftime("%Y%m%d")) + len(history)) % len(WEB_TOOL_TRACKS)
    return WEB_TOOL_TRACKS[idx]


def _curate_ai_business(
    ai: AIClient,
    now: datetime,
    track_name: str,
    track_desc: str,
    radar: dict,
    history: list[str],
) -> tuple[dict[str, Any] | None, str]:
    if not ai.api_key:
        return None, ""

    ph_lines = "\n".join(
        f"- [ProductHunt] {p['title']}: {p['tagline']}" for p in radar.get("product_hunt", [])[:15]
    ) or "- 暂无"
    hn_lines = "\n".join(
        f"- [ShowHN ▲{p['points']}] {p['title']}" for p in radar.get("show_hn", [])[:10]
    ) or "- 暂无"
    kw_lines = " | ".join(radar.get("google_keywords", [])[:16]) or "暂无"
    gn_lines = "\n".join(
        f"- [IndieNews] {h}" for h in radar.get("indie_news", [])[:8]
    ) or "- 暂无"
    covered_str = "、".join(history[-45:]) if history else "无"

    payload = ai.generate_json(
        system_prompt=(
            "你是一位专门做海外独立 AI 工具站（Web Micro-SaaS）并跑通美元现金流的实战派独立开发者导师。"
            "你的读者正准备做一个面向海外用户的【在线 AI 工具网站】，目前正在寻找靠谱方向，核心诉求是："
            "让海外用户通过搜索或社媒点进网页，几十秒内直接体验到价值，满意就直接刷卡付费（无需人工销售、无需线下交付）。"
            "【绝对铁律】：\n"
            "1. 100% 必须是【海外自助付费的网页工具站（Web Tool）】！严禁推荐国内项目、严禁推荐线下小B代运营/外包服务、严禁推荐纯原生手机App或需要销售团队谈单的重型企业软件！\n"
            "2. 必须强锚定下面【实时抓回来的海外一手线索】——优先直接引用【Google 美国站实时联想词】里的真实长尾搜索词，或直接拆解【Product Hunt / Show HN】刚上线的高赞工具并给出 1 人可切分的细分工具站机会，并在正文中明确注明所依据的实时线索（如 'Google实测热词' 或 '参考PH/ShowHN新品xxx'），绝不脱离线索瞎编！\n"
            "3. 落地必须贴合 1 人独立开发：明确 1-2 周 MVP 技术栈（如 Next.js/Cloudflare + 具体模型API）、个人可直接接入的海外收款 MoR（如 Creem / LemonSqueezy / Paddle，免美司）、具体冷启动渠道与致命避坑点。\n"
            "4. 按实际信息量弹性安排 **2–4 页（通常 3 页，最多不超过 5 页）**：装不下就自然拆页，把每个关键点讲清楚、绝不硬挤砍干货，但也绝不注水凑字数，绝不出现省略号。"
        ),
        user_prompt=(
            f"当前时间：{now.strftime('%Y年%m月%d日 %H:%M')}。\n"
            f"本期指定品类：【{track_name}】—— {track_desc}\n"
            f"历史已写过的案例（严禁重复或高度雷同）：{covered_str}\n\n"
            f"=== 实时抓取的海外一手需求与新品线索 ===\n"
            f"【Google 美国站实时搜索联想词（老外正在搜）】：\n{kw_lines}\n\n"
            f"【Product Hunt 今日新上线产品】：\n{ph_lines}\n\n"
            f"【Hacker News Show HN 近期高赞网页工具】：\n{hn_lines}\n\n"
            f"【海外独立开发与 AI 工具动态】：\n{gn_lines}\n\n"
            "请结合上面的【实时 Google 英文搜索词】或【Product Hunt / Show HN 实时新品】，围绕本期品类精选 **1 个具体、细分、海外用户打开网页就愿意直接付费的 AI 工具站方向**，"
            "按内容量弹性组织为 **3 页（极简方向可 2 页，信息特别丰富可扩至 4 页，最多 5 页）** 选品与落地蓝图，确保每页呼吸感好、每段讲透不截断，返回 JSON：\n"
            "{\n"
            '  "has_new_topic": true,\n'
            '  "product_key": "简短唯一中文标识（如：银行流水PDF一键转Excel在线工具站）",\n'
            '  "category": "4字标签（如：视觉工具 / 文档工具 / 音视频站 / 职业工具 / 营销工具 / 开发工具 / 生活工具 / 标杆拆解）",\n'
            '  "title": "直白具体的工具站名/方向（严格 12-20 字，一看就懂是什么网站，无省略号）",\n'
            '  "short_title": "页眉短名（6-12字）",\n'
            '  "sub_badge": "定价：$9.9积分包 · 线索：Google实词/PH · 1人2周（严格32字内，简短精准）",\n'
            '  "lead_summary": "一句话讲透依据哪条海外实时线索、网站让老外输入什么得什么成品，以及为何打开网页就愿付费（严格 48-76 字，句号收尾）",\n'
            '  "bullet_heading": "本周验证这个方向的 3 步动作",\n'
            '  "pages": [\n'
            "    {\n"
            '      "section_title": "01 · 实时需求线索 & 网站核心体验（6-16字）",\n'
            '      "paragraphs": [\n'
            '        "第1段（70-105字）：明确点出本方向锚定的实时线索（直接引用上面抓到的真实 Google 英文搜索词，或参考 PH/ShowHN 具体新品名称），说清哪类海外用户正在搜它、原有痛点有多烦。",\n'
            '        "第2段（70-105字）：写清网站首页的 30 秒极简交互（用户打开网页上传/输入什么、拿到什么成品结果），并讲透为什么老外不自己去用 ChatGPT 而愿意用你这个单点网站。"\n'
            "      ],\n"
            '      "expert_box": null,\n'
            '      "bullets": []\n'
            "    },\n"
            "    {\n"
            '      "section_title": "02 · 付费墙钩子、定价与竞品切口（6-16字）",\n'
            '      "paragraphs": [\n'
            '        "第1段（75-115字）：写明首页怎么设计免登录试用→付费转化钩子（如免费预览带水印/前2页结果，解锁高清/批量导出收费），给出具体定价阶梯（按次积分/一次性Pass/月费）与单次 AI API 成本毛利。",\n'
            '        "第2段（75-115字）：分析当前排名前列的海外竞品贵在哪或难用在哪，指出 1 人小站怎么靠更细分场景、更好看模板或免注册极速出图实现错位突围。"\n'
            "      ],\n"
            '      "expert_box": null,\n'
            '      "bullets": []\n'
            "    },\n"
            "    {\n"
            '      "section_title": "03 · 1人2周建站：技术栈、收款与获客（6-16字）",\n'
            '      "paragraphs": [\n'
            '        "1段实操干货（80-120字）：具体写清前端与 AI 接口栈（如 Next.js/Cloudflare Pages + 具体模型API/开源库）、个人海外收款通道（Creem/LemonSqueezy/Paddle 免注册美司），以及前 500 精准海外访客从哪来（围绕上述英文词做长尾SEO页/AI导航站/Reddit具体板块/Product Hunt）。"\n'
            "      ],\n"
            '      "expert_box": {\n'
            '        "role": "选型避坑 · 致命死穴",\n'
            '        "quote": "一针见血点出做这个工具站最容易踩的坑（如大词SEO卷不动/低频工具硬做月订阅导致高退订/算力成本倒挂/同质化）及破局写法（50-78字，句号收尾）"\n'
            "      },\n"
            '      "bullets": [\n'
            '        "查需求：写码前怎么用上述英文词查量与看竞品（22-38字）",\n'
            '        "搭MVP：只做哪1个核心页+付费墙就上线（22-38字）",\n'
            '        "测首单：去哪发帖/投目录拿前500精准访客（22-38字）"\n'
            "      ]\n"
            "    }\n"
            "  ],\n"
            '  "closing_note": "一句帮你做方向判断的犀利结论（16-36字，句号收尾）"\n'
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
        default_closing="好工具站不靠大而全，只靠把老外正在搜的一个具体麻烦30秒解决。",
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

    track_name, track_desc, seed_prefixes = _pick_track(now, history)
    radar = collect_overseas_radar(seed_prefixes)
    article, product_key = _curate_ai_business(
        ai, now, track_name, track_desc, radar, history=history
    )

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
