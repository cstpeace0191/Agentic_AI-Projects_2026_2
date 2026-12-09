"""Local API for the market-wide paper desk. Order execution has no broker network route."""
import asyncio
import json
import re
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from trader.marketdata.council_market import valid_symbol
from trader.marketdata.feed import FeedError, supports_symbol
from trader.accounts.council_book import INTRADAY_SCOPE

router=APIRouter(prefix="/api/council")
Market=Literal["KR","US"]
Source=Literal["toss"]
NAMES={"INTC":"인텔","AAPL":"애플","NVDA":"엔비디아","MSFT":"마이크로소프트","TSLA":"테슬라",
       "AMZN":"아마존","META":"메타","GOOGL":"알파벳 A","GOOG":"알파벳 C",
       "005930":"삼성전자","005380":"현대차","000660":"SK하이닉스","035420":"NAVER"}
ENGLISH_NAMES = {"INTC":"Intel","AAPL":"Apple","NVDA":"NVIDIA","MSFT":"Microsoft","TSLA":"Tesla",
                 "AMZN":"Amazon","META":"Meta Platforms","GOOGL":"Alphabet Class A","GOOG":"Alphabet Class C",
                 "AMD":"AMD","AVGO":"Broadcom","005930":"Samsung Electronics","005380":"Hyundai Motor",
                 "000660":"SK hynix","035420":"NAVER","035720":"Kakao"}


class Body(BaseModel):
    model_config=ConfigDict(extra="forbid")


class Delegation(Body):
    mode: Literal["off", "selected", "full"]


class Instrument(Body):
    market: Market
    symbol: str = Field(min_length=1, max_length=15)
    enabled: bool = Field(strict=True)
    buy_below: float | None = Field(default=None, gt=0, allow_inf_nan=False, strict=True)
    sell_above: float | None = Field(default=None, gt=0, allow_inf_nan=False, strict=True)
    quantity: int = Field(default=1, strict=True, gt=0, le=1_000_000_000)


class Favorite(Body):
    market: Market
    symbol: str = Field(min_length=1,max_length=14)
    enabled: bool


class ReportRequest(Body):
    query: str = Field(min_length=1,max_length=120)
    market: Market
    source: Source = "toss"
    language: Literal["ko", "en"] = "ko"


class MarketSwitch(Body):
    market: Market
    enabled: bool = Field(strict=True)


class IntradayRequest(Body):
    market: Market
    symbol: str = Field(min_length=1, max_length=14)
    duration_minutes: int = Field(strict=True, ge=1, le=390)
    starts_at: float | None = Field(default=None, strict=True, gt=0, allow_inf_nan=False)
    budget: float = Field(strict=True, gt=0, le=1_000_000_000_000, allow_inf_nan=False)
    request_id: str = Field(min_length=1, max_length=128, pattern=r"^[a-zA-Z0-9_.:-]+$")


def desk(request):
    return request.app.state.council


def symbol_code(market,symbol):
    code=symbol.strip().upper()
    if not valid_symbol(market,code):
        raise HTTPException(422,"시장과 종목코드를 확인하세요.")
    return code


@router.get("/state")
async def state(request:Request):
    return desk(request).snapshot()


@router.post("/delegation")
async def delegation(request: Request, body: Delegation):
    service = desk(request)
    async with service.control_lock:
        try:
            await service.set_delegation(body.mode)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None
        return service.snapshot()


@router.post("/instruments")
async def instrument(request: Request, body: Instrument):
    service = desk(request)
    symbol = symbol_code(body.market, body.symbol)
    if body.buy_below and body.sell_above and body.buy_below >= body.sell_above:
        raise HTTPException(422, "매도 목표가는 매수 기준가보다 높아야 합니다.")
    if body.market == "KR" and any(p and not p.is_integer() for p in (body.buy_below, body.sell_above)):
        raise HTTPException(422, "국내 종목의 기준가는 원 단위로 입력하세요.")
    async with service.control_lock:
        try:
            await service.set_instrument(**{**body.model_dump(), "symbol": symbol})
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None
        return service.snapshot()


@router.post("/favorite")
async def favorite(request:Request,body:Favorite):
    svc=desk(request)
    symbol=symbol_code(body.market,body.symbol)
    if body.enabled and not supports_symbol(svc.feed,body.market,symbol):
        raise HTTPException(422,"시연용 데이터에 포함되지 않은 종목입니다.")
    svc.book.watch(body.market,symbol,body.enabled)
    svc.changed+=1
    return {"favorites":svc.book.favorites(body.market)}


@router.get("/history")
async def history(request:Request,before:int|None=Query(None,gt=0,le=2**63-1),limit:int=Query(50,ge=1,le=200)):
    svc=desk(request)
    return svc.book.events(svc.scope,before,limit)

@router.get("/intraday/history")
async def intraday_history(request:Request,before:int|None=Query(None,gt=0,le=2**63-1),limit:int=Query(50,ge=1,le=200)):
    return desk(request).book.events(INTRADAY_SCOPE,before,limit)


@router.get("/stream")
async def stream(request:Request):
    svc=desk(request)
    async def updates():
        # The initial notification also requests a fresh snapshot after reconnect.
        last=None
        heartbeat=0
        while not await request.is_disconnected():
            if last!=svc.changed:
                last=svc.changed
                yield "data: "+json.dumps({"revision":last})+"\n\n"
            elif heartbeat%15==0:
                yield ": heartbeat\n\n"
            heartbeat+=1
            await asyncio.sleep(1)
    return StreamingResponse(updates(),media_type="text/event-stream",headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})


def resolve(request,market,query,language="ko"):
    code=re.sub(r"\s*(기업\s*)?(리포트|보고서)(\s*(를|을))?(\s*(작성|생성|만들어|써)\s*(해|해줘|줘|주세요)?[.!?]*)?\s*$","",query.strip()).strip().upper()
    stocks=request.app.state.engine.catalog.stocks
    names={**NAMES,**{s:r["name"] for s,r in stocks.items()}}
    english = {**ENGLISH_NAMES, **{s:r["englishName"] for s,r in stocks.items() if r.get("englishName")}}
    hits = {s for name_list in (names, english) for s,n in name_list.items() if n.upper()==code and valid_symbol(market,s)}
    if len(hits)>1:
        raise HTTPException(422,"동일 이름의 종목이 있습니다. 종목코드를 입력하세요.")
    symbol=symbol_code(market,next(iter(hits)) if hits else code)
    return symbol,(english.get(symbol) if language=="en" else None) or names.get(symbol,symbol)


@router.post("/reports",status_code=202)
async def report(request:Request,body:ReportRequest):
    svc=desk(request)
    symbol,name=resolve(request,body.market,body.query,body.language)
    source,market=body.source,body.market
    if not supports_symbol(svc.feed,market,symbol):
        raise HTTPException(422,"시연용 데이터에 포함되지 않은 종목입니다.")
    if source=="toss" and not svc.feed:
        raise HTTPException(409,"토스 API 키가 필요합니다.")
    async def snapshot():
        return await svc.market.report_snapshot(source,market,symbol)
    try:
        return request.app.state.reports.start(market,symbol,name,source,snapshot,language=body.language)
    except (ValueError,RuntimeError) as exc:
        raise HTTPException(409,str(exc)) from None


@router.get("/reports")
async def reports(request:Request):
    return request.app.state.reports.list()


@router.get("/reports/{job}")
async def report_job(request:Request,job:str):
    result=request.app.state.reports.get(job)
    if not result:
        raise HTTPException(404,"리포트를 찾을 수 없습니다.")
    return result


@router.get("/reports/{job}/pdf")
async def report_pdf(request:Request,job:str):
    path=request.app.state.reports.pdf_path(job)
    if not path:
        raise HTTPException(404,"PDF가 아직 준비되지 않았습니다.")
    return FileResponse(path,media_type="application/pdf",filename=f"Ticklab-{job}.pdf")


@router.post("/markets")
async def switch_market(request: Request, body: MarketSwitch):
    service = desk(request)
    async with service.control_lock:
        await service.set_market(body.market, body.enabled)
        return service.snapshot()


@router.post("/intraday")
async def start_intraday(request: Request, body: IntradayRequest):
    service = desk(request)
    fields = {**body.model_dump(), "symbol": symbol_code(body.market, body.symbol)}
    async with service.control_lock:
        try:
            service.start_intraday(**fields)
        except (ValueError, FeedError) as exc:
            raise HTTPException(409,str(exc)) from None
        return service.snapshot()

@router.post("/intraday/markets")
async def switch_intraday_market(request: Request, body: MarketSwitch):
    service = desk(request)
    async with service.control_lock:
        service.set_intraday_market(body.market,body.enabled)
        return service.snapshot()


@router.post("/intraday/{session_id}/stop")
async def stop_intraday(request: Request, session_id: str, body: Body):
    service = desk(request)
    async with service.control_lock:
        try:
            service.intraday.stop(session_id)
        except (ValueError, KeyError) as exc:
            raise HTTPException(409,str(exc)) from None
        return service.snapshot()
