"""Timed one-minute sessions using the dedicated intraday portfolio and Toss prices."""
import asyncio
import math
import os
import time
from uuid import uuid4
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from trader.accounts.council_book import INTRADAY_SCOPE as SCOPE, UNITS, fee, units
from trader.marketdata.council_market import CURRENCIES, valid_symbol
from trader.dashboard.engine import safe_message
from trader.marketdata.feed import market_data_source

class MinuteDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["BUY", "HOLD", "SELL"]
    percent: int = Field(strict=True, ge=0, le=100)
    reason: str = Field(min_length=1, max_length=600)

    @model_validator(mode="after")
    def valid_fraction(self):
        if (self.action == "HOLD") != (self.percent == 0):
            raise ValueError("관망 비율은 0, 매매 비율은 1~100이어야 합니다.")
        return self


async def minute_decision(context):
    from trader.agents import llm
    from openai import APIError
    try:
        async with llm.openai_client() as client:
            model = llm.OpenAIResponsesLlm(model=os.getenv("INTRADAY_MODEL") or os.getenv("COUNCIL_ANALYST_MODEL") or "gpt-5-mini",
                                           client=client, store=False)
            return await llm._turn(model, "intraday_strategist",
                "이번 분의 행동과 비중을 결정하세요. 시간·가격·유동성 근거가 부족하거나 의도한 매수 비중으로 "
                "1주도 살 수 없으면 HOLD를 선택하세요. 거래 비용을 고려해 근거를 한국어 한 문장으로 작성하세요.",
                context, MinuteDecision, [], common="롱 전용 모의투자입니다. 제공된 시세 출처와 관측값만 사용하세요.",
                skill_role="intraday")
    except APIError as exc:
        raise RuntimeError(f"OpenAI 단기투자 분석 요청 실패 ({getattr(exc,'status_code',None) or '연결 오류'})") from None


class IntradayDesk:
    def __init__(self, book, market_data, *, enabled, changed=lambda: None, clock=time.time,
                 decide=None, role_callback=None, background=True):
        self.book, self.db, self.market = book, book.db, market_data
        self.enabled, self.changed, self.clock = enabled, changed, clock
        self.decide = decide or minute_decision
        self.role_callback = role_callback
        self.background = background
        self.worker = None
        self.jobs = {}
        self.busy = set()
        self.generations = {"KR": 0, "US": 0}
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS intraday_sessions(
                id TEXT PRIMARY KEY, request_id TEXT UNIQUE, market TEXT NOT NULL, symbol TEXT NOT NULL,
                duration_minutes INTEGER NOT NULL, budget_units INTEGER NOT NULL, started_at REAL NOT NULL,
                ends_at REAL NOT NULL, closing_at REAL, status TEXT NOT NULL, activity TEXT NOT NULL, reason TEXT NOT NULL,
                quantity INTEGER NOT NULL, basis_units INTEGER NOT NULL, balance_units INTEGER NOT NULL,
                fees_units INTEGER NOT NULL, realized_units INTEGER NOT NULL,
                last_quote REAL NOT NULL DEFAULT 0, requested_start REAL);
            CREATE UNIQUE INDEX IF NOT EXISTS intraday_reserved_symbol ON intraday_sessions(market,symbol)
                WHERE status!='completed';
            CREATE TABLE IF NOT EXISTS intraday_turns(
                id INTEGER PRIMARY KEY, session_id TEXT NOT NULL, minute INTEGER, at REAL NOT NULL, action TEXT NOT NULL,
                percent INTEGER NOT NULL, reason TEXT NOT NULL, filled_qty INTEGER NOT NULL DEFAULT 0,
                price REAL, fee REAL NOT NULL DEFAULT 0, stage TEXT NOT NULL DEFAULT 'done',
                outcome TEXT NOT NULL DEFAULT '', requested_qty INTEGER NOT NULL DEFAULT 0, UNIQUE(session_id,minute));
            CREATE INDEX IF NOT EXISTS intraday_recent ON intraday_turns(session_id,id);
        """)
        for table,column,kind in (("intraday_sessions","requested_start","REAL"),
                                  ("intraday_turns","stage","TEXT NOT NULL DEFAULT 'done'"),
                                  ("intraday_turns","outcome","TEXT NOT NULL DEFAULT ''"),
                                  ("intraday_turns","requested_qty","INTEGER NOT NULL DEFAULT 0")):
            if column not in {r["name"] for r in self.db.execute(f"PRAGMA table_info({table})")}:
                self.db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")
        # Older schemas required a manual-fill cursor on every session insert.
        # Portfolio migration has already finished before this desk is opened.
        with self.db:
            columns = {r["name"] for r in self.db.execute("PRAGMA table_info(intraday_sessions)")}
            for obsolete in ("fill_cursor", "initial_priority"):
                if obsolete in columns:
                    self.db.execute(f"ALTER TABLE intraday_sessions DROP COLUMN {obsolete}")
            self.db.execute("""UPDATE intraday_turns SET stage='error',action='SKIP',reason='서버 종료로 판단 중단'
                               WHERE action='PENDING'""")
            self.db.execute("UPDATE intraday_turns SET stage='unfilled',outcome='서버 재시작으로 미체결 판단 종료' WHERE stage='ready'")
            self.db.execute("""UPDATE intraday_sessions SET activity='waiting',reason='서버 재시작 후 새 시세 대기'
                               WHERE status='running'""")

    def _row(self, sid):
        row = self.db.execute("SELECT * FROM intraday_sessions WHERE id=?", (sid,)).fetchone()
        if not row:
            raise ValueError("단기투자 세션을 찾을 수 없습니다.")
        return row

    def _view(self, row):
        turns = [dict(r) for r in self.db.execute("""SELECT minute,at,stage,action,percent,reason,outcome,requested_qty,filled_qty,price,fee
            FROM intraday_turns WHERE session_id=? ORDER BY id DESC LIMIT 60""", (row["id"],))]
        return {**{k:row[k] for k in ("id","market","symbol","duration_minutes","started_at","ends_at","status",
                                      "activity","reason","quantity")}, "currency":CURRENCIES[row["market"]],
                **{k:row[k+"_units"]/UNITS for k in ("budget","balance","fees","realized")},
                "last_decision":turns[0] if turns else None,"recent":turns}

    def snapshot(self):
        rows = self.db.execute("""SELECT * FROM intraday_sessions WHERE status!='completed' OR id IN (
            SELECT id FROM intraday_sessions WHERE status='completed' ORDER BY started_at DESC LIMIT 15)
            ORDER BY (status='completed'),started_at DESC""").fetchall()
        return [self._view(row) for row in rows]

    def owns(self, market, symbol):
        return bool(self.db.execute("SELECT 1 FROM intraday_sessions WHERE market=? AND symbol=? AND status!='completed'",
                                    (market,symbol)).fetchone())

    def start(self, market, symbol, duration_minutes, budget, request_id, starts_at=None):
        if not valid_symbol(market,symbol) or type(duration_minutes) is not int or not 1 <= duration_minutes <= 390:
            raise ValueError("단기투자 시장·종목 또는 운용 시간(1~390분)을 확인하세요.")
        if type(budget) not in (float,int) or not math.isfinite(budget) or not 0 < budget <= 1_000_000_000_000 or units(budget)<=0:
            raise ValueError("단기투자 예산은 0보다 크고 1조 이하여야 합니다.")
        if not isinstance(request_id,str) or not 1 <= len(request_id.strip()) <= 128:
            raise ValueError("유효한 단기투자 시작 요청 ID가 필요합니다.")
        now = self.clock()
        if starts_at is not None and (type(starts_at) not in (int,float) or not math.isfinite(starts_at)):
            raise ValueError("단기투자 시작 시각을 확인하세요.")
        amount = units(budget)
        prior = self.db.execute("SELECT * FROM intraday_sessions WHERE request_id=?", (request_id,)).fetchone()
        if prior:
            if (market,symbol,duration_minutes,amount,starts_at) != tuple(prior[k] for k in ("market","symbol","duration_minutes","budget_units","requested_start")):
                raise ValueError("이미 다른 단기투자 세션에 사용한 요청 ID입니다.")
            return self._view(prior)
        if starts_at is not None and not now-60 <= starts_at <= now+7*86400:
            raise ValueError("단기투자 시작은 현재 시각부터 7일 이내로 예약하세요.")
        if not self.enabled(market):
            raise ValueError("단기투자 계좌에서 해당 시장의 운용을 먼저 켜세요.")
        if not self.market.feed:
            raise ValueError("토스 시세 연결이 필요합니다.")
        if self.decide is minute_decision and not os.getenv("OPENAI_API_KEY"):
            raise ValueError("OpenAI API 키가 필요합니다.")
        if self.owns(market,symbol):
            raise ValueError("이 시장·종목에 진행 중인 단기투자 세션이 있습니다.")
        acct = self.book.account(SCOPE, market)
        allocated = self.db.execute("""SELECT COALESCE(SUM(balance_units),0) FROM intraday_sessions
                                    WHERE market=? AND status IN ('running','scheduled')""", (market,)).fetchone()[0]
        if amount+allocated > units(acct["cash"]):
            raise ValueError("진행 중인 단기투자 예산을 제외한 주문 가능 잔액이 부족합니다.")
        sid = uuid4().hex
        begin = max(now, starts_at or now)
        status = "scheduled" if begin > now else "running"
        with self.db:
            self.db.execute("""INSERT INTO intraday_sessions
                (id,request_id,market,symbol,duration_minutes,budget_units,started_at,ends_at,status,activity,reason,
                 quantity,basis_units,balance_units,fees_units,realized_units,requested_start)
                VALUES(?,?,?,?,?,?,?,?,?,'waiting',?,0,0,?,0,0,?)""",
                (sid,request_id,market,symbol,duration_minutes,amount,begin,begin+60*duration_minutes,status,
                 "예약 시각 대기" if status=="scheduled" else "확정 1분봉 대기",amount,starts_at))
            self.book._event(SCOPE,market,symbol,now,"intraday_start",{"session_id":sid,"budget":budget,"minutes":duration_minutes})
        self.changed()
        self.restore()
        return self._view(self._row(sid))

    def _status(self, sid, activity, reason):
        current = self._row(sid)
        if (activity,reason) != (current["activity"],current["reason"]):
            with self.db:
                self.db.execute("UPDATE intraday_sessions SET activity=?,reason=? WHERE id=?",(activity,reason,sid))
            self.changed()

    def _end(self, sid, now):
        row = self._row(sid)
        if row["status"] == "completed":
            return
        status = "closing" if row["quantity"] else "completed"
        reason = "세션 보유분 청산 호가 대기" if row["quantity"] else "세션 종료 · 남은 보유분 없음"
        if row["status"] != status:
            with self.db:
                self.db.execute("""UPDATE intraday_sessions SET status=?,activity=?,reason=?,closing_at=COALESCE(closing_at,?)
                                   WHERE id=?""",(status,status,reason,now,sid))
                self.book._event(SCOPE,row["market"],row["symbol"],now,"intraday_"+status,{"session_id":sid,"reason":reason})
            self.changed()

    def stop(self, sid):
        self._discard_ready(sid,"사용자가 세션 종료 요청")
        self._end(sid,self.clock())
        self._cancel_job(sid)
        return self._view(self._row(sid))

    def _cancel_job(self,sid):
        task = self.jobs.get(sid)
        if task and task is not asyncio.current_task():
            task.cancel()

    def market_changed(self, market):
        self.generations[market] += 1
        for row in self.db.execute("SELECT id FROM intraday_sessions WHERE market=? AND status!='completed'", (market,)).fetchall():
            self._cancel_job(row["id"])
            self._discard_ready(row["id"],"시장 운용 권한 변경")
            self._status(row["id"],"waiting" if self.enabled(market) else "paused",
                         "현재 시장 권한에서 새 시세 대기" if self.enabled(market) else "단기투자 계좌에서 이 시장의 운용이 꺼져 있습니다.")

    def restore(self):
        if self.background and (not self.worker or self.worker.done()) and self.db.execute(
                "SELECT 1 FROM intraday_sessions WHERE status!='completed'").fetchone():
            self.worker = asyncio.create_task(self._loop())

    async def _loop(self):
        while True:
            rows = self.db.execute("SELECT id FROM intraday_sessions WHERE status!='completed'").fetchall()
            if not rows:
                return
            for row in rows:
                sid = row["id"]
                if sid not in self.jobs or self.jobs[sid].done():
                    task = asyncio.create_task(self.tick(sid))
                    self.jobs[sid] = task
            for key in list(self.jobs):
                if self.jobs[key].done():
                    self.jobs.pop(key)
            await asyncio.sleep(2)

    async def close(self):
        tasks = [t for t in (self.worker,*self.jobs.values()) if t]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
        self.jobs.clear()
        self.worker = None

    def _entry(self, sid, stamp, action, percent, reason, *, minute=None, qty=0, price=None, commission=0, stage="done", outcome="", requested=0):
        self.db.execute("""INSERT INTO intraday_turns(session_id,minute,at,action,percent,reason,filled_qty,price,fee,stage,outcome,requested_qty)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(session_id,minute) DO UPDATE SET at=excluded.at,
            action=excluded.action,percent=excluded.percent,reason=excluded.reason,filled_qty=excluded.filled_qty,
            price=excluded.price,fee=excluded.fee,stage=excluded.stage,outcome=excluded.outcome,requested_qty=excluded.requested_qty""",
            (sid,minute,stamp,action,percent,reason,qty,price,commission,stage,outcome,requested))

    def _discard_ready(self,sid,why,before=None):
        with self.db:
            self.db.execute("""UPDATE intraday_turns SET stage='unfilled',outcome=?
                WHERE session_id=? AND stage='ready' AND (? IS NULL OR minute<?)""",(why,sid,before,before))

    def _apply_fill(self,sid,side,quantity,price,commission):
        row=self._row(sid)
        gross, charges = quantity*units(price), units(commission)
        qty,basis=row["quantity"],row["basis_units"]
        if side=="BUY":
            net=-gross-charges
            gain=0
            basis-=net
            qty+=quantity
        else:
            if quantity > qty:
                raise ValueError("단기투자 보유 수량보다 매도 수량이 많습니다.")
            sold_basis=basis*quantity//qty
            net=gross-charges
            gain=net-sold_basis
            basis-=sold_basis
            qty-=quantity
        self.db.execute("""UPDATE intraday_sessions SET quantity=?,basis_units=?,balance_units=balance_units+?,
            fees_units=fees_units+?,realized_units=realized_units+? WHERE id=?""",(qty,basis,net,charges,gain,sid))

    def _still_current(self,sid,gen,status):
        row=self._row(sid)
        return row["status"]==status and self.enabled(row["market"]) and self.generations[row["market"]]==gen

    @staticmethod
    def _open(session, now):
        return bool(session.get("tradable", session.get("regular")) and session["open"]<=now<session["close"])

    @staticmethod
    def _buys_allowed(row, now):
        return now < row["ends_at"]-min(300,row["duration_minutes"]*6)

    def _order_size(self,row,action,percent,quote):
        mk=row["market"]
        if action=="SELL":
            available = min(row["quantity"], self.book.position(SCOPE,mk,row["symbol"])["qty"])
            quantity = min(available,max(1,(row["quantity"]*percent)//100))
            if quantity:
                return quantity, ""
            return 0, "단기투자 계좌에서 매도할 수 있는 세션 보유 수량 0주"
        if not self._buys_allowed(row,self.clock()):
            return 0, "세션 종료 전 신규 매수 제한"
        px=units(quote["ask"])
        acct=self.book.account(SCOPE,mk)
        limit=min(row["balance_units"],units(acct["cash"]))
        allocation=row["budget_units"]*percent//100
        qty=min(allocation//px,limit//px)
        def payment(q):
            amt=q*px
            charges=fee(amt,True,CURRENCIES[mk])
            return amt+charges
        if allocation < px or limit < payment(1):
            def money(value):
                if mk=="KR":
                    return f"{value/UNITS:,.0f}원"
                if value % 10_000 == 0:
                    return f"${value/UNITS:,.2f}"
                return f"${value/UNITS:,.6f}".rstrip("0")
            why = (f"배정액 {money(allocation)} (예산의 {percent}%)" if allocation < px
                   else f"주문 가능 잔액 {money(limit)}")
            return 0, f"{why}으로 1주 매수 불가 · 매도 1호가 {money(px)}, 수수료 포함 {money(payment(1))}"
        low,high=0,qty
        while low<high:
            mid=(low+high+1)//2
            if payment(mid)<=limit:
                low=mid
            else:
                high=mid-1
        return low, ""

    def _execute(self,sid,action,percent,reason,quote,now,minute=None):
        with self.db:
            row=self._row(sid)
            quantity,shortfall=self._order_size(row,action,percent,quote)
            result={"quantity":0,"price":None,"fee":0.0}
            if quantity:
                order_id=f"{sid}/{minute if minute is not None else 'exit'}/{quote['time']}"
                result=self.book.execute_intraday(SCOPE,row["market"],row["symbol"],action,quantity,quote,now,sid,order_id)
                if result["quantity"]:
                    self._apply_fill(sid,action,result["quantity"],result["price"],result["fee"])
            count=result["quantity"]
            stage = "unfilled" if not count else "filled" if count==quantity else "partial"
            if not count:
                depth = quote["ask_size" if action=="BUY" else "bid_size"]
                outcome = shortfall or ("주문 요청 후 호가 잔량 1주 미만" if int(depth)==0 else "주문 요청 후 체결 가능 수량 0주")
            else:
                outcome = "호가 잔량만큼 부분 체결" if count<quantity else "체결 완료"
            self.db.execute("UPDATE intraday_sessions SET last_quote=? WHERE id=?",(quote["time"],sid))
            self._entry(sid,now,action if minute is not None else "CLOSE",percent,reason,minute=minute,
                        qty=count,price=result["price"],commission=result["fee"],stage=stage,outcome=outcome,requested=quantity)
        self.changed()

    async def tick(self,sid):
        if sid in self.busy:
            return
        self.busy.add(sid)
        try:
            await self._tick(sid)
        except Exception as exc:
            self._status(sid,"error",safe_message(exc))
        finally:
            self.busy.discard(sid)

    async def _tick(self,sid):
        row=self._row(sid)
        now=self.clock()
        if row["status"]=="completed":
            return
        if now>=row["ends_at"] or row["status"]=="closing":
            self._discard_ready(sid,"단기투자 세션 종료")
            self._end(sid,min(now,row["ends_at"]))
            row=self._row(sid)
            if row["status"]=="completed":
                return
        if row["status"]=="scheduled":
            if now<row["started_at"]:
                return
            with self.db:
                self.db.execute("UPDATE intraday_sessions SET status='running' WHERE id=?", (sid,))
            self._status(sid,"waiting","예약 시각 도달 · 확정 1분봉 대기")
            row=self._row(sid)
        mk,sym=row["market"],row["symbol"]
        gen=self.generations[mk]
        if not self.enabled(mk):
            self._status(sid,"paused","단기투자 계좌에서 이 시장의 운용이 꺼져 있습니다.")
            return
        minute=int(now//60)*60
        self._discard_ready(sid,"해당 1분 동안 새 체결 호가 미수신",before=minute)
        pending = self.db.execute("SELECT * FROM intraday_turns WHERE session_id=? AND minute=?",(sid,minute)).fetchone()
        if row["status"]=="running" and pending and pending["stage"]!="ready":
            return
        session=await self.market.session("toss",mk,now=now)
        if not self._still_current(sid,gen,row["status"]):
            return
        if not self._open(session,self.clock()):
            self._status(sid,"waiting","거래 가능 세션 대기")
            return
        if row["status"]=="closing":
            quote=await self.market.quote("toss",mk,sym)
            now=self.clock()
            if (self._still_current(sid,gen,"closing") and self._open(session,now) and self.book._valid_quote(quote,now)
                    and quote["time"]>=max(session["open"],row["closing_at"]) and quote["time"]>row["last_quote"]):
                self._execute(sid,"SELL",100,"세션 종료 청산",quote,now)
                self._end(sid,now)
            else:
                self._status(sid,"closing","세션 보유분 청산용 최신 호가 대기")
            return
        if pending and pending["stage"]=="ready":
            await self._attempt(sid,gen,session,pending)
            return
        bars=await self.market._minutes(mk,sym,minute,30,2)
        bars=sorted({b["time"]:b for b in bars if session["open"]<b["time"]<=minute and b["time"]%60==0}.values(),
                    key=lambda b:b["time"])
        if not bars or bars[-1]["time"]!=minute or bars[-1]["volume"]<=0:
            self._status(sid,"waiting","거래량이 있는 최신 확정 1분봉 대기")
            return
        quote=await self.market.quote("toss",mk,sym)
        now=self.clock()
        if (not self._still_current(sid,gen,"running") or not self._open(session,now) or
                now>=min(minute+60,row["ends_at"])):
            return
        if not self.book._valid_quote(quote,now) or quote["time"]<max(session["open"],row["started_at"]):
            self._status(sid,"waiting","최신 양방향 시연 호가 대기" if market_data_source(self.market.feed)=="sample" else "최신 양방향 토스 호가 대기")
            return
        row=self._row(sid)
        max_buy_qty,shortfall=self._order_size(row,"BUY",100,quote)
        if not row["quantity"] and not max_buy_qty:
            with self.db:
                self._entry(sid,now,"SKIP",0,"주문 가능한 매수·매도 수량이 없어 AI 호출 생략",
                            minute=minute,stage="skipped",outcome=shortfall)
                self.db.execute("UPDATE intraday_sessions SET activity='waiting',reason=? WHERE id=?", (shortfall,sid))
            self.changed()
            return
        context=dict(market=mk,symbol=sym,currency=CURRENCIES[mk],bars=bars[-30:],quote=quote,
                     data_source=market_data_source(self.market.feed),
                     initial_budget=row["budget_units"]/UNITS,remaining_cash=row["balance_units"]/UNITS,
                     max_buyable_shares=max_buy_qty,
                     session_quantity=row["quantity"],session_cost=row["basis_units"]/UNITS,
                     seconds_remaining=int(row["ends_at"]-now),buys_allowed=self._buys_allowed(row,now))
        with self.db:
            self._entry(sid,now,"PENDING",0,"AI 판단 중",minute=minute,stage="analyzing")
        self._status(sid,"analyzing","단기투자 에이전트가 확정 1분봉 분석 중")
        role=self.role_callback(mk,sym) if self.role_callback else lambda *args: None
        try:
            role("intraday","started")
            timeout=min(minute+60,row["ends_at"],session["close"])-now
            raw=await asyncio.wait_for(self.decide(context),timeout)
            answer=MinuteDecision.model_validate(raw)
            role("intraday","completed")
        except (Exception,asyncio.CancelledError) as exc:
            role("intraday","failed")
            reason="판단 취소" if isinstance(exc,asyncio.CancelledError) else "1분 판단 시간 만료" if isinstance(exc,TimeoutError) else safe_message(exc)
            with self.db:
                self._entry(sid,self.clock(),"SKIP",0,reason,minute=minute,stage="error")
            if isinstance(exc,asyncio.CancelledError):
                raise
            self._status(sid,"error",reason)
            return
        decision_at=self.clock()
        if (not self._still_current(sid,gen,"running") or not self._open(session,decision_at)
                or decision_at>=min(minute+60,row["ends_at"])):
            with self.db:
                self._entry(sid,decision_at,answer.action,answer.percent,answer.reason,minute=minute,stage="unfilled",outcome="판단 도중 운용 권한·시간 변경")
            return
        action,pct,reason=answer.action,answer.percent,answer.reason
        outcome = "세션 종료 전 신규 매수 제한" if action=="BUY" and not self._buys_allowed(row,decision_at) else ""
        stage="unfilled" if outcome else "done" if action=="HOLD" else "ready"
        with self.db:
            self._entry(sid,decision_at,action,pct,reason,minute=minute,stage=stage,outcome=outcome)
        if stage=="ready":
            pending=self.db.execute("SELECT * FROM intraday_turns WHERE session_id=? AND minute=?",(sid,minute)).fetchone()
            await self._attempt(sid,gen,session,pending)
        else:
            self._status(sid,"waiting","다음 확정 1분봉 대기")

    async def _attempt(self,sid,gen,session,pending):
        row=self._row(sid)
        quote=await self.market.quote("toss",row["market"],row["symbol"])
        now=self.clock()
        if not self._still_current(sid,gen,"running"):
            return
        if not self._open(session,now) or now>=min(pending["minute"]+60,row["ends_at"]):
            self._discard_ready(sid,"1분 판단 또는 거래 세션 만료")
            return
        if not self.book._valid_quote(quote,now) or quote["time"]<pending["at"] or quote["time"]<=row["last_quote"]:
            self._status(sid,"waiting","이번 1분 판단 이후 시연 호가 대기" if market_data_source(self.market.feed)=="sample" else "이번 1분 판단 이후 토스 호가 대기")
            return
        self._execute(sid,pending["action"],pending["percent"],pending["reason"],quote,now,pending["minute"])
        self._status(sid,"waiting","다음 확정 1분봉 대기")
