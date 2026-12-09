"""Company research with dated filings and prices from the selected market feed."""
import asyncio
import json
import math
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from .activity import year_range
from trader.marketdata.feed import market_data_source
from trader.reports.sample_evidence import ARCHIVE_KIND, QUOTE_SOURCE, SAMPLE_NOTICE, archived_sources

FACTS = json.loads(Path(__file__).with_name('company_facts.json').read_text(encoding='utf-8'))
FY = '2025년 12월 결산'
Q3 = '2026년 3분기'
KST = ZoneInfo('Asia/Seoul')
TOSS = ['토스증권 Open API', 'https://openapi.tossinvest.com/openapi-docs/latest/api-reference/README.md']
KAKAO = {'name': '카카오', 'fy': {'sales': 8.0991, 'operating': 0.7320}, 'fy_multiples': {'per': 54.14, 'pbr': 2.36},
         'sources': {'filing': ['카카오 연간 실적 발표', 'https://www.kakaocorp.com/page/detail/11931'],
                     'broker': ['하나증권 인터넷 업종 보고서 · 카카오 71쪽',
                                'https://file.hanaw.com/download/research/FileServer/WEB/industry/industry/2026/05/19/IG_2H26.pdf#page=71']}}


def _row(label, value, as_of, source):
    return {'label': label, 'value': str(value), 'as_of': as_of, 'source': source[0]}


def _section(key, title, as_of, rows, note, sources, status='snapshot'):
    sources = dict((url, name) for name, url in sources)
    return {'id': key, 'title': title, 'status': status, 'as_of': as_of, 'note': note,
            'rows': rows, 'sources': [{'name': name, 'url': url} for url, name in sources.items()]}


def _won(value):
    return f'{value:,.0f}원'


def _amount(trillion):
    units = round(trillion * 10_000)
    whole, rest = divmod(units, 10_000)
    return f'{whole:,}조 {rest:,}억원' if whole else f'{rest:,}억원'


def _pct(num, denom):
    return f'{num / denom * 100:,.2f}%'


def _positive(value):
    try:
        num = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return num if math.isfinite(num) and num > 0 and not isinstance(value, bool) else None


def _quote_basis(quote, now):
    price = _positive(quote.get('lastPrice'))
    try:
        stamp = datetime.fromisoformat(quote['timestamp'].replace('Z', '+00:00'))
        if price and stamp.tzinfo and timedelta(0) <= now - stamp <= timedelta(days=7):
            return price, stamp.astimezone(KST).strftime('%Y-%m-%d %H:%M:%S KST')
    except (KeyError, ValueError, TypeError, AttributeError, OverflowError):
        pass
    return None, ''


async def _market_info(symbol, feed):
    if feed is None:
        return {}, {}
    results = await asyncio.gather(feed.stock_data(symbol, 'stocks'), feed.stock_data(symbol, 'prices'),
                                   return_exceptions=True)
    def matching(items):
        if isinstance(items, list):
            return next((r for r in items if isinstance(r, dict) and r.get('symbol') == symbol
                         and r.get('currency') == 'KRW'), {})
        return {}
    return matching(results[0]), matching(results[1])


def _performance(data):
    fy, quarter, src = data['fy'], data['q3'], data['sources']
    annual, interim = src['filing'], src['quarter']
    financial_rows = []
    for period, item, source in [('2026-09-30', quarter, src['balance']), ('2025-12-31', fy, annual)]:
        financial_rows.extend(_row(title, _amount(item[key]), period, source) for key, title in
                              [('assets', '자산총계'), ('liabilities', '부채총계'), ('equity', '자본총계')])
        financial_rows.append(_row('부채비율', _pct(item['liabilities'], item['equity']), period, source))
    financial = _section('financials', '재무', '2026-09-30', financial_rows,
                         '연결 기준입니다. 부채비율은 부채총계를 자본총계로 나눠 계산했습니다.', [src['balance'], annual])
    q_net_src = src.get('interim', interim)
    rows = []
    for period, item, source, net_source in [(Q3, quarter, interim, q_net_src), (FY, fy, annual, annual)]:
        rows.extend([_row(title, _amount(item[key]), period, net_source if key == 'net' else source)
                     for key, title in [('sales','매출액'), ('operating','영업이익'), ('net','당기순이익')]])
        rows.extend([_row('영업이익률', _pct(item['operating'], item['sales']), period, source),
                     _row('순이익률', _pct(item['net'], item['sales']), period, net_source)])
    rows.extend([_row('직전 분기 매출액', _amount(quarter['q2_sales']), '2026년 2분기', interim),
                 _row('직전 분기 영업이익', _amount(quarter['q2_operating']), '2026년 2분기', interim)])
    return financial, _section('earnings', '실적', Q3, rows, '분기는 해당 3개월, 연간은 12개월의 연결 실적입니다.',
                               [interim, q_net_src, annual])


def _peers(data):
    other = FACTS.get(data['peer'], KAKAO)
    rows, sources = [], []
    for company in [data, other]:
        actual = company['fy']
        source = company['sources']['filing']
        sources.append(source)
        rows.extend([_row(f"{company['name']} · {key}", value, FY, source) for key, value in [
            ('매출액', _amount(actual['sales'])), ('영업이익', _amount(actual['operating'])),
            ('영업이익률', _pct(actual['operating'], actual['sales']))]])
        valuation_source = company['sources']['broker']
        sources.append(valuation_source)
        for metric, value in company['fy_multiples'].items():
            rows.append(_row(f"{company['name']} · {metric.upper()}", f'{value:.2f}배', FY, valuation_source))
    note = ('검색·콘텐츠·커머스 등 사업이 겹치는 국내 플랫폼 기업의 연결 실적입니다.' if other is KAKAO else
            '메모리 사업이 겹치는 두 기업의 연결 실적입니다. 삼성전자에는 스마트폰·가전 등도 포함됩니다.')
    return _section('peers', '동종 업계 비교', FY, rows, note + ' PER·PBR은 증권사가 2025년 결산 기준으로 발표한 배수입니다.', sources)


def _listed_company(listing, stock, price, date, extrema, now, *, sample=False):
    symbol = listing['symbol']
    checked = now.date()
    source = QUOTE_SOURCE if sample else TOSS
    shares = _positive(stock.get('sharesOutstanding'))
    rows = [_row('종목명', listing['name'], '', source), _row('종목코드', symbol, '', source),
            _row('상장 시장', listing['market'], '', source)]
    types = {'STOCK':'주식', 'REIT':'리츠', 'FOREIGN_STOCK':'외국 주권', 'DEPOSITARY_RECEIPT':'예탁증서',
             'INFRASTRUCTURE_FUND':'인프라 펀드', 'FOREIGN_ETF':'해외 ETF', 'STOCK_WARRANTS':'신주인수권'}
    kind = listing['securityType']
    if kind:
        rows.append(_row('종목 유형', types.get(kind, kind), '', source))
    if price:
        rows.append(_row('최근 체결가', _won(price), date, source))
        if shares and shares.is_integer():
            rows.append(_row('시가총액 (가격 × 발행수량)', _amount(price * shares / 10**12), date, source))
    else:
        rows.append(_row('최근 체결가', '샘플 시세 미확인' if sample else '토스 시세 미확인', '', source))
    rows.extend(extrema)
    if shares and shares.is_integer():
        rows.append(_row('발행수량', f'{shares:,.0f}', checked.isoformat(), source))
    for field, label in [('englishName', '영문명'), ('listDate', '상장일'), ('isinCode', '국제증권식별번호')]:
        if stock.get(field):
            rows.append(_row(label, stock[field], checked.isoformat(), source))
    if sample:
        overview = _section('overview', '주요 정보', date or '', rows, SAMPLE_NOTICE, [source],
                            'quote' if price and date else 'directory')
        sections = [overview]
        for doc in archived_sources('KR', symbol):
            release = (doc['title'], doc['url'])
            sections.append(_section('earnings', '실적', doc['date'],
                                     [_row(doc['title'], doc['text'], doc['date'], release)],
                                     ARCHIVE_KIND, [release]))
        return {'symbol': symbol, 'as_of': date or '', 'data_source': 'sample', 'sections': sections}
    analytics = ['토스증권 종목정보', f'https://www.tossinvest.com/stocks/A{symbol}/analytics']
    sources = [TOSS, analytics]
    if kind in ('STOCK', 'REIT', 'FOREIGN_STOCK', 'DEPOSITARY_RECEIPT'):
        sources.append(['DART 회사별 공시', f'https://dart.fss.or.kr/dsab001/main.do?autoSearch=true&textCrpNm={symbol}'])
    note = '토스 종목 목록과 기본정보입니다. 세부 재무·투자지표는 종목정보 원문에서 확인할 수 있습니다.'
    return {'symbol': symbol, 'as_of': date or '', 'data_source': 'toss', 'sections': [
        _section('overview', '주요 정보', date or '', rows, note, sources, 'quote' if price and date else 'directory')]}


async def company_data(symbol, feed=None, *, listing=None):
    if symbol not in FACTS and (not listing or listing.get('symbol') != symbol):
        raise ValueError('지원하지 않는 종목입니다.')
    (stock, quote), ranges = await asyncio.gather(_market_info(symbol, feed), year_range(feed, symbol))
    now = datetime.now(KST)
    price, price_date = _quote_basis(quote, now)
    data_source = market_data_source(feed)
    sample = data_source == 'sample'
    source = QUOTE_SOURCE if sample else TOSS
    extrema = [_row(row['label'], row['value'], row['as_of'], source) for row in ranges]
    if symbol not in FACTS:
        return _listed_company(listing, stock, price, price_date, extrema, now, sample=sample)
    data = FACTS[symbol]
    fy, rep, src = data['fy'], data['report'], data['sources']
    shares = _positive(stock.get('sharesOutstanding'))
    has_shares = shares is not None and shares.is_integer()
    checked = now.strftime('%Y-%m-%d 조회')
    missing = '샘플 시세 미확인' if sample else '토스 시세 미확인'
    cap = _row('시가총액', '발행주식수 미확인' if price else missing, price_date, source)
    if price and has_shares:
        cap = _row('시가총액 (보통주 추산)', _amount(price * shares / 10**12), price_date, source)
    book_src = src.get('book', src['broker'])
    overview = [cap, _row('PER', f"{price / fy['eps']:,.2f}배" if price else missing, price_date, source),
                _row('PBR', f"{price / fy['bps']:,.2f}배" if price else missing, price_date, source),
                _row('EPS (기본주당순이익)', _won(fy['eps']), FY, src['filing']),
                _row('계산 기준 주가', _won(price) if price else missing, price_date, source),
                _row('BPS (주당순자산)', _won(fy['bps']), FY, book_src),
                _row('기업명', data['english'], '', src['filing']),
                _row('주요 사업', data['business'], Q3, src['quarter']),
                _row('상장 시장', stock.get('market') or 'KOSPI', checked if stock else '', source if stock else src['filing']),
                _row('유가증권시장 상장일', stock.get('listDate') or data['listed'], '',
                     source if stock.get('listDate') else src.get('listing', src['filing']))]
    if has_shares:
        overview.append(_row('발행주식수 (해당 종목)', f'{shares:,.0f}주', checked, source))
    if stock.get('isinCode'):
        overview.append(_row('국제증권식별번호', stock['isinCode'], checked, source))
    if isinstance(stock.get('isCommonShare'), bool):
        overview.append(_row('주식 종류', '보통주' if stock['isCommonShare'] else '우선주', checked, source))
    listing = {'ACTIVE': '상장', 'DELISTED': '상장 폐지', 'SCHEDULED': '상장 예정'}.get(stock.get('status'))
    if listing:
        overview.append(_row('상장 상태', listing, checked, source))
    detail = stock.get('koreanMarketDetail')
    if isinstance(detail, dict):
        for key, label, yes, no in [
            ('nxtSupported', '넥스트레이드(NXT) 거래', '지원', '미지원'),
            ('krxTradingSuspended', '한국거래소 거래정지', '정지', '해당 없음'),
            ('nxtTradingSuspended', '넥스트레이드 거래정지', '정지', '해당 없음'),
            ('liquidationTrading', '정리매매', '진행 중', '해당 없음'),
        ]:
            flag = detail.get(key)
            if flag is None and key == 'nxtTradingSuspended' and detail.get('nxtSupported') is False:
                value = '거래 미지원'
            else:
                value = {True: yes, False: no}.get(flag, '미제공') if isinstance(flag, bool) else '미제공'
            overview.append(_row(label, value, checked, source))
    overview.extend(extrema)
    overview.append(_row('외국인 보유비중 (보고서 기준)', f"{rep['foreign']:.2f}%", rep['price_date'], src['broker']))
    basis = ('토스 최근 체결가를 반영했습니다.' if price else '최근 7일 이내의 토스 체결가를 확인할 수 없습니다.')
    if sample:
        basis = SAMPLE_NOTICE
    overview_sources = [source, src['filing'], src['quarter'], src.get('listing', src['filing']), book_src, src['broker']]
    main = _section('overview', '주요 정보', price_date or checked, overview, basis +
                    ' PER은 기준 주가 ÷ 2025년 기본 EPS, PBR은 기준 주가 ÷ 2025년 리서치 BPS입니다.',
                    overview_sources, 'quote' if price else 'snapshot')
    financial, earnings = _performance(data)
    previous_source = src['filing'] if symbol == '000660' else src['dividend']
    dividend_rows = [
        _row('연간 주당 현금배당금 (DPS)', _won(fy['dps']), FY, src['dividend']),
        _row('전년도 주당 현금배당금', _won(data['prior_dps']), '2024년 12월 결산', previous_source),
        _row('현금배당수익률', _pct(fy['dps'], price) if price else missing, price_date, source),
        _row('계산 기준 주가', _won(price) if price else missing, price_date, source)]
    if 'dps' in data['q3']:
        dividend_rows.insert(0, _row('분기 주당 현금배당금', _won(data['q3']['dps']), Q3, src['quarter']))
    dividend = _section('dividends', '배당', Q3 if 'dps' in data['q3'] else FY, dividend_rows,
        '보통주 세전 기준입니다. 수익률은 2025년 연간 현금배당금을 표시된 기준 주가로 나눠 계산했습니다.',
        [src['dividend'], previous_source, src['quarter'], source])
    analysts = _section('analysts','애널리스트 분석',rep['date'],[
        _row(label, value, rep['date'], src['broker']) for label, value in [
            ('발간 증권사', rep['broker']), ('투자의견', rep['rating']), ('해당 증권사 목표주가', _won(rep['target'])),
            ('2026년 영업이익 추정 · 해당 증권사', _amount(rep['forecast_op'])),
            ('2026년 영업이익 추정 · 보고서 인용 컨센서스', _amount(rep['consensus_op']))]],
        '목표주가는 표시된 증권사 한 곳의 발간일 기준 의견입니다. 컨센서스는 해당 보고서에 수록된 영업이익 전망 집계입니다.',
        [src['broker'], ['FnGuide 종목별 최신 컨센서스', f'https://comp.wisereport.co.kr/company/c1050001.aspx?cmp_cd={symbol}']])
    return {'symbol':symbol, 'as_of':price_date or checked, 'data_source':data_source,
            'sections':[main, financial, earnings, dividend, _peers(data), analysts]}
