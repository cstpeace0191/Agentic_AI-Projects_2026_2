"""Manual USD paper orders. Toss supplies prices, while SQLite executes the orders."""
import asyncio
import time
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .council_book import MANUAL_SCOPE
from trader.marketdata.council_market import tradable
from trader.marketdata.feed import FeedError, supports_symbol
from trader.marketdata.market import is_market_symbol


router = APIRouter(prefix="/api/council/manual")


class ManualUsOrder(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbol: str = Field(min_length=1, max_length=14)
    side: Literal["BUY", "SELL"]
    quantity: int = Field(strict=True, gt=0, le=1_000_000_000)
    request_id: str = Field(min_length=1, max_length=128, pattern=r"\S")

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, symbol):
        normalized = symbol.strip().upper()
        if not is_market_symbol("US", normalized):
            raise ValueError("미국 종목 코드를 확인하세요.")
        return normalized


@router.get("/history")
async def history(request: Request, before: int | None = Query(None, gt=0, le=2**63-1),
                  limit: int = Query(50, ge=1, le=200)):
    return request.app.state.council.book.events(MANUAL_SCOPE, before, limit)


@router.post("/us/orders")
async def place(request: Request, body: ManualUsOrder):
    desk = request.app.state.council
    # Queue simultaneous button presses before fetching quotes. The durable
    # receipt in the book handles retries across worker restarts.
    if not hasattr(request.app.state, "manual_us_order_lock"):
        request.app.state.manual_us_order_lock = asyncio.Lock()
    async with request.app.state.manual_us_order_lock:
        try:
            args = (body.symbol, body.side, body.quantity)
            result = desk.book.manual_us_receipt(*args, body.request_id)
            if result is None:
                if not supports_symbol(desk.market.feed, "US", body.symbol):
                    raise HTTPException(422, "시연용 데이터에 포함되지 않은 종목입니다.")
                session = await desk.market.session("toss", "US")
                if not tradable(session):
                    raise ValueError("현재 토스에서 미국 주식을 거래할 수 있는 시간이 아닙니다.")
                quote = await desk.market.quote("toss", "US", body.symbol)
                now = time.time()
                if not desk.book._valid_quote(quote, now) or not session["open"] <= quote["time"] <= now < session["close"]:
                    raise ValueError("미국 주식 모의 시장가 주문에 필요한 최신 거래 시간대 호가가 없습니다.")
                result = desk.book.execute_manual_us(*args, quote, now, body.request_id)
                desk.notify()
        except FeedError as exc:
            raise HTTPException(503, str(exc)) from None
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None

        order = {**result, "request_id":body.request_id, "symbol":body.symbol, "side":body.side,
                 "requested_qty":body.quantity, "currency":"USD",
                 "status":"filled" if result["quantity"] == body.quantity else "partial"}
        return {"order":order, "account":desk.book.account(MANUAL_SCOPE, "US")}
