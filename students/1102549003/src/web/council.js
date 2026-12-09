/* Market-wide council desk. A report request only starts the research job. */
(() => {
    "use strict";
    const t = uiText;
    const host = document.getElementById("council-view");
    if (!host) return;
    host.innerHTML = `
        <div id="operation-markets" class="op-markets" aria-label="${t("시장별 자동매매", "Trading by market")}"></div>
        <nav class="cn-nav" aria-label="${t("투자전략실 메뉴", "Strategy room navigation")}">
          <button data-cn-tab="desk" aria-pressed="true">${t("운용 현황", "Overview")}</button><button data-cn-tab="auto">${t("자동매매 설정", "Automation settings")}</button><button data-cn-tab="intraday">${t("단기투자 세션", "Intraday sessions")}</button><button data-cn-tab="history">${t("거래 일지", "Trading journal")}</button>
          <button data-cn-tab="reports">${t("기업 리포트", "Company reports")}</button>
        </nav>
        <div id="cn-notice" role="alert" class="cn-alert" hidden></div>
        <section data-cn-page="desk" class="cn-grid">
          <div class="cn-stack">
            <article class="cn-card"><header class="cn-hd"><h2>${t("에이전트 활동", "Agent activity")}</h2><span class="cn-status" id="agent-summary">${t("연결 중", "Connecting")}</span></header>
              <div id="agent-activity" class="op-agents"></div><p class="cn-muted" id="agent-last-seen"></p>
            </article>
            <article class="cn-card"><header class="cn-hd"><h2>${t("최근 자동매매 기록", "Recent automated trades and decisions")}</h2><button id="cn-open-journal" class="cn-btn" type="button">${t("거래 일지 보기", "View journal")}</button></header><div id="cn-signal-summary"></div></article>
            <article class="cn-card"><header class="cn-hd"><h2>${t("AI 자동매매 계좌", "Automated trading account")}</h2></header><div id="cn-wallets" class="cn-account"></div><div id="cn-holdings"></div></article>
            <article class="cn-card"><header class="cn-hd"><h2>${t("활성 전략", "Active strategies")}</h2></header><div id="cn-plans"></div></article>
          </div>
          <aside class="cn-stack">
            <article class="cn-card"><h2>${t("관심종목", "Watchlist")}</h2>
              <form id="cn-watch-form" class="cn-form"><label>${t("시장", "Market")}<select id="cn-watch-market"><option value="KR">${t("한국", "Korea")}</option><option value="US">${t("미국", "US")}</option></select></label>
              <label class="cn-query">${t("종목코드", "Symbol")}<input id="cn-watch-code" placeholder="005930" maxlength="14" required></label><button class="cn-btn" type="submit">${t("추가", "Add")}</button></form>
              <div id="cn-watch"></div>
            </article>
            <article class="cn-card"><header class="cn-hd"><h2>${t("자동매매 계좌 운용", "Account automation")}</h2><span class="cn-status" id="cn-status">${t("연결 중", "Connecting")}</span></header>
              <p id="cn-policy"></p><p id="cn-progress" class="cn-muted"></p><button class="cn-btn" type="button" data-cn-open="auto">${t("자동매매 설정", "Automation settings")}</button>
            </article>
          </aside>
        </section>
        <section data-cn-page="auto" id="cn-automation" hidden aria-label="${t("자동매매 설정", "Automation settings")}"></section>
        <section data-cn-page="intraday" id="cn-intraday" hidden aria-label="${t("단기투자 세션", "Intraday sessions")}"></section>
        <section data-cn-page="history" hidden class="cn-card"><header class="cn-hd"><h2>${t("거래 일지", "Trading journal")}</h2><span id="cn-history-scope" class="cn-sub"></span></header><nav class="cn-nav" aria-label="${t("거래 일지 계좌", "Trading journal account")}"><button data-history-book="auto">${t("AI 자동매매", "Automated trading")}</button><button data-history-book="intraday">${t("단기투자", "Intraday")}</button><button data-history-book="manual">${t("미국 수동매매", "Manual US trading")}</button></nav><div id="cn-events"></div><button id="cn-more" class="cn-btn" hidden>${t("이전 기록 더 보기", "Load older entries")}</button></section>
        <section data-cn-page="reports" hidden class="cn-card"><h2>${t("기업 분석 리포트", "Company research reports")}</h2>
          <form id="cn-report-form" class="cn-form"><label>${t("시장", "Market")}<select id="cn-report-market"><option value="KR">${t("한국", "Korea")}</option><option value="US">${t("미국", "US")}</option></select></label>
          <label class="cn-query">${t("기업명 또는 종목코드", "Company or symbol")}<input id="cn-report-query" placeholder="${t("삼성전자 기업 리포트 작성해줘", "005930 or NVDA")}" maxlength="120" required></label>
          <button class="cn-btn cn-accent" type="submit">${t("PDF 만들기", "Create PDF")}</button></form>
          <p class="cn-muted">${sampleFeed ? t("시연용 시세와 내장 자료를 바탕으로 OpenAI가 PDF를 작성합니다. OpenAI API 이용료가 발생할 수 있어요.", "OpenAI writes the PDF using sample quotes and locally supplied research. OpenAI API charges may apply.") : t("Perplexity 뉴스 검색, Firecrawl 원문 수집 및 공시 조회를 바탕으로 PDF를 작성합니다. 외부 API 이용료가 발생할 수 있어요.", "Reports use Perplexity news search, original articles retrieved with Firecrawl, and filings. External API charges may apply.")}</p>
          <div id="cn-reports" class="cn-report-list"></div>
        </section>
`;

    const node = (tag,cls,txt) => element(tag,cls,txt);
    const small = text => node("p","cn-muted",text);
    const item = (tag,text) => node(tag,"",text);
    const available = n => n != null && Number.isFinite(Number(n));
    const fmt = (n, precision=2) => available(n) ? Number(n).toLocaleString(uiLocale,{maximumFractionDigits:precision}) : "—";
    const money = (n,c) => available(n) ? fmt(n,c==="USD"?2:0)+(c==="USD"?t("달러", " USD"):t("원", " KRW")) : "—";
    const shares = n => fmt(n) + t("주", Number(n) === 1 ? " share" : " shares");
    const direction = value => ({BUY:t("신규 매수", "Open position"),ADD:t("추가 매수", "Add to position"),SELL:t("전량 청산", "Close position"),HOLD:t("보유", "Hold"),WAIT:t("관망", "Wait"),REDUCE:t("일부 매도", "Reduce position")}[value] || value || "—");
    const legs = {
        target_buy: t("목표가 매수", "Target-price buy"),
        target_sell: t("목표가 매도", "Target-price sell"),
        entry: t("첫 매수", "Initial purchase"),
        add: t("추가 매수", "Add to position"),
        target: t("차익 실현", "Take profit"),
        stop: t("손실 제한", "Stop loss"),
        reduce: t("일부 매도", "Reduce position"),
        exit: t("전량 청산", "Close position")
    };
    const statusLabel = {
        queued: t("접수", "Queued"),
        running: t("작성 중", "In progress"),
        completed: t("완료", "Completed"),
        failed: t("실패", "Failed"),
        pending: t("대기", "Waiting"),
        partial: t("부분 체결", "Partially filled"),
        filled: t("체결", "Filled"),
        cancelled: t("취소", "Canceled"),
        rejected: t("거절", "Rejected"),
        expired: t("만료", "Expired")
    };
    const eventLabel = {
        manual_fill: t("수동매매 체결", "Manual fill"),
        intraday_market: t("단기투자 시장 설정", "Intraday market settings"),
        market_switch: t("시장 설정", "Market settings"),
        market: t("시장 설정", "Market settings"),
        intraday: t("단기투자 세션", "Intraday session"),
        intraday_start: t("단기투자 시작", "Intraday session started"),
        intraday_stop: t("단기투자 종료 요청", "Intraday session stop requested"),
        intraday_closing: t("단기투자 청산 대기", "Intraday liquidation pending"),
        intraday_completed: t("단기투자 종료", "Intraday session ended"),
        intraday_decision: t("분봉 판단", "One-minute decision"),
        intraday_fill: t("단기투자 체결", "Intraday fill"),
        intraday_close: t("단기투자 종료", "Intraday session ended"),
        market_permission: t("시장 설정", "Market settings"),
        permission: t("종목 설정", "Symbol settings"),
        delegation: t("운용 방식 변경", "Trading mode changed"),
        candidate: t("시장 후보 점검", "Candidate review"),
        selected: t("지정 종목 점검", "Selected symbol review"),
        unfilled: t("미체결", "Unfilled"),
        decision: t("전략 결정", "Strategy decision"),
        signal: t("급등 감지", "Price surge detected"),
        review: t("보유 재평가", "Position review"),
        fill: t("모의 체결", "Paper fill"),
        partial: t("부분 체결", "Partially filled"),
        screened: t("분석 보류", "Analysis deferred"),
        rejected: t("주문 거절", "Order rejected"),
        expired: t("전략 만료", "Strategy expired"),
        cancelled: t("취소", "Canceled"),
        error: t("오류", "Error"),
        order: t("주문 접수", "Order received"),
        replaced: t("기존 전략 교체", "Strategy replaced"),
        fee: t("수수료", "Fee")
    };
    const delegationNames = {
        off: t("자동매매 꺼짐", "Automated trading off"),
        selected: t("지정 종목 운용", "Selected symbols"),
        full: t("자동매매 계좌 전체 위임", "Full account delegation")
    };
    let current=null, active="desk", stream=null, reportTimer=null, pollTimer=null, scope="";
    const books={auto:{name:t("AI 자동매매", "Automated trading"),events:"events",path:"/history"},intraday:{name:t("단기투자", "Intraday"),events:"intraday_events",path:"/intraday/history"},manual:{name:t("미국 수동매매", "Manual US trading"),events:"manual_us_events",path:"/manual/history"}};
    const logs=Object.fromEntries(Object.keys(books).map(k=>[k,{items:[],exhausted:false,loading:false}]));
    let historyBook="auto";
    let refreshSeq=0, reportSeq=0, reportBusy=false, watchOps=Promise.resolve();
    const notice = message => { $("cn-notice").textContent=uiMessage(message || ""); $("cn-notice").hidden=!message; };
    async function api(path, data) {
        const config = data===undefined ? {cache:"no-store"} : {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)};
        const r = await fetch(feedUrl("/api/council"+path), config);
        const d = await r.json();
        if(!r.ok) throw new Error(typeof d.detail==="string" ? d.detail : t("요청의 입력값을 확인해 주세요.", "Check the request details."));
        return d;
    }
    function changeTab(tab) {
        active=tab;
        host.querySelectorAll("[data-cn-tab]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.cnTab===tab)));
        host.querySelectorAll("[data-cn-page]").forEach(p=>p.hidden=p.dataset.cnPage!==tab);
        if(tab==="reports") updateReports();
        if(tab==="history") drawEvents();
        if(tab!=="reports") clearTimeout(reportTimer);
    }
    host.querySelectorAll("[data-cn-open]").forEach(b=>b.onclick=()=>changeTab(b.dataset.cnOpen));
    window.addEventListener("ticklab:council-tab",e=>changeTab(e.detail));
    host.querySelectorAll("[data-cn-tab]").forEach(b=>b.addEventListener("click",()=>changeTab(b.dataset.cnTab)));
    function paragraph(parent,title,value) {
        if(value!=null && value!=="") {
            const p=item("p","");p.append(item("strong",title+"　"),document.createTextNode(uiMessage(String(value))));parent.append(p);
        }
    }
    function transcript(box,d) {
        paragraph(box,t("결정", "Decision"),direction(d.action));paragraph(box,t("채택 근거", "Rationale"),d.reason);
        paragraph(box,t("반대 근거", "Counterargument"),d.counterargument);paragraph(box,t("재평가 조건", "Review conditions"),d.condition);
        for(const [key,title] of [["analyses",t("독립 분석", "Independent analysis")],["proposals",t("최초 제안", "Initial proposals")],["rebuttals",t("상호 반론", "Rebuttals")]]) {
            const data=d[key]||[];if(!data.length) continue;
            box.append(item("h3",title));
            for(const r of data) {
                paragraph(box,[r.name,r.view||r.stance,r.revision].filter(Boolean).map(v=>uiMessage(v)).join(" · "),r.reason);
                if(r.invalidation)box.append(small(t("철회 조건 · ", "Invalidation · ")+uiMessage(r.invalidation)));
            }
        }
        if(d.usage) {
            const {calls,input_tokens,output_tokens}=d.usage;
            box.append(small(t(`모델 호출 ${fmt(calls)}회 · 입력 ${fmt(input_tokens)} / 출력 ${fmt(output_tokens)} 토큰`,
                `Model calls ${fmt(calls)} · Input tokens ${fmt(input_tokens)} · Output tokens ${fmt(output_tokens)}`)));
        }
    }
    function preserved(target,items,build) {
        const open=new Set(Array.from(target.querySelectorAll("details[open]"),d=>d.dataset.key));
        const nodes=items.map(entry=>{
            const d=build(entry);
            if(d.tagName==="DETAILS" && open.has(d.dataset.key))d.open=true;
            return d;
        });
        target.replaceChildren(...nodes);
    }
    function detail(key,title){
        const d=node("details","cn-detail");d.dataset.key=key;d.append(item("summary",title));return d;
    }
    function signalTable(entries,limit) {
        const rows=entries.slice(0,limit).map(event=>{
            const d=event.detail || {};
            return [fullTime(event.stamp),event.market+" "+event.symbol,eventLabel[event.kind] || event.kind,
                d.action ? direction(d.action) : uiMessage(d.reason || "") || (d.price ? money(d.price,event.market==="US"?"USD":"KRW") : "—")];
        });
        return rows.length ? table([t("시각 (KST)", "Time (KST)"),t("종목", "Symbol"),t("이벤트", "Event"),t("판단·근거", "Decision or rationale")],rows) : small(t("아직 모니터링 기록이 없습니다.", "No monitoring activity yet."));
    }
    function openJournal(book){
        historyBook=Object.hasOwn(books,book)?book:"auto";changeTab("history");
    }
    for(const b of host.querySelectorAll("[data-history-book]"))b.onclick=()=>openJournal(b.dataset.historyBook);
    $("cn-open-journal").onclick=()=>openJournal("auto");
    document.addEventListener("click",e=>{
        if(!e.target.closest("a[data-council-history]") || e.button!==0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey)return;
        e.preventDefault(); navigateToPage("council"); openJournal(e.target.closest("a[data-council-history]").dataset.councilHistory);
    });
    function showHomeSignals(data) {
        const box=$("home-council-signals");
        if(!box)return;
        box.replaceChildren(small(feedLabel+" · "+(delegationNames[data.delegation] || t("상태 확인 중", "Checking status"))),signalTable(data.events,3));
    }
    function wallets(accounts,balances,positions,markets=["KR","US"],configure){
        const holdings=[];
        balances.replaceChildren(...markets.map(m=>{
            const a=accounts?.[m], article=item("article",""), dl=item("dl","");
            article.append(node("span","cn-sub",m==="KR"?t("한국 · 원화 평가액", "Korean equity · KRW"):t("미국 · 달러 평가액", "US equity · USD")));
            if(!a){article.append(small(t("잔액 조회 대기", "Waiting for balance")));return article;}
            article.append(item("b",money(a.equity,a.currency)));
            for(const [title,n] of [[t("현금 잔액", "Cash balance"),a.cash],[t("실현손익", "Realized P&L"),a.realized],[t("평가손익", "Unrealized P&L"),a.unrealized],[t("누적 모의 수수료", "Total paper trading fees"),a.fees]]) {
                const r=item("div","");r.append(item("dt",title),item("dd",money(n,a.currency)));dl.append(r);
            }
            article.append(dl);
            for(const h of a.holdings || [])if(h.qty>0){
                const quote=item("div",money(h.mark,a.currency));
                quote.append(node("div","cn-sub",h.mark_time>0?fullTime(h.mark_time)+" KST":t("시각 미확인", "Time unavailable")));
                const row=[m==="KR"?t("한국", "Korea"):t("미국", "US"),h.symbol,shares(h.qty),money(h.cost/h.qty,a.currency),quote,money(h.unrealized,a.currency)];
                if(configure){
                    const edit=node("button","cn-btn",t("설정", "Settings"));edit.type="button";edit.setAttribute("aria-label",h.symbol+t(" 자동매매 설정", " automation settings"));edit.onclick=()=>configure(m,h.symbol);row.push(edit);
                }
                holdings.push(row);
            }
            return article;
        }));
        const headers=[t("시장", "Market"),t("보유 종목", "Position"),t("수량", "Quantity"),t("평균 매입가", "Average cost"),t("마지막 호가", "Latest quote"),t("평가손익", "Unrealized P&L")];
        if(configure)headers.push(t("자동매매", "Automated trading"));
        positions.replaceChildren(holdings.length ? table(headers,holdings) : small(markets.every(m=>accounts?.[m])?t("보유 중인 종목이 없습니다.", "No open positions."):t("보유 종목 조회 대기", "Waiting for positions")));
    }
    function strategies() {
        const dest=$("cn-plans");
        if(!current.plans.length){dest.replaceChildren(small(t("계좌에서 승인된 매매 계획이 여기에 표시됩니다.", "Approved trading plans will appear here.")));return;}
        preserved(dest,current.plans,p=>{
            const d=detail(p.market+p.symbol,p.market+" "+p.symbol+t(" · 전략 v", " · Strategy v")+p.version+" · "+direction(p.decision.action));
            d.append(small(t("만료 거래일 ", "Valid through ")+p.expires));
            if(p.legs.length) d.append(table([t("단계", "Leg"),t("조건 가격", "Trigger price"),t("비율", "Allocation"),t("상태", "Status")],p.legs.map(l=>[
                legs[l.kind]||l.kind,l.trigger==="now"?t("즉시", "Immediately"):money(l.price,p.market==="US"?"USD":"KRW")+(l.trigger==="gte"?t(" 이상", " or higher"):t(" 이하", " or lower")),
                fmt(l.percent)+"%",statusLabel[l.state]||l.state])));
            transcript(d,p.decision);
            return d;
        });
    }
    function watchList() {
        const box=$("cn-watch");box.replaceChildren();
        for(const m of ["KR","US"]) {
            const list=node("div","cn-tags");
            for(const code of current.favorites[m] || []) {
                const b=item("button",code+" ×");b.type="button";b.setAttribute("aria-label",t(`${m} ${code} 관심종목 해제`, `Remove ${m} ${code} from watchlist`));
                b.addEventListener("click",()=>watch(m,code,false));list.append(b);
            }
            if(!list.children.length)list.append(node("span","cn-muted",t("등록된 종목 없음", "No symbols added")));
            box.append(item("h3",m==="KR"?t("한국", "Korea"):t("미국", "US")),list);
        }
    }
    function ledger(dest,records){
        if(!records.length){dest.replaceChildren(small(t("기록된 거래가 없습니다.", "No trading entries yet.")));}
        else preserved(dest,records,r=>{
            const d=r.detail||{}, known=eventLabel[r.kind]||r.kind;
            const event=detail(String(r.id),fullTime(r.stamp)+" KST · "+r.market+" "+r.symbol+" · "+known+(d.action?" · "+direction(d.action):""));
            if(d.legacy_settlement==="manual_kr")event.append(small(t("분리 전 원화 공용계좌에서 정산", "Settled in the shared KRW account before accounts were separated")));
            if(r.kind==="decision") transcript(event,d);
            else {
                paragraph(event,t("기록", "Note"),d.reason);
                if(r.kind==="intraday_start"){paragraph(event,t("운용 예산", "Session budget"),money(d.budget,r.market==="US"?"USD":"KRW"));paragraph(event,t("운용 시간", "Duration"),fmt(d.minutes)+t("분", " min"));}
                if(d.enabled!=null && ["market","market_switch","market_permission"].includes(r.kind))paragraph(event,t("시장 설정", "Market settings"),d.enabled?t("켜짐", "On"):t("꺼짐", "Off"));
                if(r.kind==="delegation")paragraph(event,t("운용 방식", "Trading mode"),delegationNames[d.mode]);
                if(r.kind==="permission"){
                    paragraph(event,t("설정", "Settings"),d.enabled?t("활성", "Enabled"):t("해제", "Disabled"));
                    if(d.buy_below!=null)paragraph(event,t("매수 이하", "Buy at or below"),money(d.buy_below,r.market==="US"?"USD":"KRW"));
                    if(d.sell_above!=null)paragraph(event,t("매도 이상", "Sell at or above"),money(d.sell_above,r.market==="US"?"USD":"KRW"));
                }
                const filled=["fill","partial","manual_fill","intraday_fill"].includes(r.kind);
                if(d.price!=null)paragraph(event,filled?t("체결 가격", "Fill price"):d.side?t("주문 가격", "Order price"):t("관측 가격", "Observed price"),money(d.price,r.market==="US"?"USD":"KRW"));
                if(d.change_pct!=null)paragraph(event,t("5분 등락", "5-minute change"),fmt(d.change_pct)+"%");
                if(d.rvol!=null)paragraph(event,t("상대 거래량", "Relative volume"),fmt(d.rvol)+t("배", "×"));
                if(d.side)paragraph(event,t("주문 방향", "Side"),d.side==="BUY"?t("매수", "Buy"):t("매도", "Sell"));
                if(d.quantity!=null)paragraph(event,filled?t("체결 수량", "Filled quantity"):t("주문 수량", "Quantity requested"),shares(d.quantity));
                if(d.fee!=null)paragraph(event,t("모의 수수료", "Paper trading fee"),money(d.fee,d.currency || (r.market==="US"?"USD":"KRW")));
                if(d.kind && d.version!=="manual")paragraph(event,t("주문 단계", "Order leg"),legs[d.kind]||d.kind);
                if(d.version!=null){
                    const origin={manual:t("수동 시장가 주문", "Manual market order"),intraday:t("단기투자 세션", "Intraday session"),target:t("종목별 목표 가격", "Symbol price target")};
                    paragraph(event,t("주문 근거", "Order basis"),origin[d.version] || t("전략 v", "Strategy v")+d.version+(d.new_version?" → v"+d.new_version:""));
                }
            }
            return event;
        });
    }
    window.ticklabAccountViews={wallets,ledger};
    function drawEvents(){
        const log=logs[historyBook];
        for(const b of host.querySelectorAll("[data-history-book]"))b.setAttribute("aria-pressed",String(b.dataset.historyBook===historyBook));
        $("cn-history-scope").textContent=books[historyBook].name+t(" 계좌", " account");
        ledger($("cn-events"),log.items);
        $("cn-more").hidden=log.exhausted || !log.items.length;
        $("cn-more").disabled=log.loading;
    }
    function controls() {
        if(!current)return;
        $("cn-status").textContent=current.busy?t("분석 중", "Analyzing"):uiMessage(current.status || "");
        $("cn-policy").textContent=delegationNames[current.delegation] || t("설정 확인 중", "Checking settings");
        $("cn-progress").textContent=["KR","US"].map(m=>{
            const p=current.progress[m];
            const market=m==="KR"?t("한국", "Korea"):t("미국", "US");
            if (!p) return market+" · "+t("대기", "Waiting");
            const scanned=p.scanned!=null ? p.scanned+"/"+p.total+t("종목", " symbols") : "";
            return market+" · "+[scanned,uiMessage(p.message || "")].filter(Boolean).join(" ");
        }).join("　/　");
    }
    function render(data) {
        const nextScope=data.source+":"+data.mode;
        for(const [book,spec] of Object.entries(books)){
            const log=logs[book],fresh=data[spec.events] || [];
            if(scope!==nextScope || (log.items.length && fresh.length && fresh.at(-1).id>log.items[0].id)){
                log.items=[];log.exhausted=false;
            }
            if(!log.items.length && fresh.length<50)log.exhausted=true;
            const byId=new Map(log.items.map(r=>[r.id,r]));
            for(const r of fresh)byId.set(r.id,r);
            log.items=Array.from(byId.values()).sort((a,b)=>b.id-a.id);
        }
        current=data;scope=nextScope;
        controls();wallets(data.accounts,$("cn-wallets"),$("cn-holdings"));strategies();watchList();
        window.dispatchEvent(new CustomEvent("ticklab:council-state",{detail:data}));
        $("cn-signal-summary").replaceChildren(signalTable(logs.auto.items,5));showHomeSignals(data);
        if(active==="history") drawEvents();
    }
    window.addEventListener("ticklab:council-saved",e=>{refreshSeq++;render(e.detail);notice("");});
    async function refresh() {
        const seq=++refreshSeq;
        try {const d=await api("/state");if(seq===refreshSeq && !host.hidden)render(d);}
        catch(e){if(seq===refreshSeq&&!host.hidden){notice(e.message);window.dispatchEvent(new Event("ticklab:council-offline"));}}
    }
    $("cn-more").onclick=async()=>{
        const book=historyBook,log=logs[book];
        if(log.loading || !log.items.length)return;
        log.loading=true;drawEvents();
        const oldScope=scope;
        try {
            const rows=await api(books[book].path+"?before="+log.items.at(-1).id+"&limit=50");
            if(oldScope!==scope)return;
            const ids=new Set(log.items.map(r=>r.id));
            log.items.push(...rows.filter(r=>!ids.has(r.id)));log.exhausted=rows.length<50;
        }catch(e){notice(e.message);}finally{log.loading=false;drawEvents();}
    };
    function watch(market,symbol,enabled) {
        watchOps=watchOps.then(async()=>{
            const data=await api("/favorite",{market,symbol:symbol.trim().toUpperCase(),enabled});
            window.ticklabFavorites?.applyServer(data.favorites,market);
            if(current){current.favorites[market]=data.favorites;watchList();}
        }).catch(e=>{if(host.hidden){$("notice").textContent=t("관심종목 동기화 실패 · ", "Watchlist sync failed · ")+uiMessage(e.message);$("notice").hidden=false;}else notice(e.message);});
        return watchOps;
    }
    $("cn-watch-form").onsubmit=event=>{event.preventDefault();watch($("cn-watch-market").value,$("cn-watch-code").value,true);};
    $("cn-watch-market").onchange=()=>{$("cn-watch-code").placeholder=$("cn-watch-market").value==="KR"?"005930":"AAPL";};
    async function syncFavorites() {
        const apiFav=window.ticklabFavorites;
        if(!apiFav)return;
        let migrated=false;
        const migrationKey=feedStorageKey("ticklab.council-favorites-imported");
        try{migrated=localStorage.getItem(migrationKey)==="1";}catch{}
        if(!migrated){
            for(const row of apiFav.list())await api("/favorite",{market:"KR",symbol:row.symbol,enabled:true});
            try{localStorage.setItem(migrationKey,"1");}catch{}
        }
        const data=await api("/state");
        apiFav.applyServer(data.favorites.KR,"KR");apiFav.applyServer(data.favorites.US,"US");showHomeSignals(data);
    }
    watchOps=syncFavorites().catch(()=>{ /* Offline home favorites remain available and will migrate on the next load. */ });
    window.addEventListener("ticklab:favorites",e=>{if(e.detail?.symbol)watch(e.detail.market || "KR",e.detail.symbol,e.detail.saved);});
    async function updateReports() {
        clearTimeout(reportTimer);
        if(host.hidden||active!=="reports")return;
        const seq=++reportSeq;
        try {
            const jobs=(await api("/reports")).filter(j=>j.source==="toss");
            if(seq!==reportSeq||active!=="reports"||host.hidden)return;
            const dest=$("cn-reports");
            if(!jobs.length)dest.replaceChildren(small(t("요청한 리포트가 없습니다.", "No reports requested yet.")));
            else dest.replaceChildren(...jobs.map(j=>{
                const card=node("article","cn-record"),row=node("div","cn-event-top");
                row.append(item("strong",j.name+" · "+j.symbol),node("span","",statusLabel[j.status]));
                const language=j.language==="en"?t("영어", "English"):t("한국어", "Korean");
                card.append(row,small(new Date(j.created_at).toLocaleString(uiLocale,{timeZone:"Asia/Seoul"})+" KST · "+language));
                if(j.error)card.append(small(uiMessage(j.error)));
                for(const w of j.warnings||[])card.append(small(uiMessage(w)));
                if(j.status==="completed"){const link=item("a",t("PDF 내려받기", "Download PDF"));link.href=feedUrl("/api/council/reports/"+encodeURIComponent(j.id)+"/pdf");card.append(link);}
                return card;
            }));
            if(jobs.some(j=>j.status==="queued"||j.status==="running"))reportTimer=setTimeout(updateReports,1800);
        }catch(e){notice(e.message);reportTimer=setTimeout(updateReports,6000);}
    }
    $("cn-report-form").onsubmit=async event=>{
        event.preventDefault();if(reportBusy)return;
        const b=event.submitter||$("cn-report-form").querySelector("button");
        reportBusy=true;b.disabled=true;notice("");
        try{
            const request={market:$("cn-report-market").value,source:"toss",query:$("cn-report-query").value.trim()};
            if(uiLocale==="en-US") request.language="en";
            await api("/reports",request);
            await updateReports();
        }catch(e){notice(e.message);}finally{reportBusy=false;b.disabled=false;}
    };
    $("stock-report-link").onclick=()=>{
        if(!state?.symbol)return;
        $("cn-report-market").value="KR";$("cn-report-query").value=state.symbol;
        navigateToPage("council");changeTab("reports");$("cn-report-query").focus();
    };
    window.addEventListener("ticklab:report-stock",event=>{
        navigateToPage("council");changeTab("reports");$("cn-report-market").value=event.detail.market;$("cn-report-query").value=event.detail.symbol;$("cn-report-query").focus();
    });
    function visibility(){
        if(host.hidden||document.hidden){stream?.close();stream=null;clearTimeout(reportTimer);clearInterval(pollTimer);pollTimer=null;return;}
        if(!stream && window.EventSource) {
            stream=new EventSource(feedUrl("/api/council/stream"));stream.onmessage=refresh;
        }
        if(!pollTimer)pollTimer=setInterval(refresh,10000);
        refresh();
        if(active==="reports")updateReports();
    }
    let homeChecked=Date.now();
    function updateHome() {
        if(document.hidden || $("home-view").hidden || Date.now()-homeChecked<30000)return;
        homeChecked=Date.now();
        api("/state").then(showHomeSignals).catch(()=>{});
    }
    window.addEventListener("ticklab:render",updateHome);
    window.addEventListener("ticklab:page",visibility);
    document.addEventListener("visibilitychange",visibility);
    if(location.pathname==="/ledger" || location.hash==="#ledger")openJournal(new URLSearchParams(location.search).get("book"));
    visibility();
})();
