import asyncio
import statistics
import unittest
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from trader.marketdata.catalog import StockCatalog
from trader.marketdata.council_market import CouncilMarket, normalized_quote
from trader.marketdata.feed import FeedError, _candle, _epoch
from trader.dashboard.home import US_BENCHMARKS, US_STOCKS, home_data
from trader.marketdata.market import DEFAULT_STOCKS
from trader.accounts.paperdesk import PaperDesk, best_book
from trader.marketdata.sample_feed import SampleFeed


NY = ZoneInfo("America/New_York")


class SampleFeedTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        # Saturday overnight, with the preceding 20 sessions spanning the DST change.
        self.now = datetime(2026, 11, 7, 22, 11, 37, tzinfo=NY).timestamp()
        self.feed = SampleFeed(clock=lambda: self.now)
        self.addAsyncCleanup(self.feed.close)

    async def test_public_and_raw_history_use_the_same_inclusive_minute_cursor(self):
        end = int(self.now // 60) * 60
        bars = await self.feed.candles("AAPL", 30, country="US")
        self.assertEqual([b["time"] for b in bars], list(range(end - 29 * 60, end + 1, 60)))
        page = await self.feed._market_get("/api/v1/candles", {
            "symbol": "AAPL", "interval": "1m", "before": datetime.fromtimestamp(end, NY).isoformat(), "count": 12})
        self.assertEqual(sorted(map(_candle, page["candles"]), key=lambda b: b["time"]), bars[-12:])
        older = await self.feed.candles("AAPL", 18, before=int(_epoch(page["nextBefore"])), country="US")
        self.assertEqual(older, bars[:-12])
        self.now += 7200
        replay = SampleFeed(clock=lambda: self.now)
        self.addAsyncCleanup(replay.close)
        self.assertEqual(await replay.candles("AAPL", 30, before=end, country="US"), bars)
        self.assertGreater(len({b["volume"] for b in bars}), 1)
        for bar in bars:
            self.assertLessEqual(bar["low"], min(bar["open"], bar["close"]))
            self.assertGreaterEqual(bar["high"], max(bar["open"], bar["close"]))

    async def test_daily_ohlcv_matches_its_minutes_even_on_a_25_hour_day(self):
        following_midnight = datetime(2026, 11, 2, tzinfo=NY)
        cutoff = int(following_midnight.timestamp())
        day = (await self.feed.candles("AMD", 1, interval="1d", before=cutoff-1, country="US"))[0]
        self.assertEqual(day["time"], datetime(2026, 11, 1, tzinfo=NY).timestamp())
        raw = await self.feed.candles("AMD", 25*60, before=cutoff, country="US")
        self.assertEqual(
            (day["open"], day["high"], day["low"], day["close"], day["volume"]),
            (raw[0]["open"], max(r["high"] for r in raw), min(r["low"] for r in raw), raw[-1]["close"],
             sum(r["volume"] for r in raw)))
        self.assertLess(raw[-1]["time"], self.now)

    async def test_weekend_session_supplies_twenty_matching_volume_slots_and_an_executable_quote(self):
        market = CouncilMarket(self.feed)
        snap = await market.snapshot("toss", "US", "NVDA", now=self.now, full=True)
        self.assertEqual((snap["phase"], snap["session_date"]), ("day", "2026-11-08"))
        self.assertEqual((snap["baseline_sessions"], snap["fresh"]), (20, True))
        target = datetime(2026, 11, 7, 22, 10, tzinfo=NY)
        self.assertEqual(snap["time"], target.timestamp())
        volumes = []
        for days_ago in range(1, 21):
            reference = (target - timedelta(days=days_ago)).timestamp()
            rows = await self.feed.candles("NVDA", 5, before=reference, country="US")
            volumes.append(sum(b["volume"] for b in rows))
        self.assertEqual(snap["rvol"], round(snap["volume"] / statistics.median(volumes), 4))
        self.assertLess(snap["quote"]["bid"], snap["quote"]["ask"])
        self.assertLess(snap["quote"]["ask"], 75)
        korean = await market.session("toss", "KR", now=self.now)
        self.assertTrue(korean["tradable"])
        self.assertLessEqual(korean["open"], self.now)
        self.assertGreater(korean["close"], self.now)

    async def test_phase_changes_keep_the_latest_closed_bar_and_its_observed_business_date(self):
        # The overnight US phase and midnight KR boundary can change the business date.
        cases = (
            ("US", "AAPL", "2026-11-07T04:02:19-05:00", "pre", "2026-11-07", "day", "2026-11-07"),
            ("US", "AAPL", "2026-11-07T09:32:19-05:00", "regular", "2026-11-07", "pre", "2026-11-07"),
            ("US", "AAPL", "2026-11-07T16:02:19-05:00", "after", "2026-11-07", "regular", "2026-11-07"),
            ("US", "AAPL", "2026-11-07T20:02:19-05:00", "day", "2026-11-08", "after", "2026-11-07"),
            ("US", "AAPL", "2026-11-07T22:12:19-05:00", "day", "2026-11-08", "day", "2026-11-08"),
            ("KR", "005930", "2026-11-08T00:02:19+09:00", "regular", "2026-11-08", "regular", "2026-11-07"),
        )
        for country, symbol, clock, phase, day, observed_phase, observed_date in cases:
            with self.subTest(clock=clock):
                market = CouncilMarket(self.feed)
                self.now = datetime.fromisoformat(clock).timestamp()
                end = int(self.now // 300) * 300
                snap = await market.snapshot("toss", country, symbol, now=self.now, full=True)
                self.assertEqual((snap["time"], snap["fresh"]), (end, True))
                self.assertEqual((snap["phase"], snap["session_date"]), (phase, day))
                self.assertEqual((snap["bar_phase"], snap["bar_session_date"]), (observed_phase, observed_date))
                rows = await self.feed.candles(symbol, 5, before=end, country=country)
                self.assertEqual((snap["close"], snap["volume"]), (rows[-1]["close"], sum(r["volume"] for r in rows)))
                self.assertEqual(snap["baseline_sessions"], 20)
                self.assertIsNotNone(snap["change_pct"])
                self.assertIsNotNone(snap["quote"])
                report = await market.report_snapshot("toss", country, symbol, now=self.now)
                self.assertEqual((report["session_date"], report["phase"]), (observed_date, phase))
                active = market.last_sessions[country]
                self.assertEqual((active["time"], active["phase"], active["session_date"]), (self.now, phase, day))

    async def test_spring_forward_missing_clock_slot_keeps_the_prior_twenty_session_window(self):
        # The March 8 sample session has 01:10 but no 02:10 New York time.
        for hour, expected in ((1, 20), (2, 19)):
            with self.subTest(hour=hour):
                self.now = datetime(2026, 3, 14, hour, 12, 17, tzinfo=NY).timestamp()
                snap = await CouncilMarket(self.feed).snapshot("toss", "US", "AAPL", now=self.now, full=True)
                self.assertEqual(snap["baseline_sessions"], expected)
                self.assertIs(snap["rvol"] is None, expected < 20)
                self.assertTrue(snap["fresh"])

    async def test_catalog_and_home_cards_populate_from_the_feed(self):
        # home_data timestamps its current overview independently of the provider.
        current = SampleFeed()
        self.addAsyncCleanup(current.close)
        catalog = await StockCatalog(current).directory()
        rows = {s["symbol"]: s for s in catalog["stocks"]}
        self.assertTrue(DEFAULT_STOCKS.keys() <= rows.keys())
        self.assertTrue(any(s["market"] == "KOSDAQ" for s in rows.values()))
        self.assertTrue(all(current.supports("US", s) for s in (*US_STOCKS, *US_BENCHMARKS)))
        self.assertFalse(current.supports("KR", "AMD"))
        self.assertFalse(current.supports("US", "UNKNOWN"))
        for country, symbols in (("KR", list(DEFAULT_STOCKS)), ("US", list(US_STOCKS))):
            result = await home_data(current, "turnover", symbols, country=country)
            self.assertGreater(len(result["ranking"]), 3)
            self.assertEqual(sorted(r["turnover"] for r in result["ranking"]),
                             [r["turnover"] for r in reversed(result["ranking"])])
            self.assertTrue(all(r["price"] > 0 and r["englishName"] for r in result["favorites"]))
            self.assertTrue(all(card["value"] > 0 and card["change"] is not None for card in result["indicators"]))
            self.assertTrue(all(row["status"] == "open" for row in result["markets"]))

    async def test_stream_and_rest_quote_match_and_fresh_depth_can_fill_a_manual_order(self):
        stream = self.feed.stream("005930")
        events = [await anext(stream), await anext(stream)]
        self.assertIn("005930", self.feed.subscribed_symbols)
        book = next(e for e in events if e["type"] == "quote")
        raw = await self.feed.stock_data("005930", "orderbook")
        self.assertEqual(book, best_book(raw, "005930"))
        self.assertIsNotNone(normalized_quote(raw, "KR", self.now))
        trades = await self.feed.stock_data("005930", "trades", count=6)
        self.assertEqual(len(trades), 6)
        self.assertEqual(next(e["price"] for e in events if e["type"] == "trade"), trades[0]["price"])
        desk = PaperDesk(":memory:", self.feed)
        self.addCleanup(desk.broker.close)
        order = desk.broker.place("toss", "005930", "삼성전자", "BUY", "MARKET", 1, None, "sample-buy",
                                  quote=book, now=self.now)
        self.assertEqual(order["filled_qty"], 1)
        waiting = asyncio.create_task(anext(stream))
        await asyncio.sleep(0)
        await self.feed.close()
        with self.assertRaises(StopAsyncIteration):
            await asyncio.wait_for(waiting, 0.5)
        self.assertNotIn("005930", self.feed.subscribed_symbols)
        with self.assertRaises(FeedError):
            await self.feed.stock_data("005930", "prices")
        with self.assertRaises(FeedError):
            await self.feed.candles("005930")

    async def test_invalid_and_mixed_symbol_batches_do_not_fabricate_instruments(self):
        only_known = await self.feed.stock_batch("stocks", ["AMD", "UNKNOWN"], country="US")
        self.assertEqual([r["symbol"] for r in only_known], ["AMD"])
        for symbol, country in (("UNKNOWN", "US"), ("005930", "US"), ("AAPL", "KR")):
            with self.assertRaises(ValueError):
                await self.feed.candles(symbol, country=country)
        with self.assertRaises(ValueError):
            await self.feed.stock_data("AMD", "orderbook", country="KR")
