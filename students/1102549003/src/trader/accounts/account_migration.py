"""Separate the original currency endowments while retaining actual cash and owned lots."""
import json
from decimal import Decimal, ROUND_HALF_UP

from .manual import CAPITAL, _fee as manual_fee

AUTO_SCOPE = "toss:debate"
INTRADAY_SCOPE = "toss:intraday"
MANUAL_SCOPE = "toss:manual"
SCOPES = (MANUAL_SCOPE, AUTO_SCOPE, INTRADAY_SCOPE)
SEEDS = {"KRW": CAPITAL, "USD": 10_000}
UNITS = 1_000_000
MIGRATION = "separate_accounts_v1"


def units(value):
    return int((Decimal(str(value)) * UNITS).to_integral_value(rounding=ROUND_HALF_UP))


def _exists(db, table):
    return bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone())


def _session_funds(db, market):
    if not _exists(db, "intraday_sessions"):
        return 0, {}
    cash, quantities = 0, {}
    for row in db.execute("SELECT * FROM intraday_sessions WHERE market=? AND status NOT IN ('completed','cancelled')", (market,)):
        if row["status"] in ("scheduled", "running"):
            cash += max(0, row["balance_units"])
        quantities[row["symbol"]] = quantities.get(row["symbol"],0) + row["quantity"]
    return cash, quantities


def _day_event(kind, detail):
    return kind.startswith("intraday_") or bool(detail.get("session_id")) or detail.get("version") == "intraday"


def _apply(lot, detail):
    """Replay one historical fill in its actual micro-currency units, including its recorded fee."""
    qty, cost, realized = lot
    n = detail["quantity"]
    px = units(detail["price"])
    fee = units(detail["fee"])
    if type(n) is not int or n <= 0 or px <= 0 or fee < 0:
        raise ValueError("이전 체결 수량·금액을 확인하세요.")
    if detail["side"] == "BUY":
        delta = -(n*px+fee)
        return (qty+n,cost-delta,realized), delta
    if detail["side"] != "SELL" or qty < n:
        raise ValueError("이전 체결의 매도 원가를 확인할 수 없습니다.")
    basis = cost*n//qty
    delta = n*px-fee
    return (qty-n,cost-basis,realized+delta-basis), delta


def _split_lots(db, market, active_quantities):
    """Reconstruct session inventory. Keep an inherited auto basis when its older journal is incomplete."""
    timed, normal, event_ids = {}, {}, []
    flows = {}
    incomplete = set()
    for row in db.execute("SELECT id,symbol,kind,detail FROM events WHERE scope=? AND market=? ORDER BY id", (AUTO_SCOPE,market)):
        detail = json.loads(row["detail"])
        is_day = _day_event(row["kind"], detail)
        if is_day:
            event_ids.append(row["id"])
        if row["kind"] not in ("fill","partial"):
            continue
        sym = row["symbol"]
        if is_day:
            try:
                timed[sym], net = _apply(timed.get(sym,(0,0,0)),detail)
            except (ValueError,TypeError,KeyError,ArithmeticError) as exc:
                raise RuntimeError("단기투자 이관에 필요한 체결 수량·원가 기록을 확인하세요.") from exc
            flows[sym] = flows.get(sym,0) + net
        elif sym not in incomplete:
            try:
                normal[sym], _ = _apply(normal.get(sym,(0,0,0)),detail)
            except (ValueError,TypeError,KeyError,ArithmeticError):
                incomplete.add(sym)
    for sym, qty in active_quantities.items():
        if timed.get(sym,(0,0,0))[0] != qty:
            raise RuntimeError("진행 중인 단기투자 세션과 체결 기록의 잔여 수량이 달라 장부를 이관할 수 없습니다.")
    for sym,(day_qty,day_cost,day_realized) in timed.items():
        old = db.execute("SELECT qty,cost,realized,mark FROM holdings WHERE scope=? AND market=? AND symbol=?",
                         (AUTO_SCOPE,market,sym)).fetchone()
        if not old or day_qty > old["qty"]:
            raise RuntimeError("분리할 단기투자 보유량이 기존 보유 장부와 일치하지 않습니다.")
        auto_qty = old["qty"]-day_qty
        rebuilt = normal.get(sym,(0,0,0))
        if not auto_qty:
            auto_cost = 0
        elif sym not in incomplete and rebuilt[0] == auto_qty:
            auto_cost = rebuilt[1]
        elif not day_qty:
            # Flat session has no remaining cost. Keep the recorded pooled basis of inherited shares.
            auto_cost = old["cost"]
        else:
            raise RuntimeError("이전 원가 근거가 없는 기존 주식과 미청산 단기투자 주식이 겹칩니다. 이전 버전에서 단기투자 청산 후 다시 시작하세요.")
        auto_realized = old["realized"] - old["cost"] + auto_cost - flows[sym]
        db.execute("UPDATE holdings SET qty=?,cost=?,realized=? WHERE scope=? AND market=? AND symbol=?",
                   (auto_qty,auto_cost,auto_realized,AUTO_SCOPE,market,sym))
        db.execute("INSERT INTO holdings VALUES(?,?,?,?,?,?,?)",
                   (INTRADAY_SCOPE,market,sym,day_qty,day_cost,day_realized,old["mark"]))
    db.executemany("UPDATE events SET scope=? WHERE id=?", ((INTRADAY_SCOPE,i) for i in event_ids))
    return sum(flows.values())


def _split_seed(currency, owner, transferable, day_minimum):
    """Start from equal thirds. Keep legacy encumbrances funded in their original account."""
    total = units(SEEDS[currency])
    quantum = UNITS if currency == "KRW" else UNITS//100
    third = total//(3*quantum)*quantum
    other = MANUAL_SCOPE if owner==AUTO_SCOPE else AUTO_SCOPE
    target_other = third if other==AUTO_SCOPE else total-2*third
    minimum = max(0,(day_minimum+quantum-1)//quantum*quantum)
    cap = min(total, max(0,transferable)//quantum*quantum)
    if minimum > cap:
        raise RuntimeError("미결 단기투자 예산을 보전할 현금이 부족합니다. 이전 버전에서 단기투자 예산을 정리한 뒤 다시 시작하세요.")
    moving = min(cap, target_other+max(third,minimum))
    day = max(minimum, min(third, moving//(2*quantum)*quantum))
    other_part = min(target_other,moving-day)
    day = moving-other_part
    return {owner:total-moving, other:other_part, INTRADAY_SCOPE:day}


def _legacy_kr_reservations(db):
    if not _exists(db,"manual_orders"):
        return 0
    total = 0
    for price,qty,filled,value,paid in db.execute("""SELECT limit_price,quantity,filled_qty,filled_value,fee FROM manual_orders
            WHERE source='toss' AND side='BUY' AND status IN ('OPEN','PARTIAL')"""):
        gross = price*(qty-filled)
        total += gross+manual_fee(value+gross,"BUY")-paid
    return units(total)


def _archive_manual_events(db):
    # These trades are already reflected in manual KRW and manual_positions. Keep their journal IDs.
    updates=[]
    for row in db.execute("SELECT id,kind,detail FROM events WHERE scope=? AND market='KR'",(AUTO_SCOPE,)):
        detail=json.loads(row["detail"])
        day=_day_event(row["kind"],detail)
        if day or row["kind"] in ("order","fill","partial","unfilled","rejected"):
            detail["legacy_settlement"]="manual_kr"
            updates.append((INTRADAY_SCOPE if day else AUTO_SCOPE,json.dumps(detail,ensure_ascii=False),row["id"]))
    db.executemany("UPDATE events SET scope=?,detail=? WHERE id=?",updates)


def separate_accounts(db):
    """All inventory, historic IDs, cash transfers and the completion marker commit atomically."""
    if db.execute("SELECT 1 FROM settings WHERE key=?", (MIGRATION,)).fetchone():
        return
    with db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM settings WHERE key=?", (MIGRATION,)).fetchone():
            return
        for table in ("wallets","holdings","intraday_executions"):
            if db.execute(f"SELECT 1 FROM {table} WHERE scope IN (?,?) LIMIT 1",(INTRADAY_SCOPE,MANUAL_SCOPE)).fetchone():
                raise RuntimeError("기존 분리 장부와 새 이관 기록이 충돌합니다. 계좌 데이터 폴더를 확인하세요.")
        db.execute("""CREATE TABLE IF NOT EXISTS manual_cash(source TEXT PRIMARY KEY,cash INTEGER NOT NULL CHECK(cash>=0))""")
        for market,currency in (("KR","KRW"),("US","USD")):
            seed=units(SEEDS[currency])
            old=db.execute("SELECT balance FROM wallets WHERE scope=? AND currency=?", (AUTO_SCOPE,currency)).fetchone()
            manual_cash=db.execute("SELECT cash FROM manual_cash WHERE source='toss'").fetchone()
            # Pre-shared standalone KR books also used wallets. Their actual owner was the automated desk.
            manual_owner=market=="KR" and old is None
            if market=="KR" and old is not None and manual_cash is not None:
                raise RuntimeError("국내 기존 원화 장부가 두 곳에 있어 합산할 원금을 확인해야 합니다.")
            owner=MANUAL_SCOPE if manual_owner else AUTO_SCOPE
            original=(units(manual_cash[0]) if manual_owner and manual_cash else old[0] if old else seed)
            active_cash, active_qty = _session_funds(db,market)
            reserve,net=0,0
            if manual_owner:
                if any(active_qty.values()):
                    raise RuntimeError("기존 국내 단기투자 주식은 수동 장부와 함께 보관되어 있습니다. 이전 버전에서 세션 청산 후 다시 시작하세요.")
                reserve=_legacy_kr_reservations(db)
                _archive_manual_events(db)
            else:
                net=_split_lots(db,market,active_qty)
            allocations=_split_seed(currency,owner,original-net-reserve,active_cash-net)
            for scope in SCOPES:
                baseline=allocations[scope]
                cash=baseline + (original-seed-net if scope==owner else net if scope==INTRADAY_SCOPE else 0)
                if cash<0:
                    raise RuntimeError("기존 자금과 체결 장부의 잔액이 일치하지 않습니다.")
                db.execute("INSERT INTO account_capital VALUES(?,?,?)",(scope,currency,baseline))
                if market=="KR" and scope==MANUAL_SCOPE:
                    db.execute("INSERT OR REPLACE INTO manual_cash VALUES('toss',?)",(cash//UNITS,))
                else:
                    db.execute("INSERT OR REPLACE INTO wallets VALUES(?,?,?)",(scope,currency,cash))
        db.execute("UPDATE intraday_executions SET scope=? WHERE scope=?",(INTRADAY_SCOPE,AUTO_SCOPE))
        db.execute("INSERT INTO settings VALUES(?, 'true')",(MIGRATION,))
