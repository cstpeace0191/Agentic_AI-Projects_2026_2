/* Stock navigation and quote context for the local trading workspace. */
(() => {
    "use strict";

    const dialog = $("stock-dialog");
    const query = $("stock-query");
    const results = $("search-results");
    const trigger = $("symbol-search");
    const watches = $("watch-items");
    const sign = new Intl.NumberFormat(uiLocale, { signDisplay: "exceptZero", maximumFractionDigits: 2 });
    const percent = new Intl.NumberFormat(uiLocale, { signDisplay: "exceptZero", maximumFractionDigits: 2 });
    const emblems = { "005930": "S", "000660": "SK", "035420": "N" };
    let symbols = [];
    let matches = [];
    let active = 0;
    let watchSignature = "";
    let searchSignature = "";
    let directory = [], directoryNote = "", directoryVersion = 0, refreshAfter = 0;
    let loading = false, limit = 30;
    let pendingChoice = null, choiceTask = null, showSwitchReason = false;
    const marketNames = {KOSPI:uiText("코스피", "KOSPI"), KOSDAQ:uiText("코스닥", "KOSDAQ"), KR_ETC:uiText("기타 국내", "Other Korean listings")};
    const normalize = text => text.normalize("NFKC").toLowerCase().replace(/\s+/g, "");
    const aliases = {"035420":"네이버", "005380":"현대자동차"};

    function switchReason() {
        if (!state || fetchError) return uiText("서버 연결 후 종목을 바꿀 수 있어요.", "Connect to the server to switch stocks.");
        return "";
    }

    function renderSwitchStatus() {
        const status = $("stock-switch-status");
        if (!status) return;
        const intent = pendingChoice;
        let message = showSwitchReason ? switchReason() : "";
        if (!message) showSwitchReason = false;
        if (intent && intent.version === navigationVersion && !message) {
            const stock = symbols.find(s => s.symbol === intent.code) || directory.find(s => s.symbol === intent.code);
            const name = displayStockName(stock) || intent.code;
            message = uiText(name + " 시세를 불러오는 중입니다.", "Loading quotes for " + name + "…");
        }
        if (status.textContent !== message) status.textContent = message;
        status.hidden = !message;
    }

    function emblem(stock) {
        const mark = element("span", "stock-mark ticker-" + stock.symbol, emblems[stock.symbol] || displayStockName(stock).slice(0, 1));
        mark.setAttribute("aria-hidden", "true");
        return mark;
    }

    function stockRow(stock, search) {
        const selected = stock.symbol === state?.symbol;
        const row = element("button", selected ? "stock-row current" : "stock-row");
        row.type = "button";
        row.dataset.symbol = stock.symbol;
        const name = displayStockName(stock);
        const locked = switchReason();
        row.disabled = Boolean(locked);
        row.setAttribute("aria-label", name + " " + stock.symbol + (selected ? uiText(", 현재 종목", ", selected stock") : ""));
        if (locked) row.title = locked;
        const copy = element("span", "stock-row-copy");
        const market = marketNames[stock.market];
        copy.append(element("strong", "", name), element("small", "", [stock.symbol, market].filter(Boolean).join(" · ")));
        row.append(emblem(stock), copy);
        if (selected) {
            const tail = element("span", "stock-row-tail", uiText("선택됨", "Selected"));
            tail.setAttribute("aria-hidden", "true");
            row.append(tail);
        }
        if (search) {
            row.id = "result-" + stock.symbol;
            row.tabIndex = -1;
            row.setAttribute("role", "option");
        } else if (selected) {
            row.setAttribute("aria-current", "true");
        }
        return row;
    }

    function setActive(index, scroll=true) {
        active = index;
        const rows = [...results.querySelectorAll("[role=option]")];
        rows.forEach((row, i) => row.setAttribute("aria-selected", String(i === active)));
        if (rows[active]) {
            query.setAttribute("aria-activedescendant", rows[active].id);
            if (scroll) rows[active].scrollIntoView({ block: "nearest" });
        } else {
            query.removeAttribute("aria-activedescendant");
        }
    }

    function renderSearch(reset = false) {
        const value = normalize(query.value.trim());
        const market = $("stock-market").value;
        const locked = switchReason();
        const key = JSON.stringify([value,market,limit,directoryVersion,loading,watchSignature,locked]);
        if (!reset && searchSignature === key) return;
        searchSignature = key;
        const all = directory.length ? directory : symbols;
        // Exact codes and names precede prefix matches, then substring matches.
        const exact = [], prefix = [], partial = [];
        for (const stock of all) {
            if (market && stock.market !== market) continue;
            const code = stock.symbol.toLowerCase();
            const terms = [code, stock.name, stock.englishName || listedEnglishNames[stock.symbol], aliases[stock.symbol]]
                .filter(Boolean).map(normalize);
            if (value && terms.includes(value)) exact.push(stock);
            else if (terms.some(term => term.startsWith(value))) prefix.push(stock);
            else if (terms.some(term => term.includes(value))) partial.push(stock);
        }
        const found = [...exact,...prefix,...partial];
        matches = found.slice(0,limit);
        const count = found.length.toLocaleString(uiLocale);
        $("search-count").textContent = loading && !directory.length ? uiText("국내 종목 목록 조회 중…", "Loading Korean stocks…") :
            uiText((value || market ? "검색 결과 " : "전체 ") + count + "종목",
                   count + (value || market ? " matching stocks" : " stocks"));
        $("directory-note").textContent = uiMessage(directoryNote);
        $("directory-note").hidden = !directoryNote;
        $("more-stocks").hidden = Boolean(locked) || found.length <= limit;
        if (locked || !matches.length) {
            results.replaceChildren(element("p", "search-empty", locked || (loading ? uiText("종목을 불러오고 있어요.", "Loading stocks…") : uiText("검색 결과가 없어요.", "No stocks match your search."))));
            setActive(-1);
            return;
        }
        results.replaceChildren(...matches.map(stock => stockRow(stock, true)));
        setActive(reset ? 0 : Math.max(0, Math.min(active, matches.length-1)),false);
    }

    async function applyChoices() {
        try {
            while (pendingChoice) {
                const intent = pendingChoice;
                if (intent.version !== navigationVersion) {
                    pendingChoice = null;
                    break;
                }
                // Other dashboard controls can also own the single engine configuration slot.
                if (mutation) {
                    await new Promise(resolve => window.addEventListener("ticklab:render", resolve, {once:true}));
                    continue;
                }
                if (state?.symbol !== intent.code || state?.source !== intent.source) {
                    if (switchReason()) {
                        showSwitchReason = true;
                        pendingChoice = null;
                        break;
                    }
                    await control("configure", {symbol:intent.code, source:intent.source});
                }
                if (pendingChoice !== intent) continue;
                pendingChoice = null;
                if (navigationVersion !== intent.version || state?.symbol !== intent.code || state?.source !== intent.source) break;
                window.dispatchEvent(new Event("ticklab:open-chart"));
                if (!intent.restore) showStockPage(intent.previousStock);
            }
        } finally {
            choiceTask = null;
            renderSwitchStatus();
        }
    }

    function choose(code, accountSource, options = {}) {
        if (!/^[A-Z0-9]{6}$/.test(code)) return;
        const reason = switchReason();
        const source = "toss";
        if (reason && (!state || fetchError || code !== state.symbol || source !== state.source)) {
            showSwitchReason = true;
            renderSwitchStatus();
            return;
        }
        if (dialog.open) dialog.close();
        showSwitchReason = false;
        let previousStock = pendingChoice?.version === navigationVersion ? pendingChoice.previousStock :
            (page === "workspace" ? {symbol:state.symbol, source:state.source} : null);
        // An in-progress Back/Forward already selected this entry in the browser's history.
        if (options.restore) previousStock = {symbol: code, source};
        pendingChoice = {code, source, previousStock, version:navigationVersion, restore:options.restore === true};
        renderSwitchStatus();
        if (!choiceTask) choiceTask = Promise.resolve().then(applyChoices);
        return choiceTask;
    }
    window.openStock = choose;

    function syncFavorite() {
        const button = $("detail-favorite");
        const active = Boolean(state && window.ticklabFavorites?.has(state.symbol));
        button.textContent = active ? uiText("♥ 관심", "♥ Watchlist") : uiText("♡ 관심", "♡ Watchlist");
        button.setAttribute("aria-pressed", String(active));
        button.disabled = !state;
    }
    $("detail-favorite").addEventListener("click", () => {
        if (state) window.ticklabFavorites?.toggle(state.symbol, state.symbol_name);
        syncFavorite();
    });
    window.addEventListener("ticklab:favorites", syncFavorite);

    async function loadDirectory() {
        if (loading || Date.now() < refreshAfter) return;
        loading = true;
        renderSearch();
        try {
            const data = await api("/api/symbols");
            directory = data.stocks.slice().sort((a,b) => displayStockName(a).localeCompare(displayStockName(b), uiLocale));
            directoryNote = data.note;
            refreshAfter = Date.now() + (data.note ? 60000 : 300000);
        } catch {
            directoryNote = uiText("전체 종목 목록을 불러오지 못했습니다. 검색창을 다시 열어 재시도하세요.", "Could not load the stock directory. Reopen search to retry.");
        } finally {
            loading = false;
            directoryVersion++;
            if (dialog.open) renderSearch(true);
        }
    }

    function openSearch() {
        if (dialog.open) return;
        query.value = ""; $("stock-market").value = ""; limit = 30;
        dialog.showModal();
        query.focus();
        renderSearch(true);
        loadDirectory();
    }

    function syncNavigation() {
        symbols = state?.symbols || [];
        const locked = switchReason();
        const key = JSON.stringify([symbols, state?.symbol, locked]);
        if (watchSignature !== key) {
            watches.replaceChildren(...symbols.map(stock => stockRow(stock, false)));
            watchSignature = key;
        }
        trigger.disabled = !state || Boolean(fetchError);
        $("browse-stocks").disabled = trigger.disabled;
        trigger.title = locked || uiText("종목 검색 (/)", "Search stocks (/)");
        const hint = $("switch-hint");
        if (hint) {
            hint.textContent = locked;
            hint.hidden = !locked;
        }
        if (dialog.open) renderSearch();
    }

    function valid(n) {
        return typeof n === "number" && Number.isFinite(n);
    }

    function renderPrice() {
        if (!state) return;
        const stock = symbols.find(s => s.symbol === state.symbol);
        const holder = $("hero-badge");
        if (stock && holder.dataset.symbol !== stock.symbol) {
            holder.replaceChildren(emblem(stock));
            holder.dataset.symbol = stock.symbol;
        }
        const bars = state.bars || [];
        const research = $("stock-workspace").classList.contains("research-view");
        const last = research ? bars.at(-1) : visibleChart()?.bars?.at(-1);
        const period = research ? uiText("전략 5분봉", "5-minute strategy bar") : intervalLabels[chartInterval];
        const caption = last ? period + " · " + uiText(fullTime(last.time) + " 마감", "Closed " + fullTime(last.time)) : period;
        $("period-caption").textContent = caption;
        $("period-caption").closest(".session-stats").setAttribute("aria-label",caption);
        const won = uiText("원", " KRW");
        const stats = { open: won, high: won, low: won, volume: uiText("주", " shares") };
        for (const [field, unit] of Object.entries(stats)) {
            const node = $("bar-" + field);
            node.textContent = valid(last?.[field]) ? digits(last[field]) + unit : "—";
            node.title = last ? caption : "";
        }
        const bid = state.quote?.bid, ask = state.quote?.ask;
        $("quote-spread").textContent = valid(bid) && valid(ask) && bid > 0 && ask >= bid ? digits(ask - bid) + won : "—";

        const change = $("price-change");
        const stamp = state.mark_time;
        const mark = state.mark_price;
        // A new live trade exactly at the boundary belongs to the following bar.
        const isTick = state.source === "toss" && state.quote?.trade_time === stamp && state.quote.price === mark;
        const reference = bars.findLast(bar => valid(bar.close) && bar.close > 0 && (bar.time < stamp || (isTick && bar.time === stamp)));
        change.classList.remove("up", "down", "flat");
        if (!valid(mark) || !valid(stamp) || !reference) {
            change.textContent = uiText("직전 전략 5분봉 대비 —", "vs. previous 5-minute strategy close —");
            change.removeAttribute("title");
            return;
        }
        const diff = mark - reference.close;
        change.classList.add(diff > 0 ? "up" : diff < 0 ? "down" : "flat");
        const difference = sign.format(diff) + won + " (" + percent.format(diff / reference.close * 100) + "%)";
        change.textContent = uiText("직전 전략 5분봉 대비 " + difference, difference + " vs. previous 5-minute strategy close");
        change.title = uiText(fullTime(reference.time) + " 마감 종가 " + digits(reference.close) + "원 기준",
                              "Reference close at " + fullTime(reference.time) + " · " + digits(reference.close) + won);
    }

    trigger.addEventListener("click", openSearch);
    $("browse-stocks").addEventListener("click", openSearch);
    $("search-close").addEventListener("click", () => dialog.close());
    dialog.addEventListener("click", event => {
        if (event.target !== dialog) return;
        const rect = dialog.getBoundingClientRect();
        if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) dialog.close();
    });
    dialog.addEventListener("close", () => query.removeAttribute("aria-activedescendant"));
    query.setAttribute("role", "combobox");
    query.setAttribute("aria-autocomplete", "list");
    query.setAttribute("aria-expanded", "true");
    query.setAttribute("aria-controls", results.id);
    results.setAttribute("role", "listbox");
    results.setAttribute("aria-label", uiText("종목 검색 결과", "Stock search results"));
    function filterChanged() { limit=30; renderSearch(true); results.scrollTop=0; }
    query.addEventListener("input", filterChanged);
    $("stock-market").addEventListener("change", filterChanged);
    $("more-stocks").addEventListener("click", () => { limit+=30; renderSearch(); });
    query.addEventListener("keydown", event => {
        if (event.isComposing || switchReason() || !matches.length) return;
        if (event.key === "ArrowDown" || event.key === "ArrowUp") {
            event.preventDefault();
            const direction = event.key === "ArrowDown" ? 1 : -1;
            setActive((active + direction + matches.length) % matches.length);
        } else if (event.key === "Enter") {
            event.preventDefault();
            if (matches[active]) choose(matches[active].symbol);
        }
    });
    for (const list of [watches, results]) {
        list.addEventListener("click", event => {
            const row = event.target.closest("button[data-symbol]");
            if (row && list.contains(row)) choose(row.dataset.symbol);
        });
    }
    document.addEventListener("keydown", event => {
        if (event.key !== "/" || event.ctrlKey || event.altKey || event.metaKey || event.isComposing || event.defaultPrevented) return;
        if (dialog.open || event.target.closest("input,textarea,select,[contenteditable=true]")) return;
        event.preventDefault();
        openSearch();
    });
    window.addEventListener("ticklab:chart", renderPrice);
    window.addEventListener("ticklab:page", () => { showSwitchReason = false; renderSwitchStatus(); });
    window.addEventListener("ticklab:render", () => { syncNavigation(); renderPrice(); syncFavorite(); renderSwitchStatus(); });
    syncNavigation();
    renderPrice();
})();
