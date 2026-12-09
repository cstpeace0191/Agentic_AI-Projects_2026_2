"""Read-only stock news, DART filings and documented domestic market statistics."""
from __future__ import annotations

import asyncio
from calendar import monthrange
import time
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.parse import urlencode, urlsplit
from xml.etree import ElementTree as XML
from zoneinfo import ZoneInfo

import httpx

from trader.marketdata.feed import FeedError, market_data_source
from trader.reports.sample_evidence import ARCHIVE_KIND, NO_ARCHIVE, QUOTE_SOURCE, SAMPLE_NOTICE, archived_sources

KST = ZoneInfo("Asia/Seoul")
COMPANIES = {
    "005930": ("삼성전자", "00126380", "https://news.samsung.com/kr/feed", "https://news.samsung.com/kr/"),
    "000660": ("SK하이닉스", "00164779", "https://news.skhynix.co.kr/feed/", "https://news.skhynix.co.kr/"),
    "035420": ("네이버", "00266961", "https://www.navercorp.com/api/article/naver/rss", "https://www.navercorp.com/media/pressReleases"),
}
TOSS_DOCS = "https://developers.tossinvest.com/docs"
DART = "https://dart.fss.or.kr"
_cache = {}
_pending = {}
_history_cache = {}


def _group(title, source, rows=(), *, note="", status=None):
    return {"title": title, "status": status or ("available" if rows else "empty"),
            "rows": list(rows), "note": note, "sources": [{"name": source[0], "url": source[1]}] if source else []}


def _date(value, seconds=False):
    if not value:
        return ""
    try:
        stamp = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        try:
            stamp = parsedate_to_datetime(value)
        except (TypeError, ValueError, OverflowError):
            return ""
    if stamp.tzinfo is None:
        return value if isinstance(value, str) and len(value) == 10 else ""
    return stamp.astimezone(KST).strftime("%Y-%m-%d %H:%M:%S KST" if seconds else "%Y-%m-%d %H:%M KST")


def _rss_rows(payload, origin, host):
    if b"<!DOCTYPE" in payload.upper():
        raise ValueError("unsupported RSS document")
    channel = XML.fromstring(payload).find("channel")
    if channel is None:
        raise ValueError("missing RSS channel")
    rows = []
    seen = set()
    for item in channel.findall("item"):
        url = (item.findtext("link") or "").strip()
        parts = urlsplit(url)
        title = unescape(item.findtext("title") or "").strip()
        if not title or parts.scheme not in ("https","http") or parts.hostname != host or parts.username or url in seen:
            continue
        seen.add(url)
        source = (item.findtext("source") or origin).strip()
        rows.append({"label":title, "value":source, "url":url, "as_of":_date(item.findtext("pubDate"))})
    # Some search feeds rank by relevance. Order the visible slice by publication date.
    return sorted(rows,key=lambda r:r["as_of"],reverse=True)[:12]


async def _get_public(url):
    # Fixed issuer / DART endpoints or a name from the domestic stock directory.
    async with httpx.AsyncClient(timeout=6,headers={"Accept-Language":"ko-KR,ko;q=0.9"}) as client:
        async with client.stream("GET",url) as response:
            response.raise_for_status()
            data = bytearray()
            async for chunk in response.aiter_bytes():
                data.extend(chunk)
                if len(data)>2_000_000:
                    raise ValueError("oversized RSS")
            return bytes(data)


async def _news_group(title, url, origin, landing, note):
    try:
        async with asyncio.timeout(9):
            content = await _get_public(url)
        rows = _rss_rows(content,origin,urlsplit(url).hostname)
        return _group(title,(origin,landing),rows,note=note)
    except (httpx.HTTPError, TimeoutError, XML.ParseError, ValueError):
        return _group(title,(origin,landing),note="피드 연결을 확인할 수 없습니다. 원문에서 확인하세요.",status="unavailable")


async def _news(symbol,name):
    query = f'"{name}"' if symbol != "035420" else '"네이버" (주식 OR 실적 OR 증권 OR 네이버클라우드)'
    language = {"q":query, "hl":"ko","gl":"KR","ceid":"KR:ko"}
    news_home = "https://news.google.com/search?"+urlencode(language)
    company_search = DART + "/dsab001/main.do?"+urlencode({"autoSearch":"true","textCrpNm":symbol})
    press = _news_group("언론 보도","https://news.google.com/rss/search?"+urlencode(language),
                        "Google 뉴스",news_home,"종목명으로 검색한 언론사 기사입니다. 발행일 기준 최대 12건입니다.")
    if symbol not in COMPANIES:
        filings = _group("전자공시", ("금융감독원 DART", company_search),
                         [{"label":name+" 공시 검색","value":"금융감독원 DART","url":company_search}],
                         note="DART에서 이 종목코드로 공시를 검색합니다.",status="external")
        return [await press, filings]
    _,corp,issuer_feed,issuer_home = COMPANIES[symbol]
    durl = DART + "/api/companyRSS.xml?"+urlencode({"crpCd":corp})
    return await asyncio.gather(
        press,
        _news_group("기업 뉴스룸",issuer_feed,name+" 공식 뉴스룸",issuer_home,"기업이 발행한 보도자료·소식입니다."),
        _news_group("전자공시",durl,"금융감독원 DART",company_search,"회사별 RSS에 공개된 최근 5영업일의 공시입니다."),
    )


def _number(raw,unit):
    if raw is None or raw == "":
        return "미집계"
    try:
        number = Decimal(str(raw))
        if not number.is_finite() or abs(number.adjusted()) > 40:
            return "미집계"
        if unit == "%":
            number *= 100
        value = format(number,",f")
        if "." in value:
            value=value.rstrip("0").rstrip(".")
        return value+unit
    except (InvalidOperation, ValueError):
        return "미집계"


def _row(label,value,when=""):
    return {"label":label,"value":value,"as_of":when}


def _fields(record,fields,when):
    return [_row(label,_number(record.get(key),unit),when) for key,label,unit in fields]


def _flow(item):
    if not isinstance(item,dict):
        return "미집계"
    return " · ".join(label+" "+_number(item.get(k),"주") for k,label in (
        ("netBuyVolume","순매수"),("buyVolume","매수"),("sellVolume","매도")))


def _with_nested(records,key,detail=False):
    """Select the newest reported subfield, retaining its own trading date."""
    for record in records:
        item=record.get(key)
        if isinstance(item,dict) and (not detail or item.get("breakdown")):
            return item,record["date"]
    return {},records[0]["date"]


def _investors(records):
    rows = []
    for key,label in (("individual","개인"),("foreigner","등록 외국인"),("institution","기관 합계"),("otherCorporation","기타법인")):
        date=records[0]["date"]
        rows.append(_row(label,_flow(records[0].get(key)),date))
    item,date=_with_nested(records,"institution",detail=True)
    breakdown=item.get("breakdown") or {}
    for key,label in (("financialInvestment","금융투자"),("insurance","보험"),("trust","투신"),
                      ("privateEquityFund","사모"),("bank","은행"),("otherFinancialInstitution","기타금융"),("pensionFund","연기금")):
        if key in breakdown:
            rows.append(_row("기관 · "+label,_flow(breakdown[key]),date))
    item,date=_with_nested(records,"foreignerHolding")
    if item:
        rows.extend(_fields(item,[("holdingQuantity","외국인 보유 수량","주"),("limitQuantity","외국인 한도 수량","주"),
                                  ("holdingRate","외국인 보유율","%")],date))
    item,date=_with_nested(records,"cfd")
    if item:
        rows.extend(_fields(item,[("buyBalanceQuantity","CFD 매수 잔고","주"),("buyBalanceRate","CFD 매수 잔고율","%"),
                                  ("sellBalanceQuantity","CFD 매도 잔고","주"),("sellBalanceRate","CFD 매도 잔고율","%")],date))
    for rec in records[1:5]:
        part = " · ".join(name+" "+_number((rec.get(key) or {}).get("netBuyVolume"),"주")
            for key,name in (("individual","개인"),("foreigner","외국인"),("institution","기관")))
        rows.append(_row("일별 순매수",part,rec["date"]))
    return rows


def _program(records):
    rows = []
    for rec in records[:5]:
        for key,label in (("arbitrage","차익거래"),("nonArbitrage","비차익거래")):
            rows.append(_row(label,_flow(rec.get(key)),rec["date"]))
    return rows


CREDIT_FIELDS = [("newQuantity","신규","주"),("returnQuantity","상환","주"),("balanceQuantity","잔고","주"),
                 ("balanceRate","잔고율","%"),("tradingRate","공여율","%")]
SHORT_FIELDS = [("shortSellingVolume","공매도 거래량","주"),("shortSellingAmount","공매도 거래대금","원"),
                ("shortSellingVolumeRate","거래량 비중","%"),("shortSellingAmountRate","거래대금 비중","%")]
LENDING_FIELDS = [("executionQuantity","체결 수량","주"),("repaymentQuantity","상환 수량","주"),
                  ("balanceQuantity","대차 잔고","주"),("balanceAmount","잔고 금액","원")]


def _credit(records):
    rows = []
    for key,label in (("marginLoan","신용융자"),("stockLoan","신용대주")):
        item,date=_with_nested(records,key)
        rows.extend(_fields(item,[(k,label+" "+name,u) for k,name,u in CREDIT_FIELDS],date))
    return rows


def _book(result):
    rows=[]
    when=_date(result.get("timestamp"),seconds=True)
    for side,label in (("asks","매도"),("bids","매수")):
        levels=sorted(result.get(side) or [],key=lambda level:Decimal(str(level["price"])),reverse=side=="bids")
        for depth,level in enumerate(levels[:10],1):
            text=_number(level.get("price"),"원")+" · 잔량 "+_number(level.get("volume"),"주")
            rows.append(_row(f"{label} {depth}호가",text,when))
    return rows


def _period_rows(bars):
    if not bars:
        return []
    by_day = {datetime.fromtimestamp(bar["time"], KST).date(): bar for bar in bars}
    days = sorted(by_day)
    end = days[-1]
    latest = Decimal(str(by_day[end]["close"]))
    stamp = end.isoformat()
    window_start = end - timedelta(days=363)
    rows = []
    for field,label,extreme in (("high","52주 최고가",max),("low","52주 최저가",min)):
        if days[0] > window_start:
            rows.append(_row(label,"이력 부족 (52주)",stamp))
            continue
        eligible = (day for day in reversed(days) if day >= window_start)
        hit = extreme(eligible,key=lambda day:by_day[day][field])
        rows.append(_row(label,_number(by_day[hit][field],"원"),hit.isoformat()))
    for months in (1,3,6,12):
        year, month_index = divmod(end.year*12 + end.month-1 - months,12)
        month = month_index+1
        cutoff = end.replace(year=year,month=month,day=min(end.day,monthrange(year,month)[1]))
        prior = next((day for day in reversed(days) if day<=cutoff),None)
        value = "이력 부족"
        if prior:
            base = Decimal(str(by_day[prior]["close"]))
            if base>0:
                change = (latest/base-1)*100
                value = f"{change:+.2f}% · 비교 종가 {_number(base,'원')} ({prior.isoformat()})"
            else:
                value = "비교 종가 미집계"
        rows.append(_row(f"{months}개월 주가수익률",value,stamp))
    previous = days[-21:-1]  # Latest bar may still include only part of today's volume.
    average = "이력 부족 (20거래일)"
    if len(previous)==20:
        mean = sum(Decimal(str(by_day[day]["volume"])) for day in previous)/20
        average = _number(mean.quantize(Decimal(".1")),"주")+" · "+previous[0].isoformat()+" ~ "+previous[-1].isoformat()
    rows.append(_row("직전 20거래일 평균 거래량",average,stamp))
    return rows


async def _period_history(feed,symbol,recent):
    if not recent:
        return []
    latest = max(recent,key=lambda b:b["time"])
    # Provider daily candle timestamps are midnight KST date labels. Historical
    # calls end on the preceding date; the mutable latest candle is never cached here.
    midnight = datetime.fromtimestamp(latest["time"],KST).replace(hour=0,minute=0,second=0,microsecond=0)
    key = (feed,symbol)
    entry = _history_cache.get(key)
    if entry and entry[0]==midnight.date() and entry[1]>time.monotonic():
        history = entry[2]
    else:
        # The sample has a session every calendar day, including weekends.
        count = 370 if market_data_source(feed) == "sample" else 300
        history = await feed.candles(symbol,count,interval="1d",before=int(midnight.timestamp())-1)
        if len(_history_cache)>=12 and key not in _history_cache:
            _history_cache.pop(next(iter(_history_cache)))
        _history_cache[key] = (midnight.date(),time.monotonic()+(6*3600 if history else 60),history)
    # Recent values win if the provider restates a previously returned session.
    return [*history,*recent]


async def year_range(feed, symbol):
    """Dated raw-price highs/lows from the same daily history as the trading tab."""
    labels = ("52주 최고가", "52주 최저가")
    if feed is not None:
        try:
            async with asyncio.timeout(12):
                recent = await feed.candles(symbol, 1, interval="1d")
                if isinstance(recent, list) and recent:
                    bars = await _period_history(feed, symbol, recent)
                    return [r for r in _period_rows(bars) if r["label"] in labels]
        except (httpx.HTTPError, RuntimeError, TimeoutError, ValueError, TypeError, KeyError, AttributeError, ArithmeticError):
            pass
    missing = "샘플 일봉 미확인" if market_data_source(feed) == "sample" else "토스 일봉 미확인"
    return [_row(label, missing) for label in labels]


TRENDS = {
    "investor-trading": ("투자자별 매매","개인·등록외국인·기관·기타법인의 KRX·NXT 합산 수량입니다. 당일 값은 잠정치이며 미집계 항목은 공개 이후 반영됩니다."),
    "program-trades": ("프로그램 매매","차익·비차익 거래를 최근 5개 기록의 거래일 순으로 표시합니다."),
    "short-selling": ("공매도","거래금액은 원, 비중은 해당 일자 전체 거래에서 차지하는 비율입니다."),
    "credit-trades": ("신용거래","최근 발표된 신용융자·신용대주 수량과 비율입니다. 잔고는 다음 영업일 반영될 수 있습니다."),
    "securities-lending": ("대차거래","거래일 기준 대차 체결·상환과 잔고입니다."),
}
MARKET = {
    "daily":("일별 시세와 거래량","토스 일봉 기준 시가·고가·저가·종가·거래량입니다. 당일 값은 장중 변동됩니다. 전일 대비는 토스의 전 거래일 원주가 일봉 종가 기준입니다. 전체 거래대금은 이 일봉 API에서 제공하지 않습니다."),
    "period-metrics":("기간별 투자 지표","최근 제공된 일봉 기준 원주가(액면분할 미보정)이며, 배당을 제외한 가격 수익률입니다. 조회일이 휴장이면 직전 거래일 종가와 비교합니다. 당일 일봉은 변동될 수 있습니다. 평균 거래량은 기준 일봉을 제외합니다."),
    "trades":("최근 시장 체결","토스증권에서 제공하는 실제 체결 시각·가격·수량입니다."),
    "orderbook":("매도·매수 호가","토스증권 국내 통합 호가 스냅샷입니다. 양쪽에 제공되는 가격과 잔량을 표시합니다."),
    "price-limits":("가격 제한","토스증권이 제공하는 상한가와 하한가입니다."),
    **TRENDS,
    "warnings":("종목 유의사항","토스증권이 제공한 거래소별 지정 내역과 적용 기간입니다."),
}

WARNING_LABELS = {
    "LIQUIDATION_TRADING":"정리매매", "OVERHEATED":"단기과열",
    "INVESTMENT_WARNING":"투자경고", "INVESTMENT_RISK":"투자위험",
    "VI_STATIC_AND_DYNAMIC":"정적·동적 변동성 완화장치 발동",
    "VI_STATIC":"정적 변동성 완화장치 발동", "VI_DYNAMIC":"동적 변동성 완화장치 발동",
    "STOCK_WARRANTS":"신주인수권증서·증권",
}


def _market_rows(kind,data):
    if kind=="warnings":
        return [_row(WARNING_LABELS.get(item["warningType"], item["warningType"]),
                     item.get("exchange") or "종목 전체",
                     f"{item.get('startDate') or '시작일 미제공'} ~ {item.get('endDate') or '종료일 미제공'}")
                for item in data]
    if kind=="period-metrics":
        return _period_rows(data)
    if kind=="daily":
        if not data:
            return []
        days=sorted(data,key=lambda b:b["time"],reverse=True)
        fields=[("open","시가","원"),("high","고가","원"),("low","저가","원"),("close","종가(장중 현재가)","원"),("volume","거래량","주")]
        def day_label(bar):
            return datetime.fromtimestamp(bar["time"],KST).strftime("%Y-%m-%d")
        rows=_fields(days[0],fields,day_label(days[0]))
        if len(days)>1:
            previous = Decimal(str(days[1]["close"]))
            prior_day = day_label(days[1])
            rows.append(_row("전 거래일 종가",_number(previous,"원"),prior_day))
            if previous>0:
                difference = Decimal(str(days[0]["close"]))-previous
                sign = "+" if difference>0 else ""
                pct = difference/previous*100
                change = f"{sign}{_number(difference,'원')} ({pct:+.2f}%) · {prior_day} 종가 대비"
                rows.append(_row("전일 대비",change,day_label(days[0])))
        for day in days[1:6]:
            rows.append(_row("일별 종가 · 거래량",_number(day.get("close"),"원")+" · "+_number(day.get("volume"),"주"),day_label(day)))
        return rows
    if kind=="trades":
        return [_row(_date(t.get("timestamp"),seconds=True),_number(t.get("price"),"원")+" · "+_number(t.get("volume"),"주"),
                     _date(t.get("timestamp"),seconds=True)) for t in data[:20]]
    if kind=="orderbook":
        return _book(data)
    if kind=="price-limits":
        return _fields(data,[("upperLimitPrice","상한가","원"),("lowerLimitPrice","하한가","원")],
                       _date(data.get("timestamp"),seconds=True))
    records=data["records"]
    if not records: return []
    if kind=="investor-trading": return _investors(records)
    if kind=="program-trades": return _program(records)
    if kind=="credit-trades": return _credit(records)
    fields=SHORT_FIELDS if kind=="short-selling" else LENDING_FIELDS
    rows=_fields(records[0],fields,records[0]["date"])
    for record in records[1:5]:
        key,label,unit=fields[0] if kind=="short-selling" else fields[2]
        rows.append(_row("일별 "+label,_number(record.get(key),unit),record["date"]))
    return rows


async def _market_group(feed,symbol,kind,recent_daily):
    title,note=MARKET[kind]
    sample = market_data_source(feed) == "sample"
    source = QUOTE_SOURCE if sample else ("토스증권 Open API",TOSS_DOCS)
    if feed is None:
        return _group(title,source,note="토스증권 조회 키를 설정하면 실제 시장 데이터를 확인할 수 있습니다.",status="unavailable")
    try:
        async with asyncio.timeout(12):
            if kind in ("daily","period-metrics"):
                data=await recent_daily
                if kind=="period-metrics":
                    data=await _period_history(feed,symbol,data)
            else:
                data=await feed.stock_data(symbol,kind,count=15 if kind=="trades" else 5)
        rows=_market_rows(kind,data)
        empty_note = "현재 제공된 종목 유의사항이 없습니다." if kind=="warnings" else "제공된 기록이 없습니다."
        if sample:
            note = SAMPLE_NOTICE
            empty_note = "이 샘플에는 해당 항목의 거래 기록이 없습니다."
        return _group(title,source,rows,note=note if rows else empty_note)
    except FeedError as exc:
        return _group(title,source,note=str(exc),status="unavailable")
    except (httpx.HTTPError,ValueError,TypeError,KeyError,AttributeError,ArithmeticError,TimeoutError,RuntimeError):
        return _group(title,source,note="해당 항목의 조회를 완료하지 못했습니다. 잠시 후 다시 확인하세요.",status="unavailable")


async def activity_data(symbol,section,feed=None,*,listing=None):
    """Return independently dated groups. None of these records enter trading decisions."""
    if section not in ("news","trading","community") or (symbol not in COMPANIES and (not listing or listing.get("symbol") != symbol)):
        raise ValueError("지원하지 않는 종목 또는 정보 탭입니다.")
    name = COMPANIES[symbol][0] if symbol in COMPANIES else listing["name"]
    data_source = market_data_source(feed)
    key=(symbol,section,data_source,feed if section=="trading" else None)
    cached=_cache.get(key)
    if cached and cached[0]>time.monotonic():
        return cached[1]
    task=_pending.get(key)
    if task is None:
        task=asyncio.create_task(_fetch_section(symbol,section,feed,key,name))
        _pending[key]=task
        task.add_done_callback(lambda finished: _pending.pop(key,None))
    return await asyncio.shield(task)


async def _fetch_section(symbol,section,feed,key,name):
    data_source = market_data_source(feed)
    sample = data_source == "sample"
    stamp=datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST")
    if sample and section=="community":
        groups=[_group("종목 커뮤니티", None, [
            _row("실습 질문", "기업 발표의 대상 기간과 모의 시세의 기준일은 어떻게 다른가요?")],
            note="샘플 커뮤니티에서 사용할 토론 질문입니다.")]
        stamp = ""
    elif sample and section=="news":
        records = archived_sources("KR", symbol)
        rows = [dict(label=r["title"], value=r["text"], as_of=r["date"], url=r["url"]) for r in records]
        source = (ARCHIVE_KIND, records[0]["url"]) if records else None
        groups = [_group("기업 뉴스룸", source, rows, note="샘플에 보관한 기업 발표입니다." if records else NO_ARCHIVE)]
        stamp = max((r["date"] for r in records), default="")
    elif section=="community":
        link=f"https://www.tossinvest.com/stocks/A{symbol}/community"
        groups=[_group("종목 커뮤니티",("토스증권 종목 커뮤니티",link),
                       [{"label":name+" 커뮤니티","value":"토스증권에서 열기","url":link}],
                       note="토스증권 Open API는 커뮤니티 글을 제공하지 않습니다.",status="external")]
    elif section=="news":
        groups=await _news(symbol,name)
    else:
        recent_daily = asyncio.create_task(asyncio.wait_for(feed.candles(symbol,6,interval="1d"),timeout=9)) if feed else None
        # Pace requests within the provider's separate trading trends limit group.
        async def paced(index,kind):
            if feed and not sample and index>=2:
                await asyncio.sleep((index//2)*.35)
            return await _market_group(feed,symbol,kind,recent_daily)
        groups=await asyncio.gather(*(paced(index,kind) for index,kind in enumerate(MARKET)))
    result={"symbol":symbol,"section":section,"groups":groups,"as_of":stamp,
            "data_source":data_source,
            "note":SAMPLE_NOTICE if sample else "실제 종목 참고 정보 · 가격·공시의 기준 시점은 각 항목에 표시됩니다."}
    ttl=300 if section!="trading" else 15
    if any(g["status"]=="unavailable" for g in groups):
        ttl=min(ttl,15)
    if len(_cache)>=32:
        _cache.pop(next(iter(_cache)))
    _cache[key]=(time.monotonic()+ttl,result)
    return result
