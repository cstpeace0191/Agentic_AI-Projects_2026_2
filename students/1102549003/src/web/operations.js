/* The console reflects accepted server settings and observed model turns. */
"use strict";
(() => {
    const t = uiText;
    const names={KR:t("한국장", "Korean market"),US:t("미국장", "US market")};
    const phases = {
        regular: t("정규장", "Regular session"),
        pre: t("프리마켓", "Pre-market"),
        after: t("애프터마켓", "After-hours"),
        day: t("데이마켓", "Day session"),
        closed: t("장 마감", "Market closed"),
        unknown: t("거래시간 미확인", "Market hours unknown")
    };
    const states = {
        scheduled: t("시작 예약", "Scheduled"),
        cancelled: t("취소", "Canceled"),
        waiting: t("다음 판단 대기", "Waiting for next decision"),
        analyzing: t("AI 분석 중", "AI analyzing"),
        paused: t("시장 일시정지", "Market paused"),
        closing: t("청산 대기", "Pending liquidation"),
        completed: t("종료", "Finished"),
        error: t("오류", "Error"),
        running: t("운용 중", "Running")
    };
    const stages = {
        analyzing: t("분석 중", "Analyzing"),
        ready: t("새 호가 대기", "Waiting for a new quote"),
        skipped: t("주문 없음", "No order"),
        unfilled: t("미체결", "Unfilled"),
        filled: t("체결 완료", "Filled"),
        partial: t("부분 체결", "Partially filled"),
        done: t("처리 완료", "Processed"),
        error: t("오류", "Error")
    };
    const actions = {
        PENDING: t("판단 대기", "Awaiting decision"),
        BUY: t("매수", "Buy"),
        SELL: t("매도", "Sell"),
        HOLD: t("관망", "Wait"),
        CLOSE: t("종료 청산", "Close session positions"),
        SKIP: t("미실행", "Skipped")
    };
    const roleNames = {
        technical: t("기술분석가", "Technical analyst"),
        flow: t("거래흐름분석가", "Order flow analyst"),
        information: t("정보분석가", "Research analyst"),
        buyer: t("매수전문가", "Buy specialist"),
        seller: t("매도전문가", "Sell specialist"),
        strategist: t("투자전략가", "Investment strategist"),
        intraday: t("단기투자 전략가", "Intraday strategist")
    };
    const roleTasks = {
        technical: t("추세·지지·저항", "Trend, support and resistance"),
        flow: t("거래량·호가", "Volume and quotes"),
        information: t("뉴스·공시", "News and filings"),
        buyer: t("매수·추가 진입", "Initial and additional purchases"),
        seller: t("분할 매도·청산", "Partial sales and liquidation"),
        strategist: t("계좌 전략 결정", "Account strategy"),
        intraday: t("1분봉 매매 판단", "One-minute trading decisions")
    };
    const value=(v,m)=>v==null?"—":digits(v,m==="US"?4:0)+(m==="US"?t("달러", " USD"):t("원", " KRW"));
    const shares=n=>digits(n)+t("주", Number(n)===1 ? " share" : " shares");
    const stamp=t=>t==null?"—":fullTime(t);
    const marketBox=$("operation-markets"), agentBox=$("agent-activity"), sessionsBox=$("cn-intraday");
    let current=null, busy=false, pendingStart=null, lastRuns=null, online=false;
    marketBox.innerHTML=Object.entries(names).map(([m,name])=>`
        <article class="op-market" data-op-market="${m}">
          <header><div><h2>${name}</h2><span id="op-phase-${m}" class="op-phase">${t("연결 중", "Connecting")}</span></div></header>
          <div class="op-market-permissions"><div class="op-market-toggle"><span>${t("자동매매", "Automated trading")}</span><small id="op-allow-${m}">${t("확인 중", "Checking")}</small><button id="desk-market-${m}" type="button" class="op-switch" role="switch" aria-label="${t(`${name} 자동매매 허용`, `Enable automated trading for the ${name}`)}" aria-checked="false" disabled><span></span></button></div>
          <div class="op-market-toggle"><span>${t("단기투자", "Intraday")}</span><small id="day-allow-${m}">${t("확인 중", "Checking")}</small><button id="day-switch-${m}" type="button" class="op-switch" role="switch" aria-label="${t(`${name} 단기투자 허용`, `Enable intraday trading for the ${name}`)}" aria-checked="false" disabled><span></span></button></div></div>
          <p id="op-policy-${m}">${t("자동매매 설정 조회 중", "Loading automation settings")}</p><dl><div><dt>${t("최근 호가 확인", "Last quote")}</dt><dd id="op-quote-${m}">—</dd></div><div><dt>${t("최근 AI 판단", "Last AI decision")}</dt><dd id="op-decision-${m}">—</dd></div></dl>
        </article>`).join("");
    sessionsBox.innerHTML=`
        <div class="cn-grid op-day-grid"><section class="cn-card"><header class="cn-hd"><h2>${t("시간 지정 단기투자", "Timed intraday trading")}</h2><span class="cn-sub">${feedLabel} · ${t("모의투자", "Paper trading")}</span></header>
          <form id="day-form" class="op-day-form">
            <label>${t("거래 시장", "Market")}<select id="day-market"><option value="KR">${t("한국 · 원화", "Korea · KRW")}</option><option value="US">${t("미국 · 달러", "US · USD")}</option></select></label>
            <label>${t("종목코드", "Symbol")}<input id="day-symbol" placeholder="005930" required maxlength="14" autocomplete="off"></label>
            <label><span id="day-budget-label">${t("운용 예산 (원)", "Session budget (KRW)")}</span><input id="day-budget" type="number" min="1" step="1" required placeholder="1000000" aria-labelledby="day-budget-label" aria-describedby="day-budget-help"><small id="day-budget-help">${t("매수 비중은 최초 예산에 적용돼요. 배정액이 1주 가격보다 작거나 잔액이 수수료까지 충당하지 못하면 주문은 0주예요.", "Buy allocations use the starting budget. The order size is zero if the allocation covers less than one share or available cash cannot cover fees.")}</small></label>
            <label>${t("운용 시간 (분)", "Duration (minutes)")}<input id="day-duration" type="number" min="1" max="390" step="1" value="60" required></label>
            <label>${t("시작 방식", "Start")}<select id="day-when"><option value="now">${t("지금 시작", "Start now")}</option><option value="scheduled">${t("시간 지정", "Schedule")}</option></select></label>
            <label id="day-at-row" hidden><span id="day-timezone"></span><input id="day-at" type="datetime-local"></label>
            <p class="cn-muted" id="day-help"></p><button type="submit" id="day-start" class="cn-btn cn-accent" disabled>${t("단기투자 세션 시작", "Start intraday session")}</button>
          </form><p id="day-feedback" role="status" class="cn-note"></p></section>
          <aside class="cn-card op-rules"><h2>${t("매매 방식", "Trading rules")}</h2>
            <dl><div><dt>${t("판단 주기", "Decision interval")}</dt><dd>${t("1분봉이 마감되면 AI가 매수·매도 비중 또는 관망을 결정합니다. 모델 API 이용료가 발생합니다.", "After each one-minute bar closes, the agent chooses a buy or sell allocation or waits. Model API charges apply.")}</dd></div>
            <div><dt>${t("분할 주문", "Partial orders")}</dt><dd>${t("배정 예산과 세션 매수분 안에서 정수 주 단위로 거래하며, 최신 호가와 잔량을 확인합니다.", "The session trades whole shares within its budget and positions, using the latest bid, ask and available size.")}</dd></div>
            <div><dt>${t("시간 종료", "End of session")}</dt><dd>${t("세션에서 산 잔여 주식만 청산합니다. 시장이 닫혔거나 실행 가능한 호가가 없으면 청산 대기로 남습니다.", "The session closes its remaining positions. Liquidation stays pending until the market is open and an executable quote is available.")}</dd></div></dl>
          </aside></div>
        <section class="cn-card op-sessions"><header class="cn-hd"><h2>${t("단기투자 계좌", "Intraday account")}</h2><a class="cn-shortcut" href="/ledger?book=intraday" data-council-history="intraday">${t("단기투자 일지 전체 보기", "View intraday journal")}</a></header><div id="day-wallets" class="cn-account"></div><div id="day-holdings"></div></section>
        <section class="cn-card op-sessions"><header class="cn-hd"><h2>${t("단기투자 세션 기록", "Intraday sessions")}</h2><span id="day-count" class="cn-sub"></span></header><div id="day-runs"></div></section>`;
    const feedback=$("day-feedback");
    function validMarketCode(m,code){return (m==="US"?/^[A-Z][A-Z0-9.\-]{0,13}$/:/^[A-Z0-9]{6}$/).test(code);}
    function warn(value){
        $("cn-notice").hidden=!value;$("cn-notice").textContent=uiMessage(value || "");
    }
    async function mutate(path,payload){
        if(busy || !online)return false;
        busy=true;controls();warn("");
        try{
            const next=await api("/api/council/"+path,payload);
            window.dispatchEvent(new CustomEvent("ticklab:council-saved",{detail:next}));
            return true;
        }catch(err){warn(err.message);return false;}
        finally{busy=false;controls();}
    }
    function marketState(m,intraday=false){return current?.[intraday?"intraday_market_enabled":"market_enabled"]?.[m]===true;}
    function setMarket(m){
        $("day-market").value=m;
        $("day-symbol").placeholder=m==="US"?"NVDA":"005930";
        $("day-budget").placeholder=m==="US"?"1000":"1000000";
        $("day-budget").min=m==="US"?"0.01":"1";$("day-budget").step=m==="US"?"0.01":"1";
        const unit=m==="US"?t("달러", "USD"):t("원", "KRW");
        $("day-budget-label").textContent=t(`운용 예산 (${unit})`, `Session budget (${unit})`); controls();
    }
    function controls(){
        for(const m of Object.keys(names)){
            const btn=$("desk-market-"+m);btn.disabled=busy || !online || current?.market_enabled?.[m]==null;
            btn.setAttribute("aria-checked",String(marketState(m)));
            const day=$("day-switch-"+m);day.disabled=busy || !online || current?.intraday_market_enabled?.[m]==null;
            day.setAttribute("aria-checked",String(marketState(m,true)));
        }
        const m=$("day-market").value, allowed=marketState(m,true);
        const hasFeed=current?.has_feed ?? current?.has_toss;
        const ready=online && allowed && hasFeed && current?.has_ai;
        $("day-start").disabled=busy || !ready;
        $("day-help").textContent=!online?t("서버 연결을 확인하고 있어요.", "Checking server connection."):!allowed?t(`${names[m]} 단기투자 스위치를 켜면 세션을 시작할 수 있어요.`, `Enable intraday trading for the ${names[m]} to start a session.`):
            !hasFeed?t("시세 연결이 필요해요.", "A market data connection is required."):!current.has_ai?t("OpenAI API 키가 필요해요.", "An OpenAI API key is required."):
            sampleFeed?t("선택한 시장의 시연용 1분봉과 호가로 운용합니다.", "Uses sample one-minute bars and quotes for the selected market."):
            m==="US"?t("토스가 거래 가능으로 제공한 미국장 시간에 운용합니다.", "Runs during US trading sessions available through Toss."):t("한국 정규장에 운용합니다.", "Runs during regular Korean market hours.");
        sessionsBox.querySelectorAll("[data-stop-session]").forEach(b=>b.disabled=busy || !online);
    }
    const zone=Intl.DateTimeFormat().resolvedOptions().timeZone || t("기기 현지시각", "device local time");
    $("day-timezone").textContent=t("시작 시각 (", "Start time (")+zone+")";
    function localInput(ts){
        const d=new Date(ts);return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16);
    }
    $("day-when").onchange=()=>{
        const future=$("day-when").value==="scheduled", input=$("day-at"),now=Date.now();
        $("day-at-row").hidden=!future;input.required=future;input.disabled=!future;
        if(future){
            input.min=localInput(now+60000);input.max=localInput(now+7*86400000);
            if(!input.value || input.value<input.min)input.value=localInput(now+5*60000);
        }
        $("day-start").textContent=future?t("단기투자 시작 예약", "Schedule session"):t("단기투자 세션 시작", "Start intraday session");
    };
    $("day-when").onchange();
    for(const m of Object.keys(names)){
        $("desk-market-"+m).onclick=()=>mutate("markets",{market:m,enabled:!marketState(m)});
        $("day-switch-"+m).onclick=()=>mutate("intraday/markets",{market:m,enabled:!marketState(m,true)});
    }
    $("day-market").onchange=()=>{setMarket($("day-market").value);$("day-symbol").value="";$("day-budget").value="";};
    $("day-form").oninput=()=>{pendingStart=null;feedback.textContent="";};
    $("day-form").onsubmit=async e=>{
        e.preventDefault();
        const market=$("day-market").value,symbol=$("day-symbol").value.trim().toUpperCase();
        if(!validMarketCode(market,symbol)){feedback.textContent=t("거래 시장과 종목코드를 확인하세요.", "Check the market and symbol.");$("day-symbol").focus();return;}
        const budget=Number($("day-budget").value),duration_minutes=Number($("day-duration").value);
        const body={market,symbol,budget,duration_minutes};
        if($("day-when").value==="scheduled"){
            const start=new Date($("day-at").value).getTime(),now=Date.now();
            if(!Number.isFinite(start) || start<=now || start>now+7*86400000){feedback.textContent=t("시작 시각은 지금부터 7일 안으로 선택하세요.", "Choose a start time within the next seven days.");return;}
            body.starts_at=start/1000;
        }
        const signature=JSON.stringify(body);
        if(pendingStart?.signature!==signature)pendingStart={signature,request_id:crypto.randomUUID()};
        if(await mutate("intraday",{...body,request_id:pendingStart.request_id})){
            feedback.textContent=symbol+t(" 세션 시작을 접수했어요.", " session request received.");pendingStart=null;
        }
    };
    $("day-runs").onclick=async e=>{
        const id=e.target.closest("[data-stop-session]")?.dataset.stopSession;
        if(id && await mutate("intraday/"+encodeURIComponent(id)+"/stop",{}))feedback.textContent=t("종료·청산을 요청했어요.", "Session close and liquidation requested.");
    };
    function drawMarkets(){
        for(const m of Object.keys(names)){
            const a=current.market_activity?.[m] || {}, enabled=marketState(m);
            const count=(current.intraday||[]).filter(s=>s.market===m && !["completed","cancelled"].includes(s.status)).length;
            const delegation={full:t("계좌 전체 운용", "Full account delegation"),selected:t("지정 종목 운용", "Selected symbols"),off:t("일반 자동매매 꺼짐", "Automated trading off")}[current.delegation];
            $("op-allow-"+m).textContent=enabled?t("주문 허용", "Orders enabled"):t("주문 중지", "Orders paused");
            $("day-allow-"+m).textContent=marketState(m,true)?t("주문 허용", "Orders enabled"):t("주문 중지", "Orders paused");
            const sessions=count ? t(`단기투자 세션 ${count}개`, `Active intraday sessions · ${count}`) : t("단기투자 세션 없음", "No intraday sessions");
            $("op-policy-"+m).textContent=[enabled?delegation:t("자동매매 일시중지", "Automated trading paused"),sessions].filter(Boolean).join(" · ");
            const phase=$("op-phase-"+m);
            phase.textContent=phases[a.phase]||t("거래시간 미확인", "Market hours unknown");phase.classList.toggle("op-available",Boolean(a.tradable));
            $("op-quote-"+m).textContent=stamp(a.last_quote);$("op-decision-"+m).textContent=stamp(a.last_decision);
        }
    }
    function drawAgents(){
        const agents=current.agents || [], runs=current.intraday||[];
        const nums=agents.filter(a=>a.active>0).length, dayActive=runs.filter(s=>s.activity==="analyzing").length;
        const total=nums+(agents.some(a=>a.role==="intraday")?0:dayActive);
        const summary=$("agent-summary");
        summary.textContent=agents.length?t(`${agents.length}개 중 ${total}개 분석 중`, `${total} of ${agents.length} analyzing`):t("상태 확인 중", "Checking status");
        summary.classList.toggle("op-active",total>0);
        agentBox.replaceChildren(...agents.map(a=>{
            const row=element("div","op-agent"),head=element("div","op-agent-head");
            const name=t(a.name || roleNames[a.role], roleNames[a.role] || uiMessage(a.name || "")) || a.role;
            const running=Number(a.active)>0;
            const eligible=Object.values(current.market_enabled||{}).some(Boolean);
            const planned=a.role==="intraday"?runs.some(s=>s.status!=="completed" && marketState(s.market,true)):
                a.role==="information" || a.role==="strategist" || current.running && eligible;
            const status=running?t("분석 중", "Analyzing"):!current.has_ai?t("키 미설정", "API key missing"):planned?t("호출 대기", "Ready"):t("운용 중지", "Stopped");
            head.append(element("strong","",name),element("span","op-tag"+(running?" op-active":""),status));
            const calls=t(`AI 호출 ${digits(a.calls)}회`, `AI calls ${digits(a.calls)}`)+(a.errors?t(` · 오류 ${digits(a.errors)}회`, ` · Errors ${digits(a.errors)}`):"");
            row.append(head,element("p","",roleTasks[a.role]||""),element("div","cn-sub",[calls,a.last_finished?t("최근 완료 ", "Last finished ")+stamp(a.last_finished):a.last_started?t("시작 ", "Started ")+stamp(a.last_started):""].filter(Boolean).join(" · ")));
            if(a.skill)row.append(element("div","cn-sub op-agent-skill", t("스킬", "Skill")+" · "+a.skill));
            return row;
        }));
        if(!agents.length)agentBox.append(element("p","cn-muted",t("에이전트별 활동 기록을 기다리고 있어요.", "Waiting for agent activity.")));
        $("agent-last-seen").textContent=t("카운터는 현재 서버 실행 기준 · 업데이트 ", "Counts since server startup · Updated ")+new Date().toLocaleTimeString(uiLocale,{timeZone:"Asia/Seoul",hour12:false})+" KST";
    }
    function drawTimes(){
        if(page!=="council" || document.hidden)return;
        for(const item of sessionsBox.querySelectorAll("[data-countdown]")){
            const seconds=Math.max(0,Math.ceil(Number(item.dataset.countdown)-Date.now()/1000));
            const waiting=item.dataset.waiting==="true", mins=Math.floor(seconds/60), secs=String(seconds%60).padStart(2,"0");
            if (!seconds) item.textContent=waiting?t("시작 대기", "Awaiting start"):t("운용 시간 종료", "Session time elapsed");
            else item.textContent=t(`${waiting ? "시작까지 " : ""}${mins}분 ${secs}초 남음`,
                waiting ? `Starts in ${mins}m ${secs}s` : `${mins}m ${secs}s remaining`);
        }
    }
    function decisionLabel(d){
        if(d.stage==="skipped")return t("AI 호출 생략", "AI call skipped");
        const action=actions[d.action] || d.action || "—";
        return ["BUY","SELL"].includes(d.action) && d.percent>0 && d.percent<100 ? t("분할 ", "Partial ")+action : action;
    }
    function orderStatus(d){
        if(d.requested_qty===0 && !d.filled_qty && ["done","unfilled"].includes(d.stage))return t("주문 없음", "No order");
        return stages[d.stage] || "—";
    }
    function orderUnits(d){
        const pending=["analyzing","ready"].includes(d.stage);
        const requested=pending && !d.requested_qty?t("산정 대기", "Pending"):d.requested_qty==null?"—":shares(d.requested_qty);
        return {requested,filled:d.filled_qty==null?"—":shares(d.filled_qty)};
    }
    function drawRuns(){
        const runs=current.intraday || [], signature=JSON.stringify(runs);
        if(signature===lastRuns){drawTimes();return;} lastRuns=signature;
        const box=$("day-runs"),open=new Set([...box.querySelectorAll("details[open]")].map(d=>d.dataset.session));
        const sorted=[...runs].sort((a,b)=>Number(a.status==="completed")-Number(b.status==="completed") || b.started_at-a.started_at);
        $("day-count").textContent=sorted.length?t("진행 ", "Active ")+sorted.filter(r=>!["completed","cancelled"].includes(r.status)).length+t(" · 전체 ", " · Total ")+sorted.length:"";
        box.replaceChildren(...sorted.map(s=>{
            const block=element("article","op-run"),head=element("header","op-run-head"), identity=element("div","");
            identity.append(element("span","cn-sub",names[s.market] +" · "+s.duration_minutes+t("분", " min")),element("h3","",s.symbol));
            const status=element("div","op-run-status"), badge=element("span","op-tag"+(s.activity==="analyzing"?" op-active":""),states[s.status] || s.status);
            status.append(badge);
            if(s.status==="running" || s.status==="scheduled"){
                const count=element("span","cn-muted");count.dataset.countdown=s.status==="scheduled"?s.started_at:s.ends_at;count.dataset.waiting=String(s.status==="scheduled");status.append(count);
                const quit=element("button","cn-btn",s.status==="scheduled"?t("예약 취소", "Cancel session"):t("종료·청산 요청", "End session and liquidate"));quit.type="button";quit.dataset.stopSession=s.id;status.append(quit);
            }
            head.append(identity,status);block.append(head);
            const info=element("dl","op-run-stats");
            for(const [k,v] of [[t("운용 예산", "Session budget"),value(s.budget,s.market)],[t("세션 보유", "Session holdings"),shares(s.quantity)],[t("남은 현금", "Remaining cash"),value(s.balance,s.market)],[t("실현손익", "Realized P&L"),value(s.realized,s.market)]]){
                const div=element("div","");div.append(element("dt","",k),element("dd","",v));info.append(div);
            }
            block.append(info,element("p","cn-muted",[stamp(s.started_at)+" → "+stamp(s.ends_at)+" KST",states[s.activity]||s.activity,uiMessage(s.reason || "")].filter(Boolean).join(" · ")));
            const events=s.recent||[], detail=element("details","cn-detail");detail.dataset.session=s.id;detail.open=open.has(String(s.id));
            const last=s.last_decision || events[0];
            if(last){
                const units=orderUnits(last);
                const skipped=last.stage==="skipped";
                block.append(element("p","op-latest",[skipped?t("최근 사전 점검", "Latest pre-trade check"):t("최근 판단", "Latest decision"),stamp(last.at || last.minute),decisionLabel(last),last.percent>0?digits(last.percent)+"%":"",orderStatus(last)].filter(Boolean).join(" · ")),
                    element("p","cn-sub",t("주문 요청 ", "Requested ")+units.requested+t(" · 체결 ", " · Filled ")+units.filled));
                if(last.reason)block.append(element("p","cn-muted",(skipped?t("점검 사유 · ", "Check reason · "):t("판단 근거 · ", "Rationale · "))+uiMessage(last.reason)));
                if(last.outcome)block.append(element("p","cn-muted",t("주문 결과 · ", "Order outcome · ")+uiMessage(last.outcome)));
            }
            detail.append(element("summary","",t(`최근 1분 점검·매매 기록 ${events.length}건`, `Recent one-minute checks and trades · ${events.length}`)));
            if(events.length){
                detail.append(table([t("시각 (KST)", "Time (KST)"),t("판단", "Decision"),t("주문 상태", "Order status"),t("지시 비중", "Allocation"),t("요청 수량", "Requested shares"),t("체결 수량", "Filled quantity"),t("체결가", "Fill price"),t("근거·결과", "Rationale and outcome")],events.map(d=>{
                    const units=orderUnits(d);
                    return [stamp(d.at || d.minute),decisionLabel(d),orderStatus(d),d.percent!=null && d.stage!=="skipped"?digits(d.percent)+"%":"—",
                        units.requested,units.filled,value(d.price,s.market),[d.reason,d.outcome].filter(Boolean).map(v=>uiMessage(v)).join(" · ") || "—"];
                })));
            }else detail.append(element("p","cn-muted",t("기록된 분봉 판단이 없어요.", "No one-minute decisions recorded.")));
            block.append(detail);return block;
        }));
        if(!sorted.length)box.append(element("p","cn-muted",t("시작한 단기투자 세션이 없습니다.", "No intraday sessions yet.")));
        drawTimes();
    }
    window.addEventListener("ticklab:council-state",e=>{
        current=e.detail;online=true;drawMarkets();drawAgents();drawRuns();controls();
        window.ticklabAccountViews.wallets(current.intraday_accounts,$("day-wallets"),$("day-holdings"));
    });
    window.addEventListener("ticklab:council-offline",()=>{
        online=false;controls();
        for(const a of agentBox.querySelectorAll(".op-active")){a.classList.remove("op-active");a.textContent=t("상태 미확인", "Status unknown");}
        for(const m of Object.keys(names)){
            $("op-policy-"+m).textContent=t("서버 연결 대기", "Waiting for server");$("op-allow-"+m).textContent=t("상태 미확인", "Status unknown");$("day-allow-"+m).textContent=t("상태 미확인", "Status unknown");
            $("op-phase-"+m).classList.remove("op-available");$("op-phase-"+m).textContent=t("거래시간 미확인", "Market hours unknown");
        }
        $("agent-summary").textContent=t("연결 대기", "Awaiting connection");$("agent-summary").classList.remove("op-active");
        $("agent-last-seen").textContent=t("서버 연결이 끊겨 에이전트의 현재 상태를 확인할 수 없어요.", "Server disconnected. Agent status is unavailable.");
    });
    window.addEventListener("ticklab:day-stock",e=>{
        navigateToPage("council");window.dispatchEvent(new CustomEvent("ticklab:council-tab",{detail:"intraday"}));
        setMarket(e.detail.market);$("day-symbol").value=e.detail.symbol;$("day-budget").focus();
    });
    setMarket("KR");setInterval(drawTimes,1000);
})();
