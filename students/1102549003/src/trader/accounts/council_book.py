"""Durable, long-only council accounts. All cash and cost amounts use integer micro-units."""
import json
import math
import sqlite3
from datetime import datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo
from pathlib import Path
from .account_migration import AUTO_SCOPE, INTRADAY_SCOPE, MANUAL_SCOPE, SEEDS, UNITS, separate_accounts, units
from trader.marketdata.market import is_market_symbol
from decimal import Decimal, ROUND_HALF_UP

BUY_KINDS = {"entry", "add"}
PRIORITY = {"stop": 0, "exit": 1, "reduce": 2, "target": 3, "entry": 4, "add": 5}


def fee(amount, buying, currency):
    rate = Decimal("0.0002") if buying else Decimal("0.0017")
    quantum = Decimal("1") if currency == "KRW" else Decimal("0.01")
    return units((Decimal(amount) / UNITS * rate).quantize(quantum, rounding=ROUND_HALF_UP))


def packed(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


class CouncilBook:
    def __init__(self, path, manual_broker=None):
        # One database keeps migration and orders atomic across the independent scopes.
        account_path = manual_broker.db.execute("PRAGMA database_list").fetchone()[2] if manual_broker else None
        self.owns_connection = account_path != ""
        self.db = sqlite3.connect(account_path or path) if self.owns_connection else manual_broker.db
        if not self.owns_connection:
            self.db.isolation_level = ""
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS wallets(scope TEXT, currency TEXT, balance INTEGER NOT NULL,
              PRIMARY KEY(scope,currency));
            CREATE TABLE IF NOT EXISTS holdings(scope TEXT, market TEXT, symbol TEXT, qty INTEGER,
              cost INTEGER, realized INTEGER, mark INTEGER, PRIMARY KEY(scope,market,symbol));
            CREATE TABLE IF NOT EXISTS strategies(scope TEXT, market TEXT, symbol TEXT, version INTEGER,
              active INTEGER, expires TEXT, approved REAL, last_quote REAL, legs TEXT, decision TEXT,
              PRIMARY KEY(scope,market,symbol));
            CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, scope TEXT, market TEXT, symbol TEXT,
              stamp REAL, kind TEXT, detail TEXT);
            CREATE INDEX IF NOT EXISTS record_scope ON events(scope,id);
            CREATE TABLE IF NOT EXISTS reviews(scope TEXT, market TEXT, symbol TEXT, day TEXT, kind TEXT,
              PRIMARY KEY(scope,market,symbol,day,kind));
            CREATE TABLE IF NOT EXISTS pending_reviews(scope TEXT,market TEXT,symbol TEXT,stamp REAL,day TEXT,kind TEXT,
              PRIMARY KEY(scope,market,symbol));
            CREATE TABLE IF NOT EXISTS retry_reviews(scope TEXT,market TEXT,symbol TEXT,day TEXT,
              attempts INTEGER, last_bar REAL, PRIMARY KEY(scope,market,symbol,day));
            CREATE TABLE IF NOT EXISTS favorites(market TEXT,symbol TEXT,PRIMARY KEY(market,symbol));
            CREATE TABLE IF NOT EXISTS instruments(
              market TEXT, symbol TEXT, buy_below REAL, sell_above REAL, quantity INTEGER NOT NULL,
              buy_remaining INTEGER NOT NULL, sell_remaining INTEGER NOT NULL, configured REAL NOT NULL,
              last_quote REAL NOT NULL DEFAULT 0, buy_state TEXT, sell_state TEXT, PRIMARY KEY(market,symbol));
            CREATE TABLE IF NOT EXISTS account_price_marks(scope TEXT,market TEXT,symbol TEXT,price REAL,stamp REAL,
              PRIMARY KEY(scope,market,symbol));
            CREATE TABLE IF NOT EXISTS account_capital(scope TEXT,currency TEXT,amount INTEGER NOT NULL,
              PRIMARY KEY(scope,currency));
            CREATE TABLE IF NOT EXISTS manual_us_receipts(request_id TEXT PRIMARY KEY,signature TEXT NOT NULL,result TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS execution_depth(scope TEXT,market TEXT,symbol TEXT,stamp REAL,bid REAL,ask REAL,
              bid_size INTEGER,ask_size INTEGER,PRIMARY KEY(scope,market,symbol));
            CREATE TABLE IF NOT EXISTS intraday_executions(scope TEXT,session_id TEXT,request_id TEXT,signature TEXT,result TEXT,
              PRIMARY KEY(scope,session_id,request_id));
            CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT);
        """)
        columns={r["name"] for r in self.db.execute("PRAGMA table_info(pending_reviews)")}
        for column in ("day","kind","claim_id"):
            if column not in columns:
                self.db.execute(f"ALTER TABLE pending_reviews ADD COLUMN {column} TEXT")

        columns={r["name"] for r in self.db.execute("PRAGMA table_info(instruments)")}
        with self.db:
            for side,price in (("buy","buy_below"),("sell","sell_above")):
                state=side+"_state"
                if state in columns:
                    continue
                self.db.execute(f"ALTER TABLE instruments ADD COLUMN {state} TEXT")
                self.db.execute(f"""UPDATE instruments SET {state}=CASE
                    WHEN {price} IS NULL THEN NULL
                    WHEN {side}_remaining>0 THEN 'pending'
                    ELSE (SELECT CASE kind WHEN 'rejected' THEN 'rejected' WHEN 'fill' THEN 'filled' END
                          FROM events WHERE scope='toss:debate' AND market=instruments.market
                          AND symbol=instruments.symbol AND kind IN ('rejected','fill')
                          AND json_extract(detail,'$.version')='target' AND json_extract(detail,'$.side')=?
                          ORDER BY id DESC LIMIT 1) END""",(side.upper(),))

        if manual_broker is not None and not self.setting("shared_account_v1", False):
            self._import_account(path, account_path)
        separate_accounts(self.db)

    def _import_account(self, path, account_path):
        # The old USD Toss/debate wallet is the USD side of this portfolio. Preserve
        # its cost basis and fills. Old autonomous orders did not have user consent.
        legacy = Path(path)
        if account_path and legacy.is_file() and legacy.resolve() != Path(account_path).resolve():
            self.db.execute("ATTACH DATABASE ? AS previous_council", (str(legacy),))
            try:
                tables = {r[0] for r in self.db.execute("SELECT name FROM previous_council.sqlite_master WHERE type='table'")}
                with self.db:
                    for table, condition in (("wallets","currency='USD' AND scope='toss:debate'"),
                                             ("holdings","market='US' AND scope='toss:debate'"),
                                             ("events","market='US' AND scope='toss:debate'"),
                                             ("favorites","1")):
                        if table in tables:
                            self.db.execute(f"INSERT OR IGNORE INTO main.{table} SELECT * FROM previous_council.{table} WHERE {condition}")
                    self.db.execute("INSERT INTO settings VALUES('shared_account_v1','true')")
            finally:
                self.db.execute("DETACH DATABASE previous_council")
        else:
            self.save_setting("shared_account_v1", True)

    def instruments(self, market=None):
        rows = self.db.execute("SELECT * FROM instruments WHERE market=COALESCE(?,market) ORDER BY market,symbol", (market,))
        return [dict(r, enabled=True) for r in rows]

    def instrument(self, market, symbol):
        row = self.db.execute("SELECT * FROM instruments WHERE market=? AND symbol=?", (market,symbol)).fetchone()
        return dict(row, enabled=True) if row else None

    def invalidate(self, scope, now, market=None, symbol=None):
        condition = "scope=? AND market=COALESCE(?,market) AND symbol=COALESCE(?,symbol)"
        params = (scope,market,symbol)
        for row in self.db.execute(f"SELECT market,symbol,version FROM strategies WHERE {condition} AND active=1", params):
            self._event(scope,row["market"],row["symbol"],now,"cancelled",{"version":row["version"],"reason":"위임 설정 변경"})
        # Erase legs as a later HOLD must not revive the old protective orders.
        self.db.execute(f"UPDATE strategies SET active=0, approved=0, legs='[]' WHERE {condition}",params)
        for row in self.db.execute(f"SELECT market,symbol FROM pending_reviews WHERE {condition}",params):
            self._event(scope,*row,now,"cancelled",{"reason":"분석 도중 위임 설정 변경"})
        self.db.execute(f"DELETE FROM pending_reviews WHERE {condition}",params)
        # Invalidate the current session's old consent, without refunding the daily
        # candidate budget or the number of model attempts on a holding/selected name.
        for country,zone in (("KR","Asia/Seoul"),("US","America/New_York")):
            if market is not None and market!=country:
                continue
            day=datetime.fromtimestamp(now,ZoneInfo(zone)).date()
            # Overnight US trading uses the following exchange business date.
            args=scope,country,symbol,day.isoformat(),(day+timedelta(days=int(country=="US"))).isoformat()
            self.db.execute("""DELETE FROM reviews WHERE scope=? AND market=? AND symbol=COALESCE(?,symbol)
                            AND day BETWEEN ? AND ? AND kind IN ('review','selected')""",args)
            self.db.execute("""UPDATE retry_reviews SET last_bar=0 WHERE scope=? AND market=?
                            AND symbol=COALESCE(?,symbol) AND day BETWEEN ? AND ?""",args)

    def set_instrument(self, scope, market, symbol, enabled, buy, sell, quantity, now):
        old = self.instrument(market,symbol)
        if enabled and old and (buy,sell,quantity)==(old["buy_below"],old["sell_above"],old["quantity"]):
            return False
        if not enabled and not old:
            return False
        with self.db:
            self.invalidate(scope,now,market,symbol)
            if enabled:
                # Editing the opposite side should not re-arm a previously completed order.
                def target(side, field, price):
                    if price is None:
                        return 0,None
                    if old and price==old[field] and quantity==old["quantity"]:
                        return old[side+"_remaining"],old[side+"_state"]
                    return quantity,"pending"
                buy_left,buy_state=target("buy","buy_below",buy)
                sell_left,sell_state=target("sell","sell_above",sell)
                self.db.execute("""INSERT OR REPLACE INTO instruments(market,symbol,buy_below,sell_above,quantity,
                                buy_remaining,sell_remaining,configured,last_quote,buy_state,sell_state)
                                VALUES(?,?,?,?,?,?,?,?,0,?,?)""",
                                (market,symbol,buy,sell,quantity,buy_left,sell_left,now,buy_state,sell_state))
            else:
                self.db.execute("DELETE FROM instruments WHERE market=? AND symbol=?", (market,symbol))
            self._event(scope,market,symbol,now,"permission",dict(enabled=enabled,buy_below=buy,sell_above=sell,quantity=quantity))
        return True

    def mark(self,scope,market,symbol,bid,stamp):
        key = (scope,market,symbol)
        changed = self.db.execute("""INSERT INTO account_price_marks VALUES(?,?,?,?,?) ON CONFLICT(scope,market,symbol)
                         DO UPDATE SET price=excluded.price,stamp=excluded.stamp WHERE excluded.stamp>=stamp""",
                         (*key,bid,stamp)).rowcount
        if changed:
            self.db.execute("UPDATE holdings SET mark=? WHERE scope=? AND market=? AND symbol=?", (units(bid),*key))

    def observe_quote(self, market, symbol, quote, now):
        """Revalue owned shares at the observed bid, leaving orders and quote liquidity untouched."""
        if not self._valid_quote(quote, now):
            return
        rows = self.db.execute("""SELECT h.scope FROM holdings AS h
            LEFT JOIN account_price_marks AS p USING(scope,market,symbol)
            WHERE (h.scope IN (?,?) OR (h.scope=? AND h.market='US')) AND h.market=? AND h.symbol=?
              AND h.qty>0 AND (p.stamp IS NULL OR p.stamp<?)""",
            (AUTO_SCOPE,INTRADAY_SCOPE,MANUAL_SCOPE,market,symbol,quote['time'])).fetchall()
        if rows:
            with self.db:
                for row in rows:
                    self.mark(row['scope'],market,symbol,quote['bid'],quote['time'])

    def match_target(self, scope, rule, quote, now):
        if not self._valid_quote(quote,now) or quote["time"] < rule["configured"] or quote["time"]<=rule["last_quote"]:
            return
        key = (scope,rule["market"],rule["symbol"])
        with self.db:
            self.mark(*key,quote["bid"],quote["time"])
            self.db.execute("UPDATE instruments SET last_quote=? WHERE market=? AND symbol=?",(quote["time"],*key[1:]))
            pos = self.position(*key)
            if rule["sell_remaining"] and pos["qty"] and quote["bid"] >= rule["sell_above"]:
                side, kind, price = "sell","exit",quote["bid"]
            elif rule["buy_remaining"] and quote["ask"] <= rule["buy_below"]:
                side, kind, price = "buy","entry",quote["ask"]
            else:
                return
            leg = {"kind":kind,"remaining":rule[side+"_remaining"],"state":"pending","percent":100}
            self._fill(key,leg,price,quote,pos,"target",now)
            remaining = leg["remaining"] if leg["state"]=="pending" else 0
            self.db.execute(f"UPDATE instruments SET {side}_remaining=?, {side}_state=? WHERE market=? AND symbol=?",
                            (remaining,leg["state"],*key[1:]))

    @staticmethod
    def _valid_quote(quote, now):
        if not isinstance(quote,dict):
            return False
        try:
            return (0 <= now-quote["time"] <= 12 and 0 < quote["bid"] < quote["ask"]
                    and all(math.isfinite(quote[k]) for k in ("bid","ask","bid_size","ask_size"))
                    and units(quote["bid"])>0 and quote["bid_size"] >= 0 and quote["ask_size"] >= 0)
        except (KeyError,TypeError,ValueError):
            return False

    def recover_reviews(self):
        with self.db:
            for row in self.db.execute("SELECT scope,market,symbol,stamp FROM pending_reviews"):
                self._event(*row,"cancelled",{"reason":"서버 재시작으로 이전 분석 종료"})
                self._release_review(tuple(row)[:3])
            self.db.execute("DELETE FROM pending_reviews")

    def _release_review(self,key):
        self.db.execute("""DELETE FROM reviews WHERE scope=? AND market=? AND symbol=?
                        AND kind IN ('review','selected') AND (day,kind) IN
                        (SELECT day,kind FROM pending_reviews WHERE scope=? AND market=? AND symbol=?)""",
                        (*key,*key))

    def owns_claim(self,key,claim_id):
        return self.db.execute("""SELECT 1 FROM pending_reviews WHERE scope=? AND market=? AND symbol=?
                               AND claim_id=?""",(*key,claim_id)).fetchone() is not None

    def finish_review(self, scope, market, symbol):
        self.db.execute("DELETE FROM pending_reviews WHERE scope=? AND market=? AND symbol=?",(scope,market,symbol))

    def fail_review(self,key,stamp,kind,reason,claim_id=None):
        with self.db:
            if claim_id is not None and not self.owns_claim(key,claim_id):
                return
            self._release_review(key)
            self.finish_review(*key)
            self._event(*key,stamp,kind,{"reason":reason})

    def close(self):
        if self.owns_connection:
            self.db.close()

    def setting(self, key, default):
        row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def save_setting(self, key, value):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (key, packed(value)))

    def watch(self, market, symbol, enabled):
        with self.db:
            if enabled:
                self.db.execute("INSERT OR IGNORE INTO favorites VALUES(?,?)", (market,symbol))
            else:
                self.db.execute("DELETE FROM favorites WHERE market=? AND symbol=?", (market,symbol))

    def favorites(self, market):
        return [r[0] for r in self.db.execute("SELECT symbol FROM favorites WHERE market=? ORDER BY symbol",(market,))]

    def _event(self, scope, market, symbol, stamp, kind, detail):
        return self.db.execute("INSERT INTO events(scope,market,symbol,stamp,kind,detail) VALUES(?,?,?,?,?,?)",
                               (scope,market,symbol,stamp,kind,packed(detail))).lastrowid

    def record(self, scope, market, symbol, stamp, kind, detail):
        with self.db:
            self._event(scope,market,symbol,stamp,kind,detail)

    def events(self, scope, before=None, limit=50):
        rows = self.db.execute("SELECT * FROM events WHERE scope=? AND id<? ORDER BY id DESC LIMIT ?",
                               (scope,before or 2**63-1,limit))
        return [{**dict(r),"detail":json.loads(r["detail"])} for r in rows]

    def note_signal(self,scope,snap):
        """Keep the first observed breakout per name/session, independent of paid review slots."""
        with self.db:
            key=scope,snap["market"],snap["symbol"]
            if self.db.execute("INSERT OR IGNORE INTO reviews VALUES(?,?,?,?,?)",
                               (*key,snap["session_date"],"detected")).rowcount:
                self._event(*key,snap["time"],"signal",{"price":snap["price"],"change_pct":snap.get("change_pct"),
                                                       "rvol":snap.get("rvol")})

    def review_count(self,scope,market,day,kind):
        return self.db.execute("SELECT COUNT(*) FROM reviews WHERE scope=? AND market=? AND day=? AND kind=?",
                               (scope,market,day,kind)).fetchone()[0]

    def claim(self, scope, snap, kind, limit=3):
        args = (scope,snap["market"],snap["symbol"],snap["session_date"],kind)
        with self.db:
            if self.db.execute("SELECT 1 FROM pending_reviews WHERE scope=? AND market=? AND symbol=?",args[:3]).fetchone():
                return False
            if kind in ("signal","candidate"):
                count = self.db.execute("SELECT count(*) FROM reviews WHERE scope=? AND market=? AND day=? AND kind=?",
                                        (scope,args[1],args[3],kind)).fetchone()[0]
                if count >= limit:
                    return False
            else:
                row=self.db.execute("SELECT attempts,last_bar FROM retry_reviews WHERE scope=? AND market=? AND symbol=? AND day=?",args[:4]).fetchone()
                if row and (row[0]>=3 or row[1]>=snap["time"]):
                    return False
            inserted = self.db.execute("INSERT OR IGNORE INTO reviews VALUES(?,?,?,?,?)",args).rowcount
            if inserted:
                if kind in ("review","selected"):
                    self.db.execute("INSERT OR REPLACE INTO retry_reviews VALUES(?,?,?,?,?,?)",
                                    (*args[:4],row[0]+1 if row else 1,snap["time"]))
                claim_id=uuid4().hex
                self.db.execute("""INSERT INTO pending_reviews(scope,market,symbol,stamp,day,kind,claim_id)
                                VALUES(?,?,?,?,?,?,?)""",(*args[:3],snap["time"],*args[3:],claim_id))
                self._event(*args[:3],snap["time"],kind,{"price":snap["price"],"change_pct":snap.get("change_pct"),"rvol":snap.get("rvol")})
                return claim_id
            return False

    def initial(self,scope,currency):
        row = self.db.execute("SELECT amount FROM account_capital WHERE scope=? AND currency=?", (scope,currency)).fetchone()
        if row is None:
            raise ValueError("등록된 모의 계좌와 통화를 확인하세요.")
        return row[0]/UNITS

    def cash(self,scope,currency):
        if scope==MANUAL_SCOPE and currency=="KRW":
            return self.db.execute("SELECT cash FROM manual_cash WHERE source='toss'").fetchone()[0]
        row = self.db.execute("SELECT balance FROM wallets WHERE scope=? AND currency=?", (scope,currency)).fetchone()
        if row is None:
            raise ValueError("등록된 모의 계좌와 통화를 확인하세요.")
        return row[0]/UNITS

    def position(self, scope, market, symbol):
        row=self.db.execute("SELECT qty,cost,realized,mark FROM holdings WHERE scope=? AND market=? AND symbol=?",
                            (scope,market,symbol)).fetchone()
        if not row:
            return dict(qty=0,cost=0,realized=0,mark=0)
        return dict(qty=row[0],cost=row[1]/UNITS,realized=row[2]/UNITS,mark=row[3]/UNITS)

    def strategy(self, scope, market, symbol):
        row = self.db.execute("SELECT * FROM strategies WHERE scope=? AND market=? AND symbol=?",(scope,market,symbol)).fetchone()
        if row:
            return {**dict(row), "legs":json.loads(row["legs"]), "decision":json.loads(row["decision"])}

    def active(self, scope, market):
        rows=self.db.execute("""SELECT symbol FROM strategies WHERE scope=? AND market=? AND active=1 UNION
                              SELECT symbol FROM holdings WHERE scope=? AND market=? AND qty>0""",(scope,market,scope,market))
        return [r[0] for r in rows]

    def account(self, scope, market):
        currency="USD" if market=="US" else "KRW"
        if scope==MANUAL_SCOPE and market=="KR":
            raise ValueError("수동 국내 계좌는 국내 모의주문 장부에서 조회하세요.")
        cash=self.cash(scope,currency)
        holdings=[]
        rows = self.db.execute("""SELECT h.*, p.price AS observed_bid, p.stamp AS mark_time FROM holdings AS h
            LEFT JOIN account_price_marks AS p USING(scope,market,symbol) WHERE h.scope=? AND h.market=?""",(scope,market))
        for row in rows:
            mark = units(row["observed_bid"]) if row["observed_bid"] is not None else row["mark"]
            holdings.append(dict(symbol=row["symbol"],qty=row["qty"],available_qty=row["qty"],mark=mark/UNITS,
                                 mark_time=row['mark_time'],cost=row["cost"]/UNITS,realized=row["realized"]/UNITS,
                                 unrealized=(row["qty"]*mark-row["cost"])/UNITS))
        fees=self.db.execute("""SELECT COALESCE(sum(round(json_extract(detail,'$.fee')*1000000)),0)
                              FROM events WHERE scope=? AND market=? AND kind IN ('fill','partial')
                              AND json_extract(detail,'$.legacy_settlement') IS NULL""",(scope,market)).fetchone()[0]/UNITS
        return dict(currency=currency,cash=cash,available_cash=cash,fees=fees,equity=cash+sum(p["qty"]*p["mark"] for p in holdings),
                    realized=sum(p["realized"] for p in holdings),unrealized=sum(p["unrealized"] for p in holdings),
                    holdings=[p for p in holdings if p["qty"]],initial=self.initial(scope,currency))

    def approve(self, scope, snap, decision, now, expires, claim_id=None):
        key=(scope,snap["market"],snap["symbol"])
        if claim_id is not None and not self.owns_claim(key,claim_id):
            return None
        old=self.strategy(*key)
        version=(old["version"] if old else 0)+1
        legs=[{**l,"state":"pending"} for l in decision["legs"]]
        if old:
            if decision["action"]=="HOLD" and not legs:
                legs=[l for l in old["legs"] if old["active"] or l["kind"] in ("stop","target")]
            elif old["active"]:
                for new in legs:
                    for previous in old["legs"]:
                        # A revised plan cannot repeat an already executed price level.
                        if new["trigger"]!="now" and all(new[k]==previous[k] for k in ("kind","trigger","price")):
                            new.update({k:previous[k] for k in ("state","remaining") if k in previous})
                            break
        with self.db:
            self.finish_review(*key)
            if old and old["active"] and legs!=old["legs"]:
                self._event(*key,now,"replaced",{"version":old["version"],"new_version":version})
            self.db.execute("INSERT OR REPLACE INTO strategies VALUES(?,?,?,?,?,?,?,?,?,?)",
                            (*key,version,int(bool(legs)),expires,now,old["last_quote"] if old else 0,packed(legs),packed(decision)))
            self._event(*key,now,"decision",{**decision,"version":version,"expires":expires})
        return version

    def match(self,scope,market,symbol,quote,now,day):
        key=(scope,market,symbol)
        plan=self.strategy(*key)
        if not plan:
            if self._valid_quote(quote,now):
                with self.db:
                    self.mark(*key,quote["bid"],quote["time"])
            return
        with self.db:
            if plan["active"] and day>plan["expires"]:
                self.db.execute("UPDATE strategies SET active=0 WHERE scope=? AND market=? AND symbol=?",key)
                self._event(*key,now,"expired",{"version":plan["version"]})
                plan["active"]=False
            if not self._valid_quote(quote,now) or quote["time"]<=plan["last_quote"]:
                return
            self.mark(*key,quote["bid"],quote["time"])
            if not plan["active"] or quote["time"]<plan["approved"]:
                return
            legs=plan["legs"]
            if not self.position(*key)["qty"] and any(l["kind"]=="stop" and quote["bid"]<=l["price"] for l in legs):
                for l in legs:
                    if l["state"]=="pending":
                        l["state"]="cancelled"
                self._event(*key,now,"cancelled",{"version":plan["version"],"reason":"최초 체결 전 청산 조건 도달"})
            for l in sorted(legs,key=lambda item:PRIORITY[item["kind"]]):
                if l["state"]!="pending":
                    continue
                buying=l["kind"] in BUY_KINDS
                price=quote["ask" if buying else "bid"]
                if l["trigger"]=="gte" and price<l["price"] or l["trigger"]=="lte" and price>l["price"]:
                    if not (l["kind"]=="stop" and "remaining" in l):
                        continue
                pos=self.position(*key)
                if not buying and not pos["qty"]:
                    continue
                self._fill(key,l,price,quote,pos,plan["version"],now)
                if not buying and self.position(*key)["qty"]==0:
                    for pending in legs:
                        if pending["state"]=="pending":
                            pending["state"]="cancelled"
                break  # one quote snapshot supplies liquidity to one order
            self.db.execute("UPDATE strategies SET legs=?,active=?,last_quote=? WHERE scope=? AND market=? AND symbol=?",
                            (packed(legs),int(any(l["state"]=="pending" for l in legs)),quote["time"],*key))

    def manual_us_receipt(self,symbol,side,quantity,request_id):
        if not isinstance(request_id,str) or not request_id.strip() or len(request_id)>128:
            raise ValueError("수동 주문의 요청 번호를 확인하세요.")
        if not is_market_symbol("US",symbol) or side not in ("BUY","SELL") or type(quantity) is not int or not 0<quantity<=1_000_000_000:
            raise ValueError("미국 종목, 주문 방향, 수량을 확인하세요.")
        row=self.db.execute("SELECT signature,result FROM manual_us_receipts WHERE request_id=?", (request_id,)).fetchone()
        if row is None:
            return None
        if row["signature"] != packed([symbol,side,quantity]):
            raise ValueError("이미 다른 수동 주문에 사용한 요청 번호입니다.")
        return json.loads(row["result"])

    def execute_manual_us(self,symbol,side,quantity,quote,now,request_id):
        """Execute an IOC market order and persist its replay receipt in the same transaction."""
        key=(MANUAL_SCOPE,"US",symbol)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            previous=self.manual_us_receipt(symbol,side,quantity,request_id)
            if previous is not None:
                return previous
            if not self._valid_quote(quote,now):
                raise ValueError("체결에 필요한 최신 호가가 없습니다.")
            buying=side=="BUY"
            price=quote["ask" if buying else "bid"]
            pos=self.position(*key)
            amount=quantity*units(price)
            if buying and amount+fee(amount,True,"USD")>units(self.cash(MANUAL_SCOPE,"USD")):
                raise ValueError("수동 계좌의 달러 주문 가능 금액이 부족합니다.")
            if not buying and quantity>pos["qty"]:
                raise ValueError("수동 계좌의 매도 가능 수량이 부족합니다.")
            self.mark(*key,quote["bid"],quote["time"])
            leg={"kind":"entry" if buying else "reduce","remaining":quantity,"percent":100,"state":"pending"}
            result=self._fill(key,leg,price,quote,pos,"manual",now,request_id=request_id)
            if result is None:
                raise ValueError("해당 호가에 남은 체결 가능 수량이 없습니다.")
            if result["quantity"]<quantity:
                self._event(*key,now,"cancelled",dict(version="manual",side=side,request_id=request_id,
                                                      quantity=quantity-result["quantity"],reason="시장가 미체결 잔량 취소"))
            self.db.execute("INSERT INTO manual_us_receipts VALUES(?,?,?)",
                            (request_id,packed([symbol,side,quantity]),packed(result)))
            return result

    def execute_intraday(self,scope,market,symbol,side,quantity,quote,now,session_id,order_id):
        """Part of the caller's session-lot transaction. Never submits a network order."""
        if scope != INTRADAY_SCOPE:
            raise ValueError("단기투자 주문은 단기투자 계좌에서만 실행할 수 있습니다.")
        key = (scope,market,symbol)
        if side not in ("BUY","SELL") or type(quantity) is not int or not 0 < quantity <= 1_000_000_000:
            raise ValueError("단기투자 주문 수량 또는 방향을 확인하세요.")
        identity = (scope,session_id,order_id)
        signature = packed([market,symbol,side,quantity])
        previous = self.db.execute("SELECT signature,result FROM intraday_executions WHERE scope=? AND session_id=? AND request_id=?",identity).fetchone()
        if previous:
            if previous["signature"] != signature:
                raise ValueError("이미 처리한 단기투자 주문 번호입니다.")
            return json.loads(previous["result"])
        result = {"quantity":0,"price":None,"fee":0,"order_id":None}
        if self._valid_quote(quote,now):
            leg={"kind":"entry" if side=="BUY" else "reduce","remaining":quantity,"percent":100,"state":"pending"}
            price=quote["ask" if side=="BUY" else "bid"]
            self.mark(*key,quote["bid"],quote["time"])
            fill = self._fill(key,leg,price,quote,self.position(*key),"intraday",now,
                              session_id=session_id,request_id=order_id)
            if fill:
                result = fill
        self.db.execute("INSERT INTO intraday_executions VALUES(?,?,?,?,?)",(*identity,signature,packed(result)))
        return result

    def _fill(self,key,leg,price,quote,pos,version,now,*,session_id=None,request_id=None):
        scope,market,symbol=key
        currency="USD" if market=="US" else "KRW"
        buying=leg["kind"] in BUY_KINDS
        # Deplete the visible quote once per instrument in this paper account.
        prior=self.db.execute("SELECT * FROM execution_depth WHERE scope=? AND market=? AND symbol=?",key).fetchone()
        if prior and prior["stamp"] >= quote["time"]:
            if prior["stamp"] != quote["time"] or (prior["bid"],prior["ask"]) != (quote["bid"],quote["ask"]):
                return
            quote={**quote,**{k:min(quote[k],prior[k]) for k in ("bid_size","ask_size")}}
        depth=int(quote["ask_size" if buying else "bid_size"])
        bid=quote["bid"]
        px=units(price)
        qty=pos["qty"]
        cash=units(self.cash(scope,currency))
        cost,realized=units(pos["cost"]),units(pos["realized"])
        if buying:
            account=self.account(scope,market)
            budget=units(account.get("risk_equity",account["equity"]))//10
            available=cash if version in ("manual","intraday","target") else min(cash,max(0,budget-qty*px))
            desired=min(leg.get("remaining",budget*leg["percent"]//100//px),available//px)
            def buy_cost(q):
                gross=q*px
                commission=fee(gross,True,currency)
                return gross+commission
            if buy_cost(desired)>available:
                low, high=0,desired
                while low<high:
                    middle=(low+high+1)//2
                    if buy_cost(middle)<=available:
                        low=middle
                    else:
                        high=middle-1
                desired=low
        else:
            desired=min(qty,leg.get("remaining",max(1,qty*leg["percent"]//100)))
        detail=dict(version=version,kind=leg["kind"],side="BUY" if buying else "SELL",price=price,currency=currency)
        if request_id is not None:
            detail["request_id"]=request_id
        if session_id is not None:
            detail["session_id"]=session_id
        if version=="target" and desired < leg["remaining"]:
            self._event(*key,now,"rejected",{**detail,"requested":leg["remaining"],"reason":"설정 수량에 필요한 주문 가능 잔액 또는 매도 가능 수량 부족"})
            leg["state"]="rejected"
            return
        if desired<=0:
            leg["state"]="rejected"
            self._event(*key,now,"rejected",{**detail,"reason":"모의 계좌의 잔액 또는 종목 한도 부족"})
            return
        if depth<=0:
            return
        if "remaining" not in leg:
            self._event(*key,now,"order",{**detail,"quantity":desired})
        filled=min(desired,depth)
        quote=dict(quote)
        quote["ask_size" if buying else "bid_size"]-=filled
        self.db.execute("INSERT OR REPLACE INTO execution_depth VALUES(?,?,?,?,?,?,?,?)",
                        (*key,quote["time"],quote["bid"],quote["ask"],quote["bid_size"],quote["ask_size"]))
        amount=filled*px
        commission=fee(amount,buying,currency)
        if buying:
            cash-=amount+commission
            cost+=amount+commission
            qty+=filled
        else:
            basis=cost*filled//qty
            cost-=basis
            cash+=amount-commission
            realized+=amount-commission-basis
            qty-=filled
        leg["state"]="filled" if filled==desired else "pending"
        leg["remaining"]=desired-filled
        self.db.execute("INSERT OR REPLACE INTO wallets VALUES(?,?,?)",(scope,currency,cash))
        self.db.execute("INSERT OR REPLACE INTO holdings VALUES(?,?,?,?,?,?,?)",(*key,qty,cost,realized,units(bid)))
        event_id=self._event(*key,now,"fill" if filled==desired else "partial",
                    {**detail,"quantity":filled,"requested":desired,"fee":commission/UNITS,"cash":cash/UNITS})
        return dict(quantity=filled,price=price,fee=commission/UNITS,order_id=event_id)
