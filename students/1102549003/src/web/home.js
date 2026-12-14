/* Market home. Quote values and rankings on this page come from /api/home. */
(() => {
    "use strict";

    const home = document.getElementById("home-view");
    if (!home) return;
    const defaults = [
        {symbol:"005930", name:"삼성전자"}, {symbol:"000660", name:"SK하이닉스"},
        {symbol:"035420", name:"NAVER"}
    ];
    const americanDefaults=[{symbol:"NVDA",name:"엔비디아"},{symbol:"AAPL",name:"애플"},{symbol:"INTC",name:"인텔"}];
    const favoriteKeys = {KR:feedStorageKey("ticklab.saved-stocks.v1"), US:feedStorageKey("ticklab.saved-us-stocks.v1")};
    let market = "KR";
    const codeValid = (code, m) => typeof code === "string" && (m === "US" ? /^[A-Z][A-Z0-9.\-]{0,13}$/ : /^[A-Z0-9]{6}$/).test(code);
    const el = (tag, cls, text) => {
        const node = document.createElement(tag);
        if (cls) node.className = cls;
        if (text !== undefined) node.textContent = text;
        return node;
    };
    function readFavorites(m) {
        try {
            const raw = JSON.parse(localStorage.getItem(favoriteKeys[m]) || "[]");
            if (!Array.isArray(raw)) return [];
            const result = new Map();
            for (const item of raw) {
                if (codeValid(item?.symbol,m) && typeof item.name === "string") {
                    const entry = {symbol:item.symbol, name:item.name};
                    if (typeof item.englishName === "string") entry.englishName = item.englishName;
                    result.set(item.symbol, entry);
                }
            }
            return [...result.values()];
        } catch { return []; }
    }
    const savedByMarket = {KR:readFavorites("KR"),US:readFavorites("US")};
    function isSaved(symbol, m="KR") { return savedByMarket[m].some(stock => stock.symbol === symbol); }
    function persist(m) {
        try {localStorage.setItem(favoriteKeys[m],JSON.stringify(savedByMarket[m]));} catch {}
    }
    window.ticklabFavorites = {
        has:isSaved,
        list:(m="KR")=>savedByMarket[m].map(stock=>({...stock})),
        applyServer(symbols,m="KR") {
            const saved=savedByMarket[m], base=m==="US"?americanDefaults:defaults;
            const names=new Map([...base,...saved].map(s=>[s.symbol,s.name]));
            const incoming=new Set(symbols.filter(s=>codeValid(s,m)));
            const next=saved.filter(s=>incoming.delete(s.symbol));
            for(const symbol of incoming)next.push({symbol,name:names.get(symbol)||symbol});
            if(JSON.stringify(next)===JSON.stringify(saved))return;
            savedByMarket[m]=next;persist(m);window.dispatchEvent(new Event("ticklab:favorites"));
        },
        toggle(symbol,name,m="KR",englishName) {
            if(!codeValid(symbol,m))return false;
            const adding=!isSaved(symbol,m);
            if(adding)savedByMarket[m].unshift({symbol,name:name || symbol,...(englishName ? {englishName} : {})});
            else savedByMarket[m]=savedByMarket[m].filter(s=>s.symbol!==symbol);
            persist(m);
            window.dispatchEvent(new CustomEvent("ticklab:favorites",{detail:{symbol,saved:adding,market:m}}));return adding;
        }
    };
    window.addEventListener("storage",event=>{
        for(const m of ["KR","US"])if(event.key===favoriteKeys[m] || event.key===null)savedByMarket[m]=readFavorites(m);
        window.dispatchEvent(new Event("ticklab:favorites"));
    });

    home.innerHTML = `
        <div class="hm-heading"><h1>${uiText("시장 홈", "Market overview")}</h1><div id="home-sessions" class="hm-sessions"></div></div>
        <section class="hm-markets" aria-label="${uiText("주요 시장 지표", "Market indicators")}">
          <div id="home-featured" class="hm-featured"></div>
          <div id="home-indicators" class="hm-indicators" aria-label="${uiText("다른 시장 지표", "More market indicators")}"></div>
        </section>
        <div class="hm-bottom">
          <section class="hm-board" aria-labelledby="home-rank-title">
            <header class="hm-board-head"><div><h2 id="home-rank-title">${uiText("국내 종목 순위", "Korean stock rankings")}</h2><div class="hm-market-switch" role="group" aria-label="${uiText("조회 시장", "Market")}"><button type="button" data-home-market="KR" aria-pressed="true">${uiText("국내", "Korea")}</button><button type="button" data-home-market="US" aria-pressed="false">${uiText("미국", "United States")}</button></div></div><button id="home-refresh" class="hm-refresh" type="button"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M20 10a8 8 0 1 0-1.9 7.4M20 4v6h-6"/></svg>${uiText("새로고침", "Refresh")}</button></header>
            <div id="home-ranking-filters" class="hm-filters" role="group" aria-label="${uiText("순위 기준", "Rank stocks by")}">
              <button type="button" data-ranking="turnover" aria-pressed="true">${uiText("거래대금", "Turnover")}</button><button type="button" data-ranking="volume" aria-pressed="false">${uiText("거래량", "Volume")}</button><button type="button" data-ranking="gainers" aria-pressed="false">${uiText("급상승", "Top gainers")}</button><button type="button" data-ranking="losers" aria-pressed="false">${uiText("급하락", "Top losers")}</button>
            </div>
            <p id="home-rank-date" class="hm-table-date"></p>
            <div class="hm-table-wrap"><table class="hm-table" aria-labelledby="home-rank-title"><thead><tr><th scope="col"><span class="hm-sr">${uiText("관심종목", "Watchlist")}</span></th><th scope="col">${uiText("순위", "Rank")}</th><th scope="col">${uiText("종목", "Stock")}</th><th scope="col">${uiText("현재가", "Last price")}</th><th scope="col">${uiText("등락률", "Change")}</th><th scope="col" class="hm-turnover">${uiText("거래대금", "Turnover")}</th><th scope="col" class="hm-volume">${uiText("거래량", "Volume")}</th><th scope="col" class="hm-cap" title="${uiText("순위 가격 × 발행 주식 수", "Ranked price × outstanding shares")}">${uiText("시가총액(추산)", "Est. market cap")}</th></tr></thead><tbody id="home-ranking"></tbody></table></div>
          </section>
          <aside class="hm-watch" aria-label="${uiText("관심종목과 기본 종목", "Watchlist and featured stocks")}">
            <div class="hm-watch-tabs" role="group" aria-label="${uiText("종목 목록", "Stock list")}"><button type="button" data-watch="saved">${uiText("관심종목", "Watchlist")} <span id="home-saved-count"></span></button><button type="button" data-watch="defaults">${uiText("기본 종목", "Featured stocks")}</button></div>
            <div id="home-watch-rows"></div><p id="home-watch-date" class="hm-watch-date" hidden></p><div id="home-watch-paging" class="hm-paging" hidden><button type="button" data-step="-1" aria-label="${uiText("이전 관심종목", "Previous watchlist page")}">‹</button><span></span><button type="button" data-step="1" aria-label="${uiText("다음 관심종목", "Next watchlist page")}">›</button></div>
            <button type="button" class="hm-search" id="home-search"><svg aria-hidden="true"><use href="#i-search"/></svg>${uiText("국내 종목 검색", "Search Korean stocks")}</button>
            <form id="hm-us-search" class="cn-form" hidden><label class="cn-query">${uiText("미국 종목코드 또는 종목명", "US ticker or company")}<input id="hm-us-symbol" list="hm-us-options" placeholder="NVDA" maxlength="100" required></label><datalist id="hm-us-options"></datalist><button class="cn-btn" type="submit">${uiText("조회", "Look up")}</button></form>
          </aside>
        </div>
        <section class="cn-card cn-home-signals"><header class="cn-hd"><h2>${uiText("AI 자동매매 계좌 모니터링", "Automated account activity")}</h2><a class="cn-shortcut" href="/council" data-nav="council">${uiText("투자전략실 열기 →", "Open strategy desk →")}</a></header><div id="home-council-signals"></div></section>
        <p id="home-notice" class="hm-notice" role="status" hidden></p>`;

    const byId = id => document.getElementById(id);
    const integer = new Intl.NumberFormat(uiLocale,{maximumFractionDigits:0});
    const decimals = new Intl.NumberFormat(uiLocale,{minimumFractionDigits:2,maximumFractionDigits:2});
    const rankData = new Map(), quotes = new Map();
    let data = {markets:[], indicators:[], defaults, note:""};
    let ranking = "turnover", watch = savedByMarket[market].length ? "saved" : "defaults", watchPage = 0;
    let featureSymbol = null, request = null, loadedKey = "", due = 0, failure = "";
    const watchSize = 6;
    const valid = n => typeof n === "number" && Number.isFinite(n);
    const tone = n => !valid(n) || n === 0 ? "hm-flat" : n > 0 ? "hm-up" : "hm-down";
    function signed(n, suffix="") {
        return valid(n) ? (n>0?"+":n<0?"−":"") + decimals.format(Math.abs(n))+suffix : "—";
    }
    const compact = new Intl.NumberFormat("en-US", {notation:"compact", maximumFractionDigits:2});
    function amountWithUnit(number, unit) {
        const english = unit === "달러" ? "$" + number : unit === "원" ? "₩" + number : number + " shares";
        return uiText(number + unit, english);
    }
    function price(n) {
        if (!valid(n)) return "—";
        return market === "US" ? amountWithUnit(digits(n,2),"달러") : amountWithUnit(integer.format(n),"원");
    }
    function amount(n, unit) {
        if (!valid(n)) return "—";
        if (uiLocale === "en-US") return amountWithUnit(compact.format(n), unit);
        if (n >= 1e12) return (n/1e12).toLocaleString("ko-KR",{maximumFractionDigits:2})+"조"+unit;
        if (n >= 1e8) return (n/1e8).toLocaleString("ko-KR",{maximumFractionDigits:1})+"억"+unit;
        if (n >= 1e4) return (n/1e4).toLocaleString("ko-KR",{maximumFractionDigits:1})+"만"+unit;
        return integer.format(n)+unit;
    }
    const marketTerms = {
        "코스피":"KOSPI", "코스닥":"KOSDAQ", "달러 환율":"USD/KRW", "원":"KRW",
        "나스닥 100 ETF · QQQ":"Nasdaq-100 ETF · QQQ", "다우존스 ETF · DIA":"Dow Jones ETF · DIA",
        "토스증권":"Toss Securities", "시연용 데이터":"Sample data", "장 운영 정보 조회 불가":"Session schedule unavailable",
        "최근 일봉":"Recent daily bars", "최근 30거래일 · 전 거래일 대비":"Last 30 sessions · change from previous close",
        "매매기준율 · 24시간 전 조회 대비":"Mid-market rate · change from 24 hours ago",
        "토스 시세 키를 연결하면 종목 순위를 볼 수 있습니다.":"Connect a Toss API key to view stock rankings.",
        "종목 순위가 아직 집계되지 않았거나 조회할 수 없습니다.":"Stock rankings are pending or unavailable."
    };
    const sessionTerms = {"장 닫힘":"Market closed","다음":"Next","데이마켓":"Day market",
        "프리마켓":"Premarket","정규장":"Regular session","애프터마켓":"After hours"};
    function marketMeta(text) {
        if (!text || uiLocale !== "en-US") return text || "";
        if (Object.hasOwn(marketTerms,text)) return marketTerms[text];
        if (/^(장 닫힘|다음 |데이마켓|프리마켓|정규장|애프터마켓)/.test(text)) {
            return text.replace(/장 닫힘|다음|데이마켓|프리마켓|정규장|애프터마켓/g, term => sessionTerms[term]);
        }
        return uiMessage(text.replace(/ 일봉$/, " daily close").replace(/(?: 미국)? 종가$/, " close"));
    }
    function announce(message) {
        const p = byId("home-notice");
        if (!p) return;
        p.textContent = marketMeta(message); p.hidden = !message;
    }
    function button(className) {
        const b=el("button",className); b.type="button"; return b;
    }
    function heart(stock) {
        const b=button("hm-heart");
        b.dataset.favorite=stock.symbol; b.dataset.stockName=stock.name;
        if (stock.englishName) b.dataset.englishName=stock.englishName;
        const selected=isSaved(stock.symbol,market);
        b.setAttribute("aria-pressed",String(selected));
        const name = displayStockName(stock);
        b.setAttribute("aria-label",uiText(name+" 관심종목 "+(selected?"해제":"추가"),
                                         selected ? "Remove " + name + " from watchlist" : "Add " + name + " to watchlist"));
        b.title=b.getAttribute("aria-label");
        b.innerHTML='<svg aria-hidden="true" viewBox="0 0 24 24"><path d="M20.4 4.6c-2.4-2.2-6.2-1.7-8.4.9-2.2-2.6-6-3.1-8.4-.9-2.5 2.3-2.6 6.2-.2 8.8L12 22l8.6-8.6c2.4-2.6 2.3-6.5-.2-8.8Z"/></svg>';
        return b;
    }
    function identity(stock) {
        const b=button("hm-instrument"); b.dataset.stock=stock.symbol;
        const brands={"005930":["S",223],"000660":["SK",12],"035420":["N",142],"035720":["K",45],"005380":["H",214]};
        const brand=brands[stock.symbol];
        let hue=0;
        for (const c of stock.symbol) hue=(hue*31+c.charCodeAt(0))%360;
        const name = displayStockName(stock);
        const mark=el("span","hm-mark",brand?.[0]||Array.from(name)[0]);
        mark.setAttribute("aria-hidden","true"); mark.style.setProperty("--hm-hue",String(brand?.[1]??hue));
        const label=el("span","hm-name");
        label.append(el("strong","",name),el("small","",stock.symbol));
        b.append(mark,label); b.setAttribute("aria-label",name+" "+stock.symbol+uiText(" 종목 상세", " stock details"));
        return b;
    }
    function spark(points, large, delta) {
        const graph=el("canvas","hm-spark "+(large?"hm-large":"hm-small"));
        graph.setAttribute("aria-hidden","true");
        const vals=Array.isArray(points)?points.filter(valid):[];
        if(vals.length<2) return null;
        const w=large?620:180,h=large?140:60;
        const ratio=2, pad=large?5:3;
        graph.width=w*ratio;graph.height=h*ratio;
        const ctx=graph.getContext("2d"); if(!ctx) return null;
        ctx.scale(ratio,ratio);
        const low=Math.min(...vals),high=Math.max(...vals);
        const y=v=>low===high?h/2:h-pad-(v-low)/(high-low)*(h-2*pad);
        const x=i=>pad+(w-2*pad)*i/(vals.length-1);
        const color=delta>0?"#d34c5a":delta<0?"#327cea":"#748398";
        ctx.strokeStyle="#cfdae7";ctx.lineWidth=1;ctx.setLineDash([4,4]);
        ctx.beginPath();ctx.moveTo(0,y(vals[0]));ctx.lineTo(w,y(vals[0]));ctx.stroke();ctx.setLineDash([]);
        ctx.beginPath();vals.forEach((v,i)=>i?ctx.lineTo(x(i),y(v)):ctx.moveTo(x(i),y(v)));
        ctx.lineJoin="round";ctx.lineCap="round";ctx.lineWidth=large?2.6:2.8;ctx.strokeStyle=color;ctx.stroke();
        ctx.lineTo(x(vals.length-1),h);ctx.lineTo(x(0),h);ctx.closePath();
        const grad=ctx.createLinearGradient(0,0,0,h);grad.addColorStop(0,color+"31");grad.addColorStop(1,color+"02");
        ctx.fillStyle=grad;ctx.fill();
        ctx.beginPath();ctx.arc(x(vals.length-1),y(vals.at(-1)),large?3.6:3,0,2*Math.PI);ctx.fillStyle=color;ctx.fill();
        return graph;
    }
    function renderMarkets() {
        const sessions=byId("home-sessions");
        sessions.replaceChildren(...data.markets.map(m=>{
            const chip=el("span","hm-session");
            const marketName = uiText(m.label, m.market === "KR" ? "Korea" : "US");
            const status = m.status === "open" ? uiText("장 열림","open") : m.status === "closed" ?
                uiText("장 닫힘","closed") : uiText("상태 미확인","status unavailable");
            chip.append(el("i",m.status==="open"?"hm-open":""),document.createTextNode(marketName+" "+status));
            const note=(m.note || "").replace(/^장 닫힘(?:\s*·\s*)?|^장 운영 정보 조회 불가$/,"");
            if(note) chip.append(el("small","hm-session-detail",marketMeta(note)));
            chip.title=[marketMeta(m.note),marketMeta(m.as_of)].filter(Boolean).join(" · "); return chip;
        }));
        const featuredBox=byId("home-featured"), tiles=byId("home-indicators");
        const all=data.indicators;
        const current=all.find(i=>i.symbol===featureSymbol) || all.find(i=>i.name==="코스피" && valid(i.value)) || all.find(i=>valid(i.value)) || all[0];
        if(!current){
            featuredBox.replaceChildren(el("h2","",uiText("시장 지수", "Market indices")),el("p","hm-empty",request?uiText("시장 지수를 불러오고 있어요.", "Loading market indices…"):uiText("시장 지수를 조회할 수 없습니다.", "Market indices unavailable.")));
            tiles.replaceChildren(); return;
        }
        featureSymbol=current.symbol;
        const label=el("h2","hm-index-name",marketMeta(current.name)); label.tabIndex=-1;
        const value=el("div","hm-index-value",valid(current.value)?decimals.format(current.value):"—");
        if(current.unit) value.append(el("small","",marketMeta(current.unit)));
        const changeLabel=[valid(current.change)?signed(current.change):"",valid(current.change_pct)?"("+signed(current.change_pct,"%")+")":""].filter(Boolean).join(" ");
        const change=el("div","hm-index-change "+tone(current.change_pct),changeLabel || uiText("등락 정보 미제공", "Change unavailable"));
        const points=spark(current.points,true,current.change_pct);
        const foot=el("div","hm-index-foot");
        const source=el("span","",marketMeta(current.source));
        if(typeof current.source_url==="string" && /^https:\/\//.test(current.source_url)) {
            const a=el("a","",marketMeta(current.source) || uiText("원문", "Source"));a.href=current.source_url;a.target="_blank";a.rel="noopener noreferrer";
            source.replaceChildren(a);
        }
        foot.append(el("span","",[current.as_of,current.period].map(marketMeta).filter(Boolean).join(" · ")),source);
        featuredBox.replaceChildren(label,value,change);
        if(points) featuredBox.append(points);
        if(valid(current.high_52w) && valid(current.low_52w)) {
            const range=el("div","hm-index-range");
            range.append(el("span","",uiText("52주 종가 최고 ", "52-week closing high ")+decimals.format(current.high_52w)),el("span","",uiText("최저 ", "Low ")+decimals.format(current.low_52w)));
            featuredBox.append(range);
        }
        featuredBox.append(foot);
        tiles.replaceChildren(...all.filter(i=>i.symbol!==current.symbol).map(item=>{
            const b=button("hm-index-tile"); b.dataset.indicator=item.symbol;
            b.title=[item.name,item.as_of,item.period,item.source].map(marketMeta).filter(Boolean).join(" · ");
            b.setAttribute("aria-label",marketMeta(item.name)+uiText(" 지표 보기", " indicator details"));
            const info=el("span","hm-index-copy");
            const quoteInfo=el("span","hm-mini-meta");
            quoteInfo.append(el("span","hm-mini-change "+tone(item.change_pct),signed(item.change_pct,"%")));
            if(item.as_of) {
                const date=item.as_of.replace(/^\d{4}-(\d\d)-(\d\d)/,"$1/$2").replace(" 미국 종가"," 종가").replace(" KST","");
                quoteInfo.append(el("small","hm-mini-date",marketMeta(date)));
            }
            info.append(el("span","hm-mini-name",marketMeta(item.name)),el("strong","",valid(item.value)?decimals.format(item.value):"—"),quoteInfo);
            b.append(info);
            const plot=spark(item.points,false,item.change_pct);if(plot)b.append(plot);
            return b;
        }));
    }

    function currentWatch() {
        const active=watch==="saved"?savedByMarket[market]:data.defaults;
        watchPage=Math.max(0,Math.min(watchPage,Math.ceil(active.length/watchSize)-1));
        return active.slice(watchPage*watchSize,(watchPage+1)*watchSize);
    }
    function renderWatch() {
        const items=currentWatch(), rows=byId("home-watch-rows"), all=watch==="saved"?savedByMarket[market]:data.defaults;
        byId("home-saved-count").textContent=savedByMarket[market].length;
        home.querySelectorAll("[data-watch]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.watch===watch)));
        rows.replaceChildren(...items.map(stock=>{
            const quote=quotes.get(stock.symbol);
            const r=el("div","hm-watch-row");r.dataset.open=stock.symbol;
            const values=el("span","hm-watch-price");
            values.append(el("strong","",price(quote?.price)),el("small",tone(quote?.change_pct),signed(quote?.change_pct,"%")));
            values.title=marketMeta(quote?.as_of)||uiText("시세 미제공", "Quote unavailable");
            const metadata = {...stock, ...quote};
            if (!quote?.name || quote.name === stock.symbol) metadata.name = stock.name;
            metadata.englishName = quote?.englishName || stock.englishName;
            r.append(identity(metadata),values,heart(metadata));return r;
        }));
        if(!items.length) rows.append(el("p","hm-empty",uiText("종목 옆 하트를 누르면 여기에 저장됩니다.", "Select the heart next to a stock to add it to your watchlist.")));
        const stamps=[...new Set(items.map(stock=>quotes.get(stock.symbol)?.as_of).filter(Boolean))].sort();
        const date=byId("home-watch-date");
        const asOf = stamps.length > 1 ? stamps[0] + " ~ " + stamps.at(-1) : stamps[0];
        date.textContent = asOf ? uiText(asOf + " 기준", "As of " + asOf) : "";
        date.hidden=!stamps.length;
        const paging=byId("home-watch-paging");
        paging.hidden=all.length<=watchSize;paging.querySelector("span").textContent=(watchPage+1)+" / "+Math.ceil(all.length/watchSize);
        paging.querySelector('[data-step="-1"]').disabled=watchPage===0;
        paging.querySelector('[data-step="1"]').disabled=(watchPage+1)*watchSize>=all.length;
    }
    function renderRank() {
        home.dataset.rank=ranking;
        if (market === "US") updateUsSearch();
        home.querySelectorAll("[data-ranking]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.ranking===ranking)));
        const result=rankData.get(ranking), isRanking=Boolean(result?.rows.length);
        const items=isRanking?result.rows:(result || failure)?data.defaults.map(s=>({...quotes.get(s.symbol),...s})):[];
        const date=isRanking?(result.rows[0].as_of||result.asOf):"";
        byId("home-rank-date").textContent = isRanking ?
            feedLabel + uiText(" · 1거래일 · ", " · 1 trading day · ") +
            (date ? uiText(date + " 기준", "As of " + date) : uiText("최근 제공 순위", "Latest ranking")) :
            items.length ? uiText("순위 자료 미제공 · 기본 종목", "Rankings unavailable · featured stocks") :
            request ? uiText("순위를 불러오고 있어요.", "Loading rankings…") : uiText("순위 자료를 조회할 수 없습니다.", "Rankings unavailable.");
        const target=byId("home-ranking");
        target.replaceChildren(...items.map(stock=>{
            const tr=el("tr");tr.dataset.open=stock.symbol;
            const fav=el("td");fav.append(heart(stock));
            const rank=el("td","hm-rank",isRanking?stock.rank:"—");
            const name=el("td");name.append(identity(stock));
            const turnover=el("td","hm-turnover",amount(stock.turnover,market==="US"?"달러":"원")),volume=el("td","hm-volume",amount(stock.volume,"주"));
            if(valid(stock.turnover))turnover.title=amountWithUnit(integer.format(stock.turnover), market==="US"?"달러":"원");
            if(valid(stock.volume))volume.title=amountWithUnit(integer.format(stock.volume),"주");
            const cap=el("td","hm-cap",amount(stock.market_cap,market==="US"?"달러":"원"));
            if(valid(stock.market_cap))cap.title=amountWithUnit(integer.format(stock.market_cap),market==="US"?"달러":"원")+uiText(" (추산)", " (est.)");
            tr.append(fav,rank,name,el("td","hm-price",price(stock.price)),el("td",tone(stock.change_pct),signed(stock.change_pct,"%")),turnover,volume,cap);
            return tr;
        }));
    }

    function usSearchStocks() {
        const entries = new Map();
        const ranked = [...rankData.values()].flatMap(result => result.rows);
        for (const stock of [...americanDefaults, ...data.defaults, ...savedByMarket.US, ...ranked, ...quotes.values()]) {
            if (!codeValid(stock.symbol,"US")) continue;
            const known = entries.get(stock.symbol);
            entries.set(stock.symbol,{
                symbol:stock.symbol, name:stock.name && stock.name !== stock.symbol ? stock.name : known?.name || stock.symbol,
                englishName:stock.englishName || known?.englishName
            });
        }
        return [...entries.values()];
    }
    function updateUsSearch() {
        byId("hm-us-options").replaceChildren(...usSearchStocks().map(stock=>{
            const option=el("option");
            option.value=stock.symbol;
            option.label=displayStockName(stock);
            return option;
        }));
    }
    byId("hm-us-search").onsubmit=event=>{
        event.preventDefault();
        const query=byId("hm-us-symbol").value.trim();
        const upper=query.toUpperCase();
        const stocks=usSearchStocks();
        const normalize=s=>s.normalize("NFKC").toLowerCase().replace(/\s+/g,"");
        const term=normalize(query);
        const match=stocks.find(s=>s.symbol===upper) || stocks.find(s=>
            [s.name,s.englishName,listedEnglishNames[s.symbol]].some(name=>name && normalize(name)===term));
        const symbol=match?.symbol || upper;
        if(codeValid(symbol,"US"))window.openUSStock(symbol);
        else announce(uiText("미국 종목코드를 확인하세요.", "Enter a valid US ticker."));
    };
    function visible() { return !home.hidden && !document.hidden; }
    function refresh(force=false) {
        if(!visible()) return;
        const symbols=currentWatch().map(s=>s.symbol).join(",");
        const key=market+"|"+ranking+"|"+symbols;
        if((request?.key===key && !force) || (!force && loadedKey===key && Date.now()<due)) return;
        request?.controller.abort();
        const job={key,controller:new AbortController()};
        request=job;
        const kind=ranking;
        byId("home-refresh").disabled=true;
        renderRank();
        if(!data.indicators.length)renderMarkets();
        const q=new URLSearchParams({market,ranking:kind,symbols});
        fetch(feedUrl("/api/home?"+q),{cache:"no-store",signal:job.controller.signal}).then(async resp=>{
            const d=await resp.json();
            if(!resp.ok)throw Error(typeof d.detail==="string"?d.detail:uiText("시장 자료를 조회할 수 없습니다.", "Market data unavailable."));
            if(request!==job)return;
            data={markets:d.markets||[],indicators:d.indicators||[],defaults:d.defaults?.length?d.defaults:(market==="US"?americanDefaults:defaults),note:d.note||""};
            rankData.set(kind,{rows:d.ranking||[],asOf:d.as_of});
            // Watchlist changes use the previous close even when the ranking uses another period.
            for(const row of d.favorites||[])quotes.set(row.symbol,row);
            failure="";due=Date.now()+60000;
            loadedKey=key;
        }).catch(err=>{
            if(job.controller.signal.aborted || request!==job)return;
            failure=err instanceof TypeError ? uiText("시장 자료 연결이 끊겼습니다. 잠시 후 새로고침해 주세요.", "Connection to market data lost. Refresh to try again.") : err.message || uiText("시장 자료를 가져오지 못했습니다.", "Could not load market data.");
            due=Date.now()+20000;loadedKey=key;
        }).finally(()=>{
            if(request!==job)return;
            request=null;byId("home-refresh").disabled=false;
            renderMarkets();renderRank();renderWatch();announce(failure || data.note);
        });
    }
    function setMarket(next) {
        if (next === market) return;
        market=next;
        byId("home-search").hidden=market==="US";byId("hm-us-search").hidden=market!=="US";
        watch=savedByMarket[market].length?"saved":"defaults";watchPage=0;
        home.querySelectorAll("[data-home-market]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.homeMarket===market)));
        quotes.clear();rankData.clear();failure="";loadedKey="";due=0;
        featureSymbol=null;
        data={markets:data.markets,indicators:[],defaults:market==="US"?americanDefaults:defaults,note:""};
        byId("home-rank-title").textContent=market==="US" ? uiText("미국 종목 순위", "US stock rankings") : uiText("국내 종목 순위", "Korean stock rankings");
        renderMarkets();renderWatch();renderRank();
    }
    function restoreMarket() {
        if (page !== "home") return;
        const requested = new URLSearchParams(location.search).get("market");
        if (requested === "US" || requested === "KR") setMarket(requested);
        else if (market === "US") rememberMarket();
    }
    function rememberMarket() {
        const url = new URL(location.href);
        url.searchParams.set("market", market);
        history.replaceState(history.state, "", url);
    }
    home.addEventListener("click",event=>{
        const target=event.target.closest("button, [data-open]");
        if(!target) return;
        if(target.dataset.favorite) {
            const sym=target.dataset.favorite, scope=target.closest(".hm-watch")?".hm-watch":".hm-table";
            window.ticklabFavorites.toggle(sym,target.dataset.stockName,market,target.dataset.englishName);
            home.querySelector(scope+' [data-favorite="'+sym+'"]')?.focus({preventScroll:true});
        } else if(target.dataset.stock || target.dataset.open) {
            const symbol=target.dataset.stock || target.dataset.open;
            if(market==="US")window.openUSStock(symbol);
            else window.openStock?.(symbol);
        } else if(target.dataset.homeMarket && target.dataset.homeMarket!==market){
            setMarket(target.dataset.homeMarket);
            rememberMarket();
            refresh(true);
        } else if(target.dataset.indicator){
            featureSymbol=target.dataset.indicator;renderMarkets();home.querySelector(".hm-index-name")?.focus({preventScroll:true});
        } else if(target.dataset.ranking){
            ranking=target.dataset.ranking;renderRank();refresh();
        } else if(target.dataset.watch){
            watch=target.dataset.watch;watchPage=0;renderWatch();refresh();
        } else if(target.dataset.step){
            watchPage+=Number(target.dataset.step);renderWatch();refresh();
        } else if(target.id==="home-search") {
            byId("symbol-search")?.click();
        } else if(target.id==="home-refresh") {
            refresh(true);
        }
    });
    window.addEventListener("ticklab:favorites",()=>{
        renderWatch();renderRank();refresh();
    });
    window.addEventListener("ticklab:page",()=>{
        restoreMarket();
        if(visible())refresh();
        else if(request){request.controller.abort();request=null;byId("home-refresh").disabled=false;}
    });
    window.addEventListener("ticklab:render",()=>refresh());
    document.addEventListener("visibilitychange",()=>{if(visible())refresh();});
    restoreMarket();renderWatch();renderMarkets();renderRank();refresh();
})();
