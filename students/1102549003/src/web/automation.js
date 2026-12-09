"use strict";
(() => {
    const t = uiText;
    const host = $("account-management");
    const modes = {off:t("일반 자동매매 끄기", "Turn off automated trading"), selected:t("지정 종목만 운용", "Trade selected symbols"), full:t("자동매매 계좌 전체 위임", "Full account delegation")};
    const unit = market => market === "US" ? t("달러", "USD") : t("원", "KRW");
    const amount = (value, market) => value == null ? "—" : digits(value,market === "US" ? 2 : 0) + t("", " ") + unit(market);
    let current, refreshToken = 0, saving = false, modeEdited = false, lastView = "";
    host.innerHTML = `
        <section class="cn-card automation-card">
          <header class="cn-hd"><h2>${t("자동매매 계좌 설정", "Automated trading settings")}</h2><span id="auto-status" class="cn-status" role="status">${t("조회 중", "Loading")}</span></header>
          <form class="cn-form" id="auto-mode-form">
            <label>${t("계좌 운용 방식", "Account trading mode")}<select id="auto-mode" required></select></label>
            <button type="submit" class="cn-btn cn-accent">${t("운용 방식 적용", "Apply trading mode")}</button>
            <a class="cn-shortcut" href="/ledger" data-council-history>${t("AI 판단·체결 일지 보기 →", "View AI decisions and fills →")}</a>
          </form><p id="auto-mode-help" class="cn-muted"></p>
          <h3>${t("종목별 자동매매", "Per-symbol automation")}</h3><p class="cn-muted">${t("목표가를 입력하면 해당 가격 조건으로만 주문해요. 두 가격을 비우면 에이전트가 매수·보유·매도를 판단해요.", "Set price targets to trade on those conditions. Leave both prices blank for the agent to decide whether to buy, hold or sell.")}</p>
          <form id="auto-rule-form" class="cn-form">
            <label>${t("시장", "Market")}<select id="auto-market"><option value="KR">${t("한국", "Korea")}</option><option value="US">${t("미국", "US")}</option></select></label>
            <label>${t("종목코드", "Symbol")}<input id="auto-symbol" placeholder="005930" required maxlength="14" autocomplete="off"></label>
            <label><span id="auto-buy-label">${t("매수 이하 (원)", "Buy at or below (KRW)")}</span><input type="number" step="any" min="0.000001" id="auto-buy" placeholder="${t("선택", "Optional")}"></label>
            <label><span id="auto-sell-label">${t("매도 이상 (원)", "Sell at or above (KRW)")}</span><input type="number" step="any" min="0.000001" id="auto-sell" placeholder="${t("선택", "Optional")}"></label>
            <label>${t("조건별 수량 (주)", "Shares per condition")}<input type="number" step="1" min="1" max="1000000000" value="1" required id="auto-quantity"></label>
            <button type="submit" class="cn-btn">${t("종목 설정 저장", "Save symbol settings")}</button>
          </form><p class="cn-muted" id="auto-rule-help">${t("매수는 매도 1호가, 매도는 매수 1호가가 목표에 도달하면 지정 수량까지 체결해요.", "Buy orders use the best ask and sell orders use the best bid. Orders fill up to the configured quantity when the target is reached.")}</p>
          <div id="auto-instruments"></div><p id="auto-message" class="manual-feedback" role="status"></p>
        </section>`;
    const settingsCard=host.firstElementChild;
    const modeSelect = $("auto-mode"), marketSelect = $("auto-market"), message = $("auto-message");
    for (const [code, name] of Object.entries(modes)) modeSelect.add(new Option(name, code));
    const modeHelp = {
        off:t("지정 종목·계좌 전체의 자동매매를 중지해요. 단기투자 계좌는 단기투자 스위치와 세션에서 따로 관리해요.", "Stops automated trading for the account. Manage intraday trading separately with its market switches and sessions."),
        selected:t("아래 목록에서 활성화한 종목만 주문해요. AI 판단에는 OpenAI API 이용료가 발생할 수 있어요.", "Trade only symbols enabled below. OpenAI API charges may apply to AI decisions."),
        full:t("허용한 시장의 자동매매 계좌 잔액을 AI에 위임해요. 보유·관심 종목과 시장 후보에서 매수·매도를 판단해요. 목표가 설정을 해제한 종목도 다시 선정할 수 있어요. OpenAI API 이용료가 발생할 수 있어요.", "The AI manages the automated account in enabled markets. It can buy or sell holdings, watchlist stocks and market candidates, including symbols whose targets were removed. OpenAI API charges may apply.")
    };
    const updateHelp = () => { $("auto-mode-help").textContent = modeHelp[modeSelect.value]; };
    modeSelect.onchange = () => {modeEdited = true; updateHelp();};
    function currencyFields() {
        const u = unit(marketSelect.value);
        for (const id of ["auto-buy","auto-sell"]) {
            $(id).min = marketSelect.value === "KR" ? "1" : "0.000001";
            $(id).step = marketSelect.value === "KR" ? "1" : "any";
        }
        $("auto-symbol").placeholder = marketSelect.value === "KR" ? "005930" : "NVDA";
        $("auto-buy-label").textContent = t(`매수 이하 (${u})`, `Buy at or below (${u})`);
        $("auto-sell-label").textContent = t(`매도 이상 (${u})`, `Sell at or above (${u})`);
    }
    marketSelect.onchange = currencyFields;
    function edit(market, symbol) {
        const rule = current?.instruments?.find(r => r.market === market && r.symbol === symbol);
        marketSelect.value = market;
        currencyFields();
        $("auto-symbol").value = symbol;
        $("auto-buy").value = rule?.buy_below ?? "";
        $("auto-sell").value = rule?.sell_above ?? "";
        $("auto-quantity").value = rule?.quantity ?? 1;
        $("auto-buy").focus();
    }
    function button(label, fn, name) {
        const b = element("button","cn-btn",label);
        b.type = "button"; b.disabled = saving; b.onclick = fn;
        if (name) b.setAttribute("aria-label",name);
        return b;
    }
    function payload(r, enabled) {
        return {market:r.market,symbol:r.symbol,enabled,buy_below:r.buy_below,sell_above:r.sell_above,quantity:r.quantity};
    }
    function draw() {
        const disabled = saving || !current;
        for (const form of settingsCard.querySelectorAll("form")) {
            for (const field of form.elements) field.disabled = disabled;
        }
        document.querySelectorAll("#auto-instruments button,#account-auto-holdings button").forEach(b => b.disabled=disabled);
        if (!current) return;
        if (!modeEdited) modeSelect.value = current.delegation;
        updateHelp();
        $("auto-status").textContent = current.running
            ? (current.delegation === "full" ? t("전체 위임 중", "Full delegation active") : t("지정 종목 운용 중", "Trading selected symbols"))
            : current.delegation === "off" ? t("중지", "Stopped") : t("운용 중단 · ", "Stopped · ")+(uiMessage(current.status || "") || t("연결 확인", "Check connection"));
        const rules=current.instruments || [];
        const digest=JSON.stringify([rules,current.accounts,current.intraday_accounts,current.manual_us_account,current.events,current.intraday_events,current.manual_us_events]);
        if(digest===lastView)return;
        lastView=digest;
        for(const [key,books,entries] of [
            ["auto",current.accounts,current.events],["intraday",current.intraday_accounts,current.intraday_events],["manual",{US:current.manual_us_account},current.manual_us_events]
        ]){
            window.ticklabAccountViews.wallets(books,$("account-"+key+"-wallets"),$("account-"+key+"-holdings"),key==="manual"?["US"]:["KR","US"],key==="auto"?edit:null);
            window.ticklabAccountViews.ledger($("account-"+key+"-events"),(entries||[]).slice(0,5));
        }
        const rows = rules.map(r => {
            const actions = element("div","manual-table-actions");
            const toggleLabel=r.enabled?t(`${r.symbol} 설정 해제`, `Disable automation for ${r.symbol}`):t(`${r.symbol} 설정 활성화`, `Enable automation for ${r.symbol}`);
            actions.append(button(t("수정", "Edit"),() => edit(r.market,r.symbol),t(`${r.symbol} 설정 수정`, `Edit settings for ${r.symbol}`)),
                button(r.enabled ? t("해제", "Disable") : t("활성화", "Enable"),() => save("instruments",payload(r,!r.enabled)),toggleLabel));
            function target(price, remaining, status) {
                if (price == null) return "—";
                const left=remaining ?? r.quantity;
                const label = status === "rejected" ? t("주문 거절", "Order rejected") : remaining === 0 ? t("종료", "Finished") :
                    t(`잔여 ${digits(left)}주`, `${digits(left)} ${Number(left)===1 ? "share" : "shares"} remaining`);
                return amount(price,r.market)+" · "+(status === "filled" ? t("체결 완료", "Filled") : label);
            }
            return [r.market+" "+r.symbol, r.enabled ? t("활성", "Enabled") : t("해제", "Disabled"), r.buy_below || r.sell_above ? t("가격 조건", "Price targets") : t("AI 판단", "AI decision"),
                target(r.buy_below,r.buy_remaining,r.buy_state),target(r.sell_above,r.sell_remaining,r.sell_state), actions];
        });
        $("auto-instruments").replaceChildren(rows.length ? table([t("종목", "Symbol"),t("설정", "Settings"),t("방식", "Mode"),t("매수 이하", "Buy at or below"),t("매도 이상", "Sell at or above"),t("관리", "Actions")],rows) :
            element("p","manual-empty",t("등록된 자동매매 종목이 없어요.", "No symbols configured for automated trading.")));
    }
    async function reload() {
        if(page==="council")$("cn-automation").append(settingsCard);
        else if(page==="account" && settingsCard.parentNode!==host)host.prepend(settingsCard);
        if (page !== "account" || document.hidden || saving) return;
        const token = ++refreshToken;
        try {
            const data = await api("/api/council/state");
            if (token !== refreshToken) return;
            current = data; draw();
            if (message.dataset.network) {message.textContent=""; delete message.dataset.network;}
        } catch (err) {
            if (token !== refreshToken) return;
            current = null; draw(); $("auto-status").textContent = t("조회 실패", "Could not load");
            for(const k of ["auto","intraday","manual"]){
                $("account-"+k+"-wallets").replaceChildren(element("p","manual-empty",uiMessage(err.message)));
                $("account-"+k+"-holdings").replaceChildren();$("account-"+k+"-events").replaceChildren();
            }
            lastView="";
            message.textContent = uiMessage(err.message); message.dataset.network = "true";
        }
    }
    async function save(path, data) {
        if (saving || !current) return;
        refreshToken++; saving = true; message.textContent = ""; draw();
        try {
            current = await api("/api/council/"+path,data);
            if (path === "delegation") modeEdited = false;
            window.dispatchEvent(new CustomEvent("ticklab:council-saved",{detail:current}));
            message.textContent = path === "delegation" ? t("운용 방식을 적용했어요.", "Trading mode applied.") : t("종목별 설정을 저장했어요.", "Symbol settings saved.");
        } catch (err) {message.textContent = uiMessage(err.message);}
        finally {saving = false; draw();}
    }
    $("auto-mode-form").onsubmit = event => { event.preventDefault(); save("delegation",{mode:modeSelect.value}); };
    $("auto-rule-form").onsubmit = event => {
        event.preventDefault();
        const optional = id => $(id).value === "" ? null : Number($(id).value);
        const symbol = $("auto-symbol").value.trim().toUpperCase();
        if (!symbol) { $("auto-symbol").focus(); return; }
        save("instruments",{market:marketSelect.value, symbol, enabled:true, buy_below:optional("auto-buy"),
            sell_above:optional("auto-sell"),quantity:Number($("auto-quantity").value)});
    };
    window.addEventListener("ticklab:council-state",event=>{if(page==="council" && !saving){current=event.detail;draw();}});
    window.addEventListener("ticklab:council-offline",()=>{if(page==="council"){current=null;draw();}});
    window.addEventListener("ticklab:manual-us-order",reload);
    window.addEventListener("ticklab:page",reload);
    document.addEventListener("visibilitychange",reload);
    currencyFields(); draw(); updateHelp(); reload(); setInterval(reload,8000);
})();
