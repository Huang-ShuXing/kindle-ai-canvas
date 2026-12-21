"""Scene 5 / Deck Page 5 (Style C Pro — China A-Share Market Dashboard):
- Dedicated 40px white top safe-zone for Kindle's native status bar
- Top Bento Row: Shanghai Composite Hero Card + Light-Gray Intraday Trend & Turnover Card
- 3-Column Broad Indices Row: SZSE Component / ChiNext / STAR 50
- Center Card: 6-Stock Customizable A-Share Watchlist WITH per-stock Intraday Sparkline SVG + Sector ETFs
- Bottom Card: Gemini AI Concise A-Share Market Commentary
"""

from datetime import datetime
import html as html_lib
import json
from pathlib import Path
from PIL import Image

from generator.ai_client import AIClient
from generator.eink_render import (
    KINDLE_WIDTH,
    draw_wrapped_text,
    load_font,
    new_canvas,
)
from generator.html_render import render_html_to_kindle_image
from generator.news_curation import fit_complete_text
from generator.stocks import AShareSnapshot, QuoteItem, fetch_ashare_snapshot
from generator.weather import WeatherInfo

STOCK_META_FILE = "stock_meta.json"


def should_refresh_stock_board(now: datetime, out_dir: Path) -> tuple[bool, str]:
    """Refresh A-share board every hour on weekdays 10:00-15:59 (10,11,12,13,14,15).
    Outside trading hours / weekends, reuse the already-saved closing snapshot to save AI quota.
    """
    deck_img = out_dir / "deck_5.png"
    meta_path = out_dir / STOCK_META_FILE
    if not deck_img.is_file() or not meta_path.is_file():
        return True, "no cached stock image yet"

    # Weekday 10:00 ~ 15:59 -> ALWAYS refresh every hour (covers 10:00, 11:00, 12:00, 13:00, 14:00, 15:00)
    is_weekday = now.weekday() < 5
    if is_weekday and 10 <= now.hour <= 15:
        return True, f"weekday trading window ({now.strftime('%H:%M')})"

    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except Exception:
        return True, "corrupt stock meta"

    # After 15:00 on a weekday, ensure we captured today's official close at least once
    today_mmdd = now.strftime("%m.%d")
    if is_weekday and now.hour >= 16:
        if meta.get("quote_date") == today_mmdd and meta.get("is_closed"):
            return False, f"already saved {today_mmdd} official close"
        return True, f"capturing {today_mmdd} closing snapshot"

    # Weekday before 10:00 or weekend -> reuse previous closing snapshot (0 tokens!)
    return False, f"market closed ({meta.get('market_status', 'closed')}); reusing cached close"


def record_stock_meta(now: datetime, out_dir: Path, snap: AShareSnapshot) -> None:
    is_closed = ("收盘" in snap.market_status) or (now.weekday() >= 5) or (now.hour >= 15)
    payload = {
        "quote_date": snap.quote_date or now.strftime("%m.%d"),
        "market_status": snap.market_status,
        "is_closed": is_closed,
        "updated_at": now.strftime("%Y-%m-%d %H:%M"),
        "sh_price": snap.sh_index.price,
    }
    try:
        (out_dir / STOCK_META_FILE).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except Exception:
        pass


def _fmt_turnover(yi: float) -> str:
    if yi >= 10000:
        return f"{yi / 10000:.2f}万亿"
    if yi >= 100:
        return f"{yi:,.0f}亿"
    if yi > 0:
        return f"{yi:.1f}亿"
    return "—"


def _fmt_cap(yi: float) -> str:
    if yi >= 10000:
        return f"{yi / 10000:.2f}万亿"
    if yi >= 10:
        return f"{yi:.0f}亿"
    return "—"


def _fmt_pe(pe: float) -> str:
    if pe > 999:
        return "999+"
    if pe > 0:
        return f"{pe:.1f}"
    if pe < 0:
        return "亏损"
    return "—"


def _fmt_pct_pill(pct: float, extra_cls: str = "") -> str:
    if pct > 0.005:
        return f'<span class="pct pct-up {extra_cls}">▲ +{pct:.2f}%</span>'
    if pct < -0.005:
        return f'<span class="pct pct-dn {extra_cls}">▼ {pct:.2f}%</span>'
    return f'<span class="pct pct-flat {extra_cls}">• 0.00%</span>'


def _svg_sparkline(
    values: list[float],
    ref_price: float = 0.0,
    width: float = 240.0,
    height: float = 58.0,
    stroke_w: float = 2.3,
    dot_r: float = 3.4,
    fill_color: str = "#d2d2d2",
) -> str:
    if len(values) < 2:
        mid = height / 2.0
        return (
            f'<svg width="100%" height="{height:.0f}" viewBox="0 0 {width:.0f} {height:.0f}" '
            f'xmlns="http://www.w3.org/2000/svg">'
            f'<line x1="4" y1="{mid:.1f}" x2="{width - 4:.1f}" y2="{mid:.1f}" '
            f'stroke="#888" stroke-width="1.4" stroke-dasharray="3 3"/>'
            "</svg>"
        )

    pad_x = 4.0
    pad_y = 5.0
    all_vals = list(values)
    if ref_price > 0:
        all_vals.append(ref_price)
    vmin, vmax = min(all_vals), max(all_vals)
    span = max(vmax - vmin, max(vmax * 0.002, 1e-6))
    step = (width - 2 * pad_x) / max(len(values) - 1, 1)

    def y_of(v: float) -> float:
        return pad_y + (vmax - v) / span * (height - 2 * pad_y)

    pts = [(pad_x + i * step, y_of(v)) for i, v in enumerate(values)]
    poly_pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area_pts = (
        f"{pts[0][0]:.1f},{height - pad_y:.1f} "
        + poly_pts
        + f" {pts[-1][0]:.1f},{height - pad_y:.1f}"
    )
    lx, ly = pts[-1]
    base_y = y_of(ref_price) if ref_price > 0 else height / 2.0

    return (
        f'<svg width="100%" height="{height:.0f}" viewBox="0 0 {width:.0f} {height:.0f}" '
        f'xmlns="http://www.w3.org/2000/svg">'
        f'<polygon points="{area_pts}" fill="{fill_color}" opacity="0.65"/>'
        f'<line x1="{pad_x:.1f}" y1="{base_y:.1f}" x2="{width - pad_x:.1f}" y2="{base_y:.1f}" '
        f'stroke="#8e8e8e" stroke-width="1.1" stroke-dasharray="3 2.5"/>'
        f'<polyline points="{poly_pts}" fill="none" stroke="#111111" stroke-width="{stroke_w:.1f}" '
        f'stroke-linejoin="round" stroke-linecap="round"/>'
        f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="{dot_r:.1f}" fill="#111111"/>'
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
            f"关注自选股：{watch_summary}。\n\n"
            "请结合以上真实盘面数字，写一段适合墨水屏底部的极简盘面观察，严格返回 JSON：\n"
            '{"note": "严格 26-40 字中文点评（不要超过 42 字，确保两行内完整说完不截断），客观概括指数、量能与自选/板块分化"}'
        ),
    )
    if payload and payload.get("note"):
        return fit_complete_text(str(payload["note"]), 46.0, is_sentence=True)

    sh = snap.sh_index
    dir_word = "震荡走强" if sh.change_pct >= 0 else "震荡整理"
    lead_sec = snap.sectors[0].name if snap.sectors else "科技成长"
    return f"上证报 {sh.price:.2f} 点（{sh.change_pct:+.2f}%），沪深成交 {turn_str}，整体{dir_word}，{lead_sec}方向偏强。"


def _build_stock_html(now: datetime, snap: AShareSnapshot, ai_note: str) -> str:
    esc = html_lib.escape
    sh = snap.sh_index
    turn_str = _fmt_turnover(snap.total_turnover_yi)
    sh_spark_svg = _svg_sparkline(
        snap.sh_series,
        ref_price=sh.prev_close if snap.sh_series_label == "上证当日分时" else 0.0,
        width=240.0,
        height=56.0,
        stroke_w=2.3,
        dot_r=3.5,
        fill_color="#cfcfcf",
    )

    k_min = f"{min(snap.sh_series):.0f}" if snap.sh_series else f"{sh.low:.0f}"
    k_max = f"{max(snap.sh_series):.0f}" if snap.sh_series else f"{sh.high:.0f}"
    delta_sign = "+" if sh.change >= 0 else ""

    sub_cards_html = "\n".join(
        f"""
        <div class="mini-card">
          <div class="m-top">
            <span class="m-name">{esc(idx.name)}</span>
            <div class="m-spark">
              {_svg_sparkline(idx.intraday, ref_price=idx.prev_close, width=68.0, height=22.0, stroke_w=1.8, dot_r=2.2, fill_color='#e3e3e3')}
            </div>
          </div>
          <div class="m-val">{idx.price:,.2f}</div>
          <div class="m-bot">
            {_fmt_pct_pill(idx.change_pct, 'pct-sm')}
            <span class="m-pts">{'+' if idx.change >= 0 else ''}{idx.change:.2f}</span>
          </div>
        </div>
        """
        for idx in snap.sub_indices[:3]
    )

    watch_rows_html = "\n".join(
        f"""
        <div class="st-row">
          <div class="st-left">
            <div class="st-name">{esc(st.name)}</div>
            <div class="st-meta">{esc(st.code)} · 市值{_fmt_cap(st.total_cap_yi)}</div>
          </div>
          <div class="st-chart-col">
            <div class="st-chart">
              {_svg_sparkline(st.intraday, ref_price=st.prev_close, width=114.0, height=30.0, stroke_w=1.9, dot_r=2.5, fill_color='#e0e0e0')}
            </div>
            <div class="st-hl">{st.low:.2f}–{st.high:.2f} · 振{st.amplitude:.1f}%</div>
          </div>
          <div class="st-metrics">
            <div class="sm-line"><span>换手<b>{st.turnover_rate:.2f}%</b></span><span>量比<b>{st.vol_ratio:.2f}</b></span></div>
            <div class="sm-line"><span>成交<b>{_fmt_turnover(st.turnover_yi)}</b></span><span>PE<b>{_fmt_pe(st.pe_ttm)}</b></span></div>
          </div>
          <div class="st-right">
            <div class="st-price">{st.price:,.2f}</div>
            <div class="st-chg">{_fmt_pct_pill(st.change_pct, 'pct-sm')}</div>
          </div>
        </div>
        """
        for st in snap.watchlist[:6]
    )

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
    gap: 9px;
  }}

  .card {{
    background: #ffffff;
    border: 2px solid #000000;
    border-radius: 12px;
    padding: 11px 14px;
  }}
  .card-tint {{
    background: #f5f5f5;
    border: 2px solid #000000;
    border-top: 6px solid #000000;
    border-radius: 12px;
    padding: 9px 14px 10px 14px;
  }}

  /* 1. Top Hero Row (132px) */
  .hero-grid {{
    display: grid;
    grid-template-columns: 1.06fr 1.18fr;
    gap: 10px;
    height: 132px;
    flex-shrink: 0;
  }}
  .sh-card {{
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 10px 14px 11px 14px;
  }}
  .kicker {{
    font-size: 13px;
    font-weight: 900;
    color: #111;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }}
  .kicker-code {{
    font-size: 11px;
    font-weight: 700;
    color: #666;
    letter-spacing: 0.6px;
  }}
  .sh-val {{
    font-size: 42px;
    font-weight: 900;
    line-height: 0.98;
    letter-spacing: -1.2px;
    font-variant-numeric: tabular-nums;
    color: #0b0b0b;
  }}
  .sh-bot {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    padding-top: 6px;
    border-top: 1px solid #dedede;
  }}
  .sh-pts {{
    font-size: 13px;
    font-weight: 800;
    color: #333;
    font-variant-numeric: tabular-nums;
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
    font-size: 12px;
    font-weight: 900;
    color: #111;
  }}
  .sp-range {{
    font-size: 11px;
    font-weight: 700;
    color: #555;
    font-variant-numeric: tabular-nums;
  }}
  .sp-wrap {{ margin: 1px 0; }}
  .sp-bot {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-top: 1px solid #bdbdbd;
    padding-top: 5px;
    font-size: 12px;
    font-weight: 800;
    color: #111;
  }}

  /* 2. Broad Indices 3-Column Row (84px) */
  .idx-grid {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 9px;
    height: 84px;
    flex-shrink: 0;
  }}
  .mini-card {{
    background: #ffffff;
    border: 2px solid #111;
    border-radius: 10px;
    padding: 7px 10px 8px 10px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}
  .m-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 4px;
  }}
  .m-name {{
    font-size: 12.5px;
    font-weight: 900;
    color: #222;
    white-space: nowrap;
  }}
  .m-spark {{
    width: 68px;
    height: 22px;
    flex-shrink: 0;
  }}
  .m-val {{
    font-size: 21px;
    font-weight: 900;
    line-height: 1.02;
    letter-spacing: -0.5px;
    font-variant-numeric: tabular-nums;
    color: #0b0b0b;
  }}
  .m-bot {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 4px;
  }}
  .m-pts {{
    font-size: 11px;
    font-weight: 700;
    color: #555;
    font-variant-numeric: tabular-nums;
  }}

  /* High-Contrast E-Ink Up/Down Badges */
  .pct {{
    display: inline-block;
    font-size: 12px;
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

  /* 3. Center Watchlist + Per-Stock Intraday Charts Card */
  .watch-card {{
    flex: 1;
    display: flex;
    flex-direction: column;
    padding: 9px 14px 8px 14px;
    min-height: 0;
  }}
  .sec-head {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-bottom: 5px;
    margin-bottom: 2px;
    border-bottom: 2px solid #111;
    flex-shrink: 0;
  }}
  .sec-title {{
    font-size: 14px;
    font-weight: 900;
    letter-spacing: 0.8px;
  }}
  .sec-upd {{
    font-size: 11.5px;
    font-weight: 700;
    color: #555;
  }}
  .tbl-head {{
    display: grid;
    grid-template-columns: 1.18fr 1.18fr 1.48fr 0.88fr;
    font-size: 11px;
    font-weight: 700;
    color: #666;
    padding: 3px 2px 4px 2px;
    border-bottom: 1px solid #d5d5d5;
    flex-shrink: 0;
  }}
  .tbl-head span:nth-child(2) {{ text-align: center; }}
  .tbl-head span:nth-child(3) {{ text-align: center; }}
  .tbl-head span:nth-child(4) {{ text-align: right; }}

  .st-list {{
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 1px 0;
  }}
  .st-row {{
    display: grid;
    grid-template-columns: 1.18fr 1.18fr 1.48fr 0.88fr;
    align-items: center;
    gap: 4px;
    padding: 2.5px 2px;
    border-bottom: 1px solid #e2e2e2;
  }}
  .st-row:last-child {{ border-bottom: none; }}
  .st-left {{
    display: flex;
    flex-direction: column;
    min-width: 0;
  }}
  .st-name {{
    font-size: 16.5px;
    font-weight: 900;
    color: #000000;
    line-height: 1.18;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .st-meta {{
    font-size: 11px;
    font-weight: 700;
    color: #2b2b2b;
    margin-top: 3px;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }}
  .st-chart-col {{
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 0 3px;
  }}
  .st-chart {{
    width: 100%;
    display: flex;
    align-items: center;
  }}
  .st-hl {{
    font-size: 10px;
    font-weight: 700;
    color: #2b2b2b;
    margin-top: 1px;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }}
  .st-metrics {{
    background: #fafafa;
    border: 1px solid #aaaaaa;
    border-radius: 6px;
    padding: 4px 7px;
    display: flex;
    flex-direction: column;
    gap: 3px;
  }}
  .sm-line {{
    display: flex;
    justify-content: space-between;
    font-size: 10.8px;
    color: #333333;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }}
  .sm-line b {{
    color: #000000;
    font-weight: 900;
    margin-left: 2px;
  }}
  .st-right {{
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    gap: 3px;
  }}
  .st-price {{
    text-align: right;
    font-size: 16.5px;
    font-weight: 900;
    line-height: 1.05;
    font-variant-numeric: tabular-nums;
    color: #0d0d0d;
  }}
  .st-chg {{ text-align: right; }}

  /* Sector Wind Vane Strip */
  .sector-bar {{
    margin-top: 4px;
    padding-top: 6px;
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
    background: #f8f8f8;
    border: 1.5px solid #000;
    border-radius: 6px;
    padding: 4px 5px;
    text-align: center;
    line-height: 1.2;
  }}
  .sc-n {{
    display: block;
    font-size: 12px;
    font-weight: 900;
    color: #000;
  }}
  .sc-v {{
    display: block;
    font-size: 11.8px;
    font-weight: 800;
    font-variant-numeric: tabular-nums;
    margin-top: 1px;
  }}
  .sc-up {{ color: #000; }}
  .sc-dn {{ color: #333; }}

  /* 4. Bottom AI Market Note Card */
  .note-card {{
    background: #ffffff;
    border: 2px solid #000;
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
    background: #f5f5f5;
    border: 1.5px solid #000;
    border-radius: 6px;
    padding: 5px 8px;
    line-height: 1.15;
    text-align: center;
    flex-shrink: 0;
  }}
  .note-txt {{
    font-size: 13.8px;
    font-weight: 800;
    line-height: 1.42;
    color: #000;
  }}
</style>
</head>
<body>
  <main class="page">
    <section class="hero-grid">
      <div class="card sh-card">
        <div class="kicker"><span>● 上证指数</span><span class="kicker-code">SH 000001</span></div>
        <div class="sh-val">{sh.price:,.2f}</div>
        <div class="sh-bot">
          {_fmt_pct_pill(sh.change_pct)}
          <span class="sh-pts">{delta_sign}{sh.change:.2f} 点</span>
        </div>
      </div>

      <div class="card-tint spark-card">
        <div class="sp-top">
          <span>{esc(snap.sh_series_label)}</span>
          <span class="sp-range">{k_min} – {k_max}</span>
        </div>
        <div class="sp-wrap">{sh_spark_svg}</div>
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
        <span class="sec-title">● A 股自选追踪 · 当日分时</span>
        <span class="sec-upd">{"LIVE QUOTE · 5 / 5" if snap.live_ok else "OFFLINE DEMO · 5 / 5"}</span>
      </div>
      <div class="tbl-head">
        <span>名称 / 市值</span>
        <span>当日分时 / 振幅</span>
        <span>换手 · 量比 · 成交 · PE</span>
        <span>最新价 / 涨跌</span>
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


def render_stock_board(
    now: datetime,
    weather: WeatherInfo,
    ai: AIClient,
    out_dir: Path | None = None,
) -> Image.Image:
    _ = weather
    snap = fetch_ashare_snapshot(now)
    ai_note = _compose_market_note(ai, now, snap)
    html_doc = _build_stock_html(now, snap, ai_note)
    rendered = render_html_to_kindle_image(html_doc)
    img = rendered if rendered is not None else _pillow_fallback_stock(now, snap, ai_note)
    if out_dir is not None and snap.live_ok:
        record_stock_meta(now, out_dir, snap)
    return img
