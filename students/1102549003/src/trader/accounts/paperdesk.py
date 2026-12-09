"""Local order execution across the selected instrument and the portfolio watchlist."""
import asyncio
import time

from trader.marketdata.feed import FeedError, _epoch, _market_event
from .manual import CAPITAL, ManualBroker


def price_mark(row):
    try:
        price = float(row["lastPrice"])
        stamp = _epoch(row["timestamp"])
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError):
        return None
    if row.get("currency") == "KRW" and 0 < price < 1e12 and 0 < stamp <= time.time():
        return price, stamp
    return None


def best_book(raw, symbol):
    if isinstance(raw, dict) and raw.get("symbol", symbol) == symbol:
        return _market_event({"topic": f"orderbook:kr:{symbol}", "data": raw}, symbol)
    return None


class PaperDesk:
    def __init__(self, path, feed):
        self.broker = ManualBroker(path)
        self.opening_capital = CAPITAL
        self.feed = feed
        self.mark_cache = {}
        self.mark_lock = asyncio.Lock()

    def quote(self, source, symbol, engine):
        if source != "toss":
            raise ValueError("토스 시세만 사용할 수 있습니다.")
        book = engine.quote if (engine.source, engine.symbol) == ("toss", symbol) else None
        return book if book and book.get("book_time") else None, time.time()

    async def opening_quote(self, symbol):
        # The stream starts with the next trade. Seed the screen with the dated last quote.
        prices, raw = await asyncio.gather(self.feed.stock_data(symbol, "prices"),
                                           self.feed.stock_data(symbol, "orderbook"), return_exceptions=True)
        quote = {}
        for row in prices if isinstance(prices, list) else ():
            if isinstance(row, dict) and row.get("symbol") == symbol and (mark := price_mark(row)):
                quote.update(price=mark[0], trade_time=mark[1])
                break
        try:
            book = best_book(raw, symbol)
        except (ValueError, KeyError, TypeError, AttributeError):
            book = None
        if book and 0 < book["time"] <= time.time():
            quote.update(bid=book["bid"], ask=book["ask"], bid_size=book["bid_size"],
                         ask_size=book["ask_size"], book_time=book["time"])
        if quote:
            quote["time"] = max(quote.get("book_time", 0), quote.get("trade_time", 0))
        return quote or None

    async def poll(self, engine):
        while True:
            for code in self.broker.pending_symbols("toss"):
                quote, now = self.quote("toss", code, engine)
                if quote and 0 <= now - quote["book_time"] <= 8:
                    continue
                try:
                    raw = await self.feed.stock_data(code, "orderbook")
                    book = best_book(raw, code)
                    if book:
                        self.broker.match("toss", code, book)
                except (FeedError, KeyError, ValueError, TypeError, AttributeError):
                    pass
                await asyncio.sleep(.3)
            await asyncio.sleep(3)

    async def _marks(self, symbols):
        async with self.mark_lock:
            now = time.monotonic()
            missing = [s for s in symbols if now >= self.mark_cache.get(s, (0, None, None))[0]]
            for i in range(0, len(missing), 200):
                batch = missing[i:i+200]
                try:
                    rows = await self.feed.stock_batch("prices", batch) if self.feed else []
                except (FeedError, ValueError):
                    rows = []
                for symbol in batch:
                    self.mark_cache[symbol] = (now + 15, None, None)
                for row in rows if isinstance(rows, list) else []:
                    if not isinstance(row, dict) or row.get("symbol") not in batch or row.get("currency") != "KRW":
                        continue
                    mark = price_mark(row)
                    if mark:
                        price, stamp = mark
                        self.mark_cache[row["symbol"]] = (now + 15, price, stamp)
            return {s: self.mark_cache[s][1:] for s in symbols}

    async def account(self, source):
        data = self.broker.snapshot(source)
        holdings = data["holdings"]
        marks = await self._marks([h["symbol"] for h in holdings])
        total = data["cash"]
        complete = True
        for h in holdings:
            price, stamp = marks[h["symbol"]]
            value = price * h["qty"] if price is not None else None
            h.update(mark_price=price, mark_time=stamp, market_value=value,
                     pnl=round(value - h["qty"] * h["avg_price"]) if value is not None else None)
            if value is None:
                complete = False
            else:
                total += value
        return dict(data, capital=self.opening_capital, equity=round(total) if complete else None)
