"""Free, zero-dependency China A-share live market & K-line fetcher (Tencent Finance + fallback)."""

from dataclasses import dataclass, field
from datetime import datetime
import json
import os
import re
from urllib.request import Request, urlopen


DEFAULT_WATCHLIST = [
    "sh600519",  # 贵州茅台
    "sz300750",  # 宁德时代
    "sz002594",  # 比亚迪
    "sh688981",  # 中芯国际
    "sh601318",  # 中国平安
    "sh600036",  # 招商银行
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
    turnover_yi: float = 0.0  # 成交额（亿元）
    quote_date: str = ""      # MM.DD


@dataclass
class AShareSnapshot:
    sh_index: QuoteItem
    sub_indices: list[QuoteItem] = field(default_factory=list)
    watchlist: list[QuoteItem] = field(default_factory=list)
    sectors: list[QuoteItem] = field(default_factory=list)
    sh_kline: list[float] = field(default_factory=list)
    total_turnover_yi: float = 0.0
    market_status: str = "收盘"
    quote_date: str = ""
    live_ok: bool = False


def normalize_ashare_symbol(raw: str) -> str:
    """Accept 'sh600519', '600519', or 'sh600519:茅台' and return normalized Tencent symbol."""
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
            quote_date=qdate,
        )
    return result


def _fetch_sh_kline(days: int = 20) -> list[float]:
    try:
        url = f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh000001,day,,,{days},qfq"
        req = Request(url, headers={"User-Agent": "Mozilla/5.0 KindleAICanvas/3.1"})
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
    if now.weekday() >= 5:
        return f"{quote_date} 收盘" if quote_date else "周末休市"
    hm = now.hour * 100 + now.minute
    if 930 <= hm <= 1130 or 1300 <= hm <= 1500:
        return "盘中实时"
    if 1130 < hm < 1300:
        return "午间休市"
    if quote_date and quote_date != today_mmdd:
        return f"{quote_date} 收盘"
    return "收盘定格"


def fetch_ashare_snapshot(now: datetime) -> AShareSnapshot:
    """Fetch A-share core indices, customizable watchlist, sector ETFs, and 20-day SH kline."""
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
        req = Request(url, headers={"User-Agent": "Mozilla/5.0 KindleAICanvas/3.1"})
        with urlopen(req, timeout=10) as resp:
            raw_text = resp.read().decode("gbk", errors="ignore")
        quotes = _parse_tencent_quotes(raw_text)
    except Exception as exc:
        print(f"[Stock WARN] Tencent Finance fetch failed: {exc}")

    kline = _fetch_sh_kline(days=20) if quotes else []

    if "sh000001" in quotes:
        sh = quotes["sh000001"]
        sh.name = "上证指数"
        sub_indices: list[QuoteItem] = []
        for sym, label in CORE_INDICES[1:]:
            if sym in quotes:
                item = quotes[sym]
                item.name = label
                sub_indices.append(item)

        watchlist = [quotes[sym] for sym in watch_syms if sym in quotes]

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
            sh_kline=kline,
            total_turnover_yi=total_turn,
            market_status=_infer_market_status(now, qdate),
            quote_date=qdate,
            live_ok=True,
        )

    # Graceful offline fallback so rendering never crashes
    fallback_sh = QuoteItem("sh000001", "000001", "上证指数", 3380.00, 3365.00, 15.00, 0.45, 3392.0, 3358.0, 5800.0, now.strftime("%m.%d"))
    return AShareSnapshot(
        sh_index=fallback_sh,
        sub_indices=[
            QuoteItem("sz399001", "399001", "深证成指", 10680.00, 10610.00, 70.00, 0.66, 0, 0, 8200.0),
            QuoteItem("sz399006", "399006", "创业板指", 2215.00, 2195.00, 20.00, 0.91),
            QuoteItem("sh000688", "000688", "科创50", 995.50, 984.20, 11.30, 1.15),
        ],
        watchlist=[
            QuoteItem("sh600519", "600519", "贵州茅台", 1528.00, 1515.00, 13.00, 0.86, turnover_yi=46.2),
            QuoteItem("sz300750", "300750", "宁德时代", 268.50, 264.10, 4.40, 1.67, turnover_yi=68.5),
            QuoteItem("sz002594", "002594", "比亚迪", 289.20, 290.80, -1.60, -0.55, turnover_yi=39.1),
            QuoteItem("sh688981", "688981", "中芯国际", 94.60, 92.30, 2.30, 2.49, turnover_yi=74.8),
            QuoteItem("sh601318", "601318", "中国平安", 54.80, 54.50, 0.30, 0.55, turnover_yi=31.4),
            QuoteItem("sh600036", "600036", "招商银行", 39.20, 39.45, -0.25, -0.63, turnover_yi=22.7),
        ],
        sectors=[
            QuoteItem("sh512480", "512480", "半导体", 1.0, 0.98, 0.02, 2.15),
            QuoteItem("sz159819", "159819", "人工智能", 1.0, 0.99, 0.01, 1.42),
            QuoteItem("sh512000", "512000", "券商", 1.0, 1.0, 0.0, 0.48),
            QuoteItem("sh512800", "512800", "银行", 1.0, 1.01, -0.01, -0.35),
        ],
        sh_kline=[3310, 3325, 3318, 3340, 3332, 3350, 3362, 3348, 3355, 3370, 3365, 3380],
        total_turnover_yi=14000.0,
        market_status="离线示例",
        quote_date=now.strftime("%m.%d"),
        live_ok=False,
    )
