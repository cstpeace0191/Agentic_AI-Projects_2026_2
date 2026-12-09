"""Regular-session OHLCV aggregation."""
import re
import time
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

DEFAULT_STOCKS = {"005930": "삼성전자", "000660": "SK하이닉스", "035420": "NAVER"}
KR_MARKETS = ("KOSPI", "KOSDAQ", "KR_ETC")
KST = ZoneInfo("Asia/Seoul")

def is_kr_symbol(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Z0-9]{6}", value) is not None


def is_market_symbol(market, symbol):
    if market == "KR":
        return is_kr_symbol(symbol)
    return market == "US" and isinstance(symbol, str) and re.fullmatch(r"[A-Z][A-Z0-9.\-]{0,13}", symbol) is not None


def aggregate(minutes: list[dict], *, regular_only=True) -> list[dict]:
    """Produce closed 5-minute windows only when all five 1-minute ends are present."""
    windows = defaultdict(dict)
    cutoff = time.time()
    for row in minutes:
        stamp = row["time"]
        if stamp > cutoff or stamp % 60:
            continue
        # An exact five-minute boundary belongs to the interval that just ended.
        end = int((stamp + 299) // 300) * 300
        windows[end][stamp] = row
    result = []
    for end, window in sorted(windows.items()):
        local = datetime.fromtimestamp(end, KST)
        in_regular_session = local.weekday() < 5 and 545 <= local.hour * 60 + local.minute <= 915
        if len(window) != 5 or (regular_only and not in_regular_session):
            continue
        rows = [window[end-offset] for offset in range(240, -1, -60)]
        result.append(dict(time=end, open=rows[0]["open"], high=max(r["high"] for r in rows),
                           low=min(r["low"] for r in rows), close=rows[-1]["close"],
                           volume=sum(r["volume"] for r in rows)))
    return result
