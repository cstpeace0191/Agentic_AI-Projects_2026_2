"""Local paper order book. One KRW cash balance per data source, shared by all symbols.

Limits are good until canceled. Markets take visible top-of-book depth and cancel any
remainder. Fill fees round up once per order's cumulative traded value (integer KRW).
Quotes must carry a recent provider timestamp.
"""
import json
import math
import sqlite3
import time
from contextlib import contextmanager

from trader.marketdata.market import is_kr_symbol

CAPITAL = 10_000_000
MAX_BOOK_AGE = 12
ACTIVE = "status IN ('OPEN','PARTIAL')"


def _fee(gross, side):
    return (gross * (2 if side == "BUY" else 17) + 9999) // 10000


def _source(source):
    if source != "toss":
        raise ValueError("모의계좌의 시세 종류를 확인하세요.")


def _whole(value, limit=1_000_000_000):
    return type(value) is int and 0 < value <= limit


def _clock(now):
    value = time.time() if now is None else now
    if type(value) not in (float, int) or not math.isfinite(value) or value <= 0:
        raise ValueError("모의주문의 기준 시각이 올바르지 않습니다.")
    return value


def _book(quote, now):
    if not isinstance(quote, dict):
        return None
    stamp = quote.get("book_time", quote.get("time"))
    if type(stamp) not in (int, float) or not math.isfinite(stamp) or not 0 <= now-stamp <= MAX_BOOK_AGE:
        return None
    book = {"time": stamp}
    for field in ("bid", "ask", "bid_size", "ask_size"):
        value = quote.get(field)
        if type(value) not in (float, int) or not math.isfinite(value) or value != int(value) or not 0 <= value < 2**63:
            return None
        book[field] = int(value)
    return book if 0 < book["bid"] <= book["ask"] else None


class ManualBroker:
    def __init__(self, path):
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS manual_cash (
                source TEXT PRIMARY KEY, cash INTEGER NOT NULL CHECK (cash>=0));
            CREATE TABLE IF NOT EXISTS manual_positions (
                source TEXT, symbol TEXT, name TEXT NOT NULL,
                qty INTEGER NOT NULL CHECK (qty>=0), avg_price REAL NOT NULL,
                PRIMARY KEY (source,symbol));
            CREATE TABLE IF NOT EXISTS manual_orders (
                id INTEGER PRIMARY KEY, source TEXT NOT NULL, symbol TEXT NOT NULL, name TEXT NOT NULL,
                side TEXT NOT NULL, order_type TEXT NOT NULL, quantity INTEGER NOT NULL, limit_price INTEGER,
                status TEXT NOT NULL, filled_qty INTEGER NOT NULL DEFAULT 0, filled_value INTEGER NOT NULL DEFAULT 0,
                fee INTEGER NOT NULL DEFAULT 0, created_at REAL NOT NULL, priority_at REAL NOT NULL,
                priority_seq INTEGER NOT NULL DEFAULT 0);
            CREATE INDEX IF NOT EXISTS manual_working ON manual_orders(source,symbol,side,status);
            CREATE TABLE IF NOT EXISTS manual_requests (
                seq INTEGER PRIMARY KEY, source TEXT NOT NULL, request_id TEXT NOT NULL,
                signature TEXT NOT NULL, order_id INTEGER NOT NULL, UNIQUE(source,request_id));
            CREATE TABLE IF NOT EXISTS manual_fills (
                id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL, source TEXT NOT NULL,
                symbol TEXT NOT NULL, name TEXT NOT NULL, side TEXT NOT NULL,
                quantity INTEGER NOT NULL, price INTEGER NOT NULL, fee INTEGER NOT NULL, time REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS manual_depth (
                source TEXT, symbol TEXT, time REAL NOT NULL, bid INTEGER NOT NULL, ask INTEGER NOT NULL,
                bid_size INTEGER NOT NULL, ask_size INTEGER NOT NULL, PRIMARY KEY(source,symbol));
        """)

    def close(self):
        self.db.close()

    @contextmanager
    def _transaction(self, *, read_only=False):
        self.db.execute("BEGIN" if read_only else "BEGIN IMMEDIATE")
        try:
            yield
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def _order(self, source, order_id):
        row = self.db.execute("SELECT * FROM manual_orders WHERE source=? AND id=?", (source, order_id)).fetchone()
        if row is None:
            raise ValueError("모의계좌에서 해당 주문을 찾을 수 없습니다.")
        return row

    @staticmethod
    def _describe(row):
        order = dict(row)
        order["remaining"] = row["quantity"] - row["filled_qty"]
        order["avg_price"] = row["filled_value"] / row["filled_qty"] if row["filled_qty"] else None
        return order

    def _duplicate(self, source, request_id, signature):
        if not isinstance(request_id,str) or not 1 <= len(request_id.strip()) <= 128:
            raise ValueError("모의주문 요청 번호가 필요합니다.")
        previous = self.db.execute("SELECT signature,order_id FROM manual_requests WHERE source=? AND request_id=?",
                                   (source,request_id)).fetchone()
        if previous is None:
            return None
        if previous["signature"] != signature:
            raise ValueError("모의주문 요청 번호가 다른 주문에 사용됐습니다.")
        return self._describe(self._order(source,previous["order_id"]))

    def _priority(self, source, request_id, signature, order_id, now):
        seq = self.db.execute("INSERT INTO manual_requests(source,request_id,signature,order_id) VALUES (?,?,?,?)",
                              (source,request_id,signature,order_id)).lastrowid
        self.db.execute("UPDATE manual_orders SET priority_at=?,priority_seq=? WHERE id=?", (now,seq,order_id))

    def _cash(self, source):
        row = self.db.execute("SELECT cash FROM manual_cash WHERE source=?", (source,)).fetchone()
        return row["cash"] if row else CAPITAL

    def _reserved_cash(self, source, exclude=0):
        rows = self.db.execute(f"""SELECT limit_price,quantity,filled_qty,filled_value,fee FROM manual_orders
                              WHERE {ACTIVE} AND side='BUY' AND source=? AND id!=?""", (source,exclude))
        total = 0
        for row in rows:
            gross = (row["quantity"] - row["filled_qty"]) * row["limit_price"]
            total += gross + _fee(row["filled_value"] + gross, "BUY") - row["fee"]
        return total

    def _reserved_qty(self, source, symbol, exclude=0):
        return self.db.execute(f"""SELECT COALESCE(SUM(quantity-filled_qty),0) FROM manual_orders
            WHERE {ACTIVE} AND side='SELL' AND source=? AND symbol=? AND id!=?""", (source,symbol,exclude)).fetchone()[0]

    def _position(self, source, symbol):
        row = self.db.execute("SELECT qty,avg_price FROM manual_positions WHERE source=? AND symbol=?",
                              (source,symbol)).fetchone()
        return tuple(row) if row else (0, 0)

    def _can_reserve(self, source, symbol, side, remaining, price, previous=None):
        exclude = previous["id"] if previous else 0
        if side == "BUY":
            gross = remaining * price
            previous_value = previous["filled_value"] if previous else 0
            paid = previous["fee"] if previous else 0
            required = gross + _fee(previous_value + gross, side) - paid
            if required > self._cash(source) - self._reserved_cash(source, exclude):
                raise ValueError("모의계좌의 주문 가능 금액이 부족합니다.")
        else:
            qty, _ = self._position(source,symbol)
            if remaining > qty - self._reserved_qty(source,symbol,exclude):
                raise ValueError("모의계좌의 매도 가능 수량이 부족합니다.")

    def _remaining_depth(self, source, symbol, quote, now):
        book = _book(quote, now)
        if not book:
            return None
        previous = self.db.execute("SELECT * FROM manual_depth WHERE source=? AND symbol=?", (source,symbol)).fetchone()
        if previous and previous["time"] >= book["time"]:
            if previous["time"] > book["time"] or (book["bid"], book["ask"]) != (previous["bid"], previous["ask"]):
                return None
            for side in ("bid_size","ask_size"):
                book[side] = min(book[side],previous[side])
        return book

    def _fill(self, row, quantity, price, stamp):
        gross = quantity * price
        total_value = row["filled_value"] + gross
        cumulative_fee = _fee(total_value,row["side"])
        fee = cumulative_fee - row["fee"]
        total_qty = row["filled_qty"] + quantity
        status = "FILLED" if total_qty == row["quantity"] else "PARTIAL"
        self.db.execute("UPDATE manual_orders SET filled_qty=?,filled_value=?,fee=?,status=? WHERE id=?",
                        (total_qty,total_value,cumulative_fee,status,row["id"]))
        qty, avg = self._position(row["source"],row["symbol"])
        if row["side"] == "BUY":
            change = -gross - fee
            avg = (qty * avg + gross) / (qty + quantity)
            qty += quantity
        else:
            change = gross - fee
            qty -= quantity
        self.db.execute("UPDATE manual_cash SET cash=cash+? WHERE source=?", (change,row["source"]))
        self.db.execute("""INSERT INTO manual_positions VALUES(?,?,?,?,?)
            ON CONFLICT(source,symbol) DO UPDATE SET name=excluded.name, qty=excluded.qty, avg_price=excluded.avg_price""",
                        (row["source"],row["symbol"],row["name"],qty,avg if qty else 0))
        self.db.execute("""INSERT INTO manual_fills(order_id,source,symbol,name,side,quantity,price,fee,time)
                        VALUES(?,?,?,?,?,?,?,?,?)""",
                        (row["id"],row["source"],row["symbol"],row["name"],row["side"],quantity,price,fee,stamp))

    def _match(self, source, symbol, book, immediate_id=0):
        if book is None:
            return
        for side, level, priority in (("BUY","ask","DESC"),("SELL","bid","ASC")):
            price = book[level]
            size = level + "_size"
            if book[size] == 0:
                continue
            crosses = ">=" if side=="BUY" else "<="
            rows = self.db.execute(f"""SELECT * FROM manual_orders WHERE source=? AND symbol=? AND side=? AND {ACTIVE}
                AND (priority_at<=? OR id=?) AND (order_type='MARKET' OR limit_price {crosses} ?)
                ORDER BY (order_type='MARKET') DESC,limit_price {priority},priority_seq""",
                (source,symbol,side,book["time"],immediate_id,price)).fetchall()
            for row in rows:
                quantity = min(row["quantity"]-row["filled_qty"],book[size])
                self._fill(row,quantity,price,max(row["priority_at"],book["time"]))
                book[size] -= quantity
                if not book[size]:
                    break
        # Even a non-crossing snapshot supersedes older quotes for working orders.
        self.db.execute("INSERT OR REPLACE INTO manual_depth VALUES(?,?,?,?,?,?,?)",
                        (source,symbol,book["time"],book["bid"],book["ask"],book["bid_size"],book["ask_size"]))

    def place(self, source, symbol, name, side, order_type, quantity, limit_price, request_id, *, quote=None, now=None):
        _source(source)
        now = _clock(now)
        if not is_kr_symbol(symbol) or not isinstance(name,str) or not name.strip():
            raise ValueError("모의주문 종목을 확인하세요.")
        if side not in ("BUY","SELL") or order_type not in ("MARKET","LIMIT") or not _whole(quantity):
            raise ValueError("모의주문 방향·방식·수량을 확인하세요.")
        if (order_type=="LIMIT" and not _whole(limit_price)) or (order_type=="MARKET" and limit_price is not None):
            raise ValueError("모의 지정가는 양의 정수 원으로 입력하세요. 시장가 주문은 가격을 비워 두세요.")
        signature = json.dumps(["place", symbol, side, order_type, quantity, limit_price])
        with self._transaction():
            duplicate = self._duplicate(source,request_id,signature)
            if duplicate:
                return duplicate
            book = self._remaining_depth(source,symbol,quote,now)
            self._match(source,symbol,book)
            price = limit_price
            if order_type == "MARKET":
                level = "ask" if side=="BUY" else "bid"
                if not book or not book[level+"_size"]:
                    raise ValueError("모의 시장가 주문에 필요한 최신 호가 또는 체결 가능한 잔량이 없습니다.")
                price = book[level]
            self._can_reserve(source,symbol,side,quantity,price)
            self.db.execute("INSERT OR IGNORE INTO manual_cash VALUES(?,?)", (source,CAPITAL))
            order_id = self.db.execute("""INSERT INTO manual_orders
                (source,symbol,name,side,order_type,quantity,limit_price,status,created_at,priority_at)
                VALUES(?,?,?,?,?,?,?,'OPEN',?,?)""",(source,symbol,name,side,order_type,quantity,limit_price,now,now)).lastrowid
            self._priority(source,request_id,signature,order_id,now)
            self._match(source,symbol,book,order_id)
            if order_type == "MARKET":
                self.db.execute(f"UPDATE manual_orders SET status='CANCELED' WHERE id=? AND {ACTIVE}", (order_id,))
            return self._describe(self._order(source,order_id))

    def match(self, source, symbol, quote, *, now=None):
        _source(source)
        now = _clock(now)
        if not self.db.execute(f"SELECT 1 FROM manual_orders WHERE source=? AND symbol=? AND {ACTIVE} LIMIT 1",
                               (source,symbol)).fetchone():
            return
        with self._transaction():
            self._match(source,symbol,self._remaining_depth(source,symbol,quote,now))

    def cancel(self, source, order_id):
        _source(source)
        with self._transaction():
            row = self._order(source,order_id)
            if row["status"] == "FILLED":
                raise ValueError("모의주문이 전량 체결되어 취소할 수 없습니다.")
            self.db.execute("UPDATE manual_orders SET status='CANCELED' WHERE id=?", (order_id,))
            return self._describe(self._order(source,order_id))

    def amend(self, source, order_id, quantity, limit_price, request_id, *, quote=None, now=None):
        """Replace total order quantity and limit. Previous fills survive; price/time priority restarts."""
        _source(source)
        now = _clock(now)
        if not _whole(quantity) or not _whole(limit_price):
            raise ValueError("모의주문의 정정 수량·지정가를 확인하세요.")
        signature = json.dumps(["amend",order_id,quantity,limit_price])
        with self._transaction():
            duplicate = self._duplicate(source,request_id,signature)
            if duplicate:
                return duplicate
            row = self._order(source,order_id)
            if row["order_type"] != "LIMIT" or row["status"] not in ("OPEN","PARTIAL"):
                raise ValueError("모의 미체결 지정가 주문만 정정할 수 있습니다.")
            remaining = quantity - row["filled_qty"]
            if remaining <= 0:
                raise ValueError("모의주문의 정정 총수량은 이미 체결한 수량보다 커야 합니다.")
            self._can_reserve(source,row["symbol"],row["side"],remaining,limit_price,row)
            self.db.execute("UPDATE manual_orders SET quantity=?,limit_price=? WHERE id=?", (quantity,limit_price,order_id))
            self._priority(source,request_id,signature,order_id,now)
            self._match(source,row["symbol"],self._remaining_depth(source,row["symbol"],quote,now),order_id)
            return self._describe(self._order(source,order_id))

    def pending_symbols(self, source):
        _source(source)
        return [r[0] for r in self.db.execute(f"SELECT DISTINCT symbol FROM manual_orders WHERE source=? AND {ACTIVE} ORDER BY symbol",
                                              (source,))]

    def order_symbol(self, source, order_id):
        _source(source)
        return self._order(source,order_id)["symbol"]

    def snapshot(self, source):
        _source(source)
        with self._transaction(read_only=True):
            cash = self._cash(source)
            reserved = self._reserved_cash(source)
            holdings = [dict(r) for r in self.db.execute("SELECT symbol,name,qty,avg_price FROM manual_positions WHERE source=? AND qty>0 ORDER BY symbol", (source,))]
            for holding in holdings:
                holding["available_qty"] = holding["qty"] - self._reserved_qty(source,holding["symbol"])
            orders = self.db.execute(f"""SELECT * FROM manual_orders WHERE source=? AND ({ACTIVE} OR id IN
                (SELECT id FROM manual_orders WHERE source=? ORDER BY id DESC LIMIT 100)) ORDER BY id DESC""", (source,source))
            fills = self.db.execute("SELECT * FROM manual_fills WHERE source=? ORDER BY id DESC LIMIT 100", (source,))
            return dict(source=source,cash=cash,reserved_cash=reserved,available_cash=cash-reserved,
                        holdings=holdings,orders=[self._describe(r) for r in orders],fills=[dict(r) for r in fills])
