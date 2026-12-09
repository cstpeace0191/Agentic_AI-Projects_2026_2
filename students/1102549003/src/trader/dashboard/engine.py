"""Toss quotes, chart indicators and manual paper-order matching for the open instrument."""
import asyncio
import time
from datetime import datetime

from trader.marketdata.analysis import indicators
from trader.marketdata.catalog import StockCatalog
from trader.marketdata.feed import FeedError, market_data_source
from trader.marketdata.market import DEFAULT_STOCKS, KST, aggregate
from trader.accounts.paperdesk import PaperDesk

DISPLAY = 180
RECONNECT_DELAY = 30


def last_session_gap(bars, *, regular_only=True):
    """Return the first bar after the most recent gap in the latest trading session."""
    if not bars:
        return None
    if not regular_only:
        return next((i for i in range(len(bars)-1, 0, -1)
                     if bars[i]["time"] - bars[i-1]["time"] != 300), None)
    end = datetime.fromtimestamp(bars[-1]["time"], KST)
    first_close = end.replace(hour=9, minute=5, second=0, microsecond=0).timestamp()
    for i in range(len(bars)-1, -1, -1):
        stamp = bars[i]["time"]
        if stamp == first_close:
            return None
        previous = bars[i-1]["time"] if i else None
        if previous is None or previous < first_close or stamp != previous + 300:
            return i
    return None


def safe_message(exc):
    if isinstance(exc, (FeedError, ValueError, RuntimeError)) and str(exc).startswith(
        ("토스", "시연", "OpenAI", "에이전트", "모의", "실시간", "지원", "등록", "마감", "사용", "분석", "평가", "종목", "현재")
    ):
        return str(exc)[:220]
    return "처리 중 문제가 발생했습니다. 연결과 모델 설정을 확인한 후 다시 시도하세요."


class Engine:
    def __init__(self, db_path, feed, model, has_ai, *, catalog_path=None):
        self.paper = PaperDesk(db_path, feed)
        self.paper_task = None
        self.feed, self.model, self.has_ai = feed, model, has_ai
        self.data_source = market_data_source(feed)
        self.regular_only = self.data_source != "sample"
        self.source, self.symbol = "toss", "005930"
        self.catalog = StockCatalog(feed, catalog_path)
        self.symbol_name = DEFAULT_STOCKS[self.symbol]
        self.shortcuts = [{"symbol": s, "name": n} for s, n in DEFAULT_STOCKS.items()]
        self.status, self.error = "시세 연결 대기", ""
        self.bars = []
        self.quote = self.forming = None
        self.load_task = self.stream_task = self.refresh_task = None
        self.reconnect_task = None
        self.lock = asyncio.Lock()
        self.last_repair = None
        self.stats = indicators([])

    def _bars(self, bars):
        self.bars = bars
        gap = last_session_gap(bars, regular_only=self.regular_only)
        if gap is None:
            self.stats = indicators(bars)
        else:
            self.stats = indicators(bars[gap:])
            self.stats["rsi_series"] = [None] * gap + self.stats["rsi_series"]

    async def initialize(self):
        if self.feed:
            self.load_task = asyncio.create_task(self.load())
            self.paper_task = asyncio.create_task(self.paper.poll(self))
        else:
            await self.load()

    async def load(self):
        self.quote = self.forming = None
        self.last_repair = None
        self.error = ""
        self._bars([])
        if not self.feed:
            self.status = "토스 시세를 연결하려면 API 키를 설정하세요."
            return
        self.status = "시연용 분봉 조회 중" if not self.regular_only else "토스증권 분봉 조회 중"
        try:
            self._bars(aggregate(await self.feed.candles(self.symbol,2000), regular_only=self.regular_only))
            if not self.bars:
                raise FeedError("시연용 확정 5분봉이 없습니다." if not self.regular_only
                                else "토스에서 완성된 정규장 5분봉을 찾지 못했습니다.")
        except Exception as e:
            self._schedule_reconnect(e)
            return
        if hasattr(self.feed, "stock_data"):
            try:
                self.quote = await asyncio.wait_for(self.paper.opening_quote(self.symbol), timeout=3)
            except TimeoutError:
                pass
        self.status = "시연용 분봉 수신 · 호가 재생 중" if not self.regular_only else "토스 분봉 수신 · 실시간 시세 구독 요청"
        self.stream_task = asyncio.create_task(self.quotes())
        self.refresh_task = asyncio.create_task(self.refresh())

    async def _cancel(self, tasks):
        active = [t for t in tasks if t and not t.done() and t is not asyncio.current_task()]
        for t in active:
            t.cancel()
        if active:
            await asyncio.gather(*active,return_exceptions=True)

    async def close(self):
        await self._cancel([self.load_task,self.reconnect_task,self.paper_task])
        await self._cancel([self.stream_task,self.refresh_task])
        if self.feed:
            await self.feed.close()
        self.paper.broker.close()

    def snapshot(self):
        price = stamp = None
        if self.bars:
            price, stamp = self.bars[-1]["close"], self.bars[-1]["time"]
        quote = self.quote or {}
        trade_stamp = quote.get("trade_time")
        if quote.get("price") is not None and trade_stamp is not None and (stamp is None or trade_stamp >= stamp):
            price, stamp = quote["price"], trade_stamp
        return dict(mark_price=price, mark_time=stamp,source=self.source,data_source=self.data_source,symbol=self.symbol,symbol_name=self.symbol_name,
                    symbol_english_name=self.catalog.stocks.get(self.symbol, {}).get("englishName"),
                    symbols=self.shortcuts, running=False,
                    busy=False,evaluating=False,status=self.status,error=self.error,
                    feed_recovery=bool(self.reconnect_task and not self.reconnect_task.done()),
                    feed_subscribed=self.source == "toss" and self.symbol in getattr(self.feed, "subscribed_symbols", ()),
                    config=dict(toss=bool(self.feed) and self.data_source=="toss",market_data=bool(self.feed),openai=self.has_ai,model=self.model),
                    bars=self.bars[-DISPLAY:], forming_bar=self.forming, quote=self.quote,
                    indicators={**self.stats,"rsi_series":self.stats["rsi_series"][-DISPLAY:]},
                    decisions=[],fills=[])

    async def control(self, action, source=None, symbol=None):
        if source not in (None, "toss") or action not in ("configure", "reconnect"):
            raise ValueError("지원하지 않는 시세 제어 명령입니다.")
        async with self.lock:
            if action == "configure":
                stock = await self.catalog.lookup(symbol or self.symbol)
                if stock is None:
                    raise ValueError("지원하지 않는 국내 종목입니다.")
                if self.symbol == stock["symbol"]:
                    return self.snapshot()
            await self._cancel([self.load_task, self.reconnect_task, self.stream_task, self.refresh_task])
            if action == "configure":
                self.symbol, self.symbol_name = stock["symbol"], stock["name"]
                self.shortcuts = ([stock] + [s for s in self.shortcuts if s["symbol"] != self.symbol])[:6]
            self._bars([])
            self.quote = self.forming = None
            self.error = ""
            if self.feed:
                self.status = "시연용 분봉 조회 중" if not self.regular_only else "토스증권 분봉 조회 중"
                self.load_task = asyncio.create_task(self.load())
            else:
                await self.load()
            return self.snapshot()

    async def feed_failed(self, exc):
        async with self.lock:
            await self._cancel([self.stream_task,self.refresh_task])
            self.quote = self.forming = None
            self._schedule_reconnect(exc)

    def _schedule_reconnect(self, exc):
        self.error, self.status = safe_message(exc), "시세 연결 재시도 대기"
        if self.reconnect_task is None or self.reconnect_task.done():
            self.reconnect_task = asyncio.create_task(self._reconnect())

    async def _reconnect(self):
        delay = RECONNECT_DELAY
        while True:
            await asyncio.sleep(delay)
            async with self.lock:
                await self.load()
                if not self.error:
                    return
            delay = min(delay * 2, 300)

    async def _refresh_bars(self):
        new = aggregate(await self.feed.candles(self.symbol, 25), regular_only=self.regular_only)
        if not new:
            return
        by_time = {bar["time"]: bar for bar in self.bars}
        by_time.update({bar["time"]: bar for bar in new})
        bars = [by_time[t] for t in sorted(by_time)[-2000:]]
        gap = last_session_gap(bars, regular_only=self.regular_only)
        if gap is not None:
            gap_end = bars[gap]["time"]
            if gap_end != self.last_repair:
                self.last_repair = gap_end
                # One longer request per detected gap. Late minute corrections in normal
                # refreshes can still heal it. Disconnected bars never form one RSI input.
                recovered = aggregate(await self.feed.candles(self.symbol, 200), regular_only=self.regular_only)
                by_time.update({bar["time"]: bar for bar in recovered})
                bars = [by_time[t] for t in sorted(by_time)[-2000:]]
        else:
            self.last_repair = None
        self._bars(bars)
        if self.forming and self.forming["time"] <= self.bars[-1]["time"]:
            self.forming = None

    async def refresh(self):
        try:
            while True:
                await asyncio.sleep(62 - time.time() % 60)
                await self._refresh_bars()
        except Exception as e:
            await self.feed_failed(e)

    async def quotes(self):
        try:
            async for e in self.feed.stream(self.symbol):
                now = time.time()
                if not 0 <= now-e["time"] <= 12:
                    continue
                q = dict(self.quote or {})
                if e["type"] == "trade":
                    if e["time"] < q.get("trade_time",0):
                        continue
                    q.update(price=e["price"],trade_time=e["time"])
                    end = int(e["time"]//300+1)*300
                    local = datetime.fromtimestamp(end,KST)
                    if not self.regular_only or (local.weekday()<5 and 545 <= 60*local.hour+local.minute <= 915):
                        p, v = e["price"],e.get("volume",0)
                        if not self.forming or self.forming["time"] != end:
                            self.forming=dict(time=end,open=p,high=p,low=p,close=p,volume=v)
                        else:
                            b=self.forming
                            b.update(high=max(p,b["high"]),low=min(p,b["low"]),close=p,volume=b["volume"]+v)
                else:
                    if e["time"] < q.get("book_time",0):
                        continue
                    q.update(bid=e["bid"],ask=e["ask"],book_time=e["time"],
                             bid_size=e.get("bid_size"),ask_size=e.get("ask_size"))
                    self.paper.broker.match("toss", self.symbol, q, now=now)
                q["time"] = max(q.get("time",0),e["time"])
                self.quote = q
        except Exception as exc:
            await self.feed_failed(exc)
