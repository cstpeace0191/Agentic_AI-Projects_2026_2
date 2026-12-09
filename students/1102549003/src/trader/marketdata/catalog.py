"""Directory of active domestic instruments. Prices and account data never enter this cache."""
import asyncio
import json
import time
from datetime import date, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

from .feed import FeedError
from .market import DEFAULT_STOCKS, KR_MARKETS, KST, is_kr_symbol


def _listings(rows, market):
    if not isinstance(rows, list):
        raise ValueError("invalid stock list")
    listings = []
    for row in rows:
        if not isinstance(row, dict) or not is_kr_symbol(row.get("symbol")) or not isinstance(row.get("name"), str) or not row["name"].strip():
            raise ValueError("invalid domestic listing")
        listing = {"symbol": row["symbol"], "name": row["name"].strip(), "market": market,
                   "securityType": row.get("securityType") or ""}
        if isinstance(row.get("englishName"), str) and row["englishName"].strip():
            listing["englishName"] = row["englishName"].strip()
        listings.append(listing)
    return listings


class StockCatalog:
    def __init__(self, feed, path=None):
        self.feed = feed
        self.path = Path(path) if path else None
        self.markets = {}
        self.retry_after = 0
        self.lock = asyncio.Lock()
        if self.path:
            try:
                stored = json.loads(self.path.read_text(encoding="utf-8"))
                for market in KR_MARKETS:
                    if market in stored:
                        batch = stored[market]
                        day = date.fromisoformat(batch["date"]).isoformat()
                        self.markets[market] = {"date": day, "rows": _listings(batch["rows"], market)}
            except (OSError, TypeError, KeyError, ValueError):
                pass
        self._index()

    def _index(self):
        self.stocks = {stock["symbol"]: stock for batch in self.markets.values() for stock in batch["rows"]}
        if "KOSPI" not in self.markets:
            self.stocks.update({s: {"symbol": s, "name": n, "market": "KOSPI", "securityType": "STOCK"}
                                for s, n in DEFAULT_STOCKS.items()})

    def _save(self):
        if self.path is None:
            return
        temporary = None
        try:
            self.path.parent.mkdir(exist_ok=True, parents=True)
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent, delete=False) as f:
                temporary = Path(f.name)
                json.dump(self.markets, f, ensure_ascii=False, separators=(",", ":"))
            temporary.replace(self.path)
        except OSError:
            # An unwritable disk still permits an in-memory search for this session.
            pass
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def _due(self, today):
        return [m for m in KR_MARKETS if self.markets.get(m, {}).get("date") != today]

    async def refresh(self):
        today = datetime.now(KST).date().isoformat()
        if not self.feed or not self._due(today) or time.monotonic() < self.retry_after:
            return
        async with self.lock:
            if time.monotonic() < self.retry_after:
                return
            updated = False
            for market in self._due(today):
                try:
                    rows = _listings(await self.feed.list_stocks(market), market)
                except (FeedError, ValueError):
                    self.retry_after = time.monotonic() + 60
                    continue
                self.markets[market] = {"date": today, "rows": rows}
                updated = True
            if updated:
                self._index()
                self._save()

    async def lookup(self, symbol):
        if not is_kr_symbol(symbol):
            return None
        # Keep the starter workspace usable during first-run setup and without credentials.
        if symbol not in DEFAULT_STOCKS or self.markets:
            await self.refresh()
        stock = self.stocks.get(symbol)
        if not stock and self.feed and time.monotonic() < self.retry_after:
            raise FeedError("토스 국내 종목 목록을 갱신할 수 없습니다. 잠시 후 다시 검색하세요.")
        return stock

    async def directory(self):
        await self.refresh()
        today = datetime.now(KST).date().isoformat()
        missing = self._due(today)
        note = ""
        if not self.markets:
            note = ("토스 종목 목록을 불러오지 못해 기본 종목을 표시합니다." if self.feed else
                    "토스 API 키를 연결하면 전체 국내 종목을 검색할 수 있습니다.")
        elif missing:
            note = "일부 시장의 최신 목록을 조회할 수 없어 확보한 종목을 표시합니다."
        return {"stocks": list(self.stocks.values()), "note": note,
                "dates": {m: b["date"] for m, b in self.markets.items()}}
