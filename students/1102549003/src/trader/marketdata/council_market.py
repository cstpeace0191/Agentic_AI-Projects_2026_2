"""Read-only Toss market evidence for the KR/US council."""
from __future__ import annotations

import asyncio
import logging
import math
import time
from collections import OrderedDict, defaultdict
from datetime import date, datetime, timedelta, timezone
from statistics import median
from zoneinfo import ZoneInfo

from .analysis import _levels, _rsi_series
from .feed import FeedError, _candle, _epoch, _number, market_data_source
from .market import is_market_symbol as valid_symbol

ZONES = {"KR": ZoneInfo("Asia/Seoul"), "US": ZoneInfo("America/New_York")}
CURRENCIES = {"KR": "KRW", "US": "USD"}
PHASE_FIELDS = {"regular":"regularMarket", "pre":"preMarket", "after":"afterMarket", "day":"dayMarket"}


def tradable(session):
    return session.get("tradable", session.get("regular", False))


def publish_quote(observer, market, symbol, quote, now):
    if observer is not None and quote is not None:
        try:
            observer(market, symbol, quote, now)
        except Exception:
            logging.getLogger(__name__).exception("Could not update %s %s valuation", market, symbol)


def normalized_quote(book, market, now):
    """Return only an executable snapshot. last trade or crossed books cannot fill orders."""
    try:
        if book["currency"] != CURRENCIES[market]:
            return None
        stamp = _epoch(book["timestamp"])
        if not 0 <= now - stamp <= 12:
            return None
        bid, bid_size = max((_number(q["price"]), _number(q["volume"], allow_zero=True)) for q in book["bids"])
        ask, ask_size = min((_number(q["price"]), _number(q["volume"], allow_zero=True)) for q in book["asks"])
        if bid >= ask or not int(ask_size) or not int(bid_size):
            return None
        return dict(time=stamp, bid=bid, ask=ask, bid_size=int(bid_size), ask_size=int(ask_size))
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def _require_feed(source, feed):
    if source != "toss":
        raise ValueError("지원 시세는 토스증권입니다.")
    if feed is None:
        raise FeedError("토스 시세 연결을 먼저 설정하세요.")


def _timestamp(now):
    if isinstance(now, datetime):
        if now.tzinfo is None:
            raise ValueError("거래 시각에 시간대가 필요합니다.")
        return now.timestamp()
    return time.time() if now is None else float(now)


def _aggregate(rows, start, end):
    """Conservatively require all five raw minute ends; a missing US minute is not a zero."""
    slots = defaultdict(dict)
    for row in rows:
        minute = row["time"]
        if start < minute <= end and (minute-start) % 60 == 0:
            boundary = start + ((minute-start+299)//300)*300
            if boundary <= end:
                slots[boundary][minute] = row
    result = []
    for boundary, values in sorted(slots.items()):
        if len(values) == 5:
            window = [values[t] for t in sorted(values)]
            result.append(dict(time=boundary, open=window[0]["open"], close=window[-1]["close"],
                               low=min(r["low"] for r in window), high=max(r["high"] for r in window),
                               volume=sum(r["volume"] for r in window)))
    return result


def _summary(market, symbol, session, bars, volumes, quote, current_end, *, full):
    if not bars:
        raise FeedError("확정된 거래 세션 5분봉이 없어 분석할 수 없습니다.")
    bar = bars[-1]
    previous = bars[-2] if len(bars) >= 2 and bars[-2]["time"]+300 == bar["time"] else None
    change = round((bar["close"]/previous["close"]-1)*100, 5) if previous else None
    base = median(volumes) if len(volumes) == 20 else 0
    relative = round(bar["volume"]/base, 4) if base > 0 else None
    current = bar["time"] == current_end and tradable(session)
    signal = current and change is not None and change >= 2 and relative is not None and relative >= 2
    status = ("거래 가능 시간 외" if not tradable(session) else "최신 확정봉 대기" if not current else
              "연속 5분봉 부족" if change is None else "급등 신호" if signal else
              "거래량 비교 자료 부족" if full and relative is None else "감지 기준 미충족")
    support, resistance = _levels(bars, len(bars)-1)
    return {**session, "market":market,"symbol":symbol,"currency":CURRENCIES[market],
            "session_open":session["open"],"session_close":session["close"],
            "time":bar["time"],"open":bar["open"],"low":bar["low"],"high":bar["high"],
            "close":bar["close"],"price":bar["close"],"volume":bar["volume"],
            "turnover_estimate":round(bar["close"]*bar["volume"],2),
            "turnover_basis":"마감된 5분봉 종가 × 거래량 추정치",
            "change_pct":change,"rsi":_rsi_series(bars)[-1],"rvol":relative,
            "baseline_sessions":len(volumes),"support":support,"resistance":resistance,
            "signal":bool(signal),"status":status,"fresh":bool(current),"quote":quote,
            **{k:(quote or {}).get(k) for k in ("bid","ask","bid_size","ask_size")},
            "bars":bars[-40:]}


class CouncilMarket:
    def __init__(self, feed, *, on_quote=None):
        self.feed = feed
        self.on_quote = on_quote
        self.last_sessions = {}
        self.last_quotes = {}
        self._cache = OrderedDict()
        self._locks = {}
        self.universe_warning = {}
        self._rate_locks = defaultdict(asyncio.Lock)
        self._last_start = defaultdict(float)

    async def _cached(self, key, ttl, fetch):
        entry = self._cache.get(key)
        if entry and entry[0] > time.monotonic():
            self._cache.move_to_end(key)
            return entry[1]
        lock = self._locks.setdefault(key, asyncio.Lock())
        try:
            async with lock:
                entry = self._cache.get(key)
                if entry and entry[0] > time.monotonic():
                    return entry[1]
                value = await fetch()
                self._cache[key] = (time.monotonic()+ttl, value)
                self._cache.move_to_end(key)
                if len(self._cache) > 1300:
                    self._cache.popitem(last=False)
                return value
        finally:
            if self._locks.get(key) is lock and not lock.locked():
                self._locks.pop(key, None)

    async def _request(self, group, fetch):
        # Space new requests per provider group. TossFeed also honors 429 backoff.
        if market_data_source(self.feed) == "sample":
            return await fetch()
        async with self._rate_locks[group]:
            wait = .13 - (time.monotonic()-self._last_start[group])
            if wait > 0:
                await asyncio.sleep(wait)
            self._last_start[group] = time.monotonic()
        return await fetch()

    async def _calendar(self, market, day):
        async def fetch():
            result = await self._request("calendar", lambda: self.feed.market_calendar(market, day))
            if not isinstance(result, dict) or (result.get("today") or {}).get("date") != day.isoformat():
                raise FeedError("요청한 거래일의 장 운영 정보를 확인할 수 없습니다.")
            return result
        return await self._cached(("calendar", market, day), 3600, fetch)

    @staticmethod
    def _window(market, row, phase="regular"):
        details = row.get("integrated") if market == "KR" else row
        regular = (details or {}).get(PHASE_FIELDS[phase])
        if not regular:
            return None
        start, end = (int(_epoch(regular[key])) for key in ("startTime", "endTime"))
        if end <= start:
            raise FeedError("거래 세션 운영 시간이 올바르지 않습니다.")
        return start, end

    def _active_session(self, market, calendar, stamp):
        """Resolve a timestamp without publishing it as the desk's current phase."""
        phases = ("regular",) if market == "KR" else tuple(PHASE_FIELDS)
        # US day trading can start on the preceding calendar date. The provider's
        # business date controls daily review limits even when the wall date differs.
        for key in ("today","nextBusinessDay","previousBusinessDay"):
            row = calendar.get(key) or {}
            if not row.get("date"):
                continue
            for phase in phases:
                window = self._window(market,row,phase)
                if window and window[0] <= stamp < window[1]:
                    return dict(regular=phase=="regular",tradable=True,phase=phase,session_date=row["date"],
                                open=window[0],close=window[1],time=stamp)
        return None

    async def session(self, source, market, *, now=None):
        if market not in ZONES:
            raise ValueError("지원 시장은 KR, US입니다.")
        _require_feed(source,self.feed)
        stamp = _timestamp(now)
        day = datetime.fromtimestamp(stamp, ZONES[market]).date()
        calendar = await self._calendar(market, day)
        session = self._active_session(market,calendar,stamp)
        if session is None:
            start,end = self._window(market,calendar["today"]) or (None,None)
            session=dict(regular=False,tradable=False,phase="closed",session_date=day.isoformat(),
                         open=start,close=end,time=stamp)
        self.last_sessions[market]=session
        return session

    async def expiry(self, source, market, session_date, count):
        """Last local trading date covered by a strategy, inclusive of its first session."""
        if market not in ZONES or type(count) is not int or not 1 <= count <= 30:
            raise ValueError("전략 유효기간은 1~30거래일입니다.")
        _require_feed(source,self.feed)
        day = date.fromisoformat(session_date)
        for _ in range(count-1):
            calendar = await self._calendar(market,day)
            next_day = date.fromisoformat(calendar["nextBusinessDay"]["date"])
            if next_day <= day:
                raise FeedError("다음 거래일을 확인할 수 없습니다.")
            day = next_day
        return day.isoformat()

    async def universe(self, source, market, favorites=(), active=()):
        if market not in ZONES:
            raise ValueError("지원 시장은 KR, US입니다.")
        self.universe_warning.pop(market, None)
        _require_feed(source,self.feed)
        async def rankings():
            async def rank(kind, duration):
                return await self._request("rank",lambda:self.feed._market_get("/api/v1/rankings", {
                    "marketCountry":market,"type":kind,"duration":duration,"count":30}))
            amount, gainers = await asyncio.gather(rank("MARKET_TRADING_AMOUNT","realtime"),rank("TOP_GAINERS","1d"))
            return [r["symbol"] for ranking in (amount,gainers) for r in ranking["rankings"]
                    if r.get("currency") == CURRENCIES[market] and valid_symbol(market,r.get("symbol"))]
        try:
            symbols = await self._cached(("rankings",market), 60, rankings)
        except (FeedError, ValueError, KeyError, TypeError):
            self.universe_warning[market] = "시장 순위를 조회할 수 없어 관심·보유 종목을 감시합니다."
            symbols = []
        ordered = list(dict.fromkeys(s for s in (*active,*favorites,*symbols) if valid_symbol(market,s)))
        eligible = set(active)
        for i in range(0,len(ordered),200):
            batch = tuple(ordered[i:i+200])
            async def fetch(batch=batch):
                return await self._request("stock",lambda:self.feed._market_get("/api/v1/stocks",{"symbols":",".join(batch)}))
            try:
                rows = await self._cached(("eligible",market,batch),600,fetch)
            except (FeedError, ValueError, KeyError, TypeError):
                self.universe_warning[market] = "종목 정보를 조회할 수 없어 관심·보유 종목을 감시합니다."
                eligible.update(favorites)
                continue
            for row in rows:
                if (row.get("currency")==CURRENCIES[market] and row.get("status")=="ACTIVE" and
                        row.get("securityType")=="STOCK" and row.get("isCommonShare") is True):
                    eligible.add(row["symbol"])
        return [symbol for symbol in ordered if symbol in eligible]

    async def quote(self, source, market, symbol, *, now=None):
        if not valid_symbol(market,symbol):
            raise ValueError("시장의 종목코드를 확인하세요.")
        session = await self.session(source,market,now=now)
        if not tradable(session):
            return None
        async def fetch():
            return await self._request("quote",lambda:self.feed._market_get("/api/v1/orderbook", {"symbol":symbol}))
        book = await self._cached(("quote",market,symbol),1.4,fetch)
        current = _timestamp(now)
        if not isinstance(book,dict) or book.get("symbol",symbol)!=symbol:
            return None
        result = normalized_quote(book, market, current)
        if result and session["open"] <= result["time"] < session["close"] and current < session["close"]:
            self.last_quotes[market]=max(self.last_quotes.get(market,0),result["time"])
            publish_quote(self.on_quote, market, symbol, result, current)
            return result
        return None

    async def _minutes(self, market, symbol, cutoff, count, ttl):
        async def fetch():
            reply = await self._request("chart",lambda:self.feed._market_get("/api/v1/candles",{
                "symbol":symbol,"interval":"1m","adjusted":"false","count":count,
                "before":datetime.fromtimestamp(cutoff,timezone.utc).isoformat()}))
            try:
                return [_candle(r) for r in reply["candles"] if r["currency"] == CURRENCIES[market]]
            except (ValueError,KeyError,TypeError):
                raise FeedError("분봉 가격·거래량을 읽을 수 없습니다.") from None
        return await self._cached(("minutes",market,symbol,cutoff,count),ttl,fetch)

    async def _previous_windows(self, market, day, phase):
        async def fetch():
            windows = []
            cursor = day
            for _ in range(20):
                calendar = await self._calendar(market,cursor)
                previous = calendar.get("previousBusinessDay")
                if not previous:
                    break
                candidate = date.fromisoformat(previous["date"])
                if candidate >= cursor:
                    raise FeedError("이전 거래일을 확인할 수 없습니다.")
                window = self._window(market,previous,phase)
                if window:
                    windows.append(window)
                cursor = candidate
            return windows
        return await self._cached(("previous20",market,day,phase),3600,fetch)

    async def _history(self, market, symbol, session_day, reference_end, phase):
        windows = await self._previous_windows(market,session_day,phase)
        # Match the local clock reading so U.S. daylight-saving boundaries preserve the same slot.
        clock = datetime.fromtimestamp(reference_end,ZONES[market]).time()
        sample = market_data_source(self.feed) == "sample"
        async def window_volume(start,end):
            day = datetime.fromtimestamp(start,ZONES[market]).date()
            target = int(datetime.combine(day,clock,ZONES[market]).timestamp())
            if target <= start and datetime.fromtimestamp(end,ZONES[market]).date() > day:
                target = int(datetime.combine(day+timedelta(days=1),clock,ZONES[market]).timestamp())
            if not start < target <= end:
                return None
            # The seven-day sample includes spring-forward Sundays. An imaginary
            # 02:xx normalizes to 03:xx and cannot supply the requested observation.
            if sample and datetime.fromtimestamp(target,ZONES[market]).time() != clock:
                return None
            # Whole three-hour chunks are shared across upcoming five-minute scans.
            cutoff = min(end,start+math.ceil((target-start)/10800)*10800)
            raw = await self._minutes(market,symbol,cutoff,185,12*3600)
            values = _aggregate(raw,target-300,target)
            return values[0]["volume"] if values else None
        results = await asyncio.gather(*(window_volume(start,end) for start,end in windows))
        return [v for v in results if v is not None]

    async def snapshot(self, source, market, symbol, *, now=None, full=False):
        if not valid_symbol(market,symbol):
            raise ValueError("시장의 종목코드를 확인하세요.")
        session = await self.session(source,market,now=now)
        day = date.fromisoformat(session["session_date"])
        calendar = await self._calendar(market,day)
        data_source = market_data_source(self.feed)
        continuous = data_source == "sample" and tradable(session)
        if continuous:
            # The sample trades through phase boundaries. A close at 16:00 is
            # already observable at 16:02, including its adjacent trading history.
            cutoff = int(session["time"] // 300) * 300
            first, prev, target = cutoff - 200 * 60, None, cutoff
        else:
            first,last = session["open"], session["close"]
            prev = self._window(market,calendar.get("previousBusinessDay") or {})
            if first is None or session["time"] < first+300:
                if not prev:
                    raise FeedError("직전 정규장 데이터가 없습니다.")
                first,last = prev
            cutoff = first+int((min(last,session["time"])-first)//300)*300
            target = cutoff if first==session["open"] else 0
        rows = await self._minutes(market,symbol,cutoff,200,60)
        bars = _aggregate(rows,first,cutoff)
        if prev and prev[0] < first and len(bars)<31:
            earlier = await self._minutes(market,symbol,prev[1],180,12*3600)
            bars = _aggregate(earlier,*prev)+bars
        if not bars:
            raise FeedError("분석할 거래 세션 5분봉이 없습니다.")
        last_bar = bars[-1]
        # A minute-end stamp on a boundary completes the preceding phase. The
        # session that owns this bar supplies both its business date and RVOL peers.
        observed = self._active_session(market,calendar,last_bar["time"]-1) if continuous else None
        if continuous and observed is None:
            raise FeedError("확정 샘플 봉의 거래 세션을 확인할 수 없습니다.")
        recent = (len(bars)>1 and bars[-2]["time"]+300==last_bar["time"] and last_bar["time"]==cutoff)
        full = full or bool(recent and last_bar["close"] >= bars[-2]["close"]*1.02)
        volumes = []
        if full:
            if observed:
                phase, last_day = observed["phase"], date.fromisoformat(observed["session_date"])
            else:
                phase = session["phase"] if first == session["open"] and tradable(session) else "regular"
                last_day = day if first == session["open"] else datetime.fromtimestamp(last_bar["time"],ZONES[market]).date()
            volumes = await self._history(market,symbol,last_day,last_bar["time"],phase)
        book = await self.quote(source,market,symbol,now=now) if full and tradable(session) else None
        snap = _summary(market,symbol,session,bars,volumes,book,target,full=full)
        snap["data_source"] = data_source
        if observed:
            snap.update(bar_phase=observed["phase"],bar_session_date=observed["session_date"])
        return snap

    async def report_snapshot(self, source, market, symbol, *, now=None):
        data = await self.snapshot(source, market, symbol, now=now, full=True)
        # A holiday or pre-open report must label the last trading day actually observed.
        data["session_date"] = data.get("bar_session_date") or datetime.fromtimestamp(data["time"], ZONES[market]).date().isoformat()
        return data
