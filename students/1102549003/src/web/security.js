/* Public company and market context for the selected instrument, outside the simulation. */
(() => {
    "use strict";
    const researchTerms = {
        "Ticklab 샘플 시세": "Ticklab sample quotes",
        "샘플 시세 미확인": "Sample quote unavailable",
        "샘플 일봉 미확인": "Sample daily bars unavailable",
        "보관된 공식 자료": "Archived issuer material",
        "시세와 거래 기록은 샘플로 생성한 모의 값입니다.": "Prices and trading activity are simulated.",
        "기업 자료에는 공식 원문의 발행일을 표시합니다.": "Issuer documents show their original publication dates.",
        "이 샘플에는 해당 항목의 거래 기록이 없습니다.": "The sample contains no trading records for this item.",
        "샘플 커뮤니티에서 사용할 토론 질문입니다.": "Discussion prompt for the sample community.",
        "실습 질문": "Practice question",
        "기업 발표의 대상 기간과 모의 시세의 기준일은 어떻게 다른가요?": "How does the period covered by the company announcement compare with the date of the simulated quote?",
        "샘플에 보관한 기업 발표입니다.": "Company announcement archived with the sample.",
        "차트 · 호가": "Chart & order book",
        "종목정보": "Company information",
        "뉴스 · 공시": "News & filings",
        "거래현황": "Trading activity",
        "커뮤니티": "Community",
        "주요 정보": "Overview",
        "재무": "Financials",
        "실적": "Earnings",
        "배당": "Dividends",
        "동종 업계 비교": "Peer comparison",
        "애널리스트 분석": "Analyst research",
        "시가총액": "Market cap",
        "시가총액 (보통주 추산)": "Market cap (estimated common equity)",
        "시가총액 (가격 × 발행수량)": "Market cap (price × shares outstanding)",
        "토스 시세 미확인": "Toss quote unavailable",
        "발행주식수 미확인": "Shares outstanding unavailable",
        "EPS (기본주당순이익)": "Basic EPS",
        "BPS (주당순자산)": "Book value per share",
        "계산 기준 주가": "Reference price",
        "기업명": "Company",
        "주요 사업": "Business",
        "상장 시장": "Exchange",
        "유가증권시장 상장일": "KOSPI listing date",
        "발행주식수 (해당 종목)": "Shares outstanding",
        "국제증권식별번호": "ISIN",
        "주식 종류": "Share class",
        "보통주": "Common shares",
        "우선주": "Preferred shares",
        "상장": "Listed",
        "상장 폐지": "Delisted",
        "상장 예정": "Pending listing",
        "상장 상태": "Listing status",
        "넥스트레이드(NXT) 거래": "Nextrade (NXT) trading",
        "한국거래소 거래정지": "KRX trading halt",
        "넥스트레이드 거래정지": "NXT trading halt",
        "정리매매": "Liquidation trading",
        "정지": "Halted",
        "해당 없음": "Not applicable",
        "진행 중": "In progress",
        "미제공": "Unavailable",
        "미집계": "Not reported",
        "지원": "Supported",
        "미지원": "Unsupported",
        "거래 미지원": "Trading unavailable",
        "외국인 보유비중 (보고서 기준)": "Foreign ownership (as reported)",
        "종목명": "Stock name",
        "종목코드": "Symbol",
        "상장일": "Listing date",
        "영문명": "English name",
        "발행수량": "Shares issued",
        "최근 체결가": "Last trade price",
        "종목 유형": "Security type",
        "주식": "Stock",
        "리츠": "REIT",
        "외국 주권": "Foreign stock",
        "예탁증서": "Depositary receipt",
        "인프라 펀드": "Infrastructure fund",
        "해외 ETF": "Foreign ETF",
        "신주인수권": "Stock warrant",
        "자산총계": "Total assets",
        "부채총계": "Total liabilities",
        "자본총계": "Total equity",
        "부채비율": "Debt-to-equity ratio",
        "매출액": "Revenue",
        "영업이익": "Operating profit",
        "당기순이익": "Net income",
        "영업이익률": "Operating margin",
        "순이익률": "Net margin",
        "직전 분기 매출액": "Previous quarter revenue",
        "직전 분기 영업이익": "Previous quarter operating profit",
        "연간 주당 현금배당금 (DPS)": "Annual cash dividend per share",
        "전년도 주당 현금배당금": "Prior-year cash dividend per share",
        "분기 주당 현금배당금": "Quarterly cash dividend per share",
        "현금배당수익률": "Cash dividend yield",
        "발간 증권사": "Brokerage",
        "투자의견": "Rating",
        "해당 증권사 목표주가": "Broker target price",
        "2026년 영업이익 추정": "2026 operating profit estimate",
        "해당 증권사": "Reporting brokerage",
        "보고서 인용 컨센서스": "Consensus cited in report",
        "52주 최고가": "52-week high",
        "52주 최저가": "52-week low",
        "토스 일봉 미확인": "Daily bars from Toss unavailable",
        "이력 부족 (52주)": "Insufficient 52-week history",
        "이력 부족 (20거래일)": "Fewer than 20 trading days of history",
        "이력 부족": "Insufficient history",
        "비교 종가 미집계": "Reference close unavailable",
        "직전 20거래일 평균 거래량": "Average volume over the prior 20 sessions",
        "일별 시세와 거래량": "Daily prices and volume",
        "기간별 투자 지표": "Historical performance",
        "최근 시장 체결": "Recent market trades",
        "매도·매수 호가": "Order book",
        "가격 제한": "Price limits",
        "종목 유의사항": "Exchange notices",
        "언론 보도": "Press coverage",
        "기업 뉴스룸": "Company newsroom",
        "전자공시": "Regulatory filings",
        "종목 커뮤니티": "Stock community",
        "토스증권 종목 커뮤니티": "Toss stock community",
        "토스증권에서 열기": "Open on Toss Securities",
        "토스증권 Open API": "Toss Securities Open API",
        "토스증권 종목정보": "Toss Securities company information",
        "DART 회사별 공시": "DART company filings",
        "금융감독원 DART": "Korean FSS DART",
        "Google 뉴스": "Google News",
        "FnGuide 종목별 최신 컨센서스": "FnGuide analyst consensus",
        "종목 전체": "All exchanges",
        "시작일 미제공": "Start date unavailable",
        "종료일 미제공": "End date unavailable",
        "투자자별 매매": "Trading by investor type",
        "프로그램 매매": "Program trading",
        "공매도": "Short selling",
        "신용거래": "Margin trading",
        "대차거래": "Securities lending",
        "단기과열": "Short-term overheating",
        "투자경고": "Investment warning",
        "투자위험": "Investment risk",
        "정적·동적 변동성 완화장치 발동": "Static and dynamic volatility interruptions",
        "정적 변동성 완화장치 발동": "Static volatility interruption",
        "동적 변동성 완화장치 발동": "Dynamic volatility interruption",
        "신주인수권증서·증권": "Warrants and subscription rights",
        "개인": "Individuals",
        "등록 외국인": "Registered foreign investors",
        "기관 합계": "Institutions (total)",
        "기타법인": "Other corporations",
        "기관": "Institutions",
        "금융투자": "Securities firms",
        "보험": "Insurers",
        "투신": "Investment trusts",
        "사모": "Private funds",
        "은행": "Banks",
        "기타금융": "Other financial institutions",
        "연기금": "Pension funds",
        "외국인 보유 수량": "Foreign-held shares",
        "외국인 한도 수량": "Foreign ownership limit (shares)",
        "외국인 보유율": "Foreign ownership",
        "CFD 매수 잔고": "CFD long balance",
        "CFD 매수 잔고율": "CFD long balance ratio",
        "CFD 매도 잔고": "CFD short balance",
        "CFD 매도 잔고율": "CFD short balance ratio",
        "일별 순매수": "Daily net purchases",
        "순매수": "Net purchases",
        "매수": "Buy",
        "매도": "Sell",
        "외국인": "Foreign investors",
        "잔량": "Remaining size",
        "차익거래": "Arbitrage",
        "비차익거래": "Non-arbitrage",
        "신용융자": "Margin loans",
        "신용대주": "Stock loans",
        "신규": "New volume",
        "상환": "Repayments",
        "잔고": "Balance",
        "잔고율": "Balance ratio",
        "공여율": "Credit ratio",
        "공매도 거래량": "Short volume",
        "공매도 거래대금": "Short turnover",
        "거래량 비중": "Share of total volume",
        "거래대금 비중": "Share of total turnover",
        "체결 수량": "Executed quantity",
        "상환 수량": "Repaid quantity",
        "대차 잔고": "Securities lending balance",
        "잔고 금액": "Balance value",
        "일별 공매도 거래량": "Daily short volume",
        "일별 대차 잔고": "Daily securities lending balance",
        "시가": "Open",
        "고가": "High",
        "저가": "Low",
        "종가(장중 현재가)": "Close (last price during trading)",
        "거래량": "Volume",
        "전 거래일 종가": "Previous close",
        "전일 대비": "Change from previous session",
        "일별 종가": "Daily close",
        "상한가": "Upper price limit",
        "하한가": "Lower price limit",
        "삼성전자": "Samsung Electronics",
        "SK하이닉스": "SK hynix",
        "카카오": "Kakao",
        "네이버": "NAVER",
        "미래에셋증권": "Mirae Asset Securities",
        "하나증권": "Hana Securities",
        "유지": "Maintained",
        "메모리와 파운드리, 스마트폰, 가전, 디스플레이 등 사업을 운영합니다.": "Operates memory, foundry, smartphone, appliance and display businesses.",
        "DRAM, HBM, NAND 플래시 등 메모리 반도체를 개발하고 생산합니다.": "Develops and manufactures DRAM, HBM and NAND flash.",
        "검색·광고, 커머스, 핀테크, 콘텐츠 및 클라우드 사업을 운영합니다.": "Operates search, advertising, commerce, fintech, content and cloud businesses.",
        "토스 최근 체결가를 반영했습니다.": "Uses the latest trade price from Toss.",
        "최근 7일 이내의 토스 체결가를 확인할 수 없습니다.": "No confirmed Toss trade in the past seven days.",
        "PER은 기준 주가 ÷ 2025년 기본 EPS, PBR은 기준 주가 ÷ 2025년 리서치 BPS입니다.": "P/E uses 2025 basic EPS and P/B uses 2025 book value per share.",
        "연결 기준입니다.": "Figures are consolidated.",
        "부채비율은 부채총계를 자본총계로 나눠 계산했습니다.": "Debt-to-equity is total liabilities divided by total equity.",
        "분기는 해당 3개월, 연간은 12개월의 연결 실적입니다.": "Consolidated results cover three months for a quarter and twelve months for a year.",
        "검색·콘텐츠·커머스 등 사업이 겹치는 국내 플랫폼 기업의 연결 실적입니다.": "Consolidated results of Korean platform companies with overlapping search, content and commerce businesses.",
        "메모리 사업이 겹치는 두 기업의 연결 실적입니다.": "Consolidated results for two companies that produce memory chips.",
        "삼성전자에는 스마트폰·가전 등도 포함됩니다.": "Samsung Electronics also includes smartphones, appliances and other businesses.",
        "PER·PBR은 증권사가 2025년 결산 기준으로 발표한 배수입니다.": "P/E and P/B multiples are brokerage figures for fiscal 2025.",
        "보통주 세전 기준입니다.": "Common shares, before tax.",
        "수익률은 2025년 연간 현금배당금을 표시된 기준 주가로 나눠 계산했습니다.": "Yield is the 2025 annual cash dividend divided by the reference price shown.",
        "목표주가는 표시된 증권사 한 곳의 발간일 기준 의견입니다.": "The target price is the named brokerage’s view on the publication date.",
        "컨센서스는 해당 보고서에 수록된 영업이익 전망 집계입니다.": "Consensus is the set of operating profit forecasts cited in that report.",
        "토스 종목 목록과 기본정보입니다.": "Listing and company data are from Toss.",
        "세부 재무·투자지표는 종목정보 원문에서 확인할 수 있습니다.": "Additional financial and valuation metrics are available on the source page.",
        "피드 연결을 확인할 수 없습니다.": "Could not reach the feed.",
        "원문에서 확인하세요.": "See the source for details.",
        "종목명으로 검색한 언론사 기사입니다.": "News articles matching the stock name.",
        "발행일 기준 최대 12건입니다.": "Up to twelve articles by publication date.",
        "DART에서 이 종목코드로 공시를 검색합니다.": "Look up filings for this symbol in DART.",
        "기업이 발행한 보도자료·소식입니다.": "Press releases and updates published by the company.",
        "회사별 RSS에 공개된 최근 5영업일의 공시입니다.": "Filings published in the company RSS feed over the last five business days.",
        "개인·등록외국인·기관·기타법인의 KRX·NXT 합산 수량입니다.": "Combined KRX and NXT volume for individuals, registered foreign investors, institutions and other corporations.",
        "당일 값은 잠정치이며 미집계 항목은 공개 이후 반영됩니다.": "Today’s figures are preliminary. Unreported entries appear after publication.",
        "차익·비차익 거래를 최근 5개 기록의 거래일 순으로 표시합니다.": "Arbitrage and non-arbitrage trades for the five most recent reported sessions.",
        "거래금액은 원, 비중은 해당 일자 전체 거래에서 차지하는 비율입니다.": "Turnover is in KRW. Percentages are shares of total trading on that date.",
        "최근 발표된 신용융자·신용대주 수량과 비율입니다.": "Latest reported margin lending and stock borrowing volumes and ratios.",
        "잔고는 다음 영업일 반영될 수 있습니다.": "Balances may update on the next business day.",
        "거래일 기준 대차 체결·상환과 잔고입니다.": "Securities loans, repayments and balances by trading date.",
        "토스 일봉 기준 시가·고가·저가·종가·거래량입니다.": "Open, high, low, close and volume from Toss daily bars.",
        "당일 값은 장중 변동됩니다.": "Today’s figures change during trading.",
        "전일 대비는 토스의 전 거래일 원주가 일봉 종가 기준입니다.": "Daily change uses the previous unadjusted Toss closing price.",
        "전체 거래대금은 이 일봉 API에서 제공하지 않습니다.": "The daily bar feed does not include total turnover.",
        "최근 제공된 일봉 기준 원주가(액면분할 미보정)이며, 배당을 제외한 가격 수익률입니다.": "Returns use unadjusted daily prices and exclude dividends.",
        "조회일이 휴장이면 직전 거래일 종가와 비교합니다.": "On a market holiday, the previous trading day’s close is used for comparison.",
        "당일 일봉은 변동될 수 있습니다.": "The current daily bar can change.",
        "평균 거래량은 기준 일봉을 제외합니다.": "Average volume excludes the reference bar.",
        "토스증권에서 제공하는 실제 체결 시각·가격·수량입니다.": "Market execution times, prices and quantities from Toss Securities.",
        "토스증권 국내 통합 호가 스냅샷입니다.": "Consolidated Korean order book snapshot from Toss Securities.",
        "양쪽에 제공되는 가격과 잔량을 표시합니다.": "Shows prices and available sizes on both sides.",
        "토스증권이 제공하는 상한가와 하한가입니다.": "Upper and lower price limits from Toss Securities.",
        "토스증권이 제공한 거래소별 지정 내역과 적용 기간입니다.": "Exchange notices and effective dates from Toss Securities.",
        "토스증권 조회 키를 설정하면 실제 시장 데이터를 확인할 수 있습니다.": "Connect a Toss market data key to view live market information.",
        "현재 제공된 종목 유의사항이 없습니다.": "No exchange notices reported for this stock.",
        "제공된 기록이 없습니다.": "No records available.",
        "해당 항목의 조회를 완료하지 못했습니다.": "Could not retrieve this item.",
        "잠시 후 다시 확인하세요.": "Please try again shortly.",
        "토스증권 Open API는 커뮤니티 글을 제공하지 않습니다.": "Community posts are available on the Toss Securities website.",
        "실제 종목 참고 정보 · 가격·공시의 기준 시점은 각 항목에 표시됩니다.": "Reference data. Each item shows the date of its quote or filing."
    };

    function researchText(text) {
        if (!text || uiLocale !== "en-US") return text || "";
        if (Object.hasOwn(researchTerms,text)) return researchTerms[text];
        const parts = text.split(" · ");
        if (parts.length > 1) return parts.map(researchText).join(" · ");
        const sentences = text.split(/(?<=\.) (?=\S)/);
        if (sentences.length > 1) return sentences.map(researchText).join(" ");
        let m = text.match(/^(\d{4})년 (\d)분기$/);
        if (m) return "Q" + m[2] + " " + m[1];
        m = text.match(/^(\d{4})년 (\d{1,2})월 결산$/);
        if (m) {
            const end = new Date(Date.UTC(Number(m[1]),Number(m[2])-1,1));
            return "Fiscal year ended " + end.toLocaleDateString(uiLocale,{year:"numeric",month:"short",timeZone:"UTC"});
        }
        m = text.match(/^(\d{4}-\d{2}-\d{2}) 조회$/);
        if (m) return "Retrieved " + m[1];
        m = text.match(/^(\d+)개월 주가수익률$/);
        if (m) return m[1] + "-month price return";
        m = text.match(/^(매도|매수) (\d+)호가$/);
        if (m) return (m[1]==="매도" ? "Ask " : "Bid ") + m[2];
        m = text.match(/^(신용융자|신용대주|순매수|매수|매도|잔량|개인|외국인|기관) (.+)$/);
        if (m) return researchTerms[m[1]] + " " + researchText(m[2]);
        m = text.match(/^(?:(-?\d+(?:,\d{3})*)조 )?(\d+(?:,\d{3})*)억원$/);
        if (m) {
            const trillions = BigInt((m[1] || "0").replaceAll(",",""));
            const hundredMillions = BigInt(m[2].replaceAll(",",""));
            const krw = (trillions * 10000n + hundredMillions) * 100000000n;
            return "₩" + krw.toLocaleString(uiLocale);
        }
        m = text.match(/^([+\-]?[\d,.]+)(원|주|배)(.*)$/);
        if (m) {
            const n = m[1], unit = m[2], suffix = m[3];
            return (unit==="원" ? "₩" + n : unit==="배" ? n + "×" : n + (n==="1" ? " share" : " shares")) + suffix;
        }
        m = text.match(/^비교 종가 (.+)$/);
        if (m) return "Reference close " + researchText(m[1]);
        m = text.match(/^(\d{4}-\d{2}-\d{2}) 종가 대비$/);
        if (m) return "vs. close on " + m[1];
        m = text.match(/^(.+) (커뮤니티|공시 검색|공식 뉴스룸)$/);
        if (m) return researchText(m[1]) + " " + {"커뮤니티":"community","공시 검색":"filing search","공식 뉴스룸":"newsroom"}[m[2]];
        return uiMessage(text);
    }

    const titles = {chart:"차트 · 호가", company:"종목정보", news:"뉴스 · 공시", trading:"거래현황", community:"커뮤니티"};
    const tossPages = {company:"analytics", news:"news", trading:"transaction-status"};
    const companyMenus = [
        ["overview","주요 정보"], ["financials","재무"], ["earnings","실적"],
        ["dividends","배당"], ["peers","동종 업계 비교"], ["analysts","애널리스트 분석"]
    ];
    let tab = "chart", selection = "", shownKey = "", payload = null, controller = null;
    const cache = new Map();
    const freshness = {company:300000, news:120000, trading:20000, community:600000};
    let nextTradingRefresh = 0;

    function link(title, url) {
        if (typeof url !== "string") return null;
        let dest;
        try { dest = new URL(url); } catch { return null; }
        if (!["https:", "http:"].includes(dest.protocol)) return null;
        const a = element("a", "", title);
        a.href = dest.href; a.target = "_blank"; a.rel = "noopener noreferrer";
        return a;
    }
    function displayDate(value) {
        if (!value) return "";
        if (typeof value === "number") return new Date(value * 1000).toLocaleString(uiLocale, {timeZone:"Asia/Seoul"});
        return researchText(String(value));
    }
    function sourceLabel(value) {
        return researchText(typeof value === "string" ? value : value?.name || "");
    }
    function groups() {
        return (payload?.sections || payload?.groups || []).map((g,index) => ({...g, id:g.id || String(index)}));
    }
    function selectSection(id) {
        selection = id;
        draw();
    }
    function draw() {
        const all = groups();
        const menu = all.length ? all.map(g => [g.id,g.title]) : tab === "company" ? companyMenus : [];
        if (!menu.some(([id])=>id===selection)) selection = menu[0]?.[0] || "";
        const nav = $("research-nav");
        const menuKey = JSON.stringify(menu);
        if (nav.dataset.menu !== menuKey) {
            nav.dataset.menu = menuKey;
            nav.replaceChildren(...menu.map(([id,label]) => {
                const b = element("button", "", researchText(label));
                b.type = "button"; b.dataset.section = id;
                b.onclick = () => selectSection(id); return b;
            }));
        }
        for (const b of nav.children) b.setAttribute("aria-pressed",String(b.dataset.section===selection));
        $("research").classList.toggle("no-research-menu", !menu.length);
        const g = all.find(item=>item.id===selection);
        $("research-eyebrow").textContent = displayStockName({symbol:state?.symbol,name:state?.symbol_name,englishName:state?.englishName}) +
            " · " + (state?.symbol || "") + " · " + (sampleFeed ? feedLabel : uiText("실제 시장 자료", "Market data"));
        $("research-title").textContent = researchText(g?.title || menu.find(x=>x[0]===selection)?.[1] || titles[tab]);
        const original = $("toss-original");
        original.hidden = sampleFeed || !(tab in tossPages);
        if (!original.hidden) original.href = "https://www.tossinvest.com/stocks/A" + encodeURIComponent(state.symbol) + "/" + tossPages[tab];
        const body = $("research-content");
        body.replaceChildren();
        $("research-retry").hidden = !payload;
        $("research-retry").disabled = Boolean(controller);
        if (!g) {
            $("research-status").textContent = researchText(payload?.note) || (controller ? uiText("자료를 조회하고 있어요.", "Loading data…") : uiText("표시할 자료가 없습니다.","No data available."));
            return;
        }
        const date = displayDate(g.as_of || payload.as_of);
        const comments = [g.note, payload.note].filter((n,i,a)=>n && a.indexOf(n)===i);
        $("research-status").textContent = [date && uiText("기준 · ","As of · ") + date,...comments.map(researchText)].filter(Boolean).join("  ·  ");
        const rows = Array.isArray(g.rows) ? g.rows : [];
        const summary = element("dl","info-summary"), list = element("dl","research-table");
        let featured = 0;
        for (const row of rows) {
            const label = String(row.label || "");
            const rawValue = row.value == null ? "—" : String(row.value);
            const value = label === "종목명" ? displayStockName({
                name:rawValue, symbol:state?.symbol, englishName:rows.find(r=>r.label==="영문명")?.value
            }) : researchText(rawValue);
            const info = [displayDate(row.as_of),sourceLabel(row.source)].filter(Boolean).join(" · ");
            if (tab === "company" && selection === "overview" && /^(PER|PBR|EPS|시가총액)(?:$|[\s(·])/.test(label) && featured < 4) {
                const card = element("div");
                card.append(element("dt","",researchText(label)), element("dd","",value));
                if (info) card.append(element("small","",info));
                summary.append(card); featured++; continue;
            }
            const cell = element("div", tab === "news" ? "news-record" : "research-record");
            const term = element("dt"), val = element("dd");
            if (tab === "news") {
                // Keep original article and filing titles as published.
                const title = g.status === "external" ? researchText(label) : label;
                const target = link(title,row.url);
                term.append(target || element("strong","",title));
                val.textContent = value;
            } else {
                term.textContent = researchText(label);
                val.append(link(value,row.url) || document.createTextNode(value));
            }
            if (info) val.append(element("small","",info));
            cell.append(term,val); list.append(cell);
        }
        if (featured) body.append(summary);
        if (rows.length) body.append(list);
        else if (!g.note) body.append(element("p","scope",researchText("제공된 기록이 없습니다.")));
        const sources = element("div","research-links");
        for (const src of g.sources || []) {
            const a = link(sourceLabel(src) || uiText("출처","Source"),src.url);
            if (a) sources.append(a);
        }
        if (sources.childElementCount) body.append(sources);
    }
    async function load(force=false) {
        if (!state || tab==="chart" || page!=="workspace") return;
        const symbol = state.symbol, kind = tab, key = symbol+"|"+kind;
        if (shownKey===key && !force && (kind!=="trading" || controller || document.hidden || Date.now()<nextTradingRefresh)) return;
        if (controller) controller.abort();
        controller = null;
        if (shownKey !== key) selection = "";
        shownKey = key;
        const cached = cache.get(key);
        payload = cached?.data || null;
        if (kind==="trading") nextTradingRefresh = Date.now()+freshness.trading;
        if (!force && cached && Date.now()-cached.time < freshness[kind]) { draw(); return; }
        const task = new AbortController();
        controller = task;
        draw();
        $("research-retry").disabled=true;
        try {
            const resp = await fetch(feedUrl("/api/stocks/"+encodeURIComponent(symbol)+"/"+kind), {cache:"no-store",signal:task.signal});
            const data = await resp.json();
            if (!resp.ok) throw Error(typeof data.detail === "string" ? uiMessage(data.detail) : uiText("서버에서 조회하지 못했습니다.", "Could not retrieve data from the server."));
            if (data.symbol!==symbol) throw Error(uiText("선택한 종목과 응답이 다릅니다. 다시 조회해 주세요.", "The response belongs to a different stock. Please refresh."));
            if (shownKey!==key || task.signal.aborted) return;
            cache.set(key,{time:Date.now(),data});
            payload=data;
            draw();
        } catch(e) {
            if (task.signal.aborted || shownKey!==key) return;
            $("research-status").textContent=(cached ? uiText("이전 조회 자료 · ", "Previous data · ") : "") + (e.message || uiText("자료를 조회하지 못했습니다.", "Data unavailable."));
            $("research-retry").hidden=false;
        } finally {
            if (controller===task) {
                controller=null;
                $("research-retry").disabled=false;
            }
        }
    }
    function choose(next) {
        if (!(next in titles)) return;
        tab = next;
        for (const b of qsa("[data-security]")) b.setAttribute("aria-pressed",String(b.dataset.security===tab));
        const isChart = tab==="chart";
        $("stock-workspace").classList.toggle("research-view", !isChart);
        $("research").hidden = isChart;
        if (isChart) {
            controller?.abort();
            controller=null; shownKey="";
            syncChart(); redraw();
        } else {
            load();
        }
        window.dispatchEvent(new Event("ticklab:chart"));
    }
    qsa("[data-security]").forEach(b=>b.addEventListener("click",()=>choose(b.dataset.security)));
    $("research-retry").onclick=()=>load(true);
    window.addEventListener("ticklab:render",()=>load());
    window.addEventListener("ticklab:open-chart",()=>choose("chart"));
})();
