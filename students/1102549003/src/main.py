"""Local-only web entry point for the paper trading dashboard."""
from contextlib import AsyncExitStack, asynccontextmanager, closing
import hashlib
import os
from pathlib import Path
import re
import sqlite3
from typing import Literal
from urllib.parse import urlsplit

from dotenv import load_dotenv
from fastapi import APIRouter, FastAPI, HTTPException, Request, Query
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
import uvicorn

from trader.strategy.council_api import router as council_router
from trader.accounts.council_book import MANUAL_SCOPE
from trader.strategy.council_desk import CouncilDesk
from trader.reports.council_reports import ReportService
from trader.accounts.manual_us import router as manual_us_router
from trader.dashboard.engine import Engine, safe_message
from trader.marketdata.feed import TossFeed, FeedError, market_data_source, supports_symbol
from trader.marketdata.sample_feed import SampleFeed
from trader.marketdata.chart import chart_data
from trader.dashboard.company import company_data
from trader.dashboard.activity import activity_data
from trader.dashboard.home import home_data, us_stock_detail, US_STOCKS
from trader.marketdata.market import is_market_symbol

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")


@asynccontextmanager
async def trading_runtime(target, root, feed):
    root.mkdir(parents=True, exist_ok=True)
    async with AsyncExitStack() as resources:
        engine = Engine(root/"paper.sqlite3",feed,os.getenv("COUNCIL_ANALYST_MODEL") or "gpt-5-mini",bool(os.getenv("OPENAI_API_KEY")),
                        catalog_path=root/"kr-stocks.json")
        resources.push_async_callback(engine.close)
        desk = CouncilDesk(root/"council.sqlite3",feed,manual_broker=engine.paper.broker)
        resources.push_async_callback(desk.close)
        engine.paper.opening_capital = desk.book.initial(MANUAL_SCOPE,"KRW")
        reports = ReportService(root/"reports.sqlite3",root/"reports",role_callback=desk.role_callback,
                                data_source=market_data_source(feed))
        resources.push_async_callback(reports.close)
        target.state.engine, target.state.council, target.state.reports = engine, desk, reports
        await engine.initialize()
        desk.restore()
        yield


@asynccontextmanager
async def lifespan(app):
    root = Path(os.getenv("TICKLAB_DATA_DIR") or ROOT / "data")
    root.mkdir(parents=True, exist_ok=True)
    # Only one process may recover jobs or drive orders against this data directory.
    with closing(sqlite3.connect(root / "worker-lock.sqlite3", timeout=0)) as owner:
        try:
            owner.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as exc:
            raise RuntimeError("이 데이터 폴더에서 이미 Ticklab 서버가 실행 중입니다.") from exc
        cid,secret = os.getenv("TOSS_CLIENT_ID"), os.getenv("TOSS_CLIENT_SECRET")
        feed = TossFeed(cid,secret) if cid and secret else None
        async with trading_runtime(app, root, feed), trading_runtime(sample_app, root/"sample", SampleFeed()):
            yield


app = FastAPI(title="Ticklab",lifespan=lifespan,docs_url=None,redoc_url=None)
sample_app = FastAPI(title="Ticklab sample data",docs_url=None,redoc_url=None,openapi_url=None)
api = APIRouter()
api.include_router(council_router)
api.include_router(manual_us_router)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=["localhost","127.0.0.1","[::1]","testserver"])


@app.middleware("http")
async def local_origin(request: Request, call_next):
    if request.method == "POST":
        origin = request.headers.get("origin")
        if origin and urlsplit(origin).netloc != request.headers.get("host"):
            return JSONResponse({"detail":"로컬 대시보드에서 실행하세요."},status_code=403)
        if request.headers.get("content-type","").split(";")[0] != "application/json":
            return JSONResponse({"detail":"JSON 요청이 필요합니다."},status_code=415)
    response = await call_next(request)
    if request.url.path.startswith("/sample/api/"):
        response.headers["X-Ticklab-Data-Source"] = "sample"
    elif request.url.path.startswith("/api/"):
        response.headers["X-Ticklab-Data-Source"] = "toss"
    if request.url.path.startswith("/static/") and response.status_code in (200, 304):
        response.headers.setdefault("Cache-Control", "no-cache")
    return response


class Control(BaseModel):
    model_config=ConfigDict(extra="forbid")
    action: Literal["configure","reconnect"]
    source: Literal["toss"] | None = None
    symbol: str | None = None


@app.get("/")
@app.get("/home", include_in_schema=False)
@app.get("/account", include_in_schema=False)
@app.get("/council", include_in_schema=False)
@app.get("/workspace", include_in_schema=False)
@app.get("/ledger", include_in_schema=False)
@app.get("/static/index.html", include_in_schema=False)
def home(request: Request):
    engine = getattr(request.app.state, "engine", None)
    return _page("index.html", default_feed="toss" if engine and engine.feed else "sample")


@app.get("/static/demo.html", include_in_schema=False)
@app.get("/static/presentation.html", include_in_schema=False)
@app.get("/demo", include_in_schema=False)
def demo(lang: str | None = None):
    language = f"&lang={lang}" if lang in ("ko", "en") else ""
    return RedirectResponse("/home?data=sample" + language, status_code=307)


def _page(template_name, *, default_feed=None):
    web = ROOT / "web"
    template = (web / template_name).read_text(encoding="utf-8")
    if default_feed:
        template = template.replace('data-default-feed="toss"', f'data-default-feed="{default_feed}"', 1)

    def version_asset(match):
        filename = match.group(1)
        revision = hashlib.sha256((web / filename).read_bytes()).hexdigest()[:16]
        return f'"/static/{filename}?v={revision}"'

    html = re.sub(r'"/static/([\w.-]+\.(?:js|css))"', version_asset, template)
    return HTMLResponse(html, headers={"Cache-Control": "no-store"})


@app.get("/experiment", include_in_schema=False)
def retired_experiment():
    return RedirectResponse("/council", status_code=307)


@api.get("/api/state")
async def state(request: Request):
    return request.app.state.engine.snapshot()


@api.get("/api/symbols")
async def symbols(request: Request):
    return await request.app.state.engine.catalog.directory()


@api.get("/api/home")
async def market_home(request: Request, ranking: Literal["turnover","volume","gainers","losers"]="turnover",
                      symbols: str=Query(default="",max_length=750), market: Literal["KR","US"]="KR"):
    engine = request.app.state.engine
    codes = list(dict.fromkeys(symbols.split(","))) if symbols else []
    if len(codes) > 50 or any(not is_market_symbol(market,code) for code in codes):
        raise HTTPException(422, "선택한 시장의 관심종목 코드를 50개까지 조회할 수 있습니다.")
    if market == "US":
        return await home_data(engine.feed,ranking,[{"symbol":s,"name":US_STOCKS.get(s,s)} for s in codes],country="US")
    result = await home_data(engine.feed, ranking, [engine.catalog.stocks.get(s, s) for s in codes])
    # Use listing names from the local directory and only offer instruments it can open.
    showcase = ("005930","000660","035420","005380","000270","035720",
                "373220","207940","105560","005490","012450","006400")
    result["defaults"] = [engine.catalog.stocks[s] for s in showcase if s in engine.catalog.stocks]
    return result


@api.get("/api/us/stocks/{symbol}")
async def us_detail(request: Request, symbol: str, interval: Literal["1m","5m","1d"]="1d",
                    count: int=Query(64,ge=1,le=180)):
    if not is_market_symbol("US",symbol):
        raise HTTPException(422,"미국 종목코드를 확인하세요.")
    if not supports_symbol(request.app.state.engine.feed,"US",symbol):
        raise HTTPException(404,"시연용 데이터에 포함되지 않은 종목입니다.")
    try:
        return await us_stock_detail(request.app.state.engine.feed,symbol,interval,count,
                                     on_quote=request.app.state.council.book.observe_quote)
    except FeedError as exc:
        raise HTTPException(503,safe_message(exc)) from None


class PaperAccount(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: Literal["toss"] = "toss"


class PaperChange(PaperAccount):
    request_id: str = Field(min_length=1, max_length=128)
    quantity: int = Field(strict=True, gt=0, le=1_000_000_000)


class PaperOrder(PaperChange):
    symbol: str = Field(pattern=r"^[A-Z0-9]{6}$")
    side: Literal["BUY","SELL"]
    order_type: Literal["MARKET","LIMIT"]
    limit_price: int | None = Field(default=None, strict=True, gt=0, le=1_000_000_000)


class PaperAmend(PaperChange):
    limit_price: int = Field(strict=True, gt=0, le=1_000_000_000)


@api.get("/api/paper/account")
async def paper_account(request: Request, source: Literal["toss"] | None=None):
    engine = request.app.state.engine
    return {**await engine.paper.account(source or engine.source), "data_source": engine.data_source}


@api.post("/api/paper/orders")
async def place_order(request: Request, body: PaperOrder):
    engine = request.app.state.engine
    async with engine.lock:
        if (engine.source, engine.symbol) != (body.source, body.symbol):
            raise HTTPException(409, "현재 종목이나 시세가 변경되었습니다. 주문을 다시 확인하세요.")
        quote, now = engine.paper.quote(body.source, body.symbol, engine)
        try:
            return engine.paper.broker.place(**body.model_dump(), name=engine.symbol_name, quote=quote, now=now)
        except ValueError as exc:
            raise HTTPException(409, safe_message(exc)) from None


@api.post("/api/paper/orders/{order_id}/cancel")
async def cancel_order(request: Request, order_id: int, body: PaperAccount):
    try:
        return request.app.state.engine.paper.broker.cancel(body.source, order_id)
    except ValueError as exc:
        raise HTTPException(409, safe_message(exc)) from None


@api.post("/api/paper/orders/{order_id}/amend")
async def amend_order(request: Request, order_id: int, body: PaperAmend):
    engine = request.app.state.engine
    try:
        code = engine.paper.broker.order_symbol(body.source, order_id)
        quote, now = engine.paper.quote(body.source, code, engine)
        return engine.paper.broker.amend(order_id=order_id, **body.model_dump(), quote=quote, now=now)
    except ValueError as exc:
        raise HTTPException(409, safe_message(exc)) from None


@api.get("/api/chart")
async def chart(request: Request, interval: Literal["5m","30m","60m","120m","1d","1w","1mo"] = "5m",
                count: int = Query(default=64,ge=1,le=180), symbol: str | None = None,
                source: Literal["toss"] | None = None):
    engine = request.app.state.engine
    expected = (engine.symbol, engine.source)
    if (symbol and symbol != expected[0]) or (source and source != expected[1]):
        raise HTTPException(409,"종목 또는 데이터 소스가 변경되었습니다.")
    try:
        result = await chart_data(engine,interval,count)
    except FeedError as e:
        raise HTTPException(502,safe_message(e)) from None
    if (engine.symbol,engine.source) != expected:
        raise HTTPException(409,"조회 중 종목 또는 데이터 소스가 변경되었습니다.")
    return result


@api.get("/api/stocks/{symbol}/{section}")
async def stock_detail(request: Request, symbol: str, section: Literal["company","news","trading","community"]):
    engine = request.app.state.engine
    try:
        listing = await engine.catalog.lookup(symbol)
    except FeedError as e:
        raise HTTPException(503, safe_message(e)) from None
    if listing is None:
        raise HTTPException(404,"지원하지 않는 종목입니다.")
    if section == "company":
        return await company_data(symbol,engine.feed,listing=listing)
    return await activity_data(symbol,section,engine.feed,listing=listing)


@api.post("/api/control")
async def control(request: Request, body: Control):
    try:
        return await request.app.state.engine.control(**body.model_dump())
    except FeedError as e:
        raise HTTPException(503,safe_message(e)) from None
    except ValueError as e:
        raise HTTPException(409,safe_message(e)) from None


# The path pins both the feed and its ledgers for every request, including SSE and report downloads.
app.include_router(api)
sample_app.include_router(api)
app.mount("/sample", sample_app, name="sample")
app.mount("/static",StaticFiles(directory=ROOT/"web"),name="static")

if __name__ == "__main__":
    uvicorn.run(app,host="127.0.0.1",port=int(os.getenv("PAPER_PORT") or "8768"),access_log=False)
