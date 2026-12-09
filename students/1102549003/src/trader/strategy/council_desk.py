"""Account-scoped paper automation. Only the local broker can execute an order."""
import asyncio
import math
import os
from collections import Counter
import time

from trader.agents import council
from trader.accounts.council_book import AUTO_SCOPE, INTRADAY_SCOPE, MANUAL_SCOPE, CouncilBook
from trader.marketdata.council_market import CouncilMarket, tradable, valid_symbol
from .intraday import IntradayDesk
from trader.dashboard.engine import safe_message
from trader.marketdata.feed import market_data_source, supports_symbol
from trader.agents.role_skills import ROLE_SKILLS

MARKETS = ("KR", "US")


def context_for(snap, book, scope):
    market,symbol=snap["market"],snap["symbol"]
    position=book.position(scope,market,symbol)
    old=book.strategy(scope,market,symbol)
    account=book.account(scope,market)
    return {**{k:v for k,v in snap.items() if k not in ("bars","candles")},
            **(snap.get("quote") or {}),"time":snap["time"],"close":snap["price"],
            "position":position["qty"],"cost":position["cost"],"cash":account.get("available_cash",account["cash"]),
            "budget":account.get("risk_equity",account["equity"])*.1,
            "portfolio":{"currency":account["currency"],"equity":account["equity"],
                         "holdings":[{k:r[k] for k in ("symbol","qty","cost","mark")} for r in account["holdings"]]},
            "prior_strategy": {k:old[k] for k in ("version","legs","expires","active")} if old and old["active"] else None}


class CouncilDesk:
    source = "toss"
    mode = "debate"
    scope = AUTO_SCOPE

    def __init__(self, path, feed, manual_broker=None):
        self.book = CouncilBook(path,manual_broker)
        self.book.recover_reviews()
        self.market = CouncilMarket(feed,on_quote=self.book.observe_quote)
        self.feed = feed
        self.delegation = self.book.setting("delegation", "off")
        self.market_enabled = {m:self.book.setting("market_enabled:"+m,True) is True for m in MARKETS}
        self.intraday_market_enabled = {}
        for market in MARKETS:
            key = "intraday_market_enabled:"+market
            enabled = self.book.setting(key,None)
            if enabled is None:
                enabled = self.market_enabled[market]
                self.book.save_setting(key,enabled)
            self.intraday_market_enabled[market] = enabled is True
        self.permission_revision = dict.fromkeys(MARKETS,0)
        self.permission_since = dict.fromkeys(MARKETS,0.0)
        self.last_scan = dict.fromkeys(MARKETS)
        self.active_calls = Counter()
        self.role_stats = {role:dict(role=role,name=name,skill=ROLE_SKILLS[role],active=0,calls=0,errors=0,last_started=None,last_finished=None)
                           for role,name in {**council.ROLES,"intraday":"분봉 단기투자 전략가"}.items()}
        self.running = False
        self.worker = self.matcher = self.calendar_task = None
        self.jobs = set()
        self.job_markets = {}
        self.scan_lock = asyncio.Lock()
        self.control_lock = asyncio.Lock()
        self.parallel = asyncio.Semaphore(2)
        self.seen = {}
        self.revision = 0
        self.authorized_since = 0
        self.rule_revisions = {}
        self.market_revisions = {m:0 for m in MARKETS}
        self.status = "대기"
        self.progress = {}
        self.changed = 0
        self.intraday = IntradayDesk(self.book,self.market,enabled=lambda m:self.intraday_market_enabled[m],
                                     changed=self.notify,role_callback=self.role_callback)

    def notify(self):
        self.changed += 1

    def role_callback(self, market, symbol):
        """Called immediately around each actual provider turn, including concurrent reports."""
        def on_role(role, state):
            item = self.role_stats.get(role)
            if not item:
                return
            key = (market,symbol,role)
            if state == "started":
                item["active"]+=1
                item["calls"]+=1
                item["last_started"]=time.time()
                self.active_calls[key]+=1
            elif state in ("completed","failed","cancelled") and self.active_calls[key]:
                item["active"]-=1
                item["errors"]+=int(state=="failed")
                item["last_finished"]=time.time()
                self.active_calls[key]-=1
                if not self.active_calls[key]:
                    del self.active_calls[key]
            self.notify()
        return on_role

    def _market_activity(self,market,intraday):
        session = self.market.last_sessions.get(market,{})
        current = time.time()
        has_window = tradable(session) and current < session["close"]
        # Counters reflect persisted trading records, separate from per-process role calls.
        counts=self.book.db.execute("""SELECT COUNT(CASE WHEN kind='decision' THEN 1 END) AS reviews,
                  MAX(CASE WHEN kind='decision' THEN stamp END) AS last_decision,
                  COUNT(CASE WHEN kind IN ('partial','fill') THEN 1 END) AS filled
                  FROM events WHERE scope IN (?,?) AND market=?""",(self.scope,INTRADAY_SCOPE,market)).fetchone()
        active = sum(n for (m,_,_),n in self.active_calls.items() if m==market)
        enabled = self.market_enabled[market]
        progress = self.progress.get(market,{})
        active_intraday = self.intraday_market_enabled[market] and any(
            r["market"]==market and r["status"] in ("closing","running") for r in intraday)
        minute_counts=self.book.db.execute("""SELECT count(*),max(t.at) FROM intraday_turns t
                    JOIN intraday_sessions s ON s.id=t.session_id
                    WHERE s.market=? AND t.minute IS NOT NULL AND t.action IN ('BUY','SELL','HOLD')""",(market,)).fetchone()
        latest=max((t for t in (counts["last_decision"],minute_counts[1]) if t is not None),default=None)
        status = ("AI 판단 중" if active else "단기투자 세션 감시 중" if active_intraday else
                  "자동매매 중지" if not enabled else
                  progress.get("message","감시 중") if self.running else "대기")
        return dict(enabled=enabled,phase=session.get("phase","unknown") if has_window else ("closed" if session else "unknown"),
                    tradable=bool(has_window),status=status,last_scan=self.last_scan[market],
                    last_quote=self.market.last_quotes.get(market),last_decision=latest,
                    reviews=counts["reviews"]+minute_counts[0],filled_orders=counts["filled"],in_flight=active)

    def start_intraday(self,market,symbol,duration_minutes,budget,request_id,starts_at=None):
        if not supports_symbol(self.feed,market,symbol):
            raise ValueError("시연용 데이터에 포함되지 않은 종목입니다.")
        timing = {"starts_at":starts_at} if starts_at is not None else {}
        return self.intraday.start(market,symbol,duration_minutes,budget,request_id,**timing)

    def snapshot(self):
        sessions=self.intraday.snapshot()
        return dict(market_enabled=dict(self.market_enabled),market_activity={m:self._market_activity(m,sessions) for m in MARKETS},
                    intraday_market_enabled=dict(self.intraday_market_enabled),
                    agents=[dict(s) for s in self.role_stats.values()],intraday=sessions, source=self.source, data_source=market_data_source(self.feed),
                    mode=self.mode, delegation=self.delegation, instruments=self.book.instruments(),
                    running=self.running, busy=self.scan_lock.locked() or bool(self.jobs), status=self.status,
                    progress=self.progress, accounts={m:self.book.account(self.scope,m) for m in MARKETS},
                    intraday_accounts={m:self.book.account(INTRADAY_SCOPE,m) for m in MARKETS},
                    intraday_events=self.book.events(INTRADAY_SCOPE),
                    manual_us_account=self.book.account(MANUAL_SCOPE,"US"),manual_us_events=self.book.events(MANUAL_SCOPE),
                    favorites={m:self.book.favorites(m) for m in MARKETS},
                    plans=[p for m in MARKETS for s in self.book.active(self.scope,m)
                           if (p:=self.book.strategy(self.scope,m,s)) and p["active"]],
                    events=self.book.events(self.scope),has_ai=bool(os.getenv("OPENAI_API_KEY")),
                    has_feed=bool(self.feed),has_toss=bool(self.feed) and market_data_source(self.feed)=="toss")

    def restore(self):
        self.intraday.restore()
        if self.feed and self.calendar_task is None:
            self.calendar_task=asyncio.create_task(self._market_clock())
        if self.delegation in ("full","selected") and self.book.setting("run", False):
            try:
                self.start()
            except ValueError as exc:
                self.status = str(exc)

    async def _market_clock(self):
        # Calendar is read-only. Show the actual phase even before an order or AI call.
        while True:
            previous={m:self.market.last_sessions.get(m,{}).get("phase") for m in MARKETS}
            await asyncio.gather(*(self.market.session(self.source,m) for m in MARKETS),return_exceptions=True)
            if any(self.market.last_sessions.get(m,{}).get("phase")!=previous[m] for m in MARKETS):
                self.notify()
            await asyncio.sleep(15)

    def _check_setup(self, mode):
        if mode not in ("off","selected","full"):
            raise ValueError("지원 위임 범위는 off, selected, full입니다.")
        if mode != "off" and not self.feed:
            raise ValueError("토스 시세 키를 먼저 설정하세요.")
        if mode == "full" and not os.getenv("OPENAI_API_KEY"):
            raise ValueError("OpenAI API 키를 먼저 설정하세요.")

    async def set_delegation(self, mode):
        self._check_setup(mode)
        if mode != self.delegation:
            self.revision += 1
            now = time.time()
            with self.book.db:
                self.book.invalidate(self.scope,now)
                self.book._event(self.scope,"","",now,"delegation",dict(previous=self.delegation,mode=mode))
                self.book.save_setting("delegation",mode)
            self.authorized_since = now
            self.delegation = mode
            self.seen.clear()
        if mode == "off":
            await self.stop()
        else:
            self.start()
        self.changed += 1

    async def set_market(self,market,enabled):
        if market not in MARKETS or type(enabled) is not bool:
            raise ValueError("지원 시장과 허용 여부를 확인하세요.")
        if self.market_enabled[market]==enabled:
            return
        now=time.time()
        with self.book.db:
            self.book.invalidate(self.scope,now,market)
            self.book._event(self.scope,market,"",now,"market_permission",dict(enabled=enabled))
            self.book.save_setting("market_enabled:"+market,enabled)
        self.market_enabled[market]=enabled
        self.permission_since[market]=now
        self.permission_revision[market]+=1
        self.market_revisions[market]+=1
        self.progress.pop(market,None)
        self.seen.pop(market,None)
        if not enabled:
            pending=[task for task,m in self.job_markets.items() if m==market and not task.done()]
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending,return_exceptions=True)
        self.notify()

    def set_intraday_market(self,market,enabled):
        if market not in MARKETS or type(enabled) is not bool:
            raise ValueError("지원 시장과 허용 여부를 확인하세요.")
        if self.intraday_market_enabled[market] != enabled:
            self.book.save_setting("intraday_market_enabled:"+market,enabled)
            self.intraday_market_enabled[market]=enabled
            self.intraday.market_changed(market)
            self.notify()

    async def set_instrument(self,market,symbol,enabled,buy_below=None,sell_above=None,quantity=1):
        if not valid_symbol(market,symbol) or type(enabled) is not bool:
            raise ValueError("종목과 자동매매 사용 여부를 확인하세요.")
        if enabled and not supports_symbol(self.feed,market,symbol):
            raise ValueError("시연용 데이터에 포함되지 않은 종목입니다.")
        if type(quantity) is not int or not 1<=quantity<=1_000_000_000:
            raise ValueError("모의주문 수량은 1~10억 주의 정수여야 합니다.")
        for price in (buy_below,sell_above):
            if price is not None and (type(price) not in (int,float) or not math.isfinite(price) or
                                      not 0 < price <= 1_000_000_000_000 or market=="KR" and price!=int(price)):
                raise ValueError("모의 목표가는 양수이며 국내 주식은 정수 원 단위입니다.")
        if buy_below is not None and sell_above is not None and buy_below>=sell_above:
            raise ValueError("모의 매도 목표가는 매수 목표가보다 높아야 합니다.")
        if self.book.set_instrument(self.scope,market,symbol,enabled,buy_below,sell_above,quantity,time.time()):
            key=(market,symbol)
            self.rule_revisions[key]=self.rule_revisions.get(key,0)+1
            self.market_revisions[market]+=1
            self.seen.pop(market,None)
            self.changed += 1

    async def stop(self):
        self.revision += 1
        self.running = False
        tasks = [t for t in [self.worker,self.matcher,*self.jobs] if t]
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
        self.book.recover_reviews()
        self.worker = self.matcher = None
        self.status = "정지"
        self.changed += 1
        self.book.save_setting("run",False)

    async def close(self):
        if self.calendar_task:
            self.calendar_task.cancel()
            await asyncio.gather(self.calendar_task,return_exceptions=True)
            self.calendar_task=None
        await self.intraday.close()
        resume=self.running
        await self.stop()
        self.book.save_setting("run",resume)
        self.book.close()

    def start(self):
        self._check_setup(self.delegation)
        if self.delegation == "off":
            raise ValueError("모의 자동매매 위임 범위를 먼저 선택하세요.")
        if not self.running:
            self.authorized_since = time.time()
            self.running = True
            self.status = "감시 중"
            self.seen.clear()
            self.book.save_setting("run",True)
            self.worker = asyncio.create_task(self._loop())
            self.matcher = asyncio.create_task(self._quotes())

    def _allowed(self,market,symbol):
        return (self.market_enabled[market] and
                (self.delegation=="full" or self.delegation=="selected" and self.book.instrument(market,symbol) is not None))

    def _token(self, market, symbol):
        return self.revision,self.permission_revision[market],self.rule_revisions.get((market,symbol),0)

    @staticmethod
    def _targets(rule):
        return rule is not None and (rule["buy_below"] is not None or rule["sell_above"] is not None)

    def _match(self,market,symbol,quote,session,token):
        now=time.time()
        if (not self._allowed(market,symbol) or token!=self._token(market,symbol) or not tradable(session)
                or not quote or not max(session["open"],self.authorized_since,self.permission_since[market])<=quote["time"]<=now<session["close"]):
            return
        rule=self.book.instrument(market,symbol)
        if self._targets(rule):
            self.book.match_target(self.scope,rule,quote,now)
        else:
            self.book.match(self.scope,market,symbol,quote,now,session["session_date"])

    async def _loop(self):
        while self.running:
            try:
                await self.scan()
            except Exception as exc:
                self.status=safe_message(exc)
                self.changed+=1
            await asyncio.sleep(8)

    async def _quotes(self):
        while self.running:
            for market in MARKETS:
                if not self.market_enabled[market]:
                    continue
                try:
                    names = {r["symbol"] for r in self.book.instruments(market) if r["buy_remaining"] or r["sell_remaining"]}
                    names.update(self.book.active(self.scope,market))
                    names = sorted(s for s in names if self._allowed(market,s))
                    if not names:
                        continue
                    session=await self.market.session(self.source,market)
                    if tradable(session):
                        for symbol in names:
                            token=self._token(market,symbol)
                            try:
                                quote=await self.market.quote(self.source,market,symbol)
                                self._match(market,symbol,quote,session,token)
                            except Exception as exc:
                                self.status=safe_message(exc)
                except Exception as exc:
                    self.status=safe_message(exc)
            self.changed+=1
            await asyncio.sleep(3)

    async def scan(self):
        if self.delegation=="off":
            raise ValueError("모의 자동매매 위임 범위를 먼저 선택하세요.")
        if self.scan_lock.locked():
            raise ValueError("현재 시장 분석이 진행 중입니다.")
        async with self.scan_lock:
            for market in MARKETS:
                try:
                    await self._scan_market(market)
                except Exception as exc:
                    self.progress[market]={"message":safe_message(exc)}
            self.changed+=1

    async def _scan_market(self,market):
        if not self.market_enabled[market]:
            return
        self.last_scan[market]=time.time()
        revision=self.revision
        market_revision=self.market_revisions[market]
        configured=[r["symbol"] for r in self.book.instruments(market)]
        if self.delegation=="selected" and not configured:
            self.progress[market]={"message":"지정 종목 없음","total":0,"scanned":0}
            return
        session=await self.market.session(self.source,market)
        if revision!=self.revision or market_revision!=self.market_revisions[market]:
            return
        if not tradable(session):
            self.progress[market]={"message":"거래 가능 시간 대기"}
            return
        day=session["session_date"]
        bucket=int(time.time()//300)
        if self.seen.get(market)==bucket:
            return
        owned=[h["symbol"] for h in self.book.account(self.scope,market)["holdings"] if h["qty"]]
        if self.delegation=="selected":
            names=configured
        else:
            active=list(dict.fromkeys(owned+configured+self.book.active(self.scope,market)))
            names=await self.market.universe(self.source,market,self.book.favorites(market),active)
            # Start the next session at the next candidate instead of reconsidering only the same names.
            candidates=[s for s in names if s not in active]
            start=self.book.setting("candidate_cursor:"+market,0) % max(1,len(candidates))
            names=active+candidates[start:]+candidates[:start]
        scanned=0
        problem=None
        for symbol in names:
            if revision!=self.revision or market_revision!=self.market_revisions[market]:
                return
            if not self._allowed(market,symbol):
                continue
            token=self._token(market,symbol)
            rule=self.book.instrument(market,symbol)
            try:
                if self._targets(rule):
                    if rule["buy_remaining"] or rule["sell_remaining"]:
                        quote=await self.market.quote(self.source,market,symbol)
                        self._match(market,symbol,quote,session,token)
                    scanned+=1
                    continue
                if not os.getenv("OPENAI_API_KEY"):
                    problem="OpenAI API 키를 설정하면 목표가 없는 종목도 AI가 검토합니다."
                    continue
                held=self.book.position(self.scope,market,symbol)["qty"]>0
                kind="review" if held else "selected" if rule else "candidate"
                plan=self.book.strategy(self.scope,market,symbol)
                if plan and plan["approved"] and plan["decision"].get("session_date")==day:
                    continue
                has_slot=kind!="candidate" or self.book.review_count(self.scope,market,day,kind)<3
                snap=await self.market.snapshot(self.source,market,symbol,full=has_slot)
                if (token!=self._token(market,symbol) or not self._allowed(market,symbol) or
                    not snap or not snap.get("price") or not tradable(snap) or not snap["fresh"]
                    or snap["session_date"]!=day or not 0<=time.time()-snap["time"]<300):
                    continue
                self._match(market,symbol,snap.get("quote"),session,token)
                scanned+=1
                if snap.get("signal"):
                    self.book.note_signal(self.scope,snap)
                if not has_slot:
                    continue
                context=context_for(snap,self.book,self.scope)
                context["delegation"]=self.delegation
                # An existing position deserves review even when its price and volume are flat.
                claim_id=self.book.claim(self.scope,snap,kind)
                if claim_id:
                    if kind=="candidate":
                        self.book.save_setting("candidate_cursor:"+market,self.book.setting("candidate_cursor:"+market,0)+1)
                    task=asyncio.create_task(self._review(snap,context,token,claim_id,session["close"]))
                    self.jobs.add(task)
                    self.job_markets[task]=market
                    task.add_done_callback(self._job_finished)
            except Exception as exc:
                problem=safe_message(exc)
        if revision==self.revision and market_revision==self.market_revisions[market]:
            self.seen[market]=bucket
            self.progress[market]=dict(scanned=scanned,total=len(names),session=day,
                                       message=problem or self.market.universe_warning.get(market) or "감시 완료")

    def _job_finished(self,task):
        self.jobs.discard(task)
        self.job_markets.pop(task,None)

    async def _review(self,snap,context,token,claim_id,session_close):
        market,symbol=snap["market"],snap["symbol"]
        key=self.scope,market,symbol
        try:
            async with self.parallel:
                if token!=self._token(market,symbol) or not self._allowed(market,symbol):
                    raise ValueError("모의 자동매매 위임 설정이 변경되었습니다.")
                now=time.time()
                if not 0<=now-snap["time"]<300 or now>=session_close:
                    raise ValueError("분석 대기 중 거래 세션 또는 봉이 변경되었습니다.")
                if not self.book.owns_claim(key,claim_id):
                    return
                remaining=min(240.0,snap["time"]+300-now,session_close-now)
                try:
                    decision=await asyncio.wait_for(council.decide(context,mode=self.mode,on_role=self.role_callback(market,symbol)),remaining)
                except TimeoutError:
                    raise RuntimeError(f"분석 가능 시간 종료 · 이번 토론 대기 한도 {remaining:.1f}초") from None
                if not self.book.owns_claim(key,claim_id):
                    return
                end=await self.market.expiry(self.source,market,snap["session_date"],decision["valid_sessions"])
                session=await self.market.session(self.source,market)
                now=time.time()
                if (not tradable(session) or session["session_date"]!=snap["session_date"]
                        or not 0<=now-snap["time"]<300):
                    raise ValueError("분석 중 거래 세션 또는 봉이 변경되었습니다.")
                if token!=self._token(market,symbol) or not self._allowed(market,symbol):
                    raise ValueError("모의 자동매매 위임 설정이 변경되었습니다.")
                if self.book.position(*key)["qty"]!=context["position"]:
                    raise ValueError("분석 도중 보유 수량이 변경되었습니다.")
                decision["session_date"]=snap["session_date"]
                if self.book.approve(key[0],snap,decision,now,end,claim_id) is None:
                    return
                try:
                    q=await self.market.quote(self.source,market,symbol)
                    self._match(market,symbol,q,session,token)
                except Exception as exc:
                    self.book.record(*key,time.time(),"unfilled",{"reason":safe_message(exc)})
        except asyncio.CancelledError:
            self.book.fail_review(key,snap["time"],"cancelled","분석 중지",claim_id)
            raise
        except Exception as exc:
            self.book.fail_review(key,snap["time"],"error",safe_message(exc),claim_id)
        finally:
            self.changed+=1
