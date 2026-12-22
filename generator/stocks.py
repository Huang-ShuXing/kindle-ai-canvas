"""Free, zero-dependency China A-share live market & intraday minute fetcher (Tencent Finance)."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
import json
import os
import re
from urllib.request import Request, urlopen


DEFAULT_WATCHLIST = [
    "sz002594",  # 比亚迪
    "sh688825",  # 长鑫科技
    "sz000063",  # 中兴通讯
    "sz002555",  # 三七互娱
    "sz002558",  # 巨人网络
    "sz300328",  # 宜安科技
]

CORE_INDICES = [
    ("sh000001", "上证指数"),
    ("sz399001", "深证成指"),
    ("sz399006", "创业板指"),
    ("sh000688", "科创50"),
]

SECTOR_ETFS = [
    ("sh512480", "半导体"),
    ("sz159819", "人工智能"),
    ("sh512000", "券商"),
    ("sh515030", "新能源"),
    ("sh512800", "银行"),
    ("sh512010", "医药"),
]


@dataclass
class QuoteItem:
    symbol: str
    code: str
    name: str
    price: float
    prev_close: float
    change: float
    change_pct: float
    high: float = 0.0
    low: float = 0.0
    turnover_yi: float = 0.0    # 成交额（亿元）
    turnover_rate: float = 0.0  # 换手率（%）
    vol_ratio: float = 0.0      # 量比
    pe_ttm: float = 0.0         # 市盈率 PE
    amplitude: float = 0.0      # 振幅（%）
    total_cap_yi: float = 0.0   # 总市值（亿元）
    quote_date: str = ""        # MM.DD
    intraday: list[float] = field(default_factory=list)  # 当日分时价格曲线


@dataclass
class AShareSnapshot:
    sh_index: QuoteItem
    sub_indices: list[QuoteItem] = field(default_factory=list)
    watchlist: list[QuoteItem] = field(default_factory=list)
    sectors: list[QuoteItem] = field(default_factory=list)
    sh_series: list[float] = field(default_factory=list)
    sh_series_label: str = "上证当日分时"
    total_turnover_yi: float = 0.0
    market_status: str = "收盘"
    quote_date: str = ""
    live_ok: bool = False


def normalize_ashare_symbol(raw: str) -> str:
    """Accept 'sh688825', '688825', or 'sz002594:比亚迪' and return normalized Tencent symbol."""
    token = raw.strip().split(":")[0].strip().lower()
    if not token:
        return ""
    if re.match(r"^(sh|sz|bj)\d{6}$", token):
        return token
    digits = re.sub(r"\D", "", token)
    if len(digits) == 6:
        if digits.startswith(("5", "6", "9")):
            return f"sh{digits}"
        if digits.startswith(("4", "8")):
            return f"bj{digits}"
        return f"sz{digits}"
    return ""


def get_configured_watchlist() -> list[str]:
    env_val = (os.getenv("STOCK_WATCHLIST") or "").strip()
    if not env_val:
        return list(DEFAULT_WATCHLIST)
    symbols: list[str] = []
    for part in re.split(r"[,;\s]+", env_val):
        sym = normalize_ashare_symbol(part)
        if sym and sym not in symbols:
            symbols.append(sym)
    return symbols[:6] if symbols else list(DEFAULT_WATCHLIST)


def _safe_float(val: str, default: float = 0.0) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def _parse_tencent_quotes(raw_text: str) -> dict[str, QuoteItem]:
    result: dict[str, QuoteItem] = {}
    for line in raw_text.splitlines():
        line = line.strip()
        m = re.match(r'^v_([a-z0-9_]+)="(.*)";?$', line)
        if not m:
            continue
        sym = m.group(1).lower()
        parts = m.group(2).split("~")
        if len(parts) < 38:
            continue

        name = parts[1].strip()
        code = parts[2].strip()
        price = _safe_float(parts[3])
        prev_close = _safe_float(parts[4])
        change = _safe_float(parts[31])
        change_pct = _safe_float(parts[32])
        high = _safe_float(parts[33])
        low = _safe_float(parts[34])

        # Field 37 is turnover in 万元 (10,000 RMB); convert to 亿元 (/ 10000)
        turnover_wan = _safe_float(parts[37])
        turnover_yi = turnover_wan / 10000.0 if turnover_wan > 0 else 0.0
        turnover_rate = _safe_float(parts[38]) if len(parts) > 38 else 0.0
        pe_ttm = _safe_float(parts[39]) if len(parts) > 39 else 0.0
        amplitude = _safe_float(parts[43]) if len(parts) > 43 else 0.0
        total_cap_yi = _safe_float(parts[45]) if len(parts) > 45 else 0.0
        vol_ratio = _safe_float(parts[49]) if len(parts) > 49 else 0.0

        # Fallback: field 35 format "price/vol/turnover_yuan"
        if turnover_yi <= 0 and "/" in parts[35]:
            sub = parts[35].split("/")
            if len(sub) >= 3:
                turnover_yi = _safe_float(sub[2]) / 1e8

        ts = parts[30].strip()
        qdate = ""
        if len(ts) >= 8 and ts[:8].isdigit():
            qdate = f"{ts[4:6]}.{ts[6:8]}"

        if price <= 0 and prev_close > 0:
            price = prev_close

        result[sym] = QuoteItem(
            symbol=sym,
            code=code,
            name=name,
            price=price,
            prev_close=prev_close,
            change=change,
            change_pct=change_pct,
            high=high,
            low=low,
            turnover_yi=turnover_yi,
            turnover_rate=turnover_rate,
            vol_ratio=vol_ratio,
            pe_ttm=pe_ttm,
            amplitude=amplitude,
            total_cap_yi=total_cap_yi,
            quote_date=qdate,
        )
    return result


def _fetch_intraday_minutes(symbol: str) -> list[float]:
    """Fetch intraday minute-by-minute prices (09:30~15:00) from Tencent Finance."""
    try:
        url = f"https://web.ifzq.gtimg.cn/appstock/app/minute/query?code={symbol}"
        req = Request(url, headers={"User-Agent": "Mozilla/5.0 KindleAICanvas/3.2"})
        with urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="ignore"))
        rows = payload.get("data", {}).get(symbol, {}).get("data", {}).get("data", [])
        prices: list[float] = []
        for row in rows:
            if not isinstance(row, str):
                continue
            cols = row.split()
            if len(cols) >= 2:
                hhmm = cols[0]
                # Keep regular A-share continuous trading session (09:30 ~ 15:00)
                if hhmm.isdigit() and int(hhmm) > 1500:
                    continue
                p = _safe_float(cols[1])
                if p > 0:
                    prices.append(p)
        # Downsample smoothly to <= 60 points for ultra-crisp E-Ink SVG polyline
        if len(prices) > 60:
            step = len(prices) / 60.0
            sampled = [prices[int(i * step)] for i in range(59)]
            sampled.append(prices[-1])
            return sampled
        return prices
    except Exception as exc:
        print(f"[Stock WARN] Intraday fetch failed for {symbol}: {exc}")
        return []


def _fetch_sh_kline(days: int = 20) -> list[float]:
    try:
        url = f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh000001,day,,,{days},qfq"
        req = Request(url, headers={"User-Agent": "Mozilla/5.0 KindleAICanvas/3.2"})
        with urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        rows = data.get("data", {}).get("sh000001", {}).get("day", [])
        closes = [_safe_float(r[2]) for r in rows if isinstance(r, list) and len(r) >= 3]
        return [c for c in closes if c > 0]
    except Exception as exc:
        print(f"[Stock WARN] K-line fetch failed: {exc}")
        return []


def _infer_market_status(now: datetime, quote_date: str) -> str:
    today_mmdd = now.strftime("%m.%d")
    hhmm = now.strftime("%H:%M")
    if now.weekday() >= 5:
        return f"{quote_date} 收盘" if quote_date else "周末休市"
    hm = now.hour * 100 + now.minute
    if 930 <= hm <= 1130 or 1300 <= hm < 1500:
        return f"{today_mmdd} {hhmm} 盘中"
    if 1130 < hm < 1300:
        return f"{today_mmdd} {hhmm} 午休"
    if hm >= 1500:
        return f"{quote_date or today_mmdd} 收盘"
    if quote_date and quote_date != today_mmdd:
        return f"{quote_date} 收盘"
    return f"{today_mmdd} 盘前"


def fetch_ashare_snapshot(now: datetime) -> AShareSnapshot:
    """Fetch A-share core indices, customizable watchlist + intraday minute charts, and sector ETFs."""
    watch_syms = get_configured_watchlist()
    all_syms: list[str] = []
    for s, _ in CORE_INDICES:
        all_syms.append(s)
    for s in watch_syms:
        if s not in all_syms:
            all_syms.append(s)
    for s, _ in SECTOR_ETFS:
        if s not in all_syms:
            all_syms.append(s)

    quotes: dict[str, QuoteItem] = {}
    try:
        url = "https://qt.gtimg.cn/q=" + ",".join(all_syms)
        req = Request(url, headers={"User-Agent": "Mozilla/5.0 KindleAICanvas/3.2"})
        with urlopen(req, timeout=10) as resp:
            raw_text = resp.read().decode("gbk", errors="ignore")
        quotes = _parse_tencent_quotes(raw_text)
    except Exception as exc:
        print(f"[Stock WARN] Tencent Finance fetch failed: {exc}")

    if "sh000001" in quotes:
        # Fetch intraday minute charts for all 4 major indices + all 6 watchlist stocks in parallel (~0.25s)
        chart_targets = [sym for sym, _ in CORE_INDICES if sym in quotes] + [
            sym for sym in watch_syms if sym in quotes
        ]
        intraday_map: dict[str, list[float]] = {}
        with ThreadPoolExecutor(max_workers=10) as pool:
            futs = {sym: pool.submit(_fetch_intraday_minutes, sym) for sym in chart_targets}
            for sym, fut in futs.items():
                try:
                    intraday_map[sym] = fut.result()
                except Exception:
                    intraday_map[sym] = []

        sh = quotes["sh000001"]
        sh.name = "上证指数"
        sh.intraday = intraday_map.get("sh000001", [])

        sh_series = sh.intraday
        sh_series_label = "上证当日分时"
        if len(sh_series) < 2:
            sh_series = _fetch_sh_kline(days=20)
            sh_series_label = "上证 20 日趋势"

        sub_indices: list[QuoteItem] = []
        for sym, label in CORE_INDICES[1:]:
            if sym in quotes:
                item = quotes[sym]
                item.name = label
                item.intraday = intraday_map.get(sym, [])
                sub_indices.append(item)

        watchlist: list[QuoteItem] = []
        for sym in watch_syms:
            if sym in quotes:
                st = quotes[sym]
                st.intraday = intraday_map.get(sym, [])
                watchlist.append(st)

        sectors: list[QuoteItem] = []
        for sym, short_name in SECTOR_ETFS:
            if sym in quotes:
                sec = quotes[sym]
                sec.name = short_name
                sectors.append(sec)
        sectors.sort(key=lambda x: x.change_pct, reverse=True)

        sz_turn = quotes["sz399001"].turnover_yi if "sz399001" in quotes else 0.0
        total_turn = sh.turnover_yi + sz_turn
        qdate = sh.quote_date or now.strftime("%m.%d")

        return AShareSnapshot(
            sh_index=sh,
            sub_indices=sub_indices,
            watchlist=watchlist,
            sectors=sectors,
            sh_series=sh_series,
            sh_series_label=sh_series_label,
            total_turnover_yi=total_turn,
            market_status=_infer_market_status(now, qdate),
            quote_date=qdate,
            live_ok=True,
        )

    # Graceful offline fallback so rendering never crashes
    fallback_sh = QuoteItem(
        "sh000001", "000001", "上证指数", 3619.74, 3616.04, 3.70, 0.10, 3641.24, 3603.73, 6204.0, now.strftime("%m.%d"),
        intraday=[3625, 3618, 3610, 3608, 3615, 3622, 3630, 3628, 3619, 3620],
    )
    return AShareSnapshot(
        sh_index=fallback_sh,
        sub_indices=[
            QuoteItem("sz399001", "399001", "深证成指", 10722.55, 10813.00, -90.45, -0.84, 0, 0, 7300.0, intraday=[10810, 10790, 10770, 10740, 10722]),
            QuoteItem("sz399006", "399006", "创业板指", 2338.39, 2366.50, -28.11, -1.19, intraday=[2365, 2358, 2345, 2340, 2338]),
            QuoteItem("sh000688", "000688", "科创50", 1343.90, 1340.15, 3.75, 0.28, intraday=[1339, 1341, 1346, 1342, 1344]),
        ],
        watchlist=[
            QuoteItem("sz002594", "002594", "比亚迪", 74.45, 74.59, -0.14, -0.19, turnover_yi=13.2, intraday=[75.1, 74.8, 74.6, 74.9, 74.5, 74.45]),
            QuoteItem("sh688825", "688825", "长鑫科技", 68.20, 66.80, 1.40, 2.10, turnover_yi=42.5, intraday=[66.9, 67.3, 67.8, 67.5, 68.0, 68.2]),
            QuoteItem("sz000063", "000063", "中兴通讯", 34.80, 34.50, 0.30, 0.87, turnover_yi=26.1, intraday=[34.5, 34.6, 34.9, 34.7, 34.8, 34.8]),
            QuoteItem("sz002555", "002555", "三七互娱", 18.65, 18.80, -0.15, -0.80, turnover_yi=8.4, intraday=[18.8, 18.7, 18.6, 18.7, 18.65, 18.65]),
            QuoteItem("sz002558", "002558", "巨人网络", 18.90, 18.93, -0.03, -0.16, turnover_yi=6.1, intraday=[18.76, 18.82, 18.88, 18.95, 18.89, 18.90]),
            QuoteItem("sz300328", "300328", "宜安科技", 11.25, 11.10, 0.15, 1.35, turnover_yi=6.2, intraday=[11.1, 11.15, 11.2, 11.18, 11.28, 11.25]),
        ],
        sectors=[
            QuoteItem("sh512010", "512010", "医药", 1.0, 0.99, 0.01, 0.79),
            QuoteItem("sh512800", "512800", "银行", 1.0, 0.99, 0.01, 0.56),
            QuoteItem("sh512000", "512000", "券商", 1.0, 1.0, 0.0, 0.00),
            QuoteItem("sz159819", "159819", "人工智能", 1.0, 1.01, -0.01, -1.50),
        ],
        sh_series=fallback_sh.intraday,
        sh_series_label="上证当日分时",
        total_turnover_yi=13504.0,
        market_status="离线示例",
        quote_date=now.strftime("%m.%d"),
        live_ok=False,
    )
