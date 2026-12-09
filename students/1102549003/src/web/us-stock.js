"use strict";
(() => {
    const host=$("us-stock");
    const valid=t=>/^[A-Z][A-Z0-9.\-]{0,13}$/.test(t || "");
    const dollars = n => n == null || !Number.isFinite(Number(n)) ? "—" : uiText(digits(n,4)+"달러", "$"+digits(n,4));
    const shares = n => digits(n) + uiText("주", n === 1 ? " share" : " shares");
    const sideName = side => side === "BUY" ? uiText("매수", "Buy") : uiText("매도", "Sell");
    const asDate=t=>t==null?null:new Date(typeof t==="number"?t*1000:t);
    const dateLabel=(t,day=false)=>{
        const d=asDate(t);
        return d && Number.isFinite(d.getTime()) ? d.toLocaleString(uiLocale,{timeZone:day?"America/New_York":"Asia/Seoul",month:"short",day:"numeric",
            ...(day?{}:{hour:"2-digit",minute:"2-digit",hourCycle:"h23"})}) : "—";
    };
    host.innerHTML=`
        <section class="stock-hero us-hero"><div class="stock-overview"><span class="hero-badge" id="us-badge"></span>
        <div class="stock-identity"><div class="stock-name"><h1 id="us-name">${uiText("미국 종목 상세", "US stock details")}</h1><span id="us-symbol"></span><span class="source-label">${feedLabel} · ${uiText("미국", "US")}</span></div>
        <div class="current-price"><strong id="us-price">—</strong></div><p id="us-asof" class="cn-muted"></p>
        <div class="stock-trade-actions"><button id="us-favorite" type="button">${uiText("♡ 관심", "♡ Watchlist")}</button><button id="us-day" type="button">${uiText("단기투자 설정", "Intraday settings")}</button><button id="us-report" type="button">${uiText("기업 리포트", "Company report")}</button></div></div></div></section>
        <div class="cn-grid"><article class="cn-card"><header class="cn-hd"><h2>${uiText("가격 차트", "Price chart")}</h2><div class="hm-market-switch" role="group" aria-label="${uiText("미국 차트 주기", "US chart interval")}">
        <button type="button" data-us-interval="1m">${uiText("1분", "1 min")}</button><button type="button" data-us-interval="5m">${uiText("5분", "5 min")}</button><button type="button" data-us-interval="1d">${uiText("일봉", "Daily")}</button></div></header>
        <canvas id="us-chart" aria-label="${uiText("미국 주식 가격과 거래량", "US stock price and volume")}" role="img"></canvas><p id="us-candle-date" class="cn-muted"></p>
        </article><article class="cn-card"><h2>${uiText("최우선 호가", "Top of book")}</h2><dl class="us-book"><div><dt>${uiText("매수 1호가", "Best bid")}</dt><dd id="us-bid">—</dd></div><div><dt>${uiText("매도 1호가", "Best ask")}</dt><dd id="us-ask">—</dd></div></dl>
        <p id="us-book-date" class="cn-muted"></p>
        <form class="us-order" id="us-order"><h2>${uiText("미국 주식 주문", "US stock order")}</h2><p class="cn-sub">${uiText("수동매매 계좌 · 달러 시장가", "Manual trading account · USD market order")}</p>
        <div class="manual-sides" role="group" aria-label="${uiText("미국 주문 방향", "US order side")}"><button type="button" id="us-order-buy">${uiText("매수", "Buy")}</button><button type="button" id="us-order-sell">${uiText("매도", "Sell")}</button></div>
        <label class="manual-line" for="us-order-qty">${uiText("주문 수량 (주)", "Quantity (shares)")}<input id="us-order-qty" type="number" value="1" min="1" max="1000000000" step="1" required></label>
        <p id="us-order-assets" class="cn-muted"></p><button class="manual-primary" id="us-order-review" type="submit">${uiText("매수 주문 확인", "Review buy order")}</button>
        <p id="us-order-message" class="manual-feedback" role="status"></p></form></article></div><p id="us-note" role="status" class="cn-note"></p>
        <dialog class="manual-dialog" id="us-order-dialog" aria-labelledby="us-review-title"><h2 id="us-review-title">${uiText("미국 시장가 주문 확인", "Review US market order")}</h2><p id="us-review-stock"></p><p id="us-review-price" class="cn-muted"></p><p class="cn-muted">${feedLabel} · ${uiText("최신 호가와 잔량으로 모의 체결하며, 남은 수량은 취소됩니다.", "Your paper order fills against available size at the latest quote. Any unfilled shares are cancelled.")}</p>
        <div class="manual-actions"><button id="us-review-back" type="button" class="manual-secondary">${uiText("닫기", "Close")}</button><button id="us-review-send" type="button" class="manual-primary">${uiText("모의주문 제출", "Submit paper order")}</button></div></dialog>`;
    let symbol="", interval="1d", last=null, controller=null, timer=null, wallet=null,side="BUY",draft=null,sending=false,accountSeq=0;
    const orderDialog=$("us-order-dialog");
    function orderControls(){
        const buy=side==="BUY";
        for(const [code,b] of [["BUY",$("us-order-buy")],["SELL",$("us-order-sell")]]){
            b.setAttribute("aria-pressed",String(side===code));b.disabled=sending;
        }
        $("us-order-qty").disabled=sending;$("us-order-review").disabled=sending || !valid(symbol);
        $("us-order-review").textContent=buy ? uiText("매수 주문 확인", "Review buy order") : uiText("매도 주문 확인", "Review sell order");
        $("us-order-review").dataset.side=side;orderDialog.dataset.side=side;
        const held=wallet?.holdings?.find(h=>h.symbol===symbol)?.qty || 0;
        $("us-order-assets").textContent=wallet ? uiText("주문 가능 ", "Buying power ") + dollars(wallet.available_cash ?? wallet.cash) +
            uiText(" · 보유 ", " · Held ") + shares(held) : uiText("수동 계좌 잔액 확인 대기", "Waiting for manual account balance");
    }
    async function readWallet(){
        const seq=++accountSeq;
        try{
            const state=await api("/api/council/state");
            if(seq===accountSeq){wallet=state.manual_us_account;orderControls();}
        }catch{if(seq===accountSeq){wallet=null;orderControls();}}
    }
    for(const [id,code] of [["us-order-buy","BUY"],["us-order-sell","SELL"]]){
        $(id).onclick=()=>{side=code;$("us-order-message").textContent="";orderControls();};
    }
    $("us-order").onsubmit=e=>{
        e.preventDefault();
        const quantity=Number($("us-order-qty").value);
        if(sending || !valid(symbol) || !Number.isSafeInteger(quantity) || quantity<1 || quantity>1e9)return;
        const key=[feedStorageKey("ticklab.us-manual"),symbol,side,quantity].join(".");
        draft={key,symbol,side,quantity,request_id:sessionStorage.getItem(key) || crypto.randomUUID()};
        $("us-review-stock").textContent=symbol+" · "+sideName(side)+" "+shares(quantity)+uiText(" · 수동매매 계좌", " · Manual account");
        $("us-review-price").textContent=(side==="BUY" ? uiText("표시 매도 1호가 ","Displayed best ask ") : uiText("표시 매수 1호가 ","Displayed best bid "))+dollars(side==="BUY"?last?.ask:last?.bid);
        orderDialog.showModal();
    };
    $("us-review-back").onclick=()=>orderDialog.close();
    orderDialog.onclose=()=>{draft=null;};
    $("us-review-send").onclick=async()=>{
        if(!draft || sending || page!=="us" || draft.symbol!==symbol)return;
        const {key,...body}=draft;
        sessionStorage.setItem(key,body.request_id);
        sending=true;orderDialog.close();orderControls();$("us-order-message").textContent=uiText("주문을 확인하고 있어요.", "Checking order…");
        try{
            const r=await fetch(feedUrl("/api/council/manual/us/orders"),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
            const data=await r.json();
            if(!r.ok){
                const rejected=r.status>=400 && r.status<500 && ![408,425,429].includes(r.status);
                if(rejected)sessionStorage.removeItem(key);
                const detail=typeof data.detail==="string"?uiMessage(data.detail):uiText("주문 결과를 확인할 수 없어요.", "Could not confirm the order outcome.");
                throw Error((rejected?uiText("주문 거절 · 체결 0주 · ", "Order rejected · 0 shares filled · "):"")+detail);
            }
            sessionStorage.removeItem(key);
            const order=data.order;
            accountSeq++;wallet=data.account;
            const n=order.quantity,requested=order.requested_qty;
            const result = n > 0 ? shares(n) + uiText(" 체결 · 체결가 ", " filled at ") + dollars(order.price) +
                uiText(" · 수수료 ", " · Fee ") + dollars(order.fee) : uiText("체결 0주", "0 shares filled");
            const remainder = n < requested ? uiText(" · 잔량 " + shares(requested-n) + " 취소",
                                                     " · " + shares(requested-n) + " cancelled") : "";
            if(page==="us" && symbol===body.symbol)$("us-order-message").textContent =
                body.symbol+" "+sideName(body.side)+" "+shares(requested)+uiText(" 요청 · ", " requested · ")+result+remainder;
            if(page==="account")window.dispatchEvent(new Event("ticklab:manual-us-order"));
        }catch(err){
            if(page==="us" && symbol===body.symbol)$("us-order-message").textContent=err.message+(sessionStorage.getItem(key)?uiText(" 같은 종목·방향·수량으로 다시 확인하면 기존 주문 번호를 사용해요.", " Retry the same symbol, side and quantity to reuse this order ID."):"");
        }finally{sending=false;orderControls();}
    };
    function syncStar() {
        const on=window.ticklabFavorites?.has(symbol,"US") || false;
        $("us-favorite").textContent=(on?"♥ ":"♡ ")+uiText("관심","Watchlist");$("us-favorite").setAttribute("aria-pressed",String(on));
    }
    function show(data) {
        last=data;
        $("us-name").textContent=displayStockName(data || {symbol});$("us-symbol").textContent=symbol;
        $("us-badge").textContent=symbol.slice(0,2);$("us-price").textContent=dollars(data?.price);
        $("us-asof").textContent=data?.as_of ? uiText(dateLabel(data.as_of)+" KST 기준", "As of "+dateLabel(data.as_of)+" KST") : "";
        $("us-bid").textContent=dollars(data?.bid);$("us-ask").textContent=dollars(data?.ask);
        $("us-book-date").textContent=data?.book_time ? uiText(dateLabel(data.book_time)+" KST 기준", "As of "+dateLabel(data.book_time)+" KST") : "";
        const note = data?.note || "";
        const notes = {"토스 미국 주식 시세 · 달러 기준":"Toss US market data · USD",
                       "이 종목의 토스 체결가를 확인할 수 없습니다.":"The last trade price from Toss is unavailable."};
        $("us-note").textContent = uiText(note, notes[note] || uiMessage(note));
        syncStar();draw();
        host.querySelectorAll("[data-us-interval]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.usInterval===interval)));
    }
    function draw(){
        const canvas=$("us-chart");
        const bars=(last?.bars||[]).filter(b=>[b.open,b.high,b.low,b.close].every(Number.isFinite)).slice(-64);
        const w=Math.max(220,Math.floor(canvas.clientWidth)),h=245,r=window.devicePixelRatio||1;
        canvas.width=Math.floor(w*r);canvas.height=Math.floor(h*r);
        const ctx=canvas.getContext("2d");ctx.scale(r,r);
        $("us-candle-date").textContent=bars.length ? dateLabel(bars[0].time,interval==="1d")+" – "+dateLabel(bars.at(-1).time,interval==="1d")+(interval==="1d"?uiText(" · 미국 거래일"," · US trading dates"):" KST")+" · "+bars.length+uiText("개 봉",bars.length===1?" bar":" bars") : uiText("조회 가능한 봉이 없습니다.", "No bars available.");
        if (!bars.length) return;
        const high=Math.max(...bars.map(b=>b.high)), low=Math.min(...bars.map(b=>b.low));
        const range=high>low?high-low:Math.max(.01,high*.01),top=high+range*.03,bottom=low-range*.03;
        const left=3,right=w-62,width=right-left, step=width/bars.length, maxVolume=Math.max(1,...bars.map(b=>b.volume||0));
        const y=n=>10+(top-n)/(top-bottom)*178;
        ctx.font='11px system-ui';ctx.textBaseline='middle';
        for(let i=0;i<4;i++){
            const price=bottom+(top-bottom)*i/3,row=y(price);
            ctx.strokeStyle="#e4e9ed";ctx.beginPath();ctx.moveTo(left,row);ctx.lineTo(right,row);ctx.stroke();
            ctx.fillStyle="#657287";ctx.fillText(digits(price,2),right+5,row);
        }
        bars.forEach((b,i)=>{
            const x=left+(i+.5)*step,body=Math.min(10,Math.max(1,step*.65));
            ctx.fillStyle=ctx.strokeStyle=b.close>=b.open?"#da535e":"#397ee4";
            ctx.beginPath();ctx.moveTo(x,y(b.high));ctx.lineTo(x,y(b.low));ctx.stroke();
            ctx.fillRect(x-body/2,Math.min(y(b.open),y(b.close)),body,Math.max(1,Math.abs(y(b.close)-y(b.open))));
            ctx.globalAlpha=.38;const v=(b.volume||0)/maxVolume*34;ctx.fillRect(x-body/2,235-v,body,v);ctx.globalAlpha=1;
        });
    }
    async function refresh(reset=false){
        if(page!=="us" || document.hidden)return;
        const requested=new URLSearchParams(location.search).get("symbol")?.toUpperCase()||"";
        if(!valid(requested)){$("us-note").textContent=uiText("미국 종목코드를 확인하세요.", "Enter a valid US ticker.");return;}
        if(requested!==symbol){symbol=requested;interval="1d";reset=true;side="BUY";$("us-order-qty").value="1";$("us-order-message").textContent="";orderControls();}
        if(reset)show(null);
        controller?.abort();const call=new AbortController();controller=call;
        try{
            const r=await fetch(feedUrl("/api/us/stocks/"+encodeURIComponent(symbol)+"?interval="+interval+"&count=64"),{signal:call.signal,cache:"no-store"});
            const d=await r.json();
            if(!r.ok)throw Error(typeof d.detail==="string"?uiMessage(d.detail):uiText("미국 시세를 조회할 수 없습니다.", "US market data is unavailable."));
            if(controller===call)show(d);
        }catch(e){if(!call.signal.aborted && controller===call)$("us-note").textContent=e.message;}
        finally{if(controller===call)controller=null;}
    }
    function visibility(){
        clearInterval(timer);timer=null;controller?.abort(); controller=null;
        if(orderDialog.open)orderDialog.close();
        if(page==="us"&&!document.hidden){refresh();readWallet();timer=setInterval(refresh,20000);}
    }
    window.openUSStock=code=>{
        if(!valid(code))return;
        if(page==="workspace")rememberStock(currentStock());
        const params=new URLSearchParams({market:"US",symbol:code});
        history.pushState({ticklabBack:true},"",dashboardUrl("/workspace?"+params));
        setPage("us",true);
    };
    $("us-favorite").onclick=()=>{if(symbol)window.ticklabFavorites.toggle(symbol,last?.name || symbol,"US",last?.englishName);};
    $("us-day").onclick=()=>{if(symbol)window.dispatchEvent(new CustomEvent("ticklab:day-stock",{detail:{market:"US",symbol}}));};
    $("us-report").onclick=()=>{if(symbol)window.dispatchEvent(new CustomEvent("ticklab:report-stock",{detail:{market:"US",symbol}}));};
    host.querySelectorAll("[data-us-interval]").forEach(b=>b.onclick=()=>{if(interval!==b.dataset.usInterval){interval=b.dataset.usInterval;refresh(true);}});
    window.addEventListener("ticklab:page",visibility);
    window.addEventListener("ticklab:favorites",syncStar);
    document.addEventListener("visibilitychange",visibility);
    window.addEventListener("resize",()=>{if(page==="us")draw();});
    visibility();
})();
