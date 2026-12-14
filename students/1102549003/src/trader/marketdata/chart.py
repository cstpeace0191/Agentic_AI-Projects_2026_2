"""Read-only chart views. The trading engine always consumes its original five-minute bars."""
import asyncio
import calendar
import time
from collections import OrderedDict, defaultdict
from datetime import datetime, timedelta
from weakref import WeakKeyDictionary

from .analysis import indicators
from .feed import FeedError, market_data_source
from .market import KST

INTERVALS = ("5m", "30m", "60m", "120m", "1d", "1w", "1mo")
MINUTES = {"5m": 5, "30m": 30, "60m": 60, "120m": 120}
SESSION_MINUTES = 375  # Match the strategy's 09:00–15:15 KST window.
WARMUP = 31
LIVE_PAGE_ROWS = 796  # About four 200-row REST pages, including cursor overlaps.
LIVE_CACHE_ROWS = (180 + WARMUP + 4) * 120
KST_CLOCK_ANCHOR = int(datetime(1970, 1, 1, 8, tzinfo=KST).timestamp())


def _day(stamp):
    return datetime.fromtimestamp(stamp, KST).date()


def _midnight(day):
    return int(datetime(day.year, day.month, day.day, tzinfo=KST).timestamp())


def _close(day, close_minute):
    return _midnight(day) + min(86399, close_minute * 60)


def _ohlcv(rows, start):
    return dict(start_time=start, time=rows[-1]["time"], open=rows[0]["open"],
                high=max(b["high"] for b in rows), low=min(b["low"] for b in rows),
                close=rows[-1]["close"], volume=sum(b["volume"] for b in rows))


def intraday_bars(rows, minutes, as_of):
    """The final bucket ends at the session boundary, even on the 60/120m views."""
    windows = defaultdict(dict)
    for b in rows:
        stamp = b["time"]
        if stamp > as_of or stamp % 300:  # only completed five-minute inputs
            continue
        opening = _midnight(_day(stamp)) + 9 * 3600
        elapsed = stamp - opening
        if not 0 < elapsed <= SESSION_MINUTES * 60:
            continue
        start = opening + ((elapsed-1) // (minutes*60)) * minutes*60
        end = min(start+minutes*60, opening+SESSION_MINUTES*60)
        windows[start,end][stamp] = b
    closed, forming = [], None
    for (start,end), bucket in sorted(windows.items()):
        ordered = [bucket[t] for t in sorted(bucket)]
        last = ordered[-1]["time"]
        # Exclude missing beginnings, holes and stale tails. Never fill an absent bar.
        if len(ordered) != (last-start)//300:
            continue
        if last == end:
            closed.append(_ohlcv(ordered,start))
        elif last <= as_of < end:
            forming = _ohlcv(ordered,start)
    return closed, forming


def live_intraday_bars(rows, minutes, as_of, exhausted):
    """Aggregate ordered native minute closes on a fixed Korean clock (08:00 origin)."""
    width = minutes * 60
    buckets = {}
    for row in rows:
        stamp = row["time"]
        if stamp > as_of:
            break
        # A tick at exactly 15:30 arrives in the minute *ending* at 15:31.
        start = KST_CLOCK_ANCHOR + ((stamp - 1 - KST_CLOCK_ANCHOR) // width) * width
        buckets.setdefault(start, []).append(row)
    closed, forming = [], None
    for index, (start, values) in enumerate(buckets.items()):
        if index == 0 and not exhausted and values[0]["time"] > start + 60:
            continue  # The oldest REST page may cut a candle in half.
        candle = _ohlcv(values, start)
        end = start + width
        if end <= as_of:
            candle["time"] = end
            closed.append(candle)
        else:
            forming = candle
    return closed, forming


def _period(day, interval, *, weekends=False):
    if interval == "1d":
        return day, day
    if interval == "1w":
        monday = day - timedelta(days=day.weekday())
        return monday, monday+timedelta(days=6 if weekends else 4)
    first = day.replace(day=1)
    last = day.replace(day=calendar.monthrange(day.year,day.month)[1])
    while not weekends and last.weekday() >= 5:
        last -= timedelta(days=1)
    return first, last


def calendar_bars(rows, interval, as_of, close_minute, *, weekends=False):
    """Aggregate exchange session dates. Never require a candle on an exchange holiday."""
    grouped = defaultdict(list)
    for b in sorted(rows,key=lambda b:b["time"]):
        if b["time"] <= as_of:
            grouped[_period(_day(b["time"]),interval,weekends=weekends)].append(b)
    bars, forming = [], None
    for (first,last), values in sorted(grouped.items()):
        bar = _ohlcv(values,_midnight(first))
        if as_of >= _close(last,close_minute):
            bars.append(bar)
        else:
            forming = bar
    return bars, forming


class _History:
    def __init__(self):
        self.lock = asyncio.Lock()
        self.days = {}
        self.checked_at = 0
        self.exhausted = False
        self.minutes = {}
        self.minutes_checked = 0
        self.history_checked = 0
        self.minutes_exhausted = False

    async def intraday(self, feed, symbol, minutes, count, as_of):
        target = count + WARMUP
        if self.minutes_checked and as_of - self.minutes_checked >= 60:
            # Re-read overlaps, including a 15:30 candle the provider can revise until 16:00.
            elapsed = (as_of - self.minutes_checked) // 60
            head_limit = min(199, elapsed + 40)
            recent = await feed.candles(symbol, head_limit, interval="1m")
            if recent:
                if self.minutes and recent[0]["time"] > max(self.minutes):
                    # Returning after a long disconnect: rebuild one contiguous range.
                    self.minutes.clear()
                    self.minutes_exhausted = False
                elif not self.minutes:
                    self.minutes_exhausted = len(recent) < head_limit
                self.minutes.update({row["time"]: row for row in recent})
            self.minutes_checked = as_of

        def view():
            stamps = sorted(self.minutes)[-(target + 2) * minutes:]
            exhausted = self.minutes_exhausted and len(stamps) == len(self.minutes)
            return live_intraday_bars((self.minutes[t] for t in stamps), minutes, as_of, exhausted)

        closed, forming = view()
        if (len(closed) < target and not self.minutes_exhausted
                and as_of - self.history_checked >= 2):
            before = min(self.minutes) - 1 if self.minutes else None
            limit = min(LIVE_PAGE_ROWS, (target - len(closed) + 2) * minutes)
            older = await feed.candles(symbol, limit, interval="1m", before=before)
            self.minutes.update({row["time"]: row for row in older})
            self.minutes_exhausted = len(older) < limit
            self.history_checked = as_of
            if before is None:
                self.minutes_checked = as_of
            closed, forming = view()
        if len(self.minutes) > LIVE_CACHE_ROWS:
            self.minutes = {t: self.minutes[t] for t in sorted(self.minutes)[-LIVE_CACHE_ROWS:]}
            self.minutes_exhausted = False
        return closed, forming, len(closed) < target and not self.minutes_exhausted

    async def daily(self,feed,symbol,target,as_of):
        # Warm history incrementally; refresh only the newest observations while the market runs.
        if self.days and (as_of-self.checked_at >= 60 or _day(as_of)!=_day(self.checked_at)):
            recent = await feed.candles(symbol,5,interval="1d")
            self.days.update({b["time"]:b for b in recent})
            self.checked_at = as_of
        if len(self.days)<target and not self.exhausted:
            limit = min(800,target-len(self.days))
            before = min(self.days)-1 if self.days else None
            rows = await feed.candles(symbol,limit,interval="1d",before=before)
            self.days.update({b["time"]:b for b in rows})
            self.exhausted = len(rows)<limit
            if before is None:
                self.checked_at = as_of
        # Sample months include weekends. Keep enough dates for 180 months and the RSI seed.
        keep_days = (180 + WARMUP + 4) * 31 if market_data_source(feed) == "sample" else 5100
        if len(self.days) > keep_days + 100:
            self.days = {t: self.days[t] for t in sorted(self.days)[-keep_days:]}
        return [self.days[t] for t in sorted(self.days) if t <= as_of]


_HISTORY = WeakKeyDictionary()


async def _live_rows(feed, symbol, interval, count, as_of):
    histories = _HISTORY.setdefault(feed, OrderedDict())
    cache = histories.setdefault(symbol,_History())
    histories.move_to_end(symbol)
    if len(histories) > 8:
        histories.popitem(last=False)
    async with cache.lock:
        if interval not in MINUTES:
            weekends = market_data_source(feed) == "sample"
            per = {"1d":1, "1w":7 if weekends else 5, "1mo":31 if weekends else 23}[interval]
            target = (count+WARMUP+2)*per
            raw = await cache.daily(feed,symbol,target,as_of)
            rows = []
            for b in raw:
                # 1d timestamp is a local trading DATE, not a midnight execution.
                # Retain today's mutable provider value as forming until the KST date has ended.
                end = min(as_of,_close(_day(b["time"]),1440))
                rows.append(dict(b,time=end))
            closed, forming = calendar_bars(rows,interval,as_of,1440,weekends=weekends)
            if interval != "1d" and closed and not cache.exhausted:
                closed.pop(0)  # oldest fetched month/week may begin partway through
            pending = len(closed)<count+WARMUP and len(raw)<target and not cache.exhausted
            return closed, forming, pending

        return await cache.intraday(feed, symbol, MINUTES[interval], count, as_of)


async def chart_data(engine, interval: str, count: int):
    if interval not in INTERVALS or type(count) is not int or not 1<=count<=180:
        raise ValueError("지원하지 않는 차트 주기 또는 표시 개수입니다.")
    source,symbol = engine.source,engine.symbol
    if source != "toss" or not engine.feed:
        raise FeedError("토스 시세를 조회할 수 없습니다. API 연결을 확인하세요.")
    as_of = int(time.time())
    closed, forming, pending = await _live_rows(engine.feed,symbol,interval,count,as_of)
    stats = indicators(closed)
    keep = max(0,count-int(forming is not None))
    result = closed[-keep:] if keep else []
    stats["rsi_series"] = stats["rsi_series"][-keep:] if keep else []
    intraday = interval in MINUTES
    note = ("토스증권 통합 1분봉 기준 · 장전·장후 포함 · 08:00 KST 기준으로 집계합니다." if intraday
            else "토스증권 국내 통합 일봉 기준 · 당일 값은 KST 거래일이 끝날 때까지 형성 중입니다.")
    data_source = market_data_source(engine.feed)
    if data_source == "sample":
        note = "시연용 데이터 · 로컬 분봉으로 집계합니다." if intraday else "시연용 데이터 · 로컬 일봉으로 집계합니다."
    if pending:
        note += " 이전 거래일을 추가로 불러오는 중입니다."
    elif len(result)+int(forming is not None)<count:
        note += " 조회 가능한 구간의 봉만 표시합니다."
    return dict(source=source,data_source=data_source,symbol=symbol,interval=interval,granularity=interval,
                count=len(result)+int(forming is not None),as_of=as_of,partial=forming is not None,
                bars=result,forming_bar=forming,indicators=stats,note=note,history_pending=pending)
