"""Dated issuer material bundled for research alongside simulated market prices."""
from datetime import date
from typing import NamedTuple


QUOTE_SOURCE = ("Ticklab 샘플 시세", "")
SAMPLE_NOTICE = "시세와 거래 기록은 샘플로 생성한 모의 값입니다. 기업 자료에는 공식 원문의 발행일을 표시합니다."
NO_ARCHIVE = "이 종목에 대해 기준일 이전에 발표된 공식 자료가 샘플에 없습니다."
ARCHIVE_KIND = "보관된 공식 자료"


class Publication(NamedTuple):
    date: str
    title: str
    url: str
    text: str


_KR = {
    "005930": Publication(
        "2025-01-31", "삼성전자 2024년 연간·4분기 실적",
        "https://news.samsung.com/global/samsung-electronics-announces-fourth-quarter-and-fy-2024-results",
        "삼성전자의 2024년 연결 매출은 300.9조 원, 영업이익은 32.7조 원이었다. "
        "같은 해 4분기 매출은 75.8조 원, 영업이익은 6.5조 원이었다."),
    "000660": Publication(
        "2025-01-23", "SK하이닉스 2024년 경영실적",
        "https://news.skhynix.co.kr/business-results-2024/",
        "SK하이닉스는 2024년 매출 66조 1,930억 원과 영업이익 23조 4,673억 원을 발표했다. "
        "회사는 HBM과 기업용 SSD 판매 증가를 배경으로 들었다."),
    "035420": Publication(
        "2025-02-07", "NAVER 2024년 연간·4분기 실적",
        "https://www.navercorp.com/media/pressReleasesDetail?seq=32263",
        "네이버의 2024년 연간 매출은 10조 7,377억 원으로 전년보다 11.0% 증가했다. "
        "4분기 매출은 2조 8,856억 원, 영업이익은 5,420억 원이었다."),
    "035720": Publication(
        "2025-02-13", "카카오 2024년 연결 실적",
        "https://www.kakaocorp.com/page/detail/11465?lang=KOR",
        "카카오는 2024년 연결 매출 7조 8,738억 원과 영업이익 4,915억 원을 발표했다. "
        "연결 매출은 전년보다 4.2% 증가했다."),
    "005380": Publication(
        "2025-01-23", "현대자동차 2024년 4분기 경영실적",
        "https://www.hyundaimotorgroup.com/ko/amp/CONT0000000000168675",
        "현대자동차는 2024년 4분기 연결 매출 46조 6,237억 원과 영업이익 2조 8,222억 원을 기록했다. "
        "같은 기간 도매 판매량은 106만 6,239대였다."),
    "035900": Publication(
        "2025-12-08", "JYP엔터테인먼트 사업별 매출 자료",
        "https://recruit.jype.com/ko/news/18",
        "JYP엔터테인먼트는 2024년 매출 가운데 MD가 1,326억 원, 공연이 1,036억 원, "
        "음원이 646억 원이었다고 밝혔다. 각 숫자는 해당 사업의 연간 매출이다."),
    "041510": Publication(
        "2025-02-10", "에스엠엔터테인먼트 2024년 4분기 경영실적",
        "https://cdn2.smentertainment.com/wp-content/uploads/2025/02/4Q24_ScriptKOR_%EC%8B%A4%EC%A0%81_250210_vF.pdf",
        "에스엠엔터테인먼트의 2024년 4분기 연결 매출은 2,738억 원, 영업이익은 339억 원이었다. "
        "회사는 콘서트와 상품·라이선싱 매출 증가, 드라마 제작 확대를 매출 증가 요인으로 설명했다."),
    "086520": Publication(
        "2024-11-01", "에코프로 2024년 3분기 연결 실적",
        "https://www.ecopro.co.kr/sub0401/view/page/9/view/id/1359/sub010401/id/1668",
        "에코프로는 2024년 3분기에 연결 매출 5,943억 원과 영업손실 1,088억 원을 기록했다. "
        "연결 매출은 직전 분기보다 31% 감소했다."),
}

_US = {
    "AAPL": Publication(
        "2024-10-31", "Apple fiscal Q4 2024 results",
        "https://www.apple.com/newsroom/2024/10/apple-reports-fourth-quarter-results/",
        "Apple recorded USD 94.9 billion in sales for the quarter ending September 28, 2024, "
        "a 6% increase from the same quarter a year earlier."),
    "NVDA": Publication(
        "2025-02-26", "NVIDIA fiscal 2025 results",
        "https://nvidianews.nvidia.com/news/nvidia-announces-financial-results-for-fourth-quarter-and-fiscal-2025",
        "NVIDIA reported USD 130.5 billion in fiscal 2025 revenue, up 114% year over year. "
        "The quarter ending January 26, 2025 accounted for USD 39.3 billion."),
    "MSFT": Publication(
        "2025-07-30", "Microsoft fiscal Q4 2025 results",
        "https://www.microsoft.com/en-us/Investor/earnings/fy-2025-Q4/press-release-webcast",
        "Microsoft attributed USD 46.7 billion of revenue to Microsoft Cloud in the quarter ending "
        "June 30, 2025. That measure grew 27% from the corresponding quarter of fiscal 2024."),
    "TSLA": Publication(
        "2025-01-30", "Tesla 2024 Form 10-K",
        "https://www.sec.gov/Archives/edgar/data/1318605/000162828025003063/tsla-20241231.htm",
        "Tesla reported total 2024 revenue of USD 97.69 billion. Net income attributable to common "
        "shareholders was USD 7.09 billion for the year ending December 31, 2024."),
    "AMZN": Publication(
        "2025-02-06", "Amazon 2024 earnings release filed with the SEC",
        "https://www.sec.gov/Archives/edgar/data/1018724/000101872425000002/amzn-20241231xex991.htm",
        "Amazon's net sales grew from USD 574.8 billion in 2023 to USD 638.0 billion in 2024, "
        "an 11% annual increase."),
    "GOOGL": Publication(
        "2025-02-04", "Alphabet Q4 and full-year 2024 results",
        "https://s206.q4cdn.com/479360582/files/doc_financials/2024/q4/2024q4-alphabet-earnings-release.pdf",
        "Alphabet reported 2024 revenue of USD 350.018 billion, compared with USD 307.394 billion "
        "in 2023. Revenue in the last quarter of 2024 was USD 96.469 billion."),
    "META": Publication(
        "2025-01-29", "Meta full-year 2024 results",
        "https://investor.atmeta.com/investor-news/press-release-details/2025/Meta-Reports-Fourth-Quarter-and-Full-Year-2024-Results/",
        "Meta recorded USD 164.50 billion in revenue for 2024, 22% above 2023. The fourth quarter "
        "accounted for USD 48.39 billion."),
    "INTC": Publication(
        "2025-01-30", "Intel Q4 and full-year 2024 results",
        "https://www.intc.com/news-events/press-releases/detail/1726/intel-reports-fourth-quarter-and-full-year-2024-financial",
        "Intel's net revenue fell 2% year over year to USD 53.1 billion in 2024. Fourth-quarter "
        "revenue was USD 14.3 billion, down 7% from a year earlier."),
    "AMD": Publication(
        "2025-02-04", "AMD full-year 2024 results",
        "https://ir.amd.com/news-events/press-releases/detail/1236/amd-reports-fourth-quarter-and-full-year-2024-financial-results",
        "AMD's 2024 GAAP results included revenue of USD 25.8 billion, operating income of "
        "USD 1.9 billion and net income of USD 1.6 billion."),
    "AVGO": Publication(
        "2024-12-12", "Broadcom fiscal 2024 results",
        "https://investors.broadcom.com/news-releases/news-release-details/broadcom-inc-announces-fourth-quarter-and-fiscal-year-2024",
        "Broadcom reported USD 51.6 billion in revenue for the fiscal year ending November 3, 2024. "
        "Of that, USD 30.1 billion came from semiconductors and USD 21.5 billion from infrastructure software."),
    "SPY": Publication(
        "2023-01-26", "State Street marks thirty years of SPY",
        "https://investors.statestreet.com/investor-news-events/press-releases/news-details/2023/State-Street-Global-Advisors-SPDR-SP-500-ETF-Trust-Celebrates-its-30-Year-Anniversary/default.aspx",
        "State Street identified January 22, 1993 as SPY's launch date. SPY is an exchange-traded fund "
        "designed to track the S&P 500."),
    "QQQ": Publication(
        "2025-12-22", "Invesco QQQ summary prospectus",
        "https://www.sec.gov/Archives/edgar/data/1067839/000110465925123275/tm2529177d5_497k.htm",
        "The prospectus identifies the Nasdaq-100 as QQQ's target index. The stated tracking objective "
        "applies before fund fees and expenses."),
    "DIA": Publication(
        "2025-02-25", "SPDR Dow Jones Industrial Average ETF Trust prospectus",
        "https://www.sec.gov/Archives/edgar/data/1041130/000119312525034807/d909573d485bpos.htm",
        "The prospectus identifies DIA as a fund tracking the Dow Jones Industrial Average. The trust "
        "began operating on January 14, 1998."),
}


def archived_sources(market, symbol, *, as_of=None):
    """Return independent source records. Publication times are known only to the day."""
    record = {"KR": _KR, "US": _US}.get(market, {}).get(symbol)
    cutoff = as_of or date.today().isoformat()
    if not record or record.date >= cutoff:
        return []
    return [dict(**record._asdict(), kind=ARCHIVE_KIND, provenance="bundled", fetched_at="", market=market, symbol=symbol)]
