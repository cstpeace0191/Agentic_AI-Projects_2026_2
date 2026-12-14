"""Local simulated market data for the ordinary Ticklab desks.

The bundled June 21, 2012 AAPL Level 1 excerpt supplies the recurring OHLCV
pattern and book sizes. Every displayed instrument, including AAPL, has an
illustrative price scale, volume scale and calendar. Quotes follow the current
wall clock. A given instrument and historical minute always produce the same
observation, independently of when the application starts.
"""

import asyncio
import json
import math
import time
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, time as day_time, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from .feed import FeedError, TossFeed, _epoch, _market_event
from .market import KR_MARKETS, KST


SAMPLE_SOURCE_URL = "/static/samples/aapl-20120621.json"
_TAPE_FILE = Path(__file__).resolve().parents[2] / "web" / "samples" / "aapl-20120621.json"
_HISTORY_START = date(2012, 6, 21)
_NY = ZoneInfo("America/New_York")
_DAY = timedelta(days=1)


@dataclass(frozen=True)
class Instrument:
    symbol: str
    name: str
    english_name: str
    market: str
    base: float
    tick: float
    shares_millions: int = 0
    kind: str = "STOCK"

    @property
    def country(self):
        return "KR" if self.market in (*KR_MARKETS, "INDICATOR") else "US"

    @property
    def zone(self):
        return KST if self.country == "KR" else _NY

    def price(self, value):
        ticks = round(value / self.tick)
        return round(ticks * self.tick, 2)

    def listing(self):
        return dict(symbol=self.symbol, name=self.name, englishName=self.english_name, market=self.market,
                    currency="KRW" if self.country == "KR" else "USD", securityType=self.kind,
                    sharesOutstanding=self.shares_millions * 1_000_000, isCommonShare=self.kind == "STOCK",
                    status="ACTIVE", data_source="sample")


# Prices, ticks, share counts and liquidity are scenario inputs for paper orders.
SAMPLE_STOCKS = {s.symbol: s for s in (
    Instrument("005930", "삼성전자", "Samsung Electronics", "KOSPI", 72_000, 100, 5960),
    Instrument("000660", "SK하이닉스", "SK hynix", "KOSPI", 135_000, 100, 728),
    Instrument("035420", "NAVER", "NAVER", "KOSPI", 165_000, 100, 160),
    Instrument("035720", "카카오", "Kakao", "KOSPI", 40_000, 50, 440),
    Instrument("005380", "현대차", "Hyundai Motor", "KOSPI", 180_000, 100, 210),
    Instrument("035900", "JYP Ent.", "JYP Entertainment", "KOSDAQ", 55_000, 100, 35),
    Instrument("041510", "에스엠", "SM Entertainment", "KOSDAQ", 83_000, 100, 23),
    Instrument("086520", "에코프로", "Ecopro", "KOSDAQ", 61_000, 100, 133),
    Instrument("NVDA", "엔비디아", "NVIDIA", "NASDAQ", 38, .01, 24_000),
    Instrument("AAPL", "애플", "Apple", "NASDAQ", 48, .01, 15_000),
    Instrument("MSFT", "마이크로소프트", "Microsoft", "NASDAQ", 78, .01, 7450),
    Instrument("TSLA", "테슬라", "Tesla", "NASDAQ", 64, .01, 3200),
    Instrument("AMZN", "아마존", "Amazon", "NASDAQ", 56, .01, 10_000),
    Instrument("GOOGL", "알파벳 A", "Alphabet Class A", "NASDAQ", 43, .01, 5800),
    Instrument("META", "메타", "Meta Platforms", "NASDAQ", 87, .01, 2200),
    Instrument("INTC", "인텔", "Intel", "NASDAQ", 18, .01, 4200),
    Instrument("AMD", "AMD", "Advanced Micro Devices", "NASDAQ", 32, .01, 1600),
    Instrument("AVGO", "브로드컴", "Broadcom", "NASDAQ", 67, .01, 4700),
    Instrument("SPY", "S&P 500 ETF", "SPDR S&P 500 ETF Trust", "NYSE_ARCA", 490, .01, 900, "ETF"),
    Instrument("QQQ", "나스닥 100 ETF", "Invesco QQQ Trust", "NASDAQ", 430, .01, 550, "ETF"),
    Instrument("DIA", "다우존스 ETF", "SPDR Dow Jones Industrial Average ETF", "NYSE_ARCA", 390, .01, 85, "ETF"),
)}
_INDICES = {s.symbol: s for s in (
    Instrument("KOSPI", "코스피", "KOSPI", "INDICATOR", 2600, .01),
    Instrument("KOSDAQ", "코스닥", "KOSDAQ", "INDICATOR", 820, .01),
)}
_FX = Instrument("USDKRW", "달러 환율", "USD/KRW", "INDICATOR", 1360, .01)


@lru_cache(maxsize=1)
def _tape():
    raw = json.loads(_TAPE_FILE.read_text(encoding="utf-8"))
    rows = raw["minutes"]
    return (rows, min(r["low"] for r in rows), max(r["high"] for r in rows), sum(r["volume"] for r in rows),
            [*raw["observation_quotes"].values(), *raw["execution_quotes"]])


@dataclass(frozen=True)
class DayPattern:
    opening: int
    end: int
    offset: int
    scale: float
    volume_multiplier: int


@lru_cache(maxsize=2048)
def _pattern(stock, day):
    rows = _tape()[0]
    # The phase is independent of Python's per-process string hash randomization.
    seed = sum(i * ord(c) for i, c in enumerate(stock.symbol, 1))
    serial = day.toordinal()
    phase = serial + seed
    scale = stock.base * (1 + .06 * math.sin(phase / 13) + .025 * math.sin(phase / 49)) / rows[0]["open"]
    return DayPattern(int(datetime.combine(day, day_time.min, stock.zone).timestamp()),
                      int(datetime.combine(day + _DAY, day_time.min, stock.zone).timestamp()),
                      (serial * 17 + seed) % len(rows), scale, 1 + phase % 4)


def _ohlcv(stock, pattern, first, count, label):
    """Aggregate a rotated tape segment using whole cycles for long daily histories."""
    rows, cycle_low, cycle_high, cycle_volume, _ = _tape()
    start = (pattern.offset + first) % len(rows)
    initial = rows[start]
    if count <= 1:
        low, high, close, volume = (initial[k] for k in ("low", "high", "close", "volume"))
        if not count:
            low = high = close = initial["open"]
            volume = 0
    else:
        cycles, remainder = divmod(count, len(rows))
        extra = rows[start:start + remainder]
        if len(extra) < remainder:
            extra += rows[:remainder - len(extra)]
        low = cycle_low if cycles else min(r["low"] for r in extra)
        high = cycle_high if cycles else max(r["high"] for r in extra)
        volume = cycles * cycle_volume + sum(r["volume"] for r in extra)
        close = rows[(start + count - 1) % len(rows)]["close"]
    return dict(time=label, open=stock.price(initial["open"] * pattern.scale), high=stock.price(high * pattern.scale),
                low=stock.price(low * pattern.scale), close=stock.price(close * pattern.scale),
                volume=volume * pattern.volume_multiplier)


def _minute(stock, end):
    # Midnight's minute end completes the preceding local day, also on DST transitions.
    day = datetime.fromtimestamp(end - 1, stock.zone).date()
    pattern = _pattern(stock, day)
    return _ohlcv(stock, pattern, (end - pattern.opening) // 60 - 1, 1, end)


def _daily(stock, day, now):
    pattern = _pattern(stock, day)
    count = int((min(now, pattern.end) - pattern.opening) // 60)
    return _ohlcv(stock, pattern, 0, count, pattern.opening)


def _iso(stamp):
    return datetime.fromtimestamp(stamp, timezone.utc).isoformat()


def _currency(stock):
    return "KRW" if stock.country == "KR" else "USD"


def _mark(stock, stamp):
    """Trace this minute's illustrative open, extremes and close on the wall clock."""
    end = (int(stamp) // 60 + 1) * 60
    bar = _minute(stock, end)
    middle = (bar["low"], bar["high"]) if bar["close"] >= bar["open"] else (bar["high"], bar["low"])
    prices = (bar["open"], *middle, bar["close"])
    leg, second = divmod(int(stamp) % 60, 20)
    price = stock.price(prices[leg] + (prices[leg + 1] - prices[leg]) * second / 19)
    # Assign each minute's integer volume to its 60 prints without losing a share.
    size, extra = divmod(bar["volume"], 60)
    return price, size + int(int(stamp) % 60 < extra)


def _prices(stock, stamp):
    return dict(symbol=stock.symbol, currency=_currency(stock), timestamp=_iso(stamp),
                lastPrice=_mark(stock, stamp)[0], data_source="sample")


def _book(stock, stamp):
    price, _ = _mark(stock, stamp)
    depths = _tape()[4]
    depth = depths[int(stamp) % len(depths)]
    return dict(symbol=stock.symbol, currency=_currency(stock), timestamp=_iso(stamp), data_source="sample",
                bids=[dict(price=stock.price(price - n * stock.tick), volume=depth["bid_size"] * n)
                      for n in range(1, 6)],
                asks=[dict(price=stock.price(price + n * stock.tick), volume=depth["ask_size"] * n)
                      for n in range(1, 6)])


def _calendar_row(country, day):
    zone = KST if country == "KR" else _NY
    def window(start_day, opening, end_day, closing):
        return {"startTime": datetime.combine(start_day, opening, zone).isoformat(),
                "endTime": datetime.combine(end_day, closing, zone).isoformat()}
    if country == "KR":
        return {"date": day.isoformat(), "integrated": {"regularMarket": window(day, day_time.min, day + _DAY, day_time.min)}}
    return {"date": day.isoformat(),
            "dayMarket": window(day - _DAY, day_time(20), day, day_time(4)),
            "preMarket": window(day, day_time(4), day, day_time(9, 30)),
            "regularMarket": window(day, day_time(9, 30), day, day_time(16)),
            "afterMarket": window(day, day_time(16), day, day_time(20))}


def _ranking(country, kind, stamp, count):
    ranking = []
    for stock in SAMPLE_STOCKS.values():
        if stock.country != country or stock.kind != "STOCK":
            continue
        day = datetime.fromtimestamp(stamp, stock.zone).date()
        prior = _daily(stock, day - _DAY, stamp)["close"]
        daily = _daily(stock, day, stamp)
        last, _ = _mark(stock, stamp)
        volume = daily["volume"]
        ranking.append(dict(symbol=stock.symbol, currency=_currency(stock), tradingVolume=volume,
                            tradingAmount=round(last * volume, 2), price=dict(lastPrice=last, changeRate=last / prior - 1)))
    def key(row):
        if kind == "MARKET_TRADING_AMOUNT":
            return row["tradingAmount"]
        if kind == "MARKET_TRADING_VOLUME":
            return row["tradingVolume"]
        return row["price"]["changeRate"]
    ranking.sort(key=key, reverse=kind != "TOP_LOSERS")
    return dict(rankedAt=_iso(stamp), data_source="sample",
                rankings=[dict(row, rank=i) for i, row in enumerate(ranking[:count], 1)])


class SampleFeed(TossFeed):
    """Reuse TossFeed's request signatures and validation with a local-only transport."""

    data_source = "sample"
    is_sample = True
    source_url = SAMPLE_SOURCE_URL

    def __init__(self, *, clock=None):
        self._clock = clock or time.time
        self._stopped = asyncio.Event()
        self._listeners = Counter()

    @property
    def subscribed_symbols(self):
        return set(self._listeners)

    @staticmethod
    def supports(market, symbol):
        stock = SAMPLE_STOCKS.get(symbol) if isinstance(symbol, str) else None
        return stock is not None and stock.country == market

    def _now(self):
        if self._stopped.is_set():
            raise FeedError("샘플 시세 연결이 종료됐습니다.")
        return self._clock()

    async def close(self):
        self._stopped.set()
        self._listeners.clear()

    async def candles(self, symbol: str, limit: int = 400, *, interval: str = "1m",
                      before: int | None = None, country="KR") -> list[dict]:
        now = self._now()
        if not self.supports(country, symbol):
            raise ValueError("지원하지 않는 샘플 시장 또는 종목입니다.")
        if type(limit) is not int or not 1 <= limit <= 5000 or interval not in {"1m", "1d"}:
            raise ValueError("지원하지 않는 샘플 봉 단위 또는 조회 개수입니다.")
        stock = SAMPLE_STOCKS[symbol]
        cutoff = min(now, before) if before is not None else now
        if interval == "1m":
            end = int(cutoff // 60) * 60
            first = max(end - (limit - 1) * 60, _pattern(stock, _HISTORY_START).opening + 60)
            return [_minute(stock, t) for t in range(first, end + 1, 60)]
        day = datetime.fromtimestamp(cutoff, stock.zone).date()
        count = min(limit, (day - _HISTORY_START).days + 1)
        # A daily cursor filters the exchange's midnight DATE labels. Only the
        # current date can be forming; all prior dates have a complete close.
        return [_daily(stock, day - n * _DAY, now) for n in reversed(range(count))]

    async def _market_get(self, path, params):
        now = self._now()
        stamp = int(now)
        route = path.removeprefix("/api/v1/")
        if route == "stocks/all":
            return [s.listing() for s in SAMPLE_STOCKS.values() if s.market == params["market"]]
        if route in ("stocks", "prices"):
            stocks = (SAMPLE_STOCKS[s] for s in params["symbols"].split(",") if s in SAMPLE_STOCKS)
            return [s.listing() if route == "stocks" else _prices(s, stamp) for s in stocks]
        if route.startswith("market-calendar/"):
            country, day = route.split("/")[1], date.fromisoformat(params["date"])
            return {k: _calendar_row(country, day + n * _DAY)
                    for k, n in (("previousBusinessDay", -1), ("today", 0), ("nextBusinessDay", 1))}
        if route == "rankings":
            return _ranking(params["marketCountry"], params["type"], stamp, int(params["count"]))
        if route == "market-indicators/prices":
            return [_prices(s, stamp) for s in _INDICES.values()]
        if route.startswith("market-indicators/") and route.endswith("/candles"):
            index = _INDICES[route.split("/")[1]]
            day = datetime.fromtimestamp(now, KST).date()
            history = [_daily(index, day - n * _DAY, now) for n in range(int(params["count"]))]
            return {"candles": [dict(timestamp=_iso(b["time"]), closePrice=b["close"]) for b in history]}
        if route == "exchange-rate":
            observed = int(min(now, _epoch(params["dateTime"]))) if "dateTime" in params else stamp
            return dict(baseCurrency="USD", quoteCurrency="KRW", midRate=_mark(_FX, observed)[0],
                        validFrom=_iso(observed), data_source="sample")

        symbol = params.get("symbol") or (route.split("/")[1] if route.startswith("stocks/") else None)
        if symbol not in SAMPLE_STOCKS:
            raise ValueError("지원하지 않는 샘플 종목입니다.")
        stock = SAMPLE_STOCKS[symbol]
        if route == "candles":
            interval = params["interval"]
            before = _epoch(params["before"]) if "before" in params else None
            bars = await self.candles(symbol, int(params["count"]), interval=interval, before=before, country=stock.country)
            first = _pattern(stock, _HISTORY_START).opening + (60 if interval == "1m" else 0)
            cursor = _iso(bars[0]["time"] - 1) if bars and bars[0]["time"] > first else None
            return {"candles": [dict(timestamp=_iso(b["time"]), currency=_currency(stock), volume=b["volume"],
                                    **{k + "Price": b[k] for k in ("open", "high", "low", "close")})
                                for b in reversed(bars)], "nextBefore": cursor}
        if route == "orderbook":
            return _book(stock, stamp)
        if route == "trades":
            trades = []
            for t in range(stamp, stamp - int(params["count"]), -1):
                price, volume = _mark(stock, t)
                trades.append(dict(symbol=symbol, currency=_currency(stock), timestamp=_iso(t), price=price, volume=volume))
            return trades
        if route == "price-limits":
            day = datetime.fromtimestamp(stamp, stock.zone).date()
            prior = _daily(stock, day - _DAY, now)["close"]
            return dict(timestamp=_iso(stamp), upperLimitPrice=stock.price(prior * 1.3), lowerLimitPrice=stock.price(prior * .7))
        if route == f"stocks/{symbol}/warnings":
            return []
        if route.startswith(f"stocks/{symbol}/") and route.split("/")[-1] in {
                "investor-trading", "program-trades", "credit-trades", "short-selling", "securities-lending"}:
            return {"records": []}
        raise ValueError("지원하지 않는 샘플 시세 항목입니다.")

    async def stream(self, symbol: str):
        self._now()
        if not self.supports("KR", symbol):
            raise ValueError("지원하지 않는 샘플 국내 종목입니다.")
        stock = SAMPLE_STOCKS[symbol]
        self._listeners[symbol] += 1
        try:
            while not self._stopped.is_set():
                stamp = int(self._now())
                yield _market_event({"topic": f"orderbook:kr:{symbol}", "data": _book(stock, stamp)}, symbol)
                if self._stopped.is_set():
                    break
                price, volume = _mark(stock, stamp)
                yield dict(type="trade", time=stamp, price=price, volume=volume)
                try:
                    await asyncio.wait_for(self._stopped.wait(), timeout=max(.01, stamp + 1 - self._clock()))
                except TimeoutError:
                    pass
        finally:
            if self._listeners[symbol] > 1:
                self._listeners[symbol] -= 1
            else:
                self._listeners.pop(symbol, None)
