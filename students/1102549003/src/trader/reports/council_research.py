"""On-demand company evidence from news, original pages and official filings."""
from __future__ import annotations

import asyncio
import io
import ipaddress
import os
import re
import time
import zipfile
from datetime import date, datetime, timezone
from urllib.parse import urlsplit
from xml.etree import ElementTree

import httpx

from .sample_evidence import NO_ARCHIVE, SAMPLE_NOTICE, archived_sources

_ID_CACHE: dict[str, tuple[float, dict]] = {}

# Preserve original source titles and amounts in both versions of a report.
_EN_NOTICES = {
    SAMPLE_NOTICE: "Prices and trading activity are simulated. Archived issuer documents are shown with their original publication dates.",
    NO_ARCHIVE: "The sample contains no official document for this instrument published before the observation date.",
    '가격 기준값을 확보하지 못해 시세 분석 범위가 제한됩니다.': 'No reference price was available for market analysis.',
    'Perplexity API 키가 없어 뉴스 검색을 건너뛰었습니다.': 'News search was skipped because the Perplexity API key was unavailable.',
    '이번 검색에서 확인할 뉴스 원문 주소를 찾지 못했습니다.': 'No original news article URL was found.',
    'Firecrawl API 키가 없어 원문 대신 검색 발췌를 표시합니다.': 'Only search excerpts were available because the Firecrawl API key was unavailable.',
    'SEC_USER_AGENT에 연락처를 설정하면 미국 공시를 조회할 수 있습니다.': 'Set a contact in SEC_USER_AGENT to retrieve US filings.',
    'SEC 공시 기업 매핑을 찾지 못했습니다.': 'No SEC issuer mapping was found for this symbol.',
    'OpenDART 기업 목록 파일 크기를 확인해 주세요.': 'Check the size of the OpenDART company list.',
    'OpenDART API 키가 없어 국내 재무 수치를 확인하지 못했습니다.': 'Korean financial data could not be verified because the OpenDART API key was unavailable.',
    'OpenDART의 종목-기업 코드를 확인하지 못했습니다.': 'No OpenDART issuer code was found for this symbol.',
    'OpenDART 재무공시 요청 상태를 확인해 주세요.': 'Check the status of the OpenDART filing request.',
    'Perplexity 뉴스 검색에 실패했습니다. 뉴스 근거가 부족합니다.': 'Perplexity news search failed. News coverage is limited.',
    '공식 공시 조회에 실패했습니다.': 'Official filings could not be retrieved.',
    '해당 기업에서 확인할 수 있는 공식 재무 계정을 찾지 못했습니다.': 'No financial statement items were found for this company.',
}

def english_report_notice(notice):
    suffix = ' — 원문 수집 실패, 검색 발췌만 확인했습니다.'
    if notice.endswith(suffix):
        return notice.removesuffix(suffix) + ' — Only the search excerpt could be verified.'
    match = re.fullmatch(r'SEC 공시를 확보하지 못해 Perplexity에서 찾은 자료 (\d+)건을 사용했습니다\. 뉴스에 나온 수치는 보도 기준입니다\.', notice)
    if match:
        return f'SEC filings were unavailable. Perplexity provided {match[1]} source(s). Financial figures from news articles are attributed to the reporting outlet.'
    return _EN_NOTICES.get(notice, notice)


def public_link(value):
    if not isinstance(value, str):
        return False
    try:
        url = urlsplit(value)
        host = (url.hostname or '').lower().rstrip('.')
        if url.scheme not in ('https', 'http') or url.username or url.password or '.' not in host:
            return False
        if host.endswith(('.local', '.localhost', '.internal', '.test')) or len(value) > 1800:
            return False
        try:
            return ipaddress.ip_address(host).is_global
        except ValueError:
            return bool(re.fullmatch(r'[a-z0-9.-]+', host))
    except ValueError:
        return False


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _source(kind, title, url, published, text):
    return dict(kind=kind, title=title, url=url, date=published or '', fetched_at=_now(), text=text)


async def _json(response):
    payload = (await response).raise_for_status()
    if len(payload.content) >= 1_000_000:
        return await asyncio.to_thread(payload.json)
    return payload.json()


async def research_news(client, market, symbol, name):
    key = os.getenv('PERPLEXITY_API_KEY')
    if not key:
        return [], ['Perplexity API 키가 없어 뉴스 검색을 건너뛰었습니다.']
    query = (f'{name} ({symbol}) 최근 실적 발표 기업 공시 주가 관련 뉴스' if market == 'KR'
             else f'{name} ({symbol}) recent earnings company announcements stock news')
    data = await _json(client.post('https://api.perplexity.ai/search',
                       headers={'Authorization':f'Bearer {key}'},
                       json={'query':query, 'max_results':5, 'search_recency_filter':'week'}))
    key = os.getenv('FIRECRAWL_API_KEY')
    sources, warnings, visited = [], [], set()
    for result in data.get('results', []):
        url = result.get('url', '')
        if not public_link(url) or url in visited:
            continue
        visited.add(url)
        title = str(result.get('title') or url)[:300]
        excerpt = str(result.get('snippet') or result.get('text') or '')[:3500]
        kind = '뉴스 검색 발췌 · 원문 미확인'
        if key:
            try:
                page = await _json(client.post('https://api.firecrawl.dev/v2/scrape',
                    headers={'Authorization':f'Bearer {key}'},
                    json={'url':url, 'formats':['markdown'], 'onlyMainContent':True, 'timeout':14000}))
                markdown = (page.get('data') or {}).get('markdown')
                if not markdown or not markdown.strip():
                    raise ValueError('empty extraction')
                excerpt, kind = markdown.strip()[:4200], '뉴스 원문'
            except (httpx.HTTPError, ValueError, TypeError):
                warnings.append(f'{title} — 원문 수집 실패, 검색 발췌만 확인했습니다.')
        if excerpt:
            sources.append(_source(kind,title,url,result.get('date'),excerpt))
        if len(visited) >= 3:
            break
    if not visited:
        warnings.append('이번 검색에서 확인할 뉴스 원문 주소를 찾지 못했습니다.')
    elif not key:
        warnings.append('Firecrawl API 키가 없어 원문 대신 검색 발췌를 표시합니다.')
    return sources, warnings


def _cached(key):
    item = _ID_CACHE.get(key)
    return item[1] if item and time.monotonic() - item[0] < 86400 else None


async def sec_financials(client, symbol):
    agent = os.getenv('SEC_USER_AGENT', '').strip()
    if not agent:
        raise ValueError('SEC_USER_AGENT에 연락처를 설정하면 미국 공시를 조회할 수 있습니다.')
    headers = {'User-Agent':agent, 'Accept':'application/json'}
    directory = _cached('sec')
    if directory is None:
        data = await _json(client.get('https://www.sec.gov/files/company_tickers.json',headers=headers))
        directory = {row['ticker']:str(row['cik_str']) for row in data.values()}
        _ID_CACHE['sec'] = time.monotonic(), directory
    cik = directory.get(symbol.upper().replace('.', '-'))
    if not cik:
        raise ValueError('SEC 공시 기업 매핑을 찾지 못했습니다.')
    company = await _json(client.get(f'https://data.sec.gov/api/xbrl/companyfacts/CIK{int(cik):010d}.json',
                                     headers=headers))
    facts = company.get('facts',{})
    tags = {
        '매출':('RevenueFromContractWithCustomerExcludingAssessedTax','Revenues','SalesRevenueNet','Revenue'),
        '영업이익':('OperatingIncomeLoss','ProfitLossFromOperatingActivities'),
        '순이익':('NetIncomeLoss','ProfitLoss'),
        '자산총계':('Assets',), '부채총계':('Liabilities',),
    }
    sources = []
    for label, candidates in tags.items():
        entries = []
        for namespace in ('us-gaap','ifrs-full'):
            for tag in candidates:
                units = facts.get(namespace,{}).get(tag,{}).get('units',{})
                for currency, rows in units.items():
                    if not re.fullmatch('[A-Z]{3}',currency):
                        continue
                    for row in rows:
                        if row.get('form') in ('10-Q','10-K','20-F','40-F','10-Q/A','10-K/A','20-F/A') and row.get('end') and row.get('filed') and row.get('accn') and isinstance(row.get('val'), (int, float)):
                            entries.append((row,currency))
        if not entries:
            continue
        # Among observations for the newest period prefer the shortest disclosed interval.
        row, unit = max(entries,key=lambda item:(item[0]['end'],item[0]['filed'],item[0].get('start','')))
        period = f"{row['start']} ~ {row['end']}" if row.get('start') else row['end']
        accession = row['accn']
        url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-','')}/{accession}-index.htm"
        sources.append(_source('SEC 재무공시',f"{symbol} {row['form']} · {label}",url,row['filed'],
                       f"{label} {row['val']:,} {unit} · 대상 기간 {period} · 제출일 {row['filed']}"))
    return sources


_DART_ACCOUNTS = {'매출액', '수익(매출액)', '영업수익', '영업이익', '영업이익(손실)',
                  '당기순이익', '당기순이익(손실)', '자산총계', '부채총계'}


def _dart_directory(payload):
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        member = archive.getinfo('CORPCODE.xml')
        if member.file_size > 80_000_000:
            raise ValueError('OpenDART 기업 목록 파일 크기를 확인해 주세요.')
        root = ElementTree.fromstring(archive.read(member))
    mapping = {}
    for row in root.findall('list'):
        stock = (row.findtext('stock_code') or '').strip()
        if stock:
            mapping[stock] = (row.findtext('corp_code') or '').strip()
    return mapping


async def dart_financials(client, symbol):
    key = os.getenv('OPENDART_API_KEY')
    if not key:
        raise ValueError('OpenDART API 키가 없어 국내 재무 수치를 확인하지 못했습니다.')
    directory = _cached('dart')
    if directory is None:
        response = await client.get('https://opendart.fss.or.kr/api/corpCode.xml',params={'crtfc_key':key})
        response.raise_for_status()
        directory = await asyncio.to_thread(_dart_directory,response.content)
        _ID_CACHE['dart'] = time.monotonic(),directory
    corp = directory.get(symbol)
    if not corp:
        raise ValueError('OpenDART의 종목-기업 코드를 확인하지 못했습니다.')
    for year in range(date.today().year, date.today().year - 3, -1):
        data = await _json(client.get('https://opendart.fss.or.kr/api/fnlttSinglAcnt.json',
                    params={'crtfc_key':key,'corp_code':corp,'bsns_year':year,'reprt_code':'11011'}))
        if data.get('status') == '013':
            continue
        if data.get('status') != '000':
            raise ValueError('OpenDART 재무공시 요청 상태를 확인해 주세요.')
        rows = data.get('list') or []
        group = 'CFS' if any(r.get('fs_div')=='CFS' for r in rows) else 'OFS'
        sources = []
        for row in rows:
            label = row.get('account_nm','').strip()
            receipt = row.get('rcept_no','')
            if (row.get('fs_div') != group or label not in _DART_ACCOUNTS or
                not re.fullmatch(r'\d{14}',receipt) or not row.get('thstrm_amount')):
                continue
            published = f'{receipt[:4]}-{receipt[4:6]}-{receipt[6:8]}'
            period = row.get('thstrm_dt') or str(year)
            text = f"{year} 사업연도 {'연결' if group=='CFS' else '별도'} {label} {row['thstrm_amount']} {row.get('currency','KRW')} · 기준 {period}"
            sources.append(_source('OpenDART 재무공시',f'{year} 사업보고서 · {label}',
                           f'https://dart.fss.or.kr/dsaf001/main.do?rcpNo={receipt}',published,text))
        if sources:
            return sources[:6]
    return []


async def gather_sources(market, symbol, name, *, data_source="toss", as_of=None):
    if data_source == "sample":
        evidence = archived_sources(market, symbol, as_of=as_of)
        return evidence, [SAMPLE_NOTICE] if evidence else [SAMPLE_NOTICE, NO_ARCHIVE]
    if data_source != "toss":
        raise ValueError("지원하지 않는 리포트 자료 소스입니다.")
    async with httpx.AsyncClient(timeout=httpx.Timeout(20,connect=6)) as client:
        finances = dart_financials if market=='KR' else sec_financials
        news, filings = await asyncio.gather(research_news(client,market,symbol,name),finances(client,symbol),
                                            return_exceptions=True)
    evidence, warnings = [], []
    if isinstance(news, Exception):
        warnings.append('Perplexity 뉴스 검색에 실패했습니다. 뉴스 근거가 부족합니다.')
    else:
        evidence, warnings = news
    if isinstance(filings, Exception):
        # Never expose HTTP exception URLs, which can contain the OpenDART key.
        warnings.append(str(filings) if type(filings) is ValueError and str(filings).startswith(('SEC','OpenDART'))
                        else '공식 공시 조회에 실패했습니다.')
    elif not filings:
        warnings.append('해당 기업에서 확인할 수 있는 공식 재무 계정을 찾지 못했습니다.')
    else:
        evidence.extend(filings)
    if market == 'US' and (isinstance(filings, Exception) or not filings) and evidence:
        warnings.append(f'SEC 공시를 확보하지 못해 Perplexity에서 찾은 자료 {len(evidence)}건을 사용했습니다. 뉴스에 나온 수치는 보도 기준입니다.')
    return evidence, warnings
