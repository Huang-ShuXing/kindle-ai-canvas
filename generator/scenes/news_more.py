"""Scene 4 / Deck Page 2 (Style C Pro — Deep-Dive Extended News & Trend Radar):
Matches dashboard.py's crisp Bento E-Ink design with:
- Dedicated 40px white top safe-zone for Kindle's native status bar
- Top Bento Row: Section Cover Card (P2 / 4 深度续刊) + Light-Gray AI Trend Radar Card
- Center Full-Density Card: 5 additional non-overlapping news stories (#06-#10)
- Bottom Card: Today's AI Keyword / Tech Insight
"""

from datetime import datetime
import html as html_lib
from PIL import Image

from generator.ai_client import AIClient
from generator.eink_render import (
    KINDLE_WIDTH,
    draw_wrapped_text,
    load_font,
    new_canvas,
)
from generator.html_render import render_html_to_kindle_image
from generator.news import fetch_trending_news
from generator.weather import WeatherInfo

WEEKDAYS_ZH = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]


def _curate_extended_news(
    ai: AIClient,
    now: datetime,
    weather: WeatherInfo,
    raw_news: list[dict],
) -> dict:
    # Slice the second half of interleaved feeds so Page 2 stays fresh and distinct from Page 1
    second_batch = raw_news[10:26] if len(raw_news) > 12 else raw_news[5:] or raw_news
    news_lines = (
        "\n".join(f"- [{n['source']}] {n['title']}" for n in second_batch)
        if second_batch
        else "（暂未抓取到更多外部新闻，请围绕今日科技、AI、商业与数码前沿生成 5 条延伸精选）"
    )

    payload = ai.generate_json(
        system_prompt="你是顶级中文科技与深度商业杂志副主编，擅长为第二页延伸阅读挑选高价值、不俗套的行业动态与趋势洞察。",
        user_prompt=(
            f"当前时间：{now.strftime('%Y年%m月%d日')} {WEEKDAYS_ZH[now.weekday()]} {now.strftime('%H:%M')}。\n"
            f"以下是今日第二批抓取到的原始资讯标题：\n{news_lines}\n\n"
            "请为《今日墨报·第2页 深度续刊》精选 5 条极具价值的延伸热点（英文请地道翻译成中文，去重），严格返回 JSON：\n"
            '1. "trend_keyword": 今日最核心的 1 个行业关键词（4-8 字，例如：端侧AI爆发 / 芯片博弈）\n'
            '2. "trend_note": 对该关键词的一针见血趋势解读（严格 24-40 字，2行内清晰呈现）\n'
            '3. "tip": 页尾一条值得回味的跨界冷知识或思考启发（严格 18-34 字）\n'
            '4. "stories": 长度为 5 的数组，每项包含：\n'
            '   - "tag": 2字分类标签（如 AI / 深度 / 芯片 / 出海 / 消费 / 开源 / 科学）\n'
            '   - "headline": 醒目精炼中文标题（严格 12-19 字，单行完整显示）\n'
            '   - "summary": 信息量充实的要点解读（严格 28-44 字，刚好铺满 2 行）'
        ),
    )

    if payload and isinstance(payload.get("stories"), list) and len(payload["stories"]) >= 3:
        stories = [
            {
                "tag": str(item.get("tag", "深度")).strip()[:4],
                "headline": str(item.get("headline", "")).strip(),
                "summary": str(item.get("summary", "")).strip(),
            }
            for item in payload["stories"][:5]
        ]
        return {
            "trend_keyword": str(payload.get("trend_keyword", "")).strip() or "今日趋势雷达",
            "trend_note": str(payload.get("trend_note", "")).strip()
            or "全球科技与产业节奏持续加速，保持独立思考比追逐噪音更重要。",
            "tip": str(payload.get("tip", "")).strip()
            or "好的阅读不是记住所有新闻，而是看清少数真正改变未来的信号。",
            "stories": stories,
            "ai_powered": True,
        }

    fallback_stories = [
        {
            "tag": n["source"][:4],
            "headline": n["title"][:20],
            "summary": f"来源：{n['source']} · 今日延伸资讯，翻页即可离线浏览多维行业动态与科技前沿。",
        }
        for n in second_batch[:5]
    ]
    if not fallback_stories:
        fallback_stories = [
            {"tag": "续刊", "headline": "Kindle 本地多页翻页画报已就绪", "summary": "每小时云端批量同步 4 页精选内容至本地缓存，轻点屏幕左右即可离线流畅翻页。"},
        ]

    return {
        "trend_keyword": "多维延伸阅读",
        "trend_note": f"{weather.city} {now.strftime('%m.%d')} 持续追踪科技、商业与全球热点信号。",
        "tip": "好的阅读不是记住所有新闻，而是看清少数真正改变未来的信号。",
        "stories": fallback_stories,
        "ai_powered": False,
    }


def _build_news_more_html(now: datetime, data: dict) -> str:
    esc = html_lib.escape
    weekday = WEEKDAYS_ZH[now.weekday()]
    stories = data["stories"][:5]

    rows_parts = []
    for idx, st in enumerate(stories):
        num = idx + 6
        if idx == 0:
            rows_parts.append(
                f"""
                <div class="lead-row">
                  <div class="r-top">
                    <span class="pill lead-pill">0{num} · {esc(st['tag'])}</span>
                    <div class="r-h lead-h">{esc(st['headline'])}</div>
                  </div>
                  <div class="r-p lead-p">{esc(st['summary'])}</div>
                </div>
                """
            )
        else:
            num_str = f"{num:02d}"
            rows_parts.append(
                f"""
                <div class="row">
                  <div class="r-top">
                    <span class="pill">{num_str} · {esc(st['tag'])}</span>
                    <div class="r-h">{esc(st['headline'])}</div>
                  </div>
                  <div class="r-p">{esc(st['summary'])}</div>
                </div>
                """
            )
    rows_html = "\n".join(rows_parts)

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
    padding: 40px 18px 16px 18px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }}

  /* 1. Top Bento Row (height: 126px) */
  .grid-top {{
    display: grid;
    grid-template-columns: 0.88fr 1.42fr;
    gap: 10px;
    height: 126px;
    flex-shrink: 0;
  }}
  .card {{
    background: #ffffff;
    border: 2px solid #000000;
    border-radius: 12px;
    padding: 12px 15px;
  }}
  .card-tint {{
    background: #f5f5f5;
    color: #000000;
    border: 2px solid #000000;
    border-top: 6px solid #000000;
    border-radius: 12px;
    padding: 10px 15px 11px 15px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}

  .cover-card {{
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}
  .c-kicker {{
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1.4px;
    color: #555;
  }}
  .c-title {{
    font-size: 28px;
    font-weight: 900;
    letter-spacing: 1px;
    line-height: 1.05;
    color: #0b0b0b;
  }}
  .c-meta {{
    font-size: 13px;
    font-weight: 700;
    color: #333;
    display: flex;
    justify-content: space-between;
  }}

  .t-label {{
    font-size: 11px;
    font-weight: 900;
    letter-spacing: 1.2px;
    color: #3f3f3f;
  }}
  .t-kw {{
    font-size: 21px;
    font-weight: 900;
    color: #0d0d0d;
    line-height: 1.2;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .t-note {{
    font-size: 14px;
    font-weight: 700;
    color: #000000;
    line-height: 1.38;
    border-top: 1px solid #999999;
    padding-top: 6px;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }}

  /* 2. Center Full-Density News Card */
  .news-card {{
    flex: 1;
    display: flex;
    flex-direction: column;
    padding: 11px 15px 10px 15px;
    min-height: 0;
  }}
  .sec-head {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-bottom: 7px;
    margin-bottom: 8px;
    border-bottom: 2px solid #111;
    flex-shrink: 0;
  }}
  .sec-title {{
    font-size: 14px;
    font-weight: 900;
    letter-spacing: 1.5px;
  }}
  .sec-upd {{
    font-size: 11.5px;
    color: #555;
    font-weight: 700;
    letter-spacing: 0.8px;
  }}

  .rows-wrap {{
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}

  .lead-row {{
    background: #f7f7f7;
    border-left: 5px solid #000;
    border-radius: 0 7px 7px 0;
    padding: 8px 11px;
    margin-bottom: 4px;
  }}
  .lead-h {{ font-size: 19.5px !important; }}
  .lead-p {{ color: #111111 !important; }}

  .row {{
    padding: 6px 2px 7px 2px;
    border-bottom: 1px solid #cccccc;
  }}
  .row:last-child {{
    border-bottom: none;
    padding-bottom: 1px;
  }}
  .r-top {{
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 4px;
  }}
  .pill {{
    font-size: 12px;
    font-weight: 800;
    background: #000;
    color: #fff;
    border-radius: 4px;
    padding: 2px 7px;
    flex-shrink: 0;
  }}
  .r-h {{
    font-size: 19px;
    font-weight: 900;
    line-height: 1.24;
    color: #000000;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .r-p {{
    font-size: 14.5px;
    font-weight: 500;
    color: #1c1c1c;
    line-height: 1.42;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }}

  /* 3. Bottom Insight Card */
  .q-card {{
    background: #ffffff;
    border: 2px solid #111111;
    border-radius: 12px;
    padding: 10px 15px;
    display: flex;
    align-items: center;
    gap: 11px;
    flex-shrink: 0;
  }}
  .q-badge {{
    font-size: 11.5px;
    font-weight: 900;
    background: #e9e9e9;
    border: 1.5px solid #111;
    border-radius: 6px;
    padding: 5px 8px;
    line-height: 1.15;
    text-align: center;
    flex-shrink: 0;
    color: #111;
  }}
  .q-txt {{
    font-size: 14.5px;
    font-weight: 700;
    line-height: 1.42;
    color: #111;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }}
</style>
</head>
<body>
  <main class="page">
    <section class="grid-top">
      <div class="card cover-card">
        <div class="c-kicker">DAILY BRIEF · EXTRA</div>
        <div class="c-title">深度续刊</div>
        <div class="c-meta"><span>{now.strftime('%m.%d')} {weekday}</span><span>PAGE 2 / 5</span></div>
      </div>
      <div class="card-tint">
        <div class="t-label">◆ AI 趋势雷达 · TREND RADAR</div>
        <div class="t-kw">{esc(data['trend_keyword'])}</div>
        <div class="t-note">{esc(data['trend_note'])}</div>
      </div>
    </section>

    <section class="card news-card">
      <div class="sec-head">
        <span class="sec-title">● 延伸精选 #06–#10</span>
        <span class="sec-upd">{"AI DEEP DIVE · 2 / 5" if data["ai_powered"] else "LIVE FEED · 2 / 5"}</span>
      </div>
      <div class="rows-wrap">
        {rows_html}
      </div>
    </section>

    <footer class="q-card">
      <div class="q-badge">延伸<br/>思考</div>
      <div class="q-txt">{esc(data['tip'].strip('“”" '))}</div>
    </footer>
  </main>
</body>
</html>
"""


def _pillow_fallback_news_more(now: datetime, data: dict) -> Image.Image:
    img, draw = new_canvas(bg=255)
    draw.rectangle([20, 42, KINDLE_WIDTH - 20, 780], outline=20, width=2)
    draw.text((36, 56), f"DAILY BRIEF EXTRA · {now.strftime('%m.%d')} (2/4)", font=load_font(22, bold=True), fill=10)
    draw.text((36, 94), f"趋势雷达：{data['trend_keyword']}", font=load_font(18, bold=True), fill=30)
    y = 140
    for idx, st in enumerate(data["stories"][:5], start=6):
        draw.text((36, y), f"[{idx:02d} {st['tag']}] {st['headline']}", font=load_font(18, bold=True), fill=10)
        y = draw_wrapped_text(draw, st["summary"], (36, y + 28), font=load_font(14), max_width=528, fill=60, max_lines=2) + 14
    draw_wrapped_text(draw, data["tip"], (36, 700), font=load_font(16, bold=True), max_width=528, fill=20, max_lines=2)
    return img


def render_news_more(now: datetime, weather: WeatherInfo, ai: AIClient) -> Image.Image:
    raw_news = fetch_trending_news(max_items=26)
    data = _curate_extended_news(ai, now, weather, raw_news)
    html_doc = _build_news_more_html(now, data)
    rendered = render_html_to_kindle_image(html_doc)
    if rendered is not None:
        return rendered
    return _pillow_fallback_news_more(now, data)
