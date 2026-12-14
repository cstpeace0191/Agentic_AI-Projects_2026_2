"""Market overview assembled from quoted prices, dated daily closes and session schedules."""
import asyncio
import math
import time
from datetime import date, datetime, timedelta
from functools import partial
from zoneinfo import ZoneInfo

import httpx

from trader.marketdata.feed import FeedError, market_data_source, supports_symbol
from trader.marketdata.market import DEFAULT_STOCKS, KST, is_market_symbol

US_EAST = ZoneInfo("America/New_York")
KR_INDICES = {"KOSPI": "코스피", "KOSDAQ": "코스닥"}
US_STOCKS = {"NVDA":"엔비디아","AAPL":"애플","MSFT":"마이크로소프트","TSLA":"테슬라",
             "AMZN":"아마존","GOOGL":"알파벳 A","META":"메타","INTC":"인텔","AMD":"AMD","AVGO":"브로드컴"}
CURRENCY = {"KR":"KRW", "US":"USD"}
US_BENCHMARKS = {"SPY":"S&P 500 ETF · SPY","QQQ":"나스닥 100 ETF · QQQ","DIA":"다우존스 ETF · DIA"}
TOSS_DOCS = "https://developers.tossinvest.com/docs"
RANKINGS = ("turnover", "volume", "gainers", "losers")
_cache = {}
_pending = {}


async def _cached(key, ttl, fetch):
    """Coalesce overlapping UI polls and cache provider failures briefly."""
    cached = _cache.get(key)
    if cached and cached[0] > time.monotonic():
        return cached[1]

    async def load():
        try:
            async with asyncio.timeout(6):
                result = await fetch()
        except (FeedError, httpx.HTTPError, ValueError, TimeoutError):
            result = None
        if len(_cache) >= 600 and key not in _cache:
            _cache.pop(next(iter(_cache)))
        _cache[key] = (time.monotonic() + (ttl if result is not None else 20), result)
        return result

    if key not in _pending:
        task = asyncio.create_task(load())
        _pending[key] = task
        task.add_done_callback(lambda done: _pending.pop(key, None))
    return await asyncio.shield(_pending[key])


def _number(value):
    if isinstance(value, bool):
        return None
    try:
        n = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return n if math.isfinite(n) else None


def _dt(value):
    try:
        stamp = datetime.fromisoformat(value)
    except (ValueError, TypeError):
        return None
    return stamp.astimezone(KST) if stamp.tzinfo else None


def _date_label(value):
    return value.strftime("%Y-%m-%d %H:%M KST") if value else ""


def _changes(value, base):
    if value is None or not base:
        return None, None
    return round(value - base, 6), round((value / base - 1) * 100, 4)


def _sessions(country, data, now):
    row = {"market": country, "label": "국내" if country == "KR" else "미국",
           "status": "unknown", "as_of": _date_label(now), "note": "장 운영 정보 조회 불가"}
    if not isinstance(data, dict) or not isinstance(data.get("today"), dict):
        return row
    windows = []
    sessions = {"dayMarket": "데이마켓", "preMarket": "프리마켓", "regularMarket": "정규장", "afterMarket": "애프터마켓"}
    for day in ("previousBusinessDay", "today", "nextBusinessDay"):
        entry = data.get(day)
        if not isinstance(entry, dict):
            continue
        values = (entry.get("integrated") or {}) if country == "KR" else entry
        for field, label in sessions.items():
            window = values.get(field) or {}
            start, end = _dt(window.get("startTime")), _dt(window.get("endTime"))
            if start and end and end > start:
                windows.append((start, end, label))
    upcoming = []
    for start, end, label in sorted(windows):
        if start <= now < end:
            return dict(row, status="open", note=f"{label} {start:%H:%M}~{end:%H:%M} KST")
        if start > now:
            upcoming.append((start, label))
    next_text = ""
    if upcoming:
        start, label = upcoming[0]
        next_text = f" · 다음 {label} {start:%m/%d %H:%M} KST"
    return dict(row, status="closed", note="장 닫힘" + next_text)


def _indicator(symbol, name, source, url, *, value=None, base=None, stamp="", points=(), period="", unit="pt"):
    change, change_pct = _changes(value, base)
    return {"symbol": symbol, "name": name, "source": source, "source_url": url, "unit": unit,
            "value": value, "change": change, "change_pct": change_pct, "as_of": stamp,
            "points": list(points)[-30:], "period": period}


def _kr_index(symbol, quotes, history):
    days = {}
    candles = history.get("candles") if isinstance(history, dict) else None
    for row in candles or []:
        if not isinstance(row, dict):
            continue
        stamp, val = _dt(row.get("timestamp")), _number(row.get("closePrice"))
        if stamp and val is not None:
            days[stamp.date()] = val
    quote = next((r for r in quotes or [] if isinstance(r, dict) and r.get("symbol") == symbol), {})
    stamp, value = _dt(quote.get("timestamp")), _number(quote.get("lastPrice"))
    if stamp and value is not None and (not days or stamp.date() >= max(days)):
        days[stamp.date()] = value
        as_of = _date_label(stamp)
    else:
        as_of = str(max(days)) + " 일봉" if days else ""
    points = [days[day] for day in sorted(days)]
    return _indicator(symbol, KR_INDICES[symbol], "토스증권", TOSS_DOCS,
                      value=points[-1] if points else None, base=points[-2] if len(points) > 1 else None,
                      stamp=as_of, points=points, period="최근 30거래일 · 전 거래일 대비")


def _fx_card(current, previous):
    current, previous = current or {}, previous or {}
    stamp, old = _dt(current.get("validFrom")), _dt(previous.get("validFrom"))
    return _indicator("USDKRW", "달러 환율", "토스증권", TOSS_DOCS, unit="원",
                      value=_number(current.get("midRate")) if stamp else None,
                      base=_number(previous.get("midRate")) if old and stamp and old < stamp else None,
                      stamp=_date_label(stamp), period="매매기준율 · 24시간 전 조회 대비")


def _ranking_rows(data, country="KR"):
    if not isinstance(data, dict):
        return []
    stamp = _date_label(_dt(data.get("rankedAt")))
    rows = []
    for stock in data.get("rankings") or []:
        if not isinstance(stock, dict) or stock.get("currency") != CURRENCY[country] or not is_market_symbol(country, stock.get("symbol")):
            continue
        price = stock.get("price") or {}
        if not isinstance(price, dict):
            continue
        rate = _number(price.get("changeRate"))
        rows.append({
            "country":country, "currency":CURRENCY[country], "rank": stock.get("rank"), "symbol": stock["symbol"], "name": stock["symbol"],
            "price": _number(price.get("lastPrice")),
            "change_pct": round(rate * 100, 4) if rate is not None else None,
            "turnover": _number(stock.get("tradingAmount")), "volume": _number(stock.get("tradingVolume")),
            "as_of": stamp,
        })
    return rows


def _watch_list(symbols, country="KR"):
    names = {}
    for stock in symbols:
        code = stock.get("symbol") if isinstance(stock, dict) else stock
        if is_market_symbol(country, code):
            name = stock.get("name") if isinstance(stock, dict) else None
            names[code] = name or (US_STOCKS if country == "US" else DEFAULT_STOCKS).get(code, code)
    return names


def _stocks_by_code(records, codes, country="KR"):
    return {r["symbol"]: r for r in records or []
            if isinstance(r, dict) and r.get("currency") == CURRENCY[country] and r.get("symbol") in codes}


async def _watch_changes(feed, favorites, quotes, country="KR"):
    """Compare each quote with the preceding trading day's unadjusted closing print."""
    if feed is None:
        return
    jobs = {}
    new_requests = 0
    for row in favorites:
        symbol = row["symbol"]
        stamp = _dt(quotes.get(symbol, {}).get("timestamp"))
        if not stamp or row["price"] is None or row["change_pct"] is not None:
            continue
        stamp = stamp.astimezone(US_EAST if country == "US" else KST)
        key = (feed, "previous_close", country, symbol, stamp.date())
        if key not in _pending and _cache.get(key, (0,))[0] <= time.monotonic():
            # Visible watchlist pages have six stocks. Warm larger API requests across polls.
            if new_requests >= 6:
                continue
            new_requests += 1
        midnight = stamp.replace(hour=0, minute=0, second=0, microsecond=0)
        fetch = partial(feed.candles, symbol, 1, interval="1d", before=int(midnight.timestamp()) - 1, country=country)
        jobs[symbol] = _cached(key, 4 * 3600, fetch)
    results = dict(zip(jobs, await asyncio.gather(*jobs.values())))
    for row in favorites:
        bars = results.get(row["symbol"])
        if bars:
            _, row["change_pct"] = _changes(row["price"], _number(bars[-1].get("close")))


async def home_data(feed, ranking="turnover", symbols=(), *, country="KR"):
    if country not in CURRENCY or ranking not in RANKINGS:
        raise ValueError("지원하지 않는 순위입니다.")
    now = datetime.now(KST)
    watch = _watch_list(symbols, country)
    names = US_STOCKS if country == "US" else DEFAULT_STOCKS

    async def market(key, ttl, method, *args, **kwargs):
        if feed is None:
            return None
        return await _cached((feed, key), ttl, partial(getattr(feed, method), *args, **kwargs))

    requests = {}
    for code, zone in (("KR", KST), ("US", US_EAST)):
        day = now.astimezone(zone).date()
        requests[code] = market(("calendar", code, day), 3600, "market_calendar", code, day)
    requests.update(
        fx=market("fx", 60, "dollar_rate"),
        fx_old=market(("fx_previous", now.date(), now.hour), 600, "dollar_rate", now - timedelta(days=1)),
        rankings=market(("ranking", country, ranking), 30, "market_ranking", ranking, country),
    )
    if country == "KR":
        requests["index"] = market("index",30,"domestic_index_prices")
        for symbol in KR_INDICES:
            requests[symbol] = market(("index_days", symbol),300,"domestic_index_days",symbol)
    else:
        for symbol in US_BENCHMARKS:
            requests[symbol] = market(("benchmark_days",symbol),90,"candles",symbol,32,interval="1d",country="US")
    watch_codes = tuple(watch)
    quote_codes = tuple(dict.fromkeys([*watch_codes, *(US_BENCHMARKS if country == "US" else ())]))
    if quote_codes:
        requests["quotes"] = market(("watch",country,quote_codes),30,"stock_batch","prices",quote_codes,country=country)
    got = dict(zip(requests, await asyncio.gather(*requests.values())))
    ranks = _ranking_rows(got["rankings"],country)
    ranked = {r["symbol"]: r for r in ranks}
    quotes = _stocks_by_code(got.get("quotes"), quote_codes,country)
    favorites = []
    for code, name in watch.items():
        quote, rank = quotes.get(code, {}), ranked.get(code, {})
        price = _number(quote.get("lastPrice"))
        stamp = _date_label(_dt(quote.get("timestamp")))
        # Only turnover and volume rankings define their reference as the prior close.
        same_mark = stamp and rank.get("price") == price and rank.get("as_of", "")[:10] == stamp[:10]
        pct = rank.get("change_pct") if same_mark and ranking in ("turnover", "volume") else None
        favorites.append({"symbol": code, "name": name, "price": price, "as_of": stamp,
                          "change_pct": pct, "market": None, "country":country,"currency":CURRENCY[country]})

    # Ranking and quote endpoints omit names. Resolve all stocks in a single batch when possible.
    codes = tuple(dict.fromkeys([*ranked, *watch_codes]))
    chunks = [codes[start:start + 200] for start in range(0, len(codes), 200)]
    metadata = [market(("names",country,chunk),3600,"stock_batch","stocks",chunk,country=country) for chunk in chunks]
    details = await asyncio.gather(*metadata, _watch_changes(feed, favorites, quotes,country))
    meta = {}
    for chunk, records in zip(chunks, details):
        meta.update(_stocks_by_code(records, chunk,country))
    for row in ranks:
        stock = meta.get(row["symbol"], {})
        row.update(name=stock.get("name") or names.get(row["symbol"],row["symbol"]), englishName=stock.get("englishName"),
                   market=stock.get("market"), security_type=stock.get("securityType"))
        shares = _number(stock.get("sharesOutstanding"))
        row["market_cap"] = row["price"] * shares if row["price"] is not None and shares is not None else None
    for row in favorites:
        stock = meta.get(row["symbol"], {})
        row.update(name=stock.get("name") or row["name"], englishName=stock.get("englishName"), market=stock.get("market"))

    if country == "KR":
        indicators = [_kr_index(s,got["index"],got[s]) for s in KR_INDICES]
    else:
        indicators = []
        for symbol,label in US_BENCHMARKS.items():
            quote = quotes.get(symbol,{})
            stamp = _dt(quote.get("timestamp"))
            price = _number(quote.get("lastPrice"))
            bars = got[symbol] if isinstance(got[symbol],list) else []
            points = [b["close"] for b in bars if stamp and
                      datetime.fromtimestamp(b["time"],US_EAST).date() < stamp.astimezone(US_EAST).date()]
            indicators.append(_indicator(symbol,label,"토스증권",TOSS_DOCS,unit="USD",value=price,
                              base=points[-1] if points else None,stamp=_date_label(stamp),
                              points=points+([price] if price is not None else []),period="최근 일봉"))

    indicators.append(_fx_card(got["fx"], got["fx_old"]))
    data_source = market_data_source(feed)
    if data_source == "sample":
        for indicator in indicators:
            indicator.update(source="시연용 데이터", source_url=None)
    note = ""
    if not ranks:
        note = ("토스 시세 키를 연결하면 종목 순위를 볼 수 있습니다." if feed is None else
                "종목 순위가 아직 집계되지 않았거나 조회할 수 없습니다.")
    return {
        "country":country, "currency":CURRENCY[country], "as_of": _date_label(now), "data_source": data_source,
        "markets": [_sessions(c, got[c], now) for c in ("KR", "US")],
        "indicators": indicators,
        "ranking": ranks,
        "ranking_kind": ranking,
        "ranking_as_of": ranks[0]["as_of"] if ranks else "",
        "favorites": favorites,
        "defaults": [dict(symbol=s,name=n,country=country,currency=CURRENCY[country]) for s,n in names.items()
                     if supports_symbol(feed,country,s)],
        "note": note,
    }


async def us_stock_detail(feed, symbol, interval="1d", count=64, *, on_quote=None):
    from trader.marketdata.council_market import normalized_quote, publish_quote, _aggregate
    if not is_market_symbol("US", symbol) or interval not in {"1m","5m","1d"} or not 1 <= count <= 180:
        raise ValueError("미국 종목코드와 차트 주기를 확인하세요.")
    if feed is None:
        raise FeedError("토스 시세 연결을 먼저 설정하세요.")
    raw_interval = "1m" if interval == "5m" else interval
    limit = count * 5 + 4 if interval == "5m" else count
    async def get_series():
        return await feed.candles(symbol, limit, interval=raw_interval, country="US")
    meta, prices, raw_book, candles = await asyncio.gather(
        _cached((feed,"us_meta",symbol),3600,partial(feed.stock_batch,"stocks",[symbol],country="US")),
        _cached((feed,"us_trade",symbol),3,partial(feed.stock_batch,"prices",[symbol],country="US")),
        _cached((feed,"us_book",symbol),3,partial(feed.stock_data,symbol,"orderbook",country="US")),
        _cached((feed,"us_series",symbol,interval,count),20,get_series))
    stock = _stocks_by_code(meta,[symbol],"US").get(symbol,{})
    quote = _stocks_by_code(prices,[symbol],"US").get(symbol,{})
    stamp, price = _dt(quote.get("timestamp")), _number(quote.get("lastPrice"))
    if stamp is None or stamp.timestamp() > time.time() or price is None or price <= 0:
        price, stamp = None, None
    now = time.time()
    book = normalized_quote(raw_book,"US",now) if isinstance(raw_book,dict) and raw_book.get("symbol",symbol)==symbol else None
    publish_quote(on_quote,"US",symbol,book,now)
    bars = candles or []
    if interval == "5m" and bars:
        bars = _aggregate(bars, (bars[0]["time"]-1)//300*300, int(time.time()))
    data_source = market_data_source(feed)
    note = "토스 미국 주식 시세 · 달러 기준" if price is not None else "이 종목의 토스 체결가를 확인할 수 없습니다."
    if data_source == "sample":
        note = "시연용 데이터 · 미국 주식 · 달러 기준"
    return dict(source=data_source,data_source=data_source,country="US",currency="USD",market=stock.get("market"),
                name=stock.get("name") or US_STOCKS.get(symbol,symbol),englishName=stock.get("englishName"),symbol=symbol,interval=interval,
                price=price,as_of=stamp.isoformat() if stamp else None,bars=bars[-count:],
                bid=book["bid"] if book else None,ask=book["ask"] if book else None,
                note=note)
