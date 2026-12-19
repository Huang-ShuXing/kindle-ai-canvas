"""Scene 5 / Deck Page 5 (Style C Pro — China A-Share Market Dashboard):
- Dedicated 40px white top safe-zone for Kindle's native status bar
- Top Bento Row: Shanghai Composite Hero Card + Light-Gray 20-Day SVG Sparkline & Turnover Card
- 3-Column Broad Indices Row: SZSE Component / ChiNext / STAR 50
- Center Card: 6-Stock Customizable A-Share Watchlist + Hot Sector ETF Wind Vane
- Bottom Card: Gemini AI Concise A-Share Market Commentary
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
from generator.stocks import AShareSnapshot, QuoteItem, fetch_ashare_snapshot
from generator.weather import WeatherInfo


def _fmt_turnover(yi: float) -> str:
    if yi >= 10000:
        return f"{yi / 10000:.2f}万亿"
    if yi >= 100:
        return f"{yi:,.0f}亿"
    if yi > 0:
        return f"{yi:.1f}亿"
    return "—"


def _fmt_pct_pill(pct: float, extra_cls: str = "") -> str:
    if pct > 0.005:
        return f'<span class="pct pct-up {extra_cls}">▲ +{pct:.2f}%</span>'
    if pct < -0.005:
        return f'<span class="pct pct-dn {extra_cls}">▼ {pct:.2f}%</span>'
    return f'<span class="pct pct-flat {extra_cls}">• 0.00%</span>'


def _svg_sparkline(values: list[float]) -> str:
    if len(values) < 2:
        return (
            '<svg width="100%" height="58" viewBox="0 0 240 58" xmlns="http://www.w3.org/2000/svg">'
            '<line x1="4" y1="29" x2="236" y2="29" stroke="#555" stroke-width="2" stroke-dasharray="4 4"/>'
            "</svg>"
        )

    w, h = 240.0, 58.0
    pad_x, pad_top, pad_bot = 6.0, 7.0, 7.0
    vmin, vmax = min(values), max(values)
    span = max(vmax - vmin, 1e-6)
    step = (w - 2 * pad_x) / max(len(values) - 1, 1)

    pts = []
    for i, v in enumerate(values):
        x = pad_x + i * step
        y = pad_top + (vmax - v) / span * (h - pad_top - pad_bot)
        pts.append((x, y))

    poly_pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area_pts = (
        f"{pts[0][0]:.1f},{h - pad_bot:.1f} "
        + poly_pts
        + f" {pts[-1][0]:.1f},{h - pad_bot:.1f}"
    )
    lx, ly = pts[-1]
    mid_y = (pad_top + (h - pad_bot)) / 2.0

    return (
        f'<svg width="100%" height="58" viewBox="0 0 240 58" xmlns="http://www.w3.org/2000/svg">'
        f'<line x1="{pad_x}" y1="{mid_y:.1f}" x2="{w - pad_x}" y2="{mid_y:.1f}" '
        f'stroke="#a8a8a8" stroke-width="1" stroke-dasharray="3 3"/>'
        f'<polygon points="{area_pts}" fill="#d2d2d2" opacity="0.65"/>'
        f'<polyline points="{poly_pts}" fill="none" stroke="#111111" stroke-width="2.4" '
        f'stroke-linejoin="round" stroke-linecap="round"/>'
        f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="3.6" fill="#111111"/>'
        f"</svg>"
    )


def _compose_market_note(ai: AIClient, now: datetime, snap: AShareSnapshot) -> str:
    idx_summary = "，".join(
        f"{x.name}{x.price:.2f}({x.change_pct:+.2f}%)"
        for x in [snap.sh_index, *snap.sub_indices]
    )
    watch_summary = "，".join(
        f"{w.name}({w.change_pct:+.2f}%)" for w in snap.watchlist[:6]
    )
    sec_summary = "，".join(
        f"{s.name}({s.change_pct:+.2f}%)" for s in snap.sectors[:4]
    )
    turn_str = _fmt_turnover(snap.total_turnover_yi)

    payload = ai.generate_json(
        system_prompt="你是资深 A 股盘面策略分析师，风格客观克制、信息密度高，不做任何买卖推荐。",
        user_prompt=(
            f"当前时间：{now.strftime('%Y-%m-%d %H:%M')}（{snap.market_status}）。\n"
            f"主要指数：{idx_summary}；沪深成交额约：{turn_str}。\n"
            f"行业 ETF 风向：{sec_summary}。\n"
            f"关注个股：{watch_summary}。\n\n"
            "请结合以上真实盘面数字，写一段适合墨水屏底部的极简盘面观察，严格返回 JSON：\n"
            '{"note": "严格 26-40 字中文点评（不要超过 42 字，确保两行内完整说完不截断），客观概括指数、量能与分化方向"}'
        ),
    )
    if payload and payload.get("note"):
        return str(payload["note"]).strip()

    sh = snap.sh_index
    dir_word = "震荡走强" if sh.change_pct >= 0 else "震荡整理"
    lead_sec = snap.sectors[0].name if snap.sectors else "科技权重"
    return (
        f"上证报 {sh.price:.2f} 点（{sh.change_pct:+.2f}%），沪深成交约 {turn_str}，"
        f"盘面整体{dir_word}，{lead_sec}方向相对活跃。"
    )


def _build_stock_html(now: datetime, snap: AShareSnapshot, ai_note: str) -> str:
    esc = html_lib.escape
    sh = snap.sh_index
    turn_str = _fmt_turnover(snap.total_turnover_yi)
    spark_svg = _svg_sparkline(snap.sh_kline)

    k_min = f"{min(snap.sh_kline):.0f}" if snap.sh_kline else f"{sh.low:.0f}"
    k_max = f"{max(snap.sh_kline):.0f}" if snap.sh_kline else f"{sh.high:.0f}"
    delta_sign = "+" if sh.change >= 0 else ""

    sub_cards_html = "\n".join(
        f"""
        <div class="mini-card">
          <div class="m-name">{esc(idx.name)}</div>
          <div class="m-val">{idx.price:,.2f}</div>
          <div class="m-bot">{_fmt_pct_pill(idx.change_pct, 'pct-sm')}</div>
        </div>
        """
        for idx in snap.sub_indices[:3]
    )

    watch_rows_html = "\n".join(
        f"""
        <div class="st-row">
          <div class="st-left">
            <span class="st-name">{esc(st.name)}</span>
            <span class="st-code">{esc(st.code)}</span>
          </div>
          <div class="st-price">{st.price:,.2f}</div>
          <div class="st-chg">{_fmt_pct_pill(st.change_pct)}</div>
          <div class="st-turn">{_fmt_turnover(st.turnover_yi)}</div>
        </div>
        """
        for st in snap.watchlist[:6]
    )

    # Top 3 sectors (or top 2 up + bottom 1 down for clear contrast)
    shown_sectors: list[QuoteItem] = []
    if len(snap.sectors) >= 4:
        shown_sectors = [snap.sectors[0], snap.sectors[1], snap.sectors[2], snap.sectors[-1]]
    else:
        shown_sectors = snap.sectors[:4]

    sector_chips_html = "\n".join(
        f"""
        <div class="sec-chip">
          <span class="sc-n">{esc(s.name)}</span>
          <span class="sc-v {'sc-up' if s.change_pct >= 0 else 'sc-dn'}">{s.change_pct:+.2f}%</span>
        </div>
        """
        for s in shown_sectors
    )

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
    background: #efefef;
    color: #111111;
    font-family: "Noto Sans CJK SC", "Source Han Sans SC", "PingFang SC", "Microsoft YaHei", sans-serif;
    -webkit-font-smoothing: antialiased;
  }}

  .page {{
    width: 600px;
    height: 800px;
    padding: 40px 18px 16px 18px;
    display: flex;
    flex-direction: column;
    gap: 9px;
  }}

  .card {{
    background: #ffffff;
    border: 2px solid #111111;
    border-radius: 12px;
    padding: 11px 14px;
  }}
  .card-tint {{
    background: #e9e9e9;
    border: 2px solid #111111;
    border-top: 6px solid #111111;
    border-radius: 12px;
    padding: 9px 14px 10px 14px;
  }}

  /* 1. Top Hero Row (138px) */
  .hero-grid {{
    display: grid;
    grid-template-columns: 1.08fr 1.15fr;
    gap: 10px;
    height: 138px;
    flex-shrink: 0;
  }}
  .sh-card {{
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}
  .kicker {{
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 1.1px;
    color: #555;
    display: flex;
    justify-content: space-between;
  }}
  .sh-val {{
    font-family: Georgia, "Liberation Serif", "Noto Serif", serif;
    font-size: 46px;
    font-weight: 700;
    line-height: 0.92;
    letter-spacing: -1px;
    color: #0b0b0b;
  }}
  .sh-bot {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
  }}
  .sh-pts {{
    font-size: 13px;
    font-weight: 700;
    color: #333;
  }}

  .spark-card {{
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}
  .sp-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 11.5px;
    font-weight: 800;
    color: #333;
  }}
  .sp-range {{
    font-size: 11px;
    font-weight: 700;
    color: #555;
  }}
  .sp-wrap {{
    margin: 2px 0;
  }}
  .sp-bot {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-top: 1px solid #bdbdbd;
    padding-top: 5px;
    font-size: 12.5px;
    font-weight: 800;
    color: #111;
  }}

  /* 2. Broad Indices 3-Column Row (78px) */
  .idx-grid {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 9px;
    height: 78px;
    flex-shrink: 0;
  }}
  .mini-card {{
    background: #ffffff;
    border: 2px solid #111;
    border-radius: 10px;
    padding: 7px 11px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}
  .m-name {{
    font-size: 12px;
    font-weight: 800;
    color: #444;
  }}
  .m-val {{
    font-family: Georgia, "Liberation Serif", serif;
    font-size: 21px;
    font-weight: 700;
    line-height: 1.05;
    color: #0b0b0b;
  }}

  /* Crisp E-Ink Up/Down Badges (Solid Black = UP/红涨, Outlined White = DOWN/绿跌) */
  .pct {{
    display: inline-block;
    font-size: 12.5px;
    font-weight: 800;
    padding: 2px 7px;
    border-radius: 5px;
    font-variant-numeric: tabular-nums;
    line-height: 1.25;
  }}
  .pct-sm {{
    font-size: 11.5px;
    padding: 1px 6px;
  }}
  .pct-up {{
    background: #111111;
    color: #ffffff;
    border: 1.5px solid #111111;
  }}
  .pct-dn {{
    background: #f5f5f5;
    color: #111111;
    border: 1.5px solid #111111;
  }}
  .pct-flat {{
    background: #e5e5e5;
    color: #333333;
    border: 1.5px solid #888888;
  }}

  /* 3. Center Watchlist & Sectors Card */
  .watch-card {{
    flex: 1;
    display: flex;
    flex-direction: column;
    padding: 10px 14px 10px 14px;
    min-height: 0;
  }}
  .sec-head {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-bottom: 6px;
    margin-bottom: 4px;
    border-bottom: 2px solid #111;
    flex-shrink: 0;
  }}
  .sec-title {{
    font-size: 14px;
    font-weight: 900;
    letter-spacing: 1px;
  }}
  .sec-upd {{
    font-size: 11.5px;
    font-weight: 700;
    color: #555;
  }}
  .tbl-head {{
    display: grid;
    grid-template-columns: 1.55fr 0.95fr 1.05fr 0.78fr;
    font-size: 11.5px;
    font-weight: 700;
    color: #666;
    padding: 4px 2px 5px 2px;
    border-bottom: 1px solid #d5d5d5;
    flex-shrink: 0;
  }}
  .tbl-head span:nth-child(n+2) {{ text-align: right; }}

  .st-list {{
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 2px 0;
  }}
  .st-row {{
    display: grid;
    grid-template-columns: 1.55fr 0.95fr 1.05fr 0.78fr;
    align-items: center;
    padding: 6px 2px;
    border-bottom: 1px solid #e2e2e2;
  }}
  .st-row:last-child {{ border-bottom: none; }}
  .st-left {{
    display: flex;
    align-items: baseline;
    gap: 6px;
    min-width: 0;
  }}
  .st-name {{
    font-size: 17px;
    font-weight: 900;
    color: #0d0d0d;
    white-space: nowrap;
  }}
  .st-code {{
    font-size: 11.5px;
    font-weight: 600;
    color: #666;
    font-variant-numeric: tabular-nums;
  }}
  .st-price {{
    text-align: right;
    font-size: 16.5px;
    font-weight: 800;
    font-variant-numeric: tabular-nums;
    color: #111;
  }}
  .st-chg {{ text-align: right; }}
  .st-turn {{
    text-align: right;
    font-size: 13px;
    font-weight: 700;
    color: #444;
    font-variant-numeric: tabular-nums;
  }}

  /* Sector Wind Vane Strip */
  .sector-bar {{
    margin-top: 6px;
    padding-top: 8px;
    border-top: 1.5px solid #111;
    display: flex;
    align-items: center;
    gap: 7px;
    flex-shrink: 0;
  }}
  .sb-label {{
    font-size: 11.5px;
    font-weight: 900;
    color: #111;
    white-space: nowrap;
  }}
  .sb-chips {{
    flex: 1;
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 6px;
  }}
  .sec-chip {{
    background: #f2f2f2;
    border: 1.5px solid #333;
    border-radius: 6px;
    padding: 4px 5px;
    text-align: center;
    line-height: 1.2;
  }}
  .sc-n {{
    display: block;
    font-size: 11.5px;
    font-weight: 800;
    color: #111;
  }}
  .sc-v {{
    display: block;
    font-size: 11.5px;
    font-weight: 800;
    font-variant-numeric: tabular-nums;
    margin-top: 1px;
  }}
  .sc-up {{ color: #000; }}
  .sc-dn {{ color: #555; }}

  /* 4. Bottom AI Market Note Card */
  .note-card {{
    background: #ffffff;
    border: 2px solid #111;
    border-radius: 12px;
    padding: 9px 14px;
    display: flex;
    align-items: center;
    gap: 11px;
    flex-shrink: 0;
  }}
  .note-badge {{
    font-size: 11.5px;
    font-weight: 900;
    background: #e9e9e9;
    border: 1.5px solid #111;
    border-radius: 6px;
    padding: 5px 8px;
    line-height: 1.15;
    text-align: center;
    flex-shrink: 0;
  }}
  .note-txt {{
    font-size: 13.5px;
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
    <section class="hero-grid">
      <div class="card sh-card">
        <div class="kicker"><span>A-SHARE · 上证指数</span><span>000001</span></div>
        <div class="sh-val">{sh.price:,.2f}</div>
        <div class="sh-bot">
          {_fmt_pct_pill(sh.change_pct)}
          <span class="sh-pts">{delta_sign}{sh.change:.2f}</span>
        </div>
      </div>

      <div class="card-tint spark-card">
        <div class="sp-top">
          <span>上证 20 日趋势</span>
          <span class="sp-range">{k_min} – {k_max}</span>
        </div>
        <div class="sp-wrap">{spark_svg}</div>
        <div class="sp-bot">
          <span>沪深成交 {turn_str}</span>
          <span>{esc(snap.market_status)}</span>
        </div>
      </div>
    </section>

    <section class="idx-grid">
      {sub_cards_html}
    </section>

    <section class="card watch-card">
      <div class="sec-head">
        <span class="sec-title">● A 股核心自选追踪</span>
        <span class="sec-upd">{"LIVE QUOTE · 5 / 5" if snap.live_ok else "OFFLINE DEMO · 5 / 5"}</span>
      </div>
      <div class="tbl-head">
        <span>名称 / 代码</span>
        <span>最新价</span>
        <span>涨跌幅</span>
        <span>成交额</span>
      </div>
      <div class="st-list">
        {watch_rows_html}
      </div>
      <div class="sector-bar">
        <span class="sb-label">行业风向</span>
        <div class="sb-chips">{sector_chips_html}</div>
      </div>
    </section>

    <footer class="note-card">
      <div class="note-badge">AI<br/>复盘</div>
      <div class="note-txt">{esc(ai_note)}</div>
    </footer>
  </main>
</body>
</html>
"""


def _pillow_fallback_stock(now: datetime, snap: AShareSnapshot, ai_note: str) -> Image.Image:
    img, draw = new_canvas(bg=255)
    draw.rectangle([20, 42, KINDLE_WIDTH - 20, 780], outline=20, width=2)
    sh = snap.sh_index
    draw.text((36, 56), f"A股行情看板 · {snap.market_status} (5/5)", font=load_font(22, bold=True), fill=10)
    draw.text((36, 94), f"上证指数 {sh.price:.2f} ({sh.change_pct:+.2f}%) · 沪深成交 {_fmt_turnover(snap.total_turnover_yi)}", font=load_font(18, bold=True), fill=20)
    y = 148
    for st in snap.watchlist[:6]:
        line = f"{st.name} ({st.code})   {st.price:.2f}   {st.change_pct:+.2f}%   {_fmt_turnover(st.turnover_yi)}"
        draw.text((36, y), line, font=load_font(17), fill=15)
        y += 44
    draw_wrapped_text(draw, f"AI 复盘：{ai_note}", (36, 680), font=load_font(15, bold=True), max_width=528, fill=20, max_lines=3)
    return img


def render_stock_board(now: datetime, weather: WeatherInfo, ai: AIClient) -> Image.Image:
    _ = weather
    snap = fetch_ashare_snapshot(now)
    ai_note = _compose_market_note(ai, now, snap)
    html_doc = _build_stock_html(now, snap, ai_note)
    rendered = render_html_to_kindle_image(html_doc)
    if rendered is not None:
        return rendered
    return _pillow_fallback_stock(now, snap, ai_note)
