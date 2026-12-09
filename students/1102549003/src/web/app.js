"use strict";
const $ = id => document.getElementById(id);
const qsa = selector => [...document.querySelectorAll(selector)];
const feedPreference = "ticklab.data-source";
function selectedFeed() {
    const explicit = new URLSearchParams(location.search).get("data");
    if (explicit === "sample" || explicit === "toss") return explicit;
    try {
        const saved = localStorage.getItem(feedPreference);
        if (saved === "sample" || saved === "toss") return saved;
    } catch {}
    return document.documentElement.dataset.defaultFeed === "sample" ? "sample" : "toss";
}
const dataFeed = selectedFeed();
const sampleFeed = dataFeed === "sample";
const feedLabel = sampleFeed ? uiText("시연용 데이터", "Sample data") : uiText("토스증권", "Toss Securities");
function feedUrl(path) {
    return sampleFeed ? "/sample" + path : path;
}
function feedStorageKey(key) {
    return sampleFeed ? key + ".sample" : key;
}
function dashboardUrl(path) {
    const url = new URL(path, location.origin), current = new URLSearchParams(location.search);
    if (current.get("data") === dataFeed) url.searchParams.set("data", dataFeed);
    if (current.get("lang") === uiLanguage) url.searchParams.set("lang", uiLanguage);
    return url;
}
if (new URLSearchParams(location.search).get("data") === dataFeed) {
    try { localStorage.setItem(feedPreference, dataFeed); } catch {}
}
const panelTabs = ["data-account-book", "data-manual-tab", "data-cn-tab", "data-history-book"];
const panelFields = ["day-market", "day-symbol", "cn-report-market", "cn-report-query", "cn-watch-market", "auto-market", "auto-symbol"];

function captureFeedPanel(feed) {
    const tabs = {}, fields = {};
    for (const attr of panelTabs) {
        const tab = qsa("[" + attr + '][aria-pressed="true"]').find(button => !button.closest("[hidden]"));
        if (tab) tabs[attr] = tab.getAttribute(attr);
    }
    for (const id of panelFields) {
        const field = $(id);
        if (field && !field.closest("[hidden]")) fields[id] = field.value;
    }
    return {feed, page, tabs, fields};
}

function restoreFeedPanel() {
    const entry = history.state;
    if (!entry?.ticklabFeedPanel) return;
    const {ticklabFeedPanel:panel, ...other} = entry;
    history.replaceState(Object.keys(other).length ? other : null, "");
    if (panel.feed !== dataFeed || panel.page !== page) return;
    for (const attr of panelTabs) {
        if (!Object.hasOwn(panel.tabs, attr)) continue;
        const tab = qsa("[" + attr + "]").find(button => button.getAttribute(attr) === panel.tabs[attr] && !button.closest("[hidden]"));
        tab?.click();
    }
    // Apply markets first so their normal change handlers configure the symbol fields.
    for (const id of panelFields) {
        const field = $(id);
        if (!field || field.closest("[hidden]") || !Object.hasOwn(panel.fields, id)) continue;
        field.value = panel.fields[id];
        if (field.tagName === "SELECT") field.dispatchEvent(new Event("change"));
    }
}
for (const input of qsa("#ui-feed input")) {
    input.checked = input.value === dataFeed;
    input.addEventListener("change", () => {
        if (!input.checked || input.value === dataFeed) return;
        const url = new URL(location.href);
        url.searchParams.set("data", input.value);
        if (page === "workspace" && state?.symbol && !url.searchParams.has("symbol")) {
            url.searchParams.set("symbol", state.symbol);
        }
        const entry = page === "council" || page === "account" ?
            {...history.state, ticklabFeedPanel:captureFeedPanel(input.value)} : history.state;
        history.replaceState(entry, "", url);
        location.reload();
    });
}
const listedEnglishNames = {
    "005930": "Samsung Electronics", "000660": "SK hynix", "035420": "NAVER",
    "035720": "Kakao", "005380": "Hyundai Motor", NVDA: "NVIDIA", AAPL: "Apple",
    MSFT: "Microsoft", TSLA: "Tesla", AMZN: "Amazon", GOOGL: "Alphabet Class A",
    META: "Meta Platforms", INTC: "Intel", AMD: "AMD", AVGO: "Broadcom"
};

function displayStockName(stock) {
    if (!stock) return "";
    const original = stock.name || stock.symbol || "";
    return uiText(original, stock.englishName || listedEnglishNames[stock.symbol] || original);
}

const pages = {
    home: [uiText("홈", "Home"), ""],
    account: [uiText("내 계좌", "Accounts"), feedLabel + uiText(" · 수동매매, AI 자동매매, 단기투자 계좌의 잔액과 거래 내역입니다.", " · Balances and trades for your manual, automated and intraday accounts.")],
    workspace: [uiText("종목 상세", "Stock details"), ""],
    council: [uiText("AI 투자전략실", "AI Strategy Desk"), feedLabel + uiText(" · 시세를 전환해도 각 계좌에서 실행 중인 자동매매와 단기투자 세션은 계속됩니다.", " · Each source keeps its own automation settings. Active trading and intraday sessions continue when you switch.")],
    us: [uiText("미국 종목 상세", "US stock details"), ""]
};
const timeFmt = new Intl.DateTimeFormat(uiLocale, { timeZone: "Asia/Seoul", hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
const dateFmt = new Intl.DateTimeFormat(uiLocale, { timeZone: "Asia/Seoul", month: "2-digit", day: "2-digit" });
const digits = (n, max = 0) => n !== null && n !== undefined && Number.isFinite(Number(n)) ? Number(n).toLocaleString(uiLocale, { maximumFractionDigits: max }) : "—";
const time = t => Number.isFinite(Number(t)) && Number(t) > 0 ? timeFmt.format(new Date(Number(t) * 1000)) : "—";
const fullTime = t => Number(t) > 0 ? dateFmt.format(new Date(t * 1000)) + " " + time(t) : "—";
function element(tag, cls, value) {
    const result = document.createElement(tag);
    if (cls)
        result.className = cls;
    if (value !== undefined)
        result.textContent = String(value);
    return result;
}
function icon(id) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    const ref = document.createElementNS(svg.namespaceURI, "use");
    ref.setAttribute("href", "#i-" + id);
    svg.append(ref);
    svg.setAttribute("aria-hidden", "true");
    return svg;
}
function empty(title, detail, symbol) {
    const box = element("div", "empty");
    if (symbol) {
        const frame = element("span", "empty-icon");
        frame.append(icon(symbol));
        box.append(frame);
    }
    box.append(element("strong", "", title), element("p", "", detail));
    return box;
}
function table(headers, rows) {
    const wrapper = element("div", "table-wrap"), t = element("table"), head = element("thead"), hr = element("tr"), body = element("tbody");
    headers.forEach(h => { const th = element("th", "", h); th.scope = "col"; hr.append(th); });
    head.append(hr);
    rows.forEach(values => { const tr = element("tr"); values.forEach(v => { const td = element("td"); if (typeof v === "string" || typeof v === "number")
        td.textContent = v;
    else
        td.append(v); tr.append(td); }); body.append(tr); });
    t.append(head, body);
    wrapper.append(t);
    return wrapper;
}
let state = null, page = "home";
let navigationVersion = 0, renderedURL = "", stockToRestore = null;
let mutation = false, reading = false, sequence = 0, localError = "", fetchError = "";
let range = 64, hover = -1, plot = null, chartFrame = 0, instrumentKey = "";
let latestSeen = null;
const intervalLabels = uiText(
    {"5m":"5분봉","30m":"30분봉","60m":"60분봉","120m":"120분봉","1d":"일봉","1w":"주봉","1mo":"월봉"},
    {"5m":"5-minute","30m":"30-minute","60m":"60-minute","120m":"120-minute","1d":"Daily","1w":"Weekly","1mo":"Monthly"}
);
let chartInterval = "5m";
let chartResult = null, chartKey = "", chartAbort = null, chartStamp = null, chartNext = 0, chartNote = "";

function visibleChart() {
    if (!state) return null;
    if (chartResult?.symbol === state.symbol && chartResult.source === state.source && chartResult.interval === chartInterval)
        return chartResult;
    return null;
}
function presentChart() {
    const data = visibleChart();
    const stats = data?.indicators || {};
    const label = intervalLabels[chartInterval];
    $("rsi").textContent = digits(stats.rsi, 1);
    $("rvol").textContent = stats.rvol != null ? digits(stats.rvol, 2) + "×" : "—";
    $("support").textContent = digits(stats.support);
    $("candle-state").textContent = label + (data?.forming_bar ? uiText(" 형성 중", " · forming") : "") + " · KST";
    $("chart-message").textContent = chartNote;
    $("chart-message").hidden = !chartNote;
    window.dispatchEvent(new Event("ticklab:chart"));
    redraw();
}
async function syncChart() {
    if (!state || page !== "workspace" || document.querySelector(".chart-card").hidden || $("stock-workspace").classList.contains("research-view")) return;
    const key = [state.symbol,state.source,chartInterval,range].join("|");
    if (chartKey !== key) {
        chartAbort?.abort();
        chartAbort = null;
        chartKey = key;
        chartResult = null;
        chartStamp = null;
        chartNext = 0;
        chartNote = "";
        hover = -1;
        plot = null;
        $("tooltip").hidden = true;
    }
    if (state.source === "toss" && state.feed_recovery) {
        chartAbort?.abort();
        chartStamp = null;
        chartNext = 0;
        chartNote = uiText("시세 재연결을 기다리고 있습니다.", "Waiting for market data to reconnect.");
        presentChart();
        return;
    }
    const stamp = state.bars?.at(-1)?.time ?? 0;
    const now = Date.now();
    if (chartAbort || (now < chartNext && (chartStamp === stamp || !chartResult))) return;
    chartStamp = stamp;
    const controller = new AbortController();
    chartAbort = controller;
    if (!chartResult) {
        chartNote = uiText(intervalLabels[chartInterval] + "을 불러오는 중입니다.", "Loading " + intervalLabels[chartInterval].toLowerCase() + " bars…");
        presentChart();
    }
    try {
        const params = new URLSearchParams({symbol:state.symbol,source:state.source,interval:chartInterval,count:range});
        const response = await fetch(feedUrl("/api/chart?" + params), {cache:"no-store",signal:controller.signal});
        const data = await response.json();
        if (chartKey !== key || controller.signal.aborted) return;
        if (!response.ok) throw Error(typeof data.detail === "string" ? uiMessage(data.detail) : uiText("차트를 조회하지 못했습니다.", "Could not load the chart."));
        if (data.symbol !== state.symbol || data.source !== state.source || data.interval !== chartInterval) return;
        chartResult = data;
        chartNote = uiMessage(data.note || "");
        chartNext = Date.now() + (data.history_pending ? 3000 : 60000);
    } catch (error) {
        if (controller.signal.aborted || chartKey !== key) return;
        chartNote = (chartResult ? uiText("이전 조회 결과 · ", "Last available chart · ") : "") + error.message;
        chartNext = Date.now() + 15000;
    } finally {
        if (chartAbort === controller) {
            chartAbort = null;
            presentChart();
        }
    }
}
qsa("[data-interval]").forEach(button => button.addEventListener("click", () => {
    chartInterval = button.dataset.interval;
    qsa("[data-interval]").forEach(b => b.setAttribute("aria-pressed", String(b === button)));
    syncChart();
}));

function renderNotice() {
    const messages = [...new Set([localError, fetchError, state?.error].filter(Boolean))].map(String);
    $("notice").textContent = messages.map(uiMessage).join(" · ");
    $("notice").hidden = !messages.length;
}
async function api(path, payload) {
    const opts = payload ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) } : {};
    const resp = await fetch(feedUrl(path), { ...opts, cache: "no-store" });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok)
        throw new Error(typeof data.detail === "string" ? uiMessage(data.detail) : typeof data.error === "string" ? uiMessage(data.error) :
            uiText("요청을 처리하지 못했습니다 (HTTP ", "The request failed (HTTP ") + resp.status + ").");
    return data;
}
async function refresh() {
    if (reading || mutation)
        return;
    const rev = sequence;
    reading = true;
    try {
        const data = await api("/api/state");
        if (rev !== sequence)
            return;
        state = data;
        fetchError = "";
        render();
    }
    catch (error) {
        if (rev === sequence) {
            fetchError = uiText("서버 연결을 확인하세요. ", "Check the server connection. ") + error.message;
            renderNotice();
            updateControls();
        }
    }
    finally {
        reading = false;
    }
}
async function control(action, extra = {}) {
    if (mutation)
        return;
    mutation = true;
    sequence++;
    localError = "";
    updateControls();
    renderNotice();
    try {
        await api("/api/control", { action, ...extra });
        state = await api("/api/state");
        fetchError = "";
    }
    catch (error) {
        localError = error.message;
        try {
            state = await api("/api/state");
        }
        catch {
            fetchError = uiText("서버에 연결할 수 없습니다.", "Could not connect to the server.");
        }
    }
    finally {
        mutation = false;
        if (state)
            render();
        else {
            renderNotice();
            updateControls();
        }
    }
}
function updateControls() {
    const disabled = !state || mutation || !!fetchError;
    $("feed-connection").hidden = state?.source !== "toss";
    const connected = state?.config?.market_data ?? state?.config?.toss;
    $("feed-state").textContent = !connected ? (sampleFeed ? uiText("시연용 데이터 연결 대기", "Waiting for sample data") : uiText("토스 시세 키가 필요해요", "Toss market data credentials required")) :
        state?.feed_recovery ? uiText("시세 자동 재연결 대기", "Waiting to reconnect") :
        state?.feed_subscribed ? uiText("체결·호가 구독 연결됨", "Trades and quotes connected") : uiText("체결·호가 구독 연결 중", "Connecting to trades and quotes");
    $("retry-feed").hidden = !state?.feed_recovery && state?.feed_subscribed;
    $("retry-feed").disabled = disabled;
    window.dispatchEvent(new Event("ticklab:render"));
}
function setPage(requested, focusTitle = false) {
    navigationVersion++;
    stockToRestore = null;
    renderedURL = location.href;
    page = Object.hasOwn(pages, requested) ? requested : "home";
    qsa("[data-page]").forEach(el => el.hidden = el.dataset.page !== page);
    qsa(".nav [data-nav]").forEach(a => { a.classList.toggle("active", a.dataset.nav === (page === "us" ? "workspace" : page)); if (a.dataset.nav === (page === "us" ? "workspace" : page))
        a.setAttribute("aria-current", "page");
    else
        a.removeAttribute("aria-current"); });
    $("page-title").textContent = pages[page][0];
    $("page-subtitle").textContent = pages[page][1];
    $("breadcrumb").textContent = pages[page][0];
    const back = $("page-back");
    back.disabled = page === "home" && !history.state?.ticklabBack;
    back.title = back.disabled ? uiText("첫 화면입니다", "You're on the first page") : history.state?.ticklabBack ? uiText("이전 화면으로", "Previous page") : uiText("홈으로 돌아가기", "Return home");
    document.querySelector(".page-heading").hidden = page === "workspace" || page === "home" || page === "us";
    if (focusTitle) {
        const heading = page === "us" ? ($("us-stock").querySelector("h1") || $("main")) : page === "workspace" ? $("instrument") : page === "home" ? ($("home-view").querySelector("h1") || $("main")) : $("page-title");
        heading.tabIndex = -1;
        heading.focus({ preventScroll: true });
        window.scrollTo(0, 0);
    }
    if (page === "workspace") { syncChart(); redraw(); }
    window.dispatchEvent(new Event("ticklab:page"));
}
function pageFromURL() {
    const oldLink = location.hash.slice(1);
    const path = location.pathname.split("/")[1];
    if (path === "workspace" && new URLSearchParams(location.search).get("market") === "US") return "us";
    return ["ledger","experiment"].includes(oldLink || path) ? "council" : Object.hasOwn(pages, oldLink) ? oldLink : path;
}
function currentStock() {
    return state ? {symbol:state.symbol, source:state.source} : null;
}
function rememberStock(stock) {
    if (stock) history.replaceState({...history.state, ticklabStock:stock}, "");
}
function navigateToPage(destination) {
    const path = "/" + destination;
    if (page !== destination) {
        if (page === "workspace" && (!mutation || !history.state?.ticklabStock)) rememberStock(currentStock());
        const entry = {ticklabBack:true};
        if (destination === "workspace") entry.ticklabStock = currentStock();
        history.pushState(entry, "", dashboardUrl(path));
    } else if (location.pathname !== path || location.hash) {
        history.replaceState(history.state, "", dashboardUrl(path));
    }
    setPage(destination, true);
}
function showStockPage(previous) {
    if (page !== "workspace") return navigateToPage("workspace");
    const stock = currentStock();
    if (previous && stock && (previous.symbol !== stock.symbol || previous.source !== stock.source)) {
        rememberStock(previous);
        history.pushState({ticklabBack:true, ticklabStock:stock}, "", dashboardUrl("/workspace"));
        setPage("workspace", true);
    } else {
        rememberStock(stock);
    }
}
function restoreStockWhenReady() {
    if (!stockToRestore || !state || !window.openStock) return;
    const stock = stockToRestore;
    stockToRestore = null;
    window.openStock(stock.symbol, stock.source, {restore:true});
}
function restorePage(event) {
    if (event?.type === "hashchange" && location.href === renderedURL) return;
    if (event && selectedFeed() !== dataFeed) { location.reload(); return; }
    setPage(pageFromURL(), Boolean(event));
    if (page === "workspace") {
        const code = new URLSearchParams(location.search).get("symbol");
        stockToRestore = /^[A-Z0-9]{6}$/.test(code || "") ? {symbol:code, source:"toss"} : history.state?.ticklabStock;
        restoreStockWhenReady();
    }
}
$("page-back").addEventListener("click", () => {
    if (history.state?.ticklabBack) {
        navigationVersion++;
        $("page-back").disabled = true;
        history.back();
    } else if (page !== "home") {
        history.replaceState(null, "", dashboardUrl("/home"));
        setPage("home", true);
    }
});
document.addEventListener("click", event => {
    const link = event.target.closest("a[data-nav]");
    if (!link || event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey ||
        event.shiftKey || event.altKey || link.target || !Object.hasOwn(pages, link.dataset.nav)) return;
    event.preventDefault();
    navigateToPage(link.dataset.nav);
});
window.addEventListener("popstate", restorePage);
window.addEventListener("hashchange", restorePage);
window.addEventListener("pageshow", event => {
    if (event.persisted && selectedFeed() !== dataFeed) location.reload();
});
document.addEventListener("DOMContentLoaded", () => {
    restoreFeedPanel();
    qsa("a[data-nav], a[data-council-history]").forEach(link => { link.href = dashboardUrl(link.getAttribute("href")); });
});
window.addEventListener("ticklab:render", restoreStockWhenReady);
function render() {
    const nextKey = [state.source, state.symbol].join("|");
    if (nextKey !== instrumentKey) {
        hover = -1;
        instrumentKey = nextKey;
    }
    const newSeen = state.bars?.at(-1)?.time;
    if (latestSeen !== newSeen) {
        hover = -1;
        $("tooltip").hidden = true;
        latestSeen = newSeen;
    }
    $("chart-source").textContent = feedLabel;
    $("hero-source").textContent = $("chart-source").textContent;
    $("instrument").textContent = displayStockName({symbol:state.symbol, name:state.symbol_name, englishName:state.symbol_english_name});
    $("ticker").textContent = state.symbol;
    const quote = state.quote || {};
    $("ask-price").textContent = quote.ask != null ? digits(quote.ask) + uiText("원", " KRW") : "—";
    $("bid-price").textContent = quote.bid != null ? digits(quote.bid) + uiText("원", " KRW") : "—";
    $("quote-time").textContent = time(quote.book_time);
    const last = state.bars?.at(-1);
    const mark = Object.hasOwn(state, "mark_price") ? state.mark_price : (state.forming_bar?.close ?? last?.close);
    $("last-price").textContent = digits(mark);
    $("last-price").nextElementSibling.hidden = mark == null;
    $("last-price").title = state.mark_time ? uiText("평가 기준 시각 ", "Valued at ") + fullTime(state.mark_time) : "";
    syncChart();
    updateControls();
    renderNotice();
    redraw();
}
const chartLayers = { levels: true, events: true };
const chartColors = {
    rising: "#f04452", falling: "#3275ed", flat: "#8994a3",
    muted: "#667383", grid: "#edf0f4", divider: "#e5e9ef",
    crosshair: "#7d8897", rsi: "#8062c7", fill: "#5246ad"
};
function redraw() {
    if (!chartFrame)
        chartFrame = requestAnimationFrame(() => { chartFrame = 0; drawChart(); });
}
function drawChart() {
    if (page !== "workspace") return;
    const canvas = $("chart");
    const { width, height } = canvas.getBoundingClientRect();
    if (width < 1 || height < 1) return;
    const ctx = canvas.getContext("2d");
    const scale = Math.min(window.devicePixelRatio || 1, 3);
    const pixelWidth = Math.round(width * scale), pixelHeight = Math.round(height * scale);
    if (canvas.width !== pixelWidth || canvas.height !== pixelHeight) {
        canvas.width = pixelWidth;
        canvas.height = pixelHeight;
    }
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    ctx.clearRect(0, 0, width, height);
    const c = chartColors;
    const small = width < 480;
    const font = (small ? "11px" : "12px") + " -apple-system, BlinkMacSystemFont, 'Apple SD Gothic Neo', sans-serif";
    ctx.font = font;
    function line(x1, y1, x2, y2, color, dash = []) {
        ctx.beginPath();
        ctx.lineWidth = 1;
        ctx.setLineDash(dash);
        ctx.strokeStyle = color;
        ctx.moveTo(x1, y1);
        ctx.lineTo(x2, y2);
        ctx.stroke();
        ctx.setLineDash([]);
    }
    function label(value, x, y, color = c.muted, align = "left") {
        ctx.fillStyle = color;
        ctx.textAlign = align;
        ctx.fillText(value, x, y);
    }
    const chartData = visibleChart();
    const bars = [...(chartData?.bars || [])];
    const rsi = [...(chartData?.indicators?.rsi_series || [])];
    const forming = chartData?.forming_bar;
    const intraday = chartInterval.endsWith("m");
    const calendarDate = t => new Date(t * 1000).toLocaleDateString(uiLocale, {timeZone:"Asia/Seoul",year:"numeric",month:"2-digit",day:"2-digit"});
    const chartDate = t => intraday ? fullTime(t) : calendarDate(t);
    if (forming && (!bars.length || forming.time > bars.at(-1).time)) {
        bars.push(forming);
        rsi.push(null);
    }
    const data = bars.slice(-range), offset = bars.length - data.length;
    const tip = $("tooltip");
    if (!data.length) {
        plot = null;
        tip.hidden = true;
        label(uiText("표시할 차트 데이터가 없어요", "No chart data available"), width / 2, height / 2, c.muted, "center");
        canvas.setAttribute("aria-label", intervalLabels[chartInterval] + uiText(" 차트. 표시할 데이터가 없습니다.", " chart. No data available."));
        return;
    }
    const low = Math.min(...data.map(b => b.low)), high = Math.max(...data.map(b => b.high));
    const span = Math.max(high - low, Math.abs(high) * .002, 1);
    const floor = low - span * .16, ceiling = high + span * .17;
    const left = small ? 3 : 8;
    const gutter = Math.max(46, Math.ceil(ctx.measureText(digits(ceiling)).width) + 15);
    const right = Math.max(left + 1, width - gutter - 3);
    const top = 9, bottom = height - 25, inner = bottom - top;
    const priceEnd = top + inner * .65;
    const volTop = priceEnd + 22, volEnd = top + inner * .81;
    const rsiTop = volEnd + 20;
    const dx = (right - left) / data.length;
    const x = i => left + (i + .5) * dx;
    const y = v => priceEnd - (v - floor) / (ceiling - floor) * (priceEnd - top);
    const ry = v => bottom - v * (bottom - rsiTop) / 100;
    const maxVol = Math.max(1, ...data.map(b => b.volume));
    const last = data.at(-1);
    const tagY = Math.max(top + 9, Math.min(priceEnd - 9, y(last.close)));
    const changeColor = b => b.close === b.open ? c.flat : b.close > b.open ? c.rising : c.falling;
    const rawStep = (ceiling - floor) / 4;
    const magnitude = 10 ** Math.floor(Math.log10(rawStep));
    const step = ([1, 2, 2.5, 5, 10].find(n => n * magnitude >= rawStep) || 10) * magnitude;
    for (let p = Math.ceil(floor / step) * step; p <= ceiling; p += step) {
        const yy = y(p);
        line(left, yy, right, yy, c.grid);
        if (Math.abs(yy - tagY) > 14) label(digits(p), right + 7, yy + 4);
    }
    line(left, priceEnd + 4, width, priceEnd + 4, c.divider);
    line(left, volEnd + 4, width, volEnd + 4, c.divider);
    line(left, bottom + 1, width, bottom + 1, c.divider);
    ctx.fillStyle = "#f8f6fc";
    ctx.fillRect(left, ry(70), right - left, ry(30) - ry(70));
    [30, 70].forEach(value => {
        line(left, ry(value), right, ry(value), c.divider, [2, 4]);
        label(String(value), right + 7, ry(value) + 4);
    });
    const ticks = Math.min(data.length, Math.max(2, Math.min(7, Math.floor((right-left) / 80))));
    let lastDay;
    for (let i = 0; i < ticks; i++) {
        const idx = Math.round(i / Math.max(1, ticks - 1) * (data.length - 1));
        const stamp = new Date(data[idx].time * 1000), day = dateFmt.format(stamp);
        const periodKey = stamp.toLocaleDateString(uiLocale, {timeZone:"Asia/Seoul", year:"2-digit", month:"2-digit"});
        const value = chartInterval === "1mo" ? periodKey : !intraday ? day : lastDay && day !== lastDay ? day : time(data[idx].time);
        const half = ctx.measureText(value).width / 2;
        label(value, Math.max(left + half, Math.min(right - half, x(idx))), height - 6, c.muted, "center");
        lastDay = day;
    }
    const barWidth = Math.max(1, Math.min(15, dx * .70));
    data.forEach((b, i) => {
        const color = changeColor(b), xx = x(i);
        line(xx, y(b.high), xx, y(b.low), color);
        ctx.fillStyle = color;
        ctx.fillRect(xx - barWidth / 2, Math.min(y(b.open), y(b.close)), barWidth, Math.max(1.25, Math.abs(y(b.open) - y(b.close))));
        ctx.globalAlpha = .5;
        const vh = (volEnd - volTop) * b.volume / maxVol;
        if (vh > 0) ctx.fillRect(xx - barWidth / 2, volEnd - vh, barWidth, vh);
        ctx.globalAlpha = 1;
    });
    const priceColor = changeColor(last);
    if (chartLayers.levels) {
        const levels = [
            [chartData?.indicators?.support, uiText("지지", "Support"), "#407989"],
            [chartData?.indicators?.resistance, uiText("저항", "Resistance"), "#99641b"]
        ];
        let lastLevelY = -100;
        for (const [value, name, color] of levels) {
            if (value == null || value < floor || value > ceiling) continue;
            const yy = y(value);
            line(right - (right - left) * .34, yy, right, yy, color, [3, 4]);
            if (Math.abs(yy - lastLevelY) > 13 && Math.abs(yy - tagY) > 10) {
                label(name, right - 3, yy - 3, color, "right");
                lastLevelY = yy;
            }
        }
    }
    line(left, tagY, right, tagY, priceColor, [2, 4]);
    ctx.fillStyle = priceColor;
    ctx.beginPath();
    ctx.roundRect(right, tagY - 10, gutter, 20, 4);
    ctx.fill();
    label(digits(last.close), right + gutter / 2, tagY + 4, "#ffffff", "center");
    ctx.beginPath();
    ctx.strokeStyle = c.rsi;
    ctx.lineWidth = 1.65;
    let started = false;
    data.forEach((bar, i) => {
        const val = rsi[offset + i];
        if (val == null || !Number.isFinite(val)) {
            started = false;
        } else {
            if (started) ctx.lineTo(x(i), ry(val));
            else ctx.moveTo(x(i), ry(val));
            started = true;
        }
    });
    ctx.stroke();
    ctx.lineWidth = 1;
    label(uiText("거래량", "Volume"), left + 2, volTop - 3);
    label("RSI 14", left + 2, rsiTop - 2, c.rsi);
    const fillsByBar = new Map();
    const locate = t => data.findIndex(b => t <= b.time && t > (b.start_time ?? b.time - 300));
    if (chartLayers.events) {
        for (const fill of window.ticklabPaperFills?.(state.symbol) || []) {
            const i = locate(fill.time);
            if (i < 0) continue;
            const entries = fillsByBar.get(i) || [];
            entries.push(fill);
            fillsByBar.set(i,entries);
            const yy = Math.max(top + 4, Math.min(priceEnd - 4, y(fill.price)));
            ctx.beginPath();
            ctx.arc(x(i), yy, 3.6, 0, Math.PI * 2);
            ctx.fillStyle = c.fill;
            ctx.fill();
            ctx.strokeStyle = "#fff";
            ctx.stroke();
        }
    }
    plot = { data, left, right, dx };
    if (hover >= 0 && hover < data.length) {
        const b = data[hover], xx = x(hover);
        line(xx, top, xx, bottom, c.crosshair, [3, 3]);
        line(left, y(b.close), right, y(b.close), c.crosshair, [3, 3]);
        tip.textContent = chartDate(b.time) + (b === forming ? uiText(" · 형성 중", " · forming") : "") +
            uiText("\n시 ", "\nOpen ") + digits(b.open) + uiText("   고 ", "   High ") + digits(b.high) +
            uiText("\n저 ", "\nLow ") + digits(b.low) + uiText("   종 ", "   Close ") + digits(b.close) +
            uiText("\n거래량 ", "\nVolume ") + digits(b.volume) +
            (fillsByBar.get(hover) || []).map(f => "\n" + (f.side === "BUY" ? uiText("매수 ", "Buy ") : uiText("매도 ", "Sell ")) +
                digits(f.quantity) + uiText("주 · ", " @ ") + digits(f.price) + uiText("원", " KRW")).join("");
        tip.hidden = false;
        tip.style.top = top + "px";
        const tw = tip.offsetWidth || 162;
        tip.style.left = Math.max(2, Math.min(width - tw - 2, xx + 10 + tw > width ? xx - tw - 10 : xx + 10)) + "px";
    } else {
        tip.hidden = true;
    }
    canvas.setAttribute("aria-label", uiText(
        "최근 " + intervalLabels[chartInterval] + " " + data.length + "개. " + chartDate(last.time) + "의 " +
            (last === forming ? "현재가 " : "종가 ") + digits(last.close) + "원. 좌우 방향키로 봉을 이동하세요.",
        data.length + " " + intervalLabels[chartInterval].toLowerCase() + " bars. " + chartDate(last.time) + " · " +
            (last === forming ? "Current price " : "Close ") + digits(last.close) + " KRW. Use the arrow keys to explore the bars."
    ));
}
function chartIndexAt(clientX) {
    if (!plot) return -1;
    const localX = clientX - $("chart").getBoundingClientRect().left;
    if (localX < plot.left || localX > plot.right) return -1;
    return Math.min(plot.data.length - 1, Math.floor((localX - plot.left) / plot.dx));
}
$("chart").addEventListener("pointermove", e => {
    if (e.pointerType === "touch") return;
    const index = chartIndexAt(e.clientX);
    if (index !== hover) { hover = index; redraw(); }
});
["pointerleave", "blur"].forEach(event => $("chart").addEventListener(event, () => { hover = -1; redraw(); }));
$("chart").addEventListener("click", e => {
    const index = chartIndexAt(e.clientX);
    if (index < 0) return;
    hover = index;
    redraw();
});
$("chart").addEventListener("keydown", e => {
    if (!plot) return;
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
        e.preventDefault();
        const next = hover < 0 ? plot.data.length - 1 : hover + (e.key === "ArrowLeft" ? -1 : 1);
        hover = Math.max(0, Math.min(plot.data.length - 1, next));
        redraw();
    }
    if (e.key === "Escape") { hover = -1; redraw(); }
});
function reflectChartControls() {
    qsa("[data-chart-count], [data-layer]").forEach(button => {
        const on = button.dataset.chartCount ? Number(button.dataset.chartCount) === range : chartLayers[button.dataset.layer];
        button.classList.toggle("selected", on);
        button.setAttribute("aria-pressed", String(on));
    });
}
qsa("[data-chart-count]").forEach(button => button.addEventListener("click", () => {
    range = Number(button.dataset.chartCount);
    syncChart();
    hover = -1;
    reflectChartControls();
    redraw();
}));
qsa("[data-layer]").forEach(button => button.addEventListener("click", () => {
    const key = button.dataset.layer;
    if (!Object.hasOwn(chartLayers, key)) return;
    chartLayers[key] = !chartLayers[key];
    reflectChartControls();
    redraw();
}));
reflectChartControls();
$("retry-feed").addEventListener("click", () => control("reconnect"));
document.querySelector(".skip").addEventListener("click", event => {
    event.preventDefault();
    $("main").focus();
});
function updateClock() { $("clock").textContent = new Intl.DateTimeFormat(uiLocale, { timeZone: "Asia/Seoul", hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" }).format(new Date()); }
new ResizeObserver(redraw).observe($("chart"));
restorePage();
updateClock();
updateControls();
refresh();
setInterval(updateClock, 1000);
setInterval(refresh, 2200);
