"""Read-only Toss Securities market data. All candle times are minute ends."""
import asyncio
import json
import math
import random
import time
from datetime import datetime, timezone

import httpx
from websockets.asyncio.client import connect
from websockets.exceptions import InvalidStatus, WebSocketException
from .market import KR_MARKETS, is_market_symbol

REST = "https://openapi.tossinvest.com"
WS = "wss://openapi-ws.tossinvest.com/ws/v1"


class FeedError(RuntimeError):
    """A message safe to display; provider response bodies may contain sensitive data."""


def market_data_source(feed):
    return "sample" if getattr(feed, "data_source", None) == "sample" else "toss"


def supports_symbol(feed, market, symbol):
    return market_data_source(feed) != "sample" or feed.supports(market, symbol)


def _http_error(status, label):
    hint = {
        400: "요청 형식과 Open API 키 설정을 확인하세요.",
        401: "클라이언트 ID와 시크릿을 확인하세요.",
        403: "토스증권 Open API에 등록한 허용 IP를 확인하세요.",
        404: "종목코드를 확인하세요.",
        429: "호출 한도에 도달했습니다. 잠시 후 다시 시도하세요.",
    }.get(status, "잠시 후 다시 연결해 주세요.")
    return FeedError(f"토스 {label} 실패 (HTTP {status}). {hint}")


def _auth_error(reply):
    if reply.status_code != 403:
        return _http_error(reply.status_code, "인증")
    try:
        detail = reply.json()
    except ValueError:
        detail = None
    if isinstance(detail, dict) and detail.get("error") == "access_denied" and detail.get("error_description") == "IP address not allowed":
        return FeedError("토스 인증 거부 (403) · 현재 접속 IP가 허용되지 않았습니다. 토스증권 웹 → 설정 → Open API → 허용 IP 관리에서 현재 공인 IP를 등록하세요.")
    if isinstance(detail, dict) and detail.get("error") == "edge-blocked":
        return FeedError("토스 인증 요청이 차단됐습니다 (403 edge-blocked). Open API 키가 올바른 형식으로 입력됐는지 확인하세요.")
    return FeedError("토스 인증 요청이 거부됐습니다 (HTTP 403). 토스증권 Open API 설정을 확인하세요.")


def _symbol(symbol, country="KR"):
    if not is_market_symbol(country, symbol):
        raise ValueError("시장과 종목코드를 확인하세요.")


def _epoch(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("missing time zone")
    return stamp.timestamp()


def _number(value, *, allow_zero=False):
    number = float(value)
    if not math.isfinite(number) or number < 0 or (number == 0 and not allow_zero):
        raise ValueError("invalid market value")
    return number


def _candle(row):
    result = {name: _number(row[f"{name}Price"]) for name in ("open", "high", "low", "close")}
    if not result["low"] <= min(result["open"], result["close"]) <= max(result["open"], result["close"]) <= result["high"]:
        raise ValueError("inconsistent OHLC")
    return {**result, "time": int(_epoch(row["timestamp"])), "volume": _number(row["volume"], allow_zero=True)}


def _market_event(frame, symbol):
    topic = frame.get("topic")
    if topic not in (f"trade:kr:{symbol}", f"orderbook:kr:{symbol}"):
        return None
    data = frame["data"]
    if data.get("currency") != "KRW" or not data.get("timestamp"):
        return None
    event_time = _epoch(data["timestamp"])
    if topic.startswith("trade:"):
        return {"type": "trade", "time": event_time, "price": _number(data["price"]), "volume": _number(data["volume"])}
    if not data["bids"] or not data["asks"]:
        return None
    # The two exchanges are consolidated. A crossed book isn't executable here.
    bid, bid_size = max((_number(r["price"]), _number(r["volume"], allow_zero=True)) for r in data["bids"])
    ask, ask_size = min((_number(r["price"]), _number(r["volume"], allow_zero=True)) for r in data["asks"])
    if bid >= ask or not bid_size or not ask_size:
        return None
    return {"type": "quote", "time": event_time, "bid": bid, "ask": ask,
            "bid_size": bid_size, "ask_size": ask_size}


class TossFeed:
    def __init__(self, client_id: str, client_secret: str, *, transport=None):
        self._id, self._secret = client_id, client_secret
        self._http = httpx.AsyncClient(base_url=REST, timeout=10, transport=transport)
        self._auth_lock = asyncio.Lock()
        self._token = ""
        self._expires = 0.0
        self._closed = False
        self._sockets = set()
        self.subscribed_symbols = set()

    async def close(self):
        self._closed = True
        for socket in tuple(self._sockets):
            await socket.close()
        await self._http.aclose()

    async def _bearer(self):
        if self._closed:
            raise FeedError("토스 시세 연결이 종료됐습니다.")
        if not self._id or not self._secret:
            raise FeedError("토스 Open API 클라이언트 ID와 시크릿을 설정하세요.")
        async with self._auth_lock:
            if self._token and time.monotonic() < self._expires:
                return self._token
            try:
                reply = await self._http.post("/oauth2/token", data={
                    "grant_type": "client_credentials", "client_id": self._id, "client_secret": self._secret,
                })
            except httpx.RequestError:
                raise FeedError("토스 인증 서버에 연결할 수 없습니다. 네트워크를 확인하세요.") from None
            if reply.status_code != 200:
                raise _auth_error(reply)
            try:
                value = reply.json()
                token = value["access_token"]
                ttl = int(value["expires_in"])
                if not isinstance(token, str) or not token or ttl <= 0:
                    raise ValueError
            except (ValueError, TypeError, KeyError):
                raise FeedError("토스 인증 응답 형식을 확인할 수 없습니다.") from None
            self._token = token
            self._expires = time.monotonic() + ttl - min(60, ttl / 10)
            return self._token

    async def list_stocks(self, market: str):
        if market not in KR_MARKETS:
            raise ValueError("지원하지 않는 국내 시장입니다.")
        return await self._market_get("/api/v1/stocks/all", {"market": market, "status": "ACTIVE"})

    async def market_calendar(self, country, day):
        if country not in ("KR", "US"):
            raise ValueError("지원하지 않는 시장입니다.")
        return await self._market_get(f"/api/v1/market-calendar/{country}", {"date": day.isoformat()})

    async def market_ranking(self, kind, country="KR"):
        types = {"turnover": "MARKET_TRADING_AMOUNT", "volume": "MARKET_TRADING_VOLUME",
                 "gainers": "TOP_GAINERS", "losers": "TOP_LOSERS"}
        if country not in ("KR","US") or kind not in types:
            raise ValueError("지원하지 않는 순위입니다.")
        return await self._market_get("/api/v1/rankings", {"marketCountry": country, "type": types[kind],
                                                           "duration": "1d", "count": 30})

    async def domestic_index_prices(self):
        return await self._market_get("/api/v1/market-indicators/prices", {"symbols": "KOSPI,KOSDAQ"})

    async def domestic_index_days(self, symbol):
        if symbol not in ("KOSPI", "KOSDAQ"):
            raise ValueError("지원하지 않는 지수입니다.")
        return await self._market_get(f"/api/v1/market-indicators/{symbol}/candles",
                                      {"interval": "1d", "count": 31})

    async def dollar_rate(self, at=None):
        params = {"baseCurrency": "USD", "quoteCurrency": "KRW"}
        if at is not None:
            params["dateTime"] = at.isoformat()
        return await self._market_get("/api/v1/exchange-rate", params)

    async def stock_batch(self, kind, symbols, *, country="KR"):
        if kind not in ("stocks", "prices") or not 1 <= len(symbols) <= 200:
            raise ValueError("지원하지 않는 종목 일괄 조회입니다.")
        for code in symbols:
            _symbol(code, country)
        return await self._market_get(f"/api/v1/{kind}", {"symbols": ",".join(symbols)})

    async def stock_data(self, symbol: str, kind: str, *, count: int = 10, country="KR"):
        """Fetch one public market-data resource. Return the provider's result object."""
        _symbol(symbol, country)
        if country == "US" and kind not in {"stocks", "prices", "trades", "orderbook"}:
            raise ValueError("지원하지 않는 미국 시세 항목입니다.")
        trends = {"investor-trading", "program-trades", "credit-trades",
                  "short-selling", "securities-lending"}
        if kind in {"stocks", "prices"}:
            path, params = f"/api/v1/{kind}", {"symbols": symbol}
        elif kind in {"trades", "orderbook", "price-limits"}:
            path, params = f"/api/v1/{kind}", {"symbol": symbol}
        elif kind in trends or kind == "warnings":
            path, params = f"/api/v1/stocks/{symbol}/{kind}", {}
        else:
            raise ValueError("지원하지 않는 시세 정보입니다.")
        if kind in trends or kind == "trades":
            limit = 50 if kind == "trades" else 100
            if type(count) is not int or not 1 <= count <= limit:
                raise ValueError("지원하지 않는 시세 조회 건수입니다.")
            params["count"] = count
        return await self._market_get(path, params)

    async def _market_get(self, path, params):
        for attempt in range(3):
            bearer = await self._bearer()
            try:
                reply = await self._http.get(path, params=params,
                                             headers={"Authorization": f"Bearer {bearer}"})
            except httpx.RequestError:
                if attempt == 2:
                    raise FeedError("토스 시세 서버에 연결할 수 없습니다. 네트워크를 확인하세요.") from None
                await asyncio.sleep(2 ** attempt)
                continue
            if reply.status_code == 200:
                try:
                    return reply.json()["result"]
                except (ValueError, TypeError, KeyError):
                    raise FeedError("토스 시세 응답 형식을 확인할 수 없습니다.") from None
            if reply.status_code == 401 and attempt == 0:
                if self._token == bearer:
                    self._token = ""
                continue
            if reply.status_code in (429, 500, 502, 503, 504) and attempt < 2:
                try:
                    delay = max(1, float(reply.headers.get("Retry-After", 2 ** attempt)))
                except ValueError:
                    delay = 2 ** attempt
                if delay <= 5:
                    await asyncio.sleep(delay)
                    continue
            raise _http_error(reply.status_code, "시세 조회")

    async def candles(self, symbol: str, limit: int = 400, *, interval: str = "1m",
                      before: int | None = None, country="KR") -> list[dict]:
        """Distinct ascending raw candles. Daily time is the provider's KST date label.

        Today's daily candle can still change. The display layer marks it as forming.
        before is an inclusive timestamp; existing minute callers receive closed bars.
        """
        _symbol(symbol, country)
        if not 1 <= limit <= 5000:
            raise ValueError("캔들 조회 개수는 1~5000 범위입니다.")
        if interval not in {"1m", "1d"}:
            raise ValueError("지원하지 않는 토스 원본 봉 단위입니다.")
        cutoff = min(time.time(), before) if before is not None else time.time()
        bars = {}
        seen = set()
        params = {"symbol": symbol, "interval": interval, "adjusted": "false"}
        if before is not None:
            params["before"] = datetime.fromtimestamp(before, timezone.utc).isoformat()
        while len(bars) < limit:
            # before is inclusive; allow room for the overlap or a forming candle.
            params["count"] = min(200, limit - len(bars) + 1)
            result = await self._market_get("/api/v1/candles", params)
            try:
                for row in result["candles"]:
                    if country == "US" and row.get("currency") != "USD":
                        continue
                    bar = _candle(row)
                    if bar["time"] <= cutoff:
                        bars[bar["time"]] = bar
                cursor = result.get("nextBefore")
            except (KeyError, TypeError, ValueError, AttributeError):
                raise FeedError("토스 분봉의 시각·가격·거래량을 읽을 수 없습니다.") from None
            if not cursor or cursor in seen:
                break
            seen.add(cursor)
            params["before"] = cursor
        return [bars[t] for t in sorted(bars)[-limit:]]

    async def stream(self, symbol: str):
        """Reconnect and redeclare after transport failures, with capped backoff."""
        _symbol(symbol)
        channels = ["trade:kr", "orderbook:kr"]
        expected = {f"{channel}:{symbol}" for channel in channels}
        declaration = json.dumps([{"type": channel, "codes": [symbol]} for channel in channels])
        failed = 0
        while not self._closed:
            bearer = await self._bearer()
            try:
                # Toss accepts standard WS ping/pong as well as its text "PING".
                async with connect(WS, additional_headers={"Authorization": f"Bearer {bearer}"},
                                   open_timeout=10, close_timeout=3, ping_interval=45, ping_timeout=15) as socket:
                    self._sockets.add(socket)
                    try:
                        await socket.send(declaration)
                        subscribed = False
                        while not self._closed:
                            raw = await socket.recv() if subscribed else await asyncio.wait_for(socket.recv(), timeout=10)
                            frame = json.loads(raw)
                            kind = frame.get("type")
                            if kind == "error":
                                code = frame.get("error", {}).get("code")
                                if code == "auth-revoked" and bearer == self._token:
                                    self._token = ""
                                if code in ("auth-revoked", "server-shutdown", "rate-limit-exceeded"):
                                    break
                                raise FeedError("토스 실시간 시세 구독을 완료할 수 없습니다.")
                            if kind == "subscriptions":
                                if frame.get("rejected") or not expected.issubset(frame.get("subscribed", [])):
                                    raise FeedError("토스가 종목 시세 구독을 거부했습니다. 종목코드를 확인하세요.")
                                subscribed = True
                                self.subscribed_symbols.add(symbol)
                            elif kind == "message" and subscribed:
                                event = _market_event(frame, symbol)
                                if event:
                                    failed = 0
                                    yield event
                    finally:
                        self.subscribed_symbols.discard(symbol)
                        self._sockets.discard(socket)
            except InvalidStatus as exc:
                status = exc.response.status_code
                if status == 401:
                    if self._token == bearer:
                        self._token = ""
                elif status not in (429, 500, 502, 503, 504):
                    raise _http_error(status, "실시간 연결") from None
            except (WebSocketException, OSError, TimeoutError):
                pass
            except (KeyError, TypeError, ValueError, AttributeError):
                raise FeedError("토스 실시간 시세 프레임을 읽을 수 없습니다.") from None
            if self._closed:
                break
            failed += 1
            if failed > 5:
                raise FeedError("토스 실시간 시세 연결이 반복해서 끊겼습니다. 네트워크와 허용 IP를 확인하세요.")
            await asyncio.sleep(2 ** (failed - 1) + random.uniform(0, 0.5))
