"use strict";

const frame = document.querySelector("#adk");
const panel = document.querySelector("#charts");
const metrics = [
  {key: "reader", name: "Reader", unit: "건", label: "식별 위험을 지적한 구절"},
  {key: "company", name: "CompanyReview", unit: "건", label: "위반으로 판정한 회사 규정"},
  {key: "utility", name: "Utility", unit: "개", label: "원고에서 근거를 찾은 공개 사실"},
];
const initial = new URLSearchParams(location.search);
const adkUrl = new URL("/dev-ui/", location.origin);
adkUrl.searchParams.set("app", "linkedin_post_agent");
for (const key of ["userId", "session"]) {
  if (initial.get(key)) adkUrl.searchParams.set(key, initial.get(key));
}

function currentSession() {
  const query = new URLSearchParams(frame.contentWindow.location.search);
  if (query.get("app") !== "linkedin_post_agent") return "";
  const session = query.get("session");
  if (!session) return "";
  const user = query.get("userId") || "user";
  return "/apps/linkedin_post_agent/users/" + encodeURIComponent(user) + "/sessions/" + encodeURIComponent(session);
}

function readReview(events) {
  const last = events.at(-1);
  if (!last) return null;
  const rounds = new Map();
  let phase = "waiting", recorded = false;
  for (const event of events) {
    if (event.invocationId !== last.invocationId || event.author === "user") continue;
    const update = event.customMetadata?.reviewChart;
    if (update && Number.isInteger(update.version)) {
      const row = rounds.get(update.version) || {};
      Object.assign(row, update);
      rounds.set(update.version, row);
      recorded ||= Boolean(update.recorded);
      if (update.phase) phase = update.phase;
    }
    const message = event.content?.parts?.[0]?.text || "";
    if (event.errorCode || /^\*\*실시간 (검토 중단|실행 오류)/.test(message)) phase = "interrupted";
  }
  return {rounds: [...rounds.values()].sort((a, b) => a.version - b.version), phase, recorded};
}

function reading(row, key) {
  if (key === "company") return row.rules?.length;
  if (key === "utility") return row.facts;
  return row.reader;
}

function showMetric(metric, rows) {
  const latest = rows.at(-1);
  const block = document.querySelector("#metric").content.firstElementChild.cloneNode(true);
  block.className = metric.key;
  block.querySelector("h2").textContent = metric.name;
  const verdictOnly = metric.key === "utility" && latest.utilityMode === "verdict";
  block.querySelector(".description").textContent = verdictOnly ? "당시 요청 내용 보존 판정" : metric.label;
  const values = rows.map(row => reading(row, metric.key));
  const peak = Math.max(1, ...values.filter(Number.isInteger),
    metric.key === "utility" ? latest.factCount : metric.key === "company" ? latest.ruleCount : 0);
  const format = value => !Number.isInteger(value) ? "—" :
    metric.key === "utility" ? value + "/" + latest.factCount : value + metric.unit;
  const summary = rows.length > 1 ? format(values[0]) + " → " + format(values.at(-1)) : format(values[0]);
  block.querySelector(".values").textContent = verdictOnly ? (latest.utilityVerdict || "—") : summary;
  const bars = block.querySelector(".bars");
  for (const [i, row] of rows.entries()) {
    const value = values[i];
    const bar = document.createElement("div");
    bar.className = "bar";
    bar.setAttribute("role", "listitem");
    const verdict = verdictOnly && row.utilityVerdict;
    bar.setAttribute("aria-label", "v" + row.version + " " + (verdict || (Number.isInteger(value) ? format(value) : "수치 없음")));
    const plot = document.createElement("div");
    plot.className = "plot";
    plot.textContent = verdict ? verdict.replace("요청 내용 ", "") : Number.isInteger(value) ? String(value) : "—";
    if (Number.isInteger(value)) {
      const fill = document.createElement("div");
      fill.className = "fill";
      fill.style.height = Math.round(36 * value / peak) + "px";
      plot.append(fill);
    }
    const label = document.createElement("span");
    label.className = "bar-label";
    label.textContent = "v" + row.version;
    bar.append(plot, label);
    bars.append(bar);
  }
  let detail = "";
  if (metric.key === "company" && latest.rules?.length) detail = latest.rules.join(" · ");
  if (metric.key === "utility" && latest.utilityVerdict) {
    detail = "이 기록에는 공개 사실별 보존 개수가 없습니다.";
  }
  block.querySelector(".detail").textContent = detail;
  return block;
}

let previousView;
function render(review, error = "") {
  const signature = JSON.stringify([review, error]);
  if (signature === previousView) return;
  previousView = signature;
  const rows = review?.rounds || [];
  const latest = rows.at(-1);
  const labels = {waiting: "입력 대기", draft: "검토 중", accepted: "검토 통과",
                  limit_reached: "수정 한도 도달", interrupted: "실행 중단"};
  document.querySelector("#status").textContent = error ? "연결 대기" : labels[review?.phase || "waiting"];
  document.querySelector("#context").textContent = latest
    ? (review.recorded ? "저장 기록 재생 · " : "") + (latest.project || "자유 주제") + " · v" + latest.version
    : "왼쪽에 YB 글쓰기 요청을 입력하세요. 저장 기록은 replay company-review로 볼 수 있습니다.";
  panel.replaceChildren();
  if (latest) {
    for (const metric of metrics) {
      if (metric.key === "company" && !latest.ruleCount) continue;
      if (metric.key === "utility" && !latest.factCount) continue;
      panel.append(showMetric(metric, rows));
    }
  }
  document.querySelector("#notice").textContent = error || (latest
    ? "v0는 초안입니다. — 는 해당 버전의 수치가 아직 없음을 뜻합니다."
    : review ? "이 요청에서 표시할 검토 수치가 아직 없습니다." : "");
}

// The stock ADK chat owns the run. A change in its view only wakes the reader;
// every plotted value comes from a persisted ADK event in the selected session.
let dirty = true, session = "", lastRead = 0, running = false;
const observer = new MutationObserver(() => { dirty = true; });
frame.addEventListener("load", () => {
  observer.disconnect();
  if (frame.contentDocument?.body) {
    observer.observe(frame.contentDocument.body, {childList: true, characterData: true, subtree: true});
  }
  dirty = true;
});
frame.src = adkUrl.href;

async function refresh() {
  try {
    const selected = currentSession();
    if (selected !== session) {
      session = selected;
      dirty = true;
      running = false;
      render(null);
      const inner = new URLSearchParams(frame.contentWindow.location.search);
      const link = new URL(location.href);
      for (const key of ["userId", "session"]) {
        if (selected && inner.get(key)) link.searchParams.set(key, inner.get(key));
        else link.searchParams.delete(key);
      }
      history.replaceState(null, "", link);
    }
    if (!selected || document.hidden || !(dirty || (running && Date.now() - lastRead > 2000))) return;
    dirty = false;
    lastRead = Date.now();
    const response = await fetch(selected, {cache: "no-store", signal: AbortSignal.timeout(5000)});
    if (!response.ok) throw new Error("session");
    const saved = await response.json();
    if (selected !== currentSession()) return;
    const review = readReview(saved.events || []);
    running = review?.phase === "draft";
    render(review);
  } catch {
    dirty = true;
    render(null, "세션 연결을 다시 확인하고 있습니다.");
  } finally {
    setTimeout(refresh, 450);
  }
}
render(null);
refresh();
