"use strict";
(() => {
    const ticket = $("manual-ticket"), accountPage = $("paper-account");
    if (!ticket || !accountPage) return;
    const t = uiText;
    const won = n => n == null ? "—" : t(digits(n) + "원", "₩" + digits(n));
    const shares = n => n == null ? "—" : digits(n) + t("주", Number(n) === 1 ? " share" : " shares");
    const sideName = s => s === "BUY" ? t("매수","Buy") : t("매도","Sell");
    const orderStatus = o => ({
        OPEN:t("미체결","Open"), PARTIAL:t("일부 체결","Partially filled"), FILLED:t("체결 완료","Filled"),
        CANCELED:o.filled_qty ? t("잔량 취소","Remainder canceled") : t("취소 완료","Canceled")
    })[o.status] || o.status;
    const valid = x => Number.isSafeInteger(x) && x > 0 && x <= 1e9;
    const fee = (gross, side) => Math.ceil(gross * (side === "BUY" ? 2 : 17) / 10000);
    const accounts = new Map(), fetching = new Map(), checked = new Map(), errors = new Map();
    const key = () => state ? state.source + "/" + state.symbol : "";
    let side = "BUY", type = "LIMIT", selected = "", tab = "holdings";
    let currentDialog = null, inFlight = false, signature = "", priceEdited = false;

    ticket.innerHTML = `
        <div class="manual-title"><h2>${t("주문하기","Place an order")}</h2><span>${t("수동매매 계좌 · 모의투자","Manual account · Paper trading")}</span></div>
        <div class="manual-sides" aria-label="${t("주문 방향","Order side")}"><button type="button" id="manual-buy">${sideName("BUY")}</button><button type="button" id="manual-sell">${sideName("SELL")}</button></div>
        <form class="manual-form" id="manual-form">
          <label class="manual-line" for="manual-type"><span>${t("주문 방식","Order type")}</span>
            <select id="manual-type"><option value="LIMIT">${t("지정가","Limit")}</option><option value="MARKET">${t("시장가","Market")}</option></select></label>
          <label class="manual-line" id="manual-price-row" for="manual-price"><span>${t("주당 가격","Price per share")}</span>
            <span class="manual-input"><input id="manual-price" type="number" inputmode="numeric" min="1" max="1000000000" step="1" autocomplete="off" placeholder="${t("가격","Price")}"><span>${t("원","KRW")}</span></span></label>
          <div class="manual-line" id="manual-market-row" hidden><span>${t("예상 체결가","Estimated fill price")}</span><strong id="manual-market-price"></strong></div>
          <div class="manual-line"><label for="manual-qty">${t("수량","Quantity")}</label><div class="manual-input manual-stepper">
            <button type="button" id="manual-less" aria-label="${t("수량 1주 줄이기","Remove one share")}">−</button><input id="manual-qty" type="number" inputmode="numeric" min="1" max="1000000000" step="1" value="1" required autocomplete="off"><span>${t("주","shares")}</span><button type="button" id="manual-more" aria-label="${t("수량 1주 늘리기","Add one share")}">+</button></div></div>
          <div class="manual-ratios" aria-label="${t("주문 가능 비율","Percentage of available funds or shares")}"><button data-ratio="25" type="button">25%</button><button data-ratio="50" type="button">50%</button><button data-ratio="75" type="button">75%</button><button data-ratio="100" type="button">${t("최대","Max")}</button></div>
          <dl class="manual-totals"><div><dt id="manual-power-label"></dt><dd id="manual-power">—</dd></div><div><dt id="manual-fee-label">${t("예상 비용","Estimated fees")}</dt><dd id="manual-fee">—</dd></div><div class="manual-total"><dt id="manual-total-label">${t("예상 결제금액","Estimated total")}</dt><dd id="manual-total">—</dd></div></dl>
          <button type="submit" id="manual-review" class="manual-primary">${t("매수 주문","Review buy order")}</button>
        </form>
        <p class="manual-note" id="manual-hint"></p><p class="manual-feedback" id="manual-message" role="status"></p>
        <a href="/account" data-nav="account" class="manual-link" id="manual-order-history">${t("내 주문 내역 보기","View my orders")}</a>`;
    accountPage.innerHTML = `
        <nav class="cn-nav" aria-label="${t("모의계좌 선택","Paper accounts")}"><button type="button" data-account-book="manual" aria-pressed="true">${t("수동매매 계좌","Manual account")}</button><button type="button" data-account-book="auto" aria-pressed="false">${t("AI 자동매매 계좌","AI trading account")}</button><button type="button" data-account-book="intraday" aria-pressed="false">${t("단기투자 계좌","Intraday account")}</button></nav>
        <section data-account-panel="manual" class="account-book"><div class="manual-account-top"><h2>${t("수동매매 계좌","Manual account")}</h2><span class="cn-sub">${t("국내 주식 · 원화","Korean stocks · KRW")}</span></div>
        <div id="manual-balances" class="manual-balances"></div>
        <div class="manual-account-card"><nav class="manual-account-tabs" aria-label="${t("모의계좌 내역","Manual account activity")}"><button data-manual-tab="holdings">${t("보유 종목","Holdings")}</button><button data-manual-tab="orders">${t("주문 내역","Orders")}</button><button data-manual-tab="fills">${t("체결 내역","Fills")}</button></nav>
        <p id="manual-account-message" class="manual-feedback" role="status"></p><div id="manual-records"></div></div>
        <div class="cn-card"><header class="cn-hd"><h2>${t("미국 주식","US stocks")}</h2><span class="cn-sub">${t("수동매매 · 달러","Manual trading · USD")}</span></header><div id="account-manual-wallets" class="cn-account"></div><div id="account-manual-holdings"></div></div>
        <div class="cn-card"><header class="cn-hd"><h2>${t("미국 수동매매 일지","US manual trading journal")}</h2><a class="cn-shortcut" href="/ledger?book=manual" data-council-history="manual">${t("미국 수동매매 일지 전체 보기","View full US manual journal")}</a></header><div id="account-manual-events"></div></div></section>
        ${[["auto","AI 자동매매","AI trading"],["intraday","단기투자","Intraday"]].map(([key,ko,en])=>`
        <section data-account-panel="${key}" class="account-book" hidden>
          <div class="cn-card"><header class="cn-hd"><h2>${t(ko+" 계좌",en+" account")}</h2><span class="cn-sub">${t("국내·미국 주식","Korean and US stocks")}</span></header>
          <div id="account-${key}-wallets" class="cn-account"></div><div id="account-${key}-holdings"></div></div>
          <div class="cn-card"><header class="cn-hd"><h2>${t("최근 "+ko+" 일지","Recent "+(key==="auto"?"AI trading":"intraday")+" activity")}</h2><a class="cn-shortcut" href="/ledger?book=${key}" data-council-history="${key}">${t(ko+" 일지 전체 보기","View full journal")}</a></header><div id="account-${key}-events"></div></div>
          ${key==="auto"?'<div id="account-management"></div>':`<button type="button" class="cn-btn account-session-link" id="account-day-sessions">${t("단기투자 세션 관리","Manage intraday sessions")}</button>`}
        </section>`).join("")}`;
    function selectAccount(book){
        accountPage.querySelectorAll("[data-account-book]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.accountBook===book)));
        accountPage.querySelectorAll("[data-account-panel]").forEach(p=>p.hidden=p.dataset.accountPanel!==book);
    }
    for(const b of accountPage.querySelectorAll("[data-account-book]"))b.onclick=()=>selectAccount(b.dataset.accountBook);
    $("account-day-sessions").onclick=()=>{
        navigateToPage("council");window.dispatchEvent(new CustomEvent("ticklab:council-tab",{detail:"intraday"}));
    };
    const dialog = element("dialog","manual-dialog");
    dialog.id = "manual-dialog";
    dialog.setAttribute("aria-labelledby","manual-dialog-title");
    dialog.innerHTML = `<h2 id="manual-dialog-title"></h2><p id="manual-dialog-name" class="manual-dialog-name"></p><div id="manual-dialog-body"></div>
      <p id="manual-dialog-error" class="manual-feedback" role="status"></p><div class="manual-actions"><button type="button" class="manual-secondary" id="manual-back">${t("닫기","Close")}</button><button type="button" class="manual-primary" id="manual-confirm">${t("확인","Confirm")}</button></div>`;
    document.body.append(dialog);

    function quotePrice() {
        const value = state?.quote?.[side === "BUY" ? "ask" : "bid"];
        return value > 0 ? value : null;
    }
    function waitingForBook(direction) {
        if (state?.source !== "toss") return false;
        const q = state.quote || {};
        const age = Date.now() / 1000 - q.book_time;
        return !(age >= 0 && age <= 12 && valid(q.bid) && valid(q.ask) && q.bid <= q.ask &&
            Number.isInteger(q.ask_size) && q.ask_size >= 0 && Number.isInteger(q.bid_size) && q.bid_size >= 0 &&
            q[direction === "BUY" ? "ask_size" : "bid_size"] > 0);
    }
    const bookHint = t("장 종료 등으로 체결 가능한 최신 호가를 기다리고 있어요. 지정가 주문은 접수할 수 있어요.",
        "Waiting for a fresh quote with available shares. You can still place a limit order.");
    function suggestedPrice() {
        return quotePrice() ?? state?.mark_price ?? state?.forming_bar?.close ?? state?.bars?.at(-1)?.close ?? null;
    }
    function price() { return type === "LIMIT" ? Number($("manual-price").value) : waitingForBook(side) ? null : quotePrice(); }
    function position(a) { return a?.holdings?.find(x => x.symbol === state?.symbol); }
    function buyingPower(a) {
        if (!a) return 0;
        if (side === "SELL") return position(a)?.available_qty || 0;
        return price() > 0 ? Math.floor(a.available_cash * 10000 / (price() * 10002)) : 0;
    }
    function renderTicket() {
        if (!state) { $("manual-review").disabled = true; return; }
        const a = accounts.get(state.source);
        if (key() !== selected) {
            selected = key(); priceEdited = false; side = "BUY"; type = "LIMIT";
            $("manual-type").value = type;
            $("manual-qty").value = "1"; $("manual-message").textContent = "";
        }
        if (!priceEdited) $("manual-price").value = Math.round(suggestedPrice() || 0) || "";
        ticket.dataset.side = side;
        const qty = Number($("manual-qty").value), unit = price();
        const gross = valid(qty) && valid(unit) && Number.isSafeInteger(qty * unit) ? qty * unit : null;
        const expense = gross == null ? null : fee(gross,side);
        $("manual-buy").setAttribute("aria-pressed",String(side === "BUY"));
        $("manual-sell").setAttribute("aria-pressed",String(side === "SELL"));
        $("manual-price-row").hidden = type !== "LIMIT";
        $("manual-price").required = type === "LIMIT";
        $("manual-price").disabled = type !== "LIMIT";
        $("manual-market-row").hidden = type === "LIMIT";
        const waiting = type === "MARKET" && waitingForBook(side);
        $("manual-market-price").textContent = waiting ? t("호가 대기","Waiting for quote") : won(quotePrice());
        $("manual-power-label").textContent = side === "BUY" ? t("주문 가능 금액","Buying power") : t("매도 가능 수량","Shares available to sell");
        $("manual-power").textContent = side === "BUY" ? won(a?.available_cash) : shares(a ? position(a)?.available_qty ?? 0 : null);
        $("manual-fee-label").textContent = t("모의 비용","Simulated fees") + " (" + (side === "BUY" ? "0.02%" : "0.17%") + ")";
        $("manual-fee").textContent = won(expense);
        $("manual-total-label").textContent = side === "BUY" ? t("예상 결제금액","Estimated total") : t("예상 수령금액","Estimated proceeds");
        $("manual-total").textContent = won(gross == null ? null : gross + expense * (side === "BUY" ? 1 : -1));
        $("manual-hint").textContent = errors.get(state.source) || (waiting ? bookHint : type === "LIMIT"
            ? t("지정가에 도달하면 호가 잔량만큼 체결돼요. 미체결 주문은 취소할 때까지 유지돼요.",
                "At your limit price or better, available shares fill. Any remainder stays open until you cancel.")
            : t("최우선 호가 잔량만큼 체결하고 남은 수량은 취소해요.",
                "The order fills up to the shares available at the best price. Any remainder is canceled."));
        $("manual-review").textContent = side === "BUY" ? t("매수 주문","Review buy order") : t("매도 주문","Review sell order");
        $("manual-review").disabled = !a || !!mutation || !!fetchError || inFlight || !!errors.get(state.source) || waiting;
        $("manual-less").disabled = qty <= 1;
        ticket.querySelectorAll("[data-ratio]").forEach(b => b.disabled = !a || buyingPower(a) < 1);
    }
    function metric(label, value) {
        const node = element("div","manual-metric");
        node.append(element("span","",label),element("strong","",value));
        return node;
    }
    function btn(text, fn, cls = "manual-link") {
        const b = element("button",cls,text);
        b.type = "button"; b.addEventListener("click",fn); return b;
    }
    function stockCell(row) {
        const box = element("div","manual-stock");
        const name = displayStockName(row);
        if (state && window.openStock && (state.config?.market_data ?? state.config?.toss))
            box.append(btn(name,() => window.openStock(row.symbol,"toss")));
        else box.append(element("strong","",name));
        box.append(element("small","",row.symbol));
        return box;
    }
    function renderAccount() {
        if (page !== "account") return;
        const src = "toss", a = accounts.get(src), err = errors.get(src);
        accountPage.querySelectorAll("[data-manual-tab]").forEach(b=> b.setAttribute("aria-pressed",String(b.dataset.manualTab === tab)));
        const next = JSON.stringify([a || null,err,src,tab,state?.source]);
        if (signature === next) return;
        signature = next;
        $("manual-balances").replaceChildren(metric(t("총 평가금액","Account value"),won(a?.equity)), metric(t("주문 가능 금액","Buying power"),won(a?.available_cash)),
            metric(t("주문 예약금","Cash reserved for orders"),won(a?.reserved_cash)), metric(t("현금 잔액","Cash balance"),won(a?.cash)));
        const records = $("manual-records");
        if (err || !a) {records.replaceChildren(element("p","manual-empty",err || t("계좌를 불러오는 중이에요.","Loading account…"))); return;}
        const rows = a[tab] || [];
        if (!rows.length) {
            records.replaceChildren(element("p","manual-empty",{
                holdings:t("보유한 종목이 없어요.","No holdings yet."),
                orders:t("접수한 모의주문이 없어요.","No paper orders yet."),
                fills:t("체결 내역이 없어요.","No fills yet.")
            }[tab]));
            return;
        }
        if (tab === "holdings") {
            records.replaceChildren(table(t(["종목","보유 수량","매도 가능","평균 매입가","기준 가격","평가금액","평가손익"],
                ["Stock","Shares held","Available to sell","Average cost","Mark price","Market value","Unrealized P/L"]),
                rows.map(r => [stockCell(r),shares(r.qty),shares(r.available_qty),won(r.avg_price),won(r.mark_price),won(r.market_value),won(r.pnl)])));
        } else if (tab === "fills") {
            records.replaceChildren(table(t(["체결 시각","종목","구분","체결 수량","체결 가격","비용"],
                ["Fill time","Stock","Side","Shares filled","Fill price","Fees"]),
                rows.map(r=>[fullTime(r.time),stockCell(r),sideName(r.side),shares(r.quantity),won(r.price),won(r.fee)])));
        } else {
            records.replaceChildren(table(t(["접수 시각","종목","주문","주문가","주문 수량","체결 수량","상태","관리"],
                ["Time placed","Stock","Side","Order price","Shares ordered","Shares filled","Status","Actions"]),
                rows.map(r => {
                    const buttons = element("div","manual-table-actions");
                    if (["OPEN","PARTIAL"].includes(r.status)) {
                        buttons.append(btn(t("정정","Amend"),()=>reviewExisting(r,"amend")),btn(t("취소","Cancel"),()=>reviewExisting(r,"cancel")));
                    }
                    return [fullTime(r.created_at),stockCell(r),sideName(r.side),r.order_type === "MARKET" ? t("시장가","Market") : won(r.limit_price),shares(r.quantity),shares(r.filled_qty),orderStatus(r),buttons];
                })));
        }
    }

    async function load(source, force = false) {
        if (fetching.has(source)) {
            await fetching.get(source);
            if (!force) return;
        }
        if (!force && Date.now() - (checked.get(source) || 0) < 2500) return;
        checked.set(source,Date.now());
        const task = (async () => {
            try {
                accounts.set(source,await api("/api/paper/account?source=" + source));
                errors.delete(source);
            } catch (e) {errors.set(source,uiMessage(e.message));}
            finally { fetching.delete(source); renderTicket(); renderAccount(); if (page === "workspace") redraw(); }
        })();
        fetching.set(source,task);
        await task;
    }
    window.ticklabPaperFills = symbol => (accounts.get("toss")?.fills || []).filter(f => f.symbol === symbol);
    function refreshViews() {
        renderTicket(); renderAccount();
        if (page === "account") load("toss");
        else if (page === "workspace" && state) load(state.source);
        if (dialog.open && !inFlight && currentDialog && !contextValid()) dialog.close();
    }
    function contextValid() {
        if (!currentDialog) return false;
        return currentDialog.action === "place" ? page === "workspace" && key() === currentDialog.key :
            page === "account" && "toss" === currentDialog.payload.source;
    }
    function pickSide(next) {
        side = next; priceEdited = false; $("manual-message").textContent = ""; renderTicket();
    }
    $("manual-buy").onclick = () => pickSide("BUY");
    $("manual-sell").onclick = () => pickSide("SELL");
    document.querySelectorAll("[data-order-side]").forEach(b => b.addEventListener("click",()=>{
        document.querySelector("[data-security=chart]")?.click();
        pickSide(b.dataset.orderSide); ticket.scrollIntoView({block:"nearest"}); $("manual-qty").focus({preventScroll:true});
    }));
    $("manual-type").onchange = e => {type=e.target.value; $("manual-message").textContent=""; renderTicket();};
    $("manual-price").oninput = () => {priceEdited = true; renderTicket();};
    $("manual-qty").oninput = renderTicket;
    $("manual-less").onclick = () => {$("manual-qty").value = Math.max(1,Number($("manual-qty").value) - 1); renderTicket();};
    $("manual-more").onclick = () => {$("manual-qty").value = Math.min(1e9,Number($("manual-qty").value) + 1); renderTicket();};
    ticket.querySelectorAll("[data-ratio]").forEach(b => b.onclick = () => {
        const max = buyingPower(accounts.get(state?.source));
        $("manual-qty").value = Math.min(1e9,Math.max(1,Math.floor(max * Number(b.dataset.ratio) / 100))); renderTicket();
    });
    $("manual-order-history").onclick = () => {
        selectAccount("manual");tab="orders"; $("manual-account-message").textContent="";
    };
    accountPage.querySelectorAll("[data-manual-tab]").forEach(b=>b.onclick=()=>{tab=b.dataset.manualTab;renderAccount();});

    function detail(label,value) {
        const line = element("div","manual-detail"); line.append(element("span","",label),element("strong","",value)); return line;
    }
    function field(label,value,id,min) {
        const row=element("label","manual-edit",label), input = element("input");
        input.id=id; input.type="number"; input.step="1"; input.min=String(min); input.max="1000000000"; input.value=String(value); row.append(input); return row;
    }
    function showReview(model,title,confirm,children) {
        currentDialog=model;
        dialog.dataset.side = model.side;
        $("manual-dialog-title").textContent=title;
        $("manual-dialog-name").textContent=model.name+" · "+model.symbol+" · "+t("수동매매 계좌","Manual account");
        $("manual-dialog-body").replaceChildren(...children);
        $("manual-dialog-error").textContent="";
        $("manual-confirm").textContent=confirm;
        dialog.showModal();
    }
    $("manual-form").onsubmit = e => {
        e.preventDefault();
        if (!state || !accounts.has(state.source) || inFlight) return;
        const a=accounts.get(state.source), qty=Number($("manual-qty").value), unit=price();
        const warn = m => {$("manual-message").textContent=m;};
        if (type === "MARKET" && waitingForBook(side)) {renderTicket(); return warn(bookHint);}
        if (!valid(qty) || (type === "LIMIT" && !valid(unit))) return warn(t("가격과 수량을 양의 정수로 입력하세요.","Enter a positive whole number for price and quantity."));
        if (side === "SELL" && qty > (position(a)?.available_qty || 0)) return warn(t("매도 가능 수량이 부족해요.","You do not have enough shares available to sell."));
        if (type === "LIMIT" && side === "BUY" && qty > buyingPower(a)) return warn(t("주문 가능 금액이 부족해요.","You do not have enough buying power."));
        const payload={source:state.source,symbol:state.symbol,side,order_type:type,quantity:qty,limit_price:type === "LIMIT" ? unit : null,request_id:crypto.randomUUID()};
        const gross = unit ? unit * qty : null;
        const name = sideName(side);
        const stockName = displayStockName({symbol:state.symbol,name:state.symbol_name,englishName:state.englishName});
        showReview({action:"place",key:key(),side,name:stockName,symbol:state.symbol,payload},
            t("모의 "+name+" 주문","Paper "+name.toLowerCase()+" order"),t(name+" 확인","Confirm "+name.toLowerCase()),
            [detail(type==="LIMIT"?t("지정가","Limit price"):t("예상 체결가","Estimated fill price"),won(unit)),
             detail(t("주문 수량","Quantity"),shares(qty)),detail(t("예상 주문금액","Estimated order value"),won(gross)),
             detail(t("예상 비용","Estimated fees"),won(gross === null ? null : fee(gross,side)))]);
    };
    function reviewExisting(r,action) {
        if (inFlight) return;
        const model={action,side:r.side,name:displayStockName(r),symbol:r.symbol,id:r.id,filled:r.filled_qty,payload:{source:r.source}};
        const body=[detail(t("주문","Order"),sideName(r.side)+" · "+won(r.limit_price)),detail(t("체결 / 주문","Filled / ordered"),shares(r.filled_qty)+" / "+shares(r.quantity))];
        if (action === "amend") {
            body.push(field(t("변경 지정가 (원)","New limit price (KRW)"),r.limit_price,"manual-edit-price",1),field(t("변경 총수량 (주)","New total quantity (shares)"),r.quantity,"manual-edit-qty",r.filled_qty+1));
            showReview(model,t("지정가 주문 정정","Amend limit order"),t("정정 확인","Confirm changes"),body);
        } else {
            body.push(detail(t("취소 수량","Shares to cancel"),shares(r.remaining)));
            showReview(model,t("미체결 주문 취소","Cancel open order"),t("잔량 취소","Cancel remaining shares"),body);
        }
    }
    dialog.addEventListener("cancel",e => {if (inFlight) e.preventDefault();});
    dialog.addEventListener("close",()=> {currentDialog=null;});
    $("manual-back").onclick = () => {if (!inFlight) dialog.close();};
    $("manual-confirm").onclick = async () => {
        if (inFlight || !currentDialog || !contextValid()) return;
        const d=currentDialog, payload=d.payload;
        if (!d.sent && payload.order_type === "MARKET" && waitingForBook(d.side)) {
            $("manual-dialog-error").textContent=bookHint; return;
        }
        if (d.action === "amend" && !payload.request_id) {
            const quantity=Number($("manual-edit-qty").value), limit_price=Number($("manual-edit-price").value);
            if (!valid(quantity) || quantity <= d.filled || !valid(limit_price)) {
                $("manual-dialog-error").textContent=t("가격은 1원 이상, 총수량은 이미 체결한 수량보다 크게 입력하세요.",
                    "Enter a price of at least ₩1 and a total quantity greater than the number already filled."); return;
            }
            Object.assign(payload,{quantity,limit_price,request_id:crypto.randomUUID()});
            $("manual-edit-qty").disabled=true; $("manual-edit-price").disabled=true;
        }
        inFlight=true; d.sent=true;
        $("manual-confirm").disabled=true; $("manual-back").disabled=true; $("manual-dialog-error").textContent="";
        try {
            const path="/api/paper/orders"+(d.action === "place" ? "" : "/"+d.id+"/"+d.action);
            const result=await api(path,payload), order=result.order || result;
            const message=d.name+" "+sideName(d.side)+" · "+orderStatus(order)+" · "+t("체결 ","Filled ")+shares(order.filled_qty)+" / "+shares(order.quantity);
            if (contextValid()) $(d.action === "place" ? "manual-message" : "manual-account-message").textContent=message;
            dialog.close();
            await load(payload.source,true);
        } catch(e) {
            $("manual-dialog-error").textContent=uiMessage(e.message);
            $("manual-confirm").textContent=t("같은 요청 재시도","Retry this request");
        } finally {inFlight=false; $("manual-confirm").disabled=false; $("manual-back").disabled=false; refreshViews();}
    };
    window.addEventListener("ticklab:render",refreshViews);
    window.addEventListener("ticklab:page",refreshViews);
    refreshViews();
})();
