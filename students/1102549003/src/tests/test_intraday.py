import asyncio
import unittest
from unittest.mock import AsyncMock
from trader.accounts.council_book import CouncilBook, UNITS
from trader.strategy.council_desk import CouncilDesk
from trader.strategy.intraday import IntradayDesk

START = 1800000005
class MinuteTrading(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.now = START
        self.book = CouncilBook(":memory:")
        self.addCleanup(self.book.close)
        self.permitted = True
        self.market = AsyncMock()
        self.market.session.side_effect = lambda *a,**kw: dict(tradable=True,regular=False,open=START-3600,close=START+86400)
        def bars(m,s,cut,n,ttl):
            return [dict(time=cut+i*60,open=100,high=101,low=99,close=100,volume=25) for i in (-2,-1,0,1)]
        self.market._minutes.side_effect = bars
        self.market.quote.side_effect = lambda *a,**kw: dict(time=self.now,bid=99,ask=100,bid_size=100,ask_size=100)
        self.decide = AsyncMock(return_value=dict(action="BUY",percent=50,reason="거래량 확인"))
        self.desk = IntradayDesk(self.book,self.market,enabled=lambda market:self.permitted,
                             clock=lambda:self.now,decide=self.decide,background=False)
        self.addAsyncCleanup(self.desk.close)

    def start(self,**kwargs):
        return self.desk.start(**(dict(market="US",symbol="NVDA",budget=1000,duration_minutes=60,request_id="s1")|kwargs))

    async def test_budget_below_one_share_skips_model_then_rechecks_next_minute(self):
        row = self.start(budget=100)
        ask = 133.26
        self.market.quote.side_effect = lambda *args: dict(time=self.now, bid=ask-0.01, ask=ask, bid_size=5, ask_size=5)
        await self.desk.tick(row["id"])
        await self.desk.tick(row["id"])
        self.decide.assert_not_awaited()
        last = self.desk.snapshot()[0]["last_decision"]
        self.assertEqual((last["action"], last["requested_qty"], last["filled_qty"]), ("SKIP", 0, 0))
        self.assertIn("100.00", last["outcome"])
        self.assertIn("133.26", last["outcome"])
        self.assertEqual(self.book.db.execute("SELECT count(*) FROM intraday_executions").fetchone()[0], 0)
        ask = 100.00  # price alone fits, the additional fee does not
        self.now += 60
        await self.desk.tick(row["id"])
        self.decide.assert_not_awaited()
        self.assertIn("수수료", self.desk.snapshot()[0]["last_decision"]["outcome"])
        ask = 45.00
        self.now += 60
        await self.desk.tick(row["id"])
        self.decide.assert_awaited_once()
        self.assertEqual(self.desk.snapshot()[0]["quantity"], 1)

    async def test_small_fraction_explains_zero_requested_quantity(self):
        row = self.start(budget=250)
        self.market.quote.side_effect = lambda *args: dict(time=self.now, bid=133.25, ask=133.26, bid_size=5, ask_size=5)
        self.decide.return_value = dict(action="BUY", percent=30, reason="분할 매수")
        await self.desk.tick(row["id"])
        self.decide.assert_awaited_once()
        last = self.desk.snapshot()[0]["last_decision"]
        self.assertEqual((last["action"], last["requested_qty"], last["filled_qty"]), ("BUY", 0, 0))
        self.assertIn("75.00", last["outcome"])
        self.assertIn("133.26", last["outcome"])

    async def test_executable_request_with_empty_ask_depth_differs_from_budget_skip(self):
        row = self.start(budget=300)
        self.market.quote.side_effect = lambda *args: dict(time=self.now, bid=133.25, ask=133.26, bid_size=5, ask_size=0)
        await self.desk.tick(row["id"])
        last = self.desk.snapshot()[0]["last_decision"]
        self.assertEqual((last["action"], last["requested_qty"], last["filled_qty"]), ("BUY", 1, 0))
        self.assertIn("요청 후", last["outcome"])

    async def test_cash_shortage_preserves_sell_decision_for_session_shares(self):
        row = self.start(budget=150)
        self.decide.return_value = dict(action="BUY", percent=100, reason="한 주 매수")
        await self.desk.tick(row["id"])
        self.now += 60
        self.decide.return_value = dict(action="SELL", percent=100, reason="보유분 매도")
        await self.desk.tick(row["id"])
        last = self.desk.snapshot()[0]["last_decision"]
        self.assertEqual((last["action"], last["requested_qty"], last["filled_qty"]), ("SELL", 1, 1))

    async def test_buy_hold_scale_out_and_automatic_exit_keep_existing_shares(self):
        self.book.db.execute("INSERT INTO holdings VALUES('toss:intraday','US','NVDA',5,500000000,0,100000000)")
        row=self.start()
        self.assertEqual(self.start()["id"],row["id"])
        with self.assertRaises(ValueError):
            self.start(budget=222)
        self.now+=60
        await self.desk.tick(row["id"])
        await self.desk.tick(row["id"])
        self.decide.assert_awaited_once()
        self.assertTrue(all(b["time"]<=self.now//60*60 for b in self.decide.await_args.args[0]["bars"]))
        self.assertEqual(self.desk.snapshot()[0]["quantity"],5)
        self.decide.return_value=dict(action="SELL",percent=40,reason="분할 매도")
        self.now+=60
        await self.desk.tick(row["id"])
        self.assertEqual(self.desk.snapshot()[0]["quantity"],3)
        self.now=row["ends_at"]+1
        await self.desk.tick(row["id"])
        self.assertEqual(self.desk.snapshot()[0]["status"],"completed")
        self.assertEqual(self.book.position("toss:intraday","US","NVDA")["qty"],5)

    async def test_permission_revoked_and_reenabled_during_model_run(self):
        row=self.start()
        self.now+=60
        async def revoke(ctx):
            self.permitted=False
            self.desk.market_changed("US")
            self.permitted=True
            self.desk.market_changed("US")
            return {"action":"BUY","percent":50,"reason":"test"}
        self.decide.side_effect=revoke
        await self.desk.tick(row["id"])
        self.assertEqual(self.desk.snapshot()[0]["quantity"],0)
        self.assertEqual(self.decide.await_count,1)

    async def test_unavailable_book_leaves_closing_pending_and_does_not_repeat_tick(self):
        row=self.start()
        self.now+=60
        await self.desk.tick(row["id"])
        self.desk.stop(row["id"])
        self.now+=2
        self.market.quote.side_effect=None
        self.market.quote.return_value=None
        await self.desk.tick(row["id"])
        self.assertEqual(self.desk.snapshot()[0]["status"],"closing")
        self.assertTrue(self.desk.owns("US","NVDA"))
        self.assertEqual(self.decide.await_count,1)

    async def test_scheduled_session_survives_restart_and_missed_window_stays_flat(self):
        row=self.start(starts_at=self.now+300,duration_minutes=10)
        self.assertEqual(row["status"],"scheduled")
        self.assertEqual(self.start(starts_at=self.now+300,duration_minutes=10)["id"],row["id"])
        with self.assertRaises(ValueError):
            self.start(starts_at=self.now+310,duration_minutes=10)
        await self.desk.tick(row["id"])
        self.market.session.assert_not_awaited()
        restored=IntradayDesk(self.book,self.market,enabled=lambda mk: True,clock=lambda:self.now,decide=self.decide,background=False)
        self.addAsyncCleanup(restored.close)
        self.now=row["ends_at"]+1
        await restored.tick(row["id"])
        self.assertEqual(restored.snapshot()[0]["status"],"completed")
        self.decide.assert_not_awaited()
        cancel=restored.start("US","INTC",15,200,"abc",starts_at=self.now+60)
        self.assertEqual(restored.stop(cancel["id"])["status"],"completed")

    async def test_decision_can_fill_on_later_quote_in_same_minute_without_second_model_call(self):
        row=self.start()
        self.now+=60
        async def decide(ctx):
            self.now+=2
            return dict(action="BUY",percent=50,reason="분할 진입")
        self.decide.side_effect=decide
        last=self.now
        self.market.quote.side_effect=lambda *a,**kw: dict(time=last,bid=99,ask=100,bid_size=100,ask_size=100)
        await self.desk.tick(row["id"])
        self.assertEqual(self.desk.snapshot()[0]["quantity"],0)
        self.now+=1
        last=self.now
        await self.desk.tick(row["id"])
        self.assertEqual(self.desk.snapshot()[0]["quantity"],5)
        self.decide.assert_awaited_once()

    async def test_auto_and_intraday_share_a_feed_but_have_separate_cash_stock_and_quote_depth(self):
        for market, symbol in (("KR","005930"), ("US","NVDA")):
            with self.subTest(market=market):
                code = "KRW" if market=="KR" else "USD"
                q = dict(time=self.now,ask=100,bid=99,ask_size=2,bid_size=2)
                self.market.quote.side_effect=lambda *args, **kwargs: q.copy()
                # The automatic account uses all displayed ask liquidity for itself.
                self.book.set_instrument(CouncilDesk.scope,market,symbol,True,100,None,2,self.now-1)
                self.book.match_target(CouncilDesk.scope,self.book.instrument(market,symbol),q,self.now)
                auto_before=self.book.account(CouncilDesk.scope,market)
                self.assertEqual(self.book.position(CouncilDesk.scope,market,symbol)["qty"],2)
                baseline=self.book.cash("toss:intraday",code)
                self.assertEqual(self.book.position("toss:intraday",market,symbol)["qty"],0)
                session=self.start(market=market,symbol=symbol,request_id=market)
                await self.desk.tick(session["id"])
                self.assertEqual(self.book.position("toss:intraday",market,symbol)["qty"],2)
                self.assertLess(self.book.cash("toss:intraday",code),baseline)
                self.assertEqual(self.book.account(CouncilDesk.scope,market),auto_before)
                events=self.book.events("toss:intraday")
                self.assertTrue(any(e["symbol"]==symbol and e["kind"]=="partial" for e in events))
                self.assertFalse(any(e["detail"].get("session_id")==session["id"] for e in self.book.events(CouncilDesk.scope)))
                self.desk.stop(session["id"])
                self.now+=5
                q["time"]=self.now
                await self.desk.tick(session["id"])
                self.assertEqual(self.book.position("toss:intraday",market,symbol)["qty"],0)
                self.assertEqual(self.book.account(CouncilDesk.scope,market),auto_before)
                self.now+=60

    async def test_expired_pending_vote_preserves_model_reason_and_records_zero_fills(self):
        row=self.start()
        self.now+=60
        stamp=self.now
        self.market.quote.side_effect=lambda *a,**kw: dict(time=stamp,bid=99,ask=100,bid_size=100,ask_size=100)
        async def delayed(ctx):
            self.now+=2
            return dict(action="BUY",percent=40,reason="거래량이 직전 봉보다 증가")
        self.decide.side_effect=delayed
        await self.desk.tick(row["id"])
        self.now+=65
        self.market._minutes.return_value=[]
        self.market._minutes.side_effect=None
        await self.desk.tick(row["id"])
        last=self.desk.snapshot()[0]["last_decision"]
        self.assertEqual((last["action"],last["percent"],last["stage"],last["filled_qty"]),("BUY",40,"unfilled",0))
        self.assertEqual(last["reason"],"거래량이 직전 봉보다 증가")
        self.assertIn("호가",last["outcome"])

    async def test_manual_orders_reservations_and_fills_do_not_affect_intraday_session(self):
        import tempfile
        from pathlib import Path
        from trader.accounts.manual import ManualBroker
        with tempfile.TemporaryDirectory() as temp:
            manual=ManualBroker(Path(temp)/"paper.db")
            book=CouncilBook(Path(temp)/"paper.db")
            desk=IntradayDesk(book,self.market,enabled=lambda mk:True,clock=lambda:self.now,decide=self.decide,background=False)
            try:
                q=dict(time=self.now,ask=100,bid=99,ask_size=5,bid_size=5)
                # Manual side consumes all five offered shares and reserves four for sale.
                manual.place("toss","005930","삼성전자","BUY","MARKET",5,None,"manual-buy",quote=q,now=self.now)
                manual.place("toss","005930","삼성전자","SELL","LIMIT",4,150,"manual-limit",quote=q,now=self.now)
                self.market.quote.side_effect=lambda *args,**kwargs:q.copy()
                session=desk.start("KR","005930",60,1000,"intraday-kr")
                await desk.tick(session["id"])
                self.assertEqual(desk.snapshot()[0]["quantity"],5)
                self.now+=2
                manual.place("toss","005930","삼성전자","SELL","MARKET",1,None,"manual-sell",
                             quote={**q,"time":self.now},now=self.now)
                manual_after=manual.snapshot("toss")
                self.assertEqual(desk.stop(session["id"])["quantity"],5)
                self.now+=2
                q["time"]=self.now
                await desk.tick(session["id"])
                self.assertEqual(desk.snapshot()[0]["status"],"completed")
                self.assertEqual(manual.snapshot("toss"),manual_after)
                self.assertEqual(book.position("toss:intraday","KR","005930")["qty"],0)
            finally:
                await desk.close()
                book.close()
                manual.close()

    async def test_intraday_budget_and_idempotency_survive_restart_on_own_balance(self):
        with self.book.db:
            self.book.db.execute("INSERT OR REPLACE INTO wallets VALUES(?,?,?)",(CouncilDesk.scope,"USD",UNITS))
            self.book.db.execute("INSERT OR REPLACE INTO wallets VALUES('toss:intraday','USD',?)",(1000*UNITS,))
        session=self.start()
        with self.assertRaisesRegex(ValueError,"잔액"):
            self.start(symbol="INTC",budget=1,request_id="other")
        await self.desk.tick(session["id"])
        before=self.book.cash("toss:intraday","USD")
        restored=IntradayDesk(self.book,self.market,enabled=lambda _market:True,clock=lambda:self.now,decide=self.decide,background=False)
        self.addAsyncCleanup(restored.close)
        self.assertEqual(restored.start("US","NVDA",60,1000,"s1")["id"],session["id"])
        await restored.tick(session["id"])
        self.assertEqual(self.book.cash("toss:intraday","USD"),before)
        self.assertEqual(self.book.cash(CouncilDesk.scope,"USD"),1)
        self.assertEqual(self.decide.await_count,1)

    async def test_reopen_legacy_schema_preserves_history_and_allows_new_session(self):
        with self.book.db:
            self.book.db.execute('ALTER TABLE intraday_sessions ADD COLUMN fill_cursor INTEGER NOT NULL')
            self.book.db.execute('ALTER TABLE intraday_sessions ADD COLUMN initial_priority INTEGER NOT NULL DEFAULT 0')
            self.book.db.execute('''INSERT INTO intraday_sessions
                (id,request_id,market,symbol,duration_minutes,budget_units,started_at,ends_at,status,activity,reason,
                 quantity,basis_units,balance_units,fees_units,realized_units,fill_cursor)
                VALUES('legacy','legacy-order','US','NVDA',1,?,0,60,'completed','finished','종료',0,0,?,0,0,17)''',
                (200*UNITS,200*UNITS))
        restored = IntradayDesk(self.book,self.market,enabled=lambda market:True,clock=lambda:self.now,
                                decide=self.decide,background=False)
        self.addAsyncCleanup(restored.close)
        historical, = restored.snapshot()
        self.assertEqual((historical['id'],historical['balance'],historical['status']),('legacy',200,'completed'))
        run = restored.start('US','NVDA',10,200,'after-upgrade')
        await restored.tick(run['id'])
        self.assertEqual(restored.snapshot()[0]['quantity'],1)
        self.assertEqual(self.book.position('toss:intraday','US','NVDA')['qty'],1)

    async def test_adk_model_response_drives_account_without_broker_network_order(self):
        import json, httpx
        from openai import AsyncOpenAI
        from unittest.mock import patch
        from trader.strategy.intraday import minute_decision
        requests=[]
        def respond(req):
            payload=json.loads(req.content)
            requests.append((req.method,req.url.path))
            self.assertEqual(payload["text"]["format"]["schema"]["additionalProperties"],False)
            self.assertEqual(set(payload["text"]["format"]["schema"]["required"]),{"action","percent","reason"})
            return httpx.Response(200,json={"id":"mock","created_at":12345678,"object":"response","model":payload["model"],
                    "status":"completed","output":[{"id":"msg","type":"message","role":"assistant","status":"completed",
                    "content":[{"type":"output_text","text":json.dumps(dict(action="BUY",percent=30,reason="거래량 반등")),
                    "annotations":[]}]}],"usage":{"input_tokens":12,"output_tokens":14,"total_tokens":26}})
        def client():
            return AsyncOpenAI(api_key="fixture",http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)))
        self.desk.decide=minute_decision
        with patch.dict("os.environ",OPENAI_API_KEY="fixture"), patch("trader.agents.llm.openai_client",client):
            row=self.start()
            self.now+=60
            await self.desk.tick(row["id"])
        self.assertEqual(requests,[("POST","/v1/responses")])
        self.assertEqual(self.desk.snapshot()[0]["quantity"],3)

    async def test_reopen_database_preserves_session_lots_and_shared_budget_only_within_intraday(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as temp:
            filename=Path(temp)/"portfolios.db"
            book=CouncilBook(filename)
            session=IntradayDesk(book,self.market,enabled=lambda mk:True,clock=lambda:self.now,decide=self.decide,background=False)
            try:
                sid=session.start("US","NVDA",60,500,"persistent")["id"]
                self.now+=60
                await session.tick(sid)
                count=session.snapshot()[0]["quantity"]
                before=book.cash("toss:intraday","USD")
                auto_before=book.account(CouncilDesk.scope,"US")
            finally:
                await session.close()
                book.close()
            book=CouncilBook(filename)
            session=IntradayDesk(book,self.market,enabled=lambda mk:True,clock=lambda:self.now,decide=self.decide,background=False)
            try:
                await session.tick(sid)
                self.assertEqual(book.cash("toss:intraday","USD"),before)
                self.assertEqual(book.position("toss:intraday","US","NVDA")["qty"],count)
                self.assertEqual(session.snapshot()[0]["quantity"],count)
                self.decide.assert_awaited_once()
                self.assertEqual(book.account(CouncilDesk.scope,"US"),auto_before)
            finally:
                await session.close()
                book.close()
