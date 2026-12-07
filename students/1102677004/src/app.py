"""Streamlit UI: upload a paper, watch the agents work, approve the design, download the deck.

Run: streamlit run app.py
The UI only reads the run-log files, so a live run and a replay share the same rendering code.
UI text is Korean; agent output (slides, script, verifier issues) is shown in English as produced.
"""
import asyncio
import html
import json
import os
import re
import threading
import time
from datetime import datetime
from pathlib import Path

import streamlit as st

from paper_agent import design, runlog
from paper_agent.config import MAX_RETRIES, RUNS_DIR
from run_pipeline import ANSWER_FILE, run, wait_for_file

MINUTES = 10
RUN_FOLDERS = [RUNS_DIR] + ([Path(os.environ["PA_EXTRA_RUNS"])] if os.environ.get("PA_EXTRA_RUNS") else [])
STAGES = ["extract", "organize", "slides", "script"]
STAGE_NAMES = {"extract": "추출 결과", "design": "디자인", "organize": "내용 정리",
               "slides": "슬라이드 구성", "script": "대본"}

AGENTS = {
    "extractor": ("추출 담당", "글자와 그림을 뽑아요", "#94A3B8", "📄"),
    "designer": ("디자이너", "스타일 스킬을 읽어요", "#A78BFA", "🎨"),
    "you": ("나", "승인하고 결정해요", "#FBBF24", "🙋"),
    "organizer": ("정리 담당", "논문 내용을 정리해요", "#60A5FA", "🧠"),
    "slide_planner": ("슬라이드 담당", "장별 구성을 짜요", "#34D399", "🗂️"),
    "script_writer": ("대본 담당", "발표 대본을 써요", "#F472B6", "🎤"),
    "verifier": ("검증 담당", "모든 단계를 확인해요", "#F87171", "🔍"),
}
STAGE_AGENT = {"extract": "extractor", "design": "designer", "organize": "organizer",
               "slides": "slide_planner", "script": "script_writer"}
STYLES = [
    ("academic-classic", "학술", "격식 있고 신뢰감 있게", "evergreen"),
    ("minimal-clean", "미니멀", "여백 많고 깔끔하게", "mono"),
    ("bold-vivid", "비비드", "화려하고 힘 있게", "violet"),
    ("dark-tech", "다크 테크", "어두운 바탕에 네온 포인트", "midnight"),
    ("warm-friendly", "프렌들리", "부드럽고 따뜻하게", "sand"),
]

st.set_page_config(page_title="논문 → 발표자료", page_icon="🪐", layout="wide", initial_sidebar_state="collapsed")

CSS = """
<style>
:root { --ink:#F3F4FF; --muted:#9DA5CC; --line:rgba(255,255,255,.13); --glass:rgba(255,255,255,.055); }

/* 우주 배경: 성운 같은 빛 번짐 + 별 */
.stApp { background:
    radial-gradient(1100px 640px at 10% -10%, rgba(124,58,237,.46), transparent 62%),
    radial-gradient(900px 560px at 95% 2%, rgba(236,72,153,.28), transparent 60%),
    radial-gradient(1000px 720px at 55% 115%, rgba(37,99,235,.38), transparent 62%),
    radial-gradient(700px 420px at 78% 62%, rgba(14,165,233,.12), transparent 65%),
    #05061A; background-attachment:fixed; }
.stApp::before, .stApp::after { content:""; position:fixed; inset:0; pointer-events:none; z-index:0; }
.stApp::before { background-image:
    radial-gradient(circle at 22px 34px, #fff 0 1.1px, transparent 1.7px),
    radial-gradient(circle at 131px 82px, rgba(255,255,255,.85) 0 .9px, transparent 1.5px),
    radial-gradient(circle at 210px 160px, #C7D2FE 0 1.3px, transparent 2px),
    radial-gradient(circle at 67px 201px, rgba(255,255,255,.8) 0 .9px, transparent 1.5px),
    radial-gradient(circle at 250px 44px, #FBCFE8 0 1px, transparent 1.6px),
    radial-gradient(circle at 170px 242px, #fff 0 1.4px, transparent 2.1px),
    radial-gradient(circle at 96px 128px, rgba(255,255,255,.7) 0 .8px, transparent 1.3px);
    background-size:280px 280px; animation:twinkle 4.5s ease-in-out infinite alternate; }
.stApp::after { background-image:
    radial-gradient(circle at 60px 120px, #fff 0 1.2px, transparent 1.9px),
    radial-gradient(circle at 310px 70px, #E9D5FF 0 2px, transparent 4.5px),
    radial-gradient(circle at 420px 300px, rgba(255,255,255,.85) 0 1px, transparent 1.6px),
    radial-gradient(circle at 190px 410px, #BFDBFE 0 1.8px, transparent 4px),
    radial-gradient(circle at 470px 190px, rgba(255,255,255,.8) 0 1px, transparent 1.6px),
    radial-gradient(circle at 120px 300px, #fff 0 1px, transparent 1.6px);
    background-size:520px 520px; animation:twinkle 7s ease-in-out infinite alternate-reverse; }
@keyframes twinkle { from { opacity:.35; } to { opacity:1; } }
[data-testid="stAppViewContainer"], [data-testid="stMain"] { position:relative; z-index:1; background:transparent; }
[data-testid="stHeader"] { background:transparent; }
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="stToolbar"] { display:none; }
.block-container { max-width:1120px; padding-top:2.6rem; padding-bottom:4rem; }

/* 글 */
.pa-title { font-size:2.7rem; font-weight:800; letter-spacing:-.03em; margin:0; line-height:1.15;
            background:linear-gradient(92deg,#C4B5FD 0%,#F0ABFC 42%,#93C5FD 100%);
            -webkit-background-clip:text; background-clip:text; color:transparent; display:inline-block; }
.pa-sub { color:#C3C9EA; margin:.55rem 0 1.6rem; font-size:1.05rem; }
.pa-h { font-weight:700; color:var(--ink); font-size:1.02rem; margin:1.15rem 0 .15rem; }
.pa-hint { color:var(--muted); font-size:.88rem; margin-bottom:.5rem; }
.chip { display:inline-block; font-size:.76rem; font-weight:600; padding:3px 11px; border-radius:999px;
        background:rgba(255,255,255,.1); color:#D8DCF5; margin:0 4px 4px 0; }
.chip.blue { background:rgba(96,165,250,.2); color:#A5C8FF; } .chip.green { background:rgba(52,211,153,.18); color:#7EE7BF; }
.chip.red { background:rgba(248,113,113,.2); color:#FDA4A4; } .chip.amber { background:rgba(251,191,36,.18); color:#FCD34D; }
.chip.rec { background:linear-gradient(90deg,#DB2777,#7C3AED); color:#fff; }

/* 유리 카드, 버튼 */
div[class*="st-key-card"] { background:var(--glass); border:1px solid var(--line) !important; border-radius:18px;
    -webkit-backdrop-filter:blur(14px); backdrop-filter:blur(14px); box-shadow:0 12px 44px rgba(0,0,0,.28); }
div[class*="st-key-cardask"] { border:1px solid rgba(251,191,36,.55) !important;
    box-shadow:0 0 0 4px rgba(251,191,36,.10), 0 12px 44px rgba(0,0,0,.3); }
[data-testid="stBaseButton-primary"] { background:linear-gradient(92deg,#7C3AED,#DB2777); border:0; color:#fff;
    box-shadow:0 8px 26px rgba(124,58,237,.45); transition:filter .2s, transform .2s; }
[data-testid="stBaseButton-primary"]:hover { filter:brightness(1.14); transform:translateY(-1px); color:#fff; }
[data-testid="stBaseButton-primary"]:disabled { background:rgba(255,255,255,.1); box-shadow:none; color:#8E96BD; }
[data-testid="stBaseButton-secondary"] { background:rgba(255,255,255,.07); border:1px solid rgba(255,255,255,.18); color:#E9EBF8; }
[data-testid="stBaseButton-secondary"]:hover { border-color:#C4B5FD; color:#fff; }

.st-key-generate { margin-top:1.1rem; }
.st-key-generate button { min-height:4.4rem; border-radius:18px; box-shadow:0 12px 36px rgba(124,58,237,.55); }
.st-key-generate button p { font-size:1.45rem; font-weight:800; letter-spacing:-.01em; }

/* 스타일 미리보기 */
.thumb { display:flex; height:74px; border-radius:11px; overflow:hidden; border:1px solid rgba(255,255,255,.18); }
.thumb .half { flex:1; padding:12px 10px; }
.thumb span { display:block; height:5px; border-radius:3px; margin-bottom:6px; }
.thumb .a { width:16px; height:4px; } .thumb .w60 { width:60%; } .thumb .w70 { width:70%; opacity:.55; }
.thumb .l { opacity:.55; height:4px; } .thumb .h { width:70%; }
.sname { font-weight:700; color:var(--ink); margin-top:8px; font-size:.97rem; }
.sdesc { color:var(--muted); font-size:.8rem; margin-bottom:6px; min-height:2.2em; line-height:1.3; }

/* 에이전트 캐릭터 줄 */
.strip { display:flex; align-items:flex-start; gap:4px; background:var(--glass); border:1px solid var(--line);
         border-radius:22px; padding:26px 16px 18px; -webkit-backdrop-filter:blur(14px); backdrop-filter:blur(14px);
         box-shadow:0 12px 44px rgba(0,0,0,.28); }
.agent { flex:1; text-align:center; min-width:0; transition:opacity .4s; }
.agent .nm { font-weight:700; font-size:.9rem; color:var(--ink); margin-top:10px; }
.agent .rl { font-size:.73rem; color:var(--muted); line-height:1.3; }
.agent .st { display:inline-block; margin-top:7px; font-size:.71rem; font-weight:600; padding:2px 10px;
             border-radius:999px; background:rgba(255,255,255,.09); color:var(--muted); white-space:nowrap; }
.agent.idle { opacity:.36; }
.agent.working .st, .agent.wait .st { background:rgba(96,165,250,.22); color:#A5C8FF; }
.agent.done .st { background:rgba(52,211,153,.18); color:#7EE7BF; }
.agent.rework .st { background:rgba(251,146,60,.22); color:#FDBA74; }
.agent.halted .st { background:rgba(248,113,113,.22); color:#FDA4A4; }
.arrow { align-self:center; color:rgba(255,255,255,.28); margin-top:-48px; font-size:1rem; }
.vsep { width:1px; align-self:stretch; background:var(--line); margin:0 8px; }
.bot { position:relative; width:58px; height:64px; margin:0 auto; }
.bot .ant { position:absolute; left:50%; top:0; width:3px; height:12px; margin-left:-1.5px; background:var(--c); border-radius:2px; }
.bot .ant::before { content:""; position:absolute; left:50%; top:-5px; width:9px; height:9px; margin-left:-4.5px;
                    border-radius:50%; background:var(--c); filter:brightness(1.25); box-shadow:0 0 10px var(--c); }
.bot .head { position:absolute; left:4px; right:4px; top:11px; bottom:0; background:var(--c); border-radius:17px;
             box-shadow:inset 0 -5px 0 rgba(0,0,0,.14); }
.bot .ear { position:absolute; top:30px; width:6px; height:14px; background:var(--c); border-radius:3px; filter:brightness(.85); }
.bot .ear.l { left:-1px; } .bot .ear.r { right:-1px; }
.bot .face { position:absolute; left:7px; right:7px; top:9px; height:27px; background:#fff; border-radius:11px; }
.bot .eye { position:absolute; top:8px; width:6px; height:7px; background:#1B1F27; border-radius:50%; animation:blink 4.2s infinite; }
.bot .eye.l { left:8px; } .bot .eye.r { right:8px; }
.bot .mouth { position:absolute; left:50%; bottom:5px; width:10px; height:5px; margin-left:-5px;
              border-bottom:2px solid #1B1F27; border-radius:0 0 8px 8px; }
.bot .tag { position:absolute; right:-10px; bottom:-6px; font-size:15px; background:#fff; border-radius:50%;
            width:26px; height:26px; line-height:26px; box-shadow:0 2px 8px rgba(0,0,0,.4); }
.bot.human .ant, .bot.human .ear { display:none; }
.bot.human .head { border-radius:50%; top:8px; }
.bot.human .face { background:#FFF3DD; border-radius:50%; left:6px; right:6px; top:7px; height:38px; }
.bot.human .eye { top:13px; } .bot.human .mouth { bottom:9px; }
.agent.working .bot { animation:bob .9s ease-in-out infinite; }
.agent.working .bot .head { box-shadow:0 0 0 4px rgba(255,255,255,.14), 0 0 26px var(--c), inset 0 -5px 0 rgba(0,0,0,.14); }
.agent.rework .bot .head { box-shadow:0 0 0 4px rgba(251,146,60,.3), inset 0 -5px 0 rgba(0,0,0,.14); }
@keyframes bob { 0%,100% { transform:translateY(0); } 50% { transform:translateY(-6px); } }
@keyframes blink { 0%,93%,100% { transform:scaleY(1); } 96% { transform:scaleY(.1); } }

/* 진행률 */
.prog { margin:18px 2px 8px; }
.prog .bar { height:10px; background:rgba(255,255,255,.1); border-radius:999px; }
.prog .fill { height:100%; border-radius:999px; background:linear-gradient(90deg,#7C3AED,#EC4899 60%,#F59E0B);
              box-shadow:0 0 16px rgba(236,72,153,.65); transition:width .8s ease; }
.prog .fill.ok { background:linear-gradient(90deg,#10B981,#34D399); box-shadow:0 0 16px rgba(52,211,153,.6); }
.prog .fill.bad { background:#F04438; box-shadow:0 0 16px rgba(240,68,56,.6); }
.prog .row { display:flex; justify-content:space-between; margin-top:9px; font-size:.98rem; color:var(--ink); }
.prog .pct { font-weight:800; font-variant-numeric:tabular-nums; }

/* 결과 카드 머리 */
.fh { display:flex; align-items:center; gap:10px; flex-wrap:wrap; }
.fh .dot { width:30px; height:30px; border-radius:10px; background:var(--c); display:flex; align-items:center;
           justify-content:center; font-size:15px; flex:none; }
.fh .who { font-weight:700; color:var(--ink); } .fh .what { color:#D5DAF5; }
.fh .time { margin-left:auto; color:var(--muted); font-size:.78rem; font-variant-numeric:tabular-nums; }
.ft { color:#C9CEE8; font-size:.9rem; margin:.3rem 0 0 40px; }
.issue { margin:.35rem 0 0 40px; padding:8px 12px; background:rgba(248,113,113,.12); border-left:3px solid #F87171;
         border-radius:6px; font-size:.88rem; color:#FFE1E1; }
.issue i { color:#F5B5B5; }
</style>
"""
st.html(CSS)


def start_pipeline(pdf_bytes, pdf_path, name: str, minutes: int, style_preset: str, style_text: str) -> str:
    """Create the run folder and run the workflow in a background thread."""
    run_dir = RUNS_DIR / f"{datetime.now():%Y%m%d-%H%M%S}_{Path(name).stem}"
    run_dir.mkdir(parents=True, exist_ok=True)
    if pdf_bytes is not None:
        pdf_path = run_dir / (Path(name).name or "input.pdf")
        pdf_path.write_bytes(pdf_bytes)

    def work():
        try:
            asyncio.run(run(str(pdf_path), minutes, run_dir=str(run_dir), style_preset=style_preset,
                            style_text=style_text, answer=wait_for_file(str(run_dir))))
        except Exception:
            pass

    threading.Thread(target=work, daemon=True).start()
    st.session_state.live_run = str(run_dir)
    return str(run_dir)


def open_run(run_dir: str, replay: bool = False) -> None:
    st.session_state.run_dir = run_dir
    st.session_state.replay = {"run_dir": run_dir, "pos": 1} if replay else None


STEPS = {
    ("work", "extract"): (5, "추출 담당이 PDF에서 글자와 그림을 뽑고 있어요…"),
    ("output", "extract"): (10, "추출 결과를 확인하고 있어요…"),
    ("review", "extract"): (13, "검증 담당이 잘린 그림을 하나씩 보고 있어요…"),
    ("work", "design"): (22, "디자이너가 스타일을 고르고 있어요…"),
    ("output", "design"): (28, "디자이너가 시안을 만들었어요"),
    ("work", "organize"): (38, "정리 담당이 논문 내용을 정리하고 있어요…"),
    ("output", "organize"): (46, "내용 정리를 확인하고 있어요…"),
    ("review", "organize"): (48, "검증 담당이 정리 내용을 논문과 비교하고 있어요…"),
    ("work", "slides"): (56, "슬라이드 담당이 슬라이드를 구성하고 있어요…"),
    ("output", "slides"): (64, "슬라이드 구성을 확인하고 있어요…"),
    ("review", "slides"): (66, "검증 담당이 슬라이드를 논문과 비교하고 있어요…"),
    ("work", "script"): (74, "대본 담당이 대본을 쓰고 있어요…"),
    ("output", "script"): (84, "대본을 확인하고 있어요…"),
    ("review", "script"): (86, "검증 담당이 대본을 슬라이드, 논문과 비교하고 있어요…"),
}
PASSED_AT = {"extract": 18, "organize": 52, "slides": 70, "script": 93}


def read_status(timeline: list[dict]) -> dict:
    """Build progress, agent states and per-stage verdicts from the run log."""
    agents = {name: "idle" for name in AGENTS}
    labels = {}
    stages = {s: {"verdicts": []} for s in STAGES}
    overall, info, percent, message, pending = "running", {}, 0, "시작하는 중…", None
    for r in timeline:
        kind, stage = r["kind"], r.get("stage", "")
        worker = STAGE_AGENT.get(stage)
        if (kind, stage) in STEPS:
            percent, message = max(percent, STEPS[(kind, stage)][0]), STEPS[(kind, stage)][1]
        if kind == "start":
            info = r
        elif kind in ("work", "tool") and worker:
            agents[worker] = "working"
            labels.pop(worker, None)
            if kind == "tool" and r.get("name") == "load_skill":
                message = f"디자이너가 ‘{r['args'].get('skill_name', '')}’ 스킬을 읽고 있어요…"
            if kind == "work" and (r.get("retry_issues") or r.get("feedback")):
                message = message.replace("…", " (받은 의견을 반영해 다시 하는 중)…")
        elif kind == "output" and worker:
            agents[worker] = "submitted"
            labels[worker] = "승인 대기" if stage == "design" else "확인받는 중"
        elif kind == "review":
            agents["verifier"], labels["verifier"] = "working", f"{STAGE_NAMES[stage]} 확인 중"
        elif kind == "verdict":
            stages[stage]["verdicts"].append(r)
            if r["checked_by"] == "verifier":
                agents["verifier"], labels["verifier"] = "done", "통과시킴" if r["passed"] else "문제 발견"
            agents[worker] = {"next": "done", "retry": "rework", "halt": "halted"}[r["decision"]]
            labels.pop(worker, None)
            if r["decision"] == "next":
                percent, message = max(percent, PASSED_AT[stage]), f"{STAGE_NAMES[stage]} 검증 통과"
            elif r["decision"] == "retry":
                message = f"{STAGE_NAMES[stage]}에서 문제 {len(r['issues'])}개 발견 → 다시 작업해요"
        elif kind == "ask":
            agents["you"], labels["you"], pending = "working", "내 차례", r
            if stage == "design":
                percent, message = max(percent, 30), "디자인 승인을 기다리고 있어요"
            else:
                agents[worker], labels[worker] = "submitted", "결정 대기"
                message = f"{STAGE_NAMES[stage]}: 재작업 {MAX_RETRIES}번 뒤에도 통과하지 못했어요. 결정을 기다리고 있어요"
        elif kind == "answer":
            pending = None
            agents["you"] = "done"
            if stage == "design":
                labels["you"] = "승인함" if r["approve"] else "수정 요청함"
                agents["designer"] = "done" if r["approve"] else "rework"
                labels.pop("designer", None)
                if r["approve"]:
                    percent, message = max(percent, 34), "디자인 승인됨"
                else:
                    message = "디자인 수정 요청 → 디자이너가 다시 만들어요"
            else:
                labels["you"] = "계속 진행 선택" if r["approve"] else "중단 선택"
                agents[worker] = "done" if r["approve"] else "halted"
                labels[worker] = "사람이 통과시킴" if r["approve"] else "중단"
                if r["approve"]:
                    percent, message = max(percent, PASSED_AT[stage]), f"{STAGE_NAMES[stage]}: 문제가 남은 채로 계속 진행해요"
        elif kind in ("done", "halt", "error"):
            overall, info = kind, {**info, **r}
            if kind == "done":
                percent, message = 100, "완료! 슬라이드와 대본이 준비됐어요"
            elif kind == "halt":
                message = f"중단됨: {STAGE_NAMES.get(stage, stage)}이(가) 검증을 통과하지 못했어요"
            else:
                message = "오류로 멈췄어요"
    return {"timeline": timeline, "agents": agents, "labels": labels, "stages": stages, "overall": overall,
            "info": info, "percent": percent, "message": message, "pending": pending}


def stage_file(run_dir: str, stage: str, attempt: int, name: str = "output"):
    path = Path(run_dir) / runlog.STAGE_DIRS[stage] / f"attempt{attempt}_{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def final_file(run_dir: str, key: str):
    path = Path(run_dir) / "final" / f"{key}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def saved_runs() -> dict[str, str]:
    runs = {p.name: str(p) for folder in RUN_FOLDERS for p in folder.glob("*") if (p / "timeline.jsonl").exists()}
    return dict(sorted(runs.items(), reverse=True))


def run_label(name: str) -> str:
    m = re.match(r"\d{4}(\d{2})(\d{2})-(\d{2})(\d{2})\d{2}_(.+)", name)
    return f"{int(m[1])}월 {int(m[2])}일 {m[3]}:{m[4]} · {m[5]}" if m else name


def ko_summary(text: str) -> str:
    """Translate the one-line English log summary into Korean."""
    for pattern, form in ((r"(\d+) pages, (\d+) figures/tables", "{}쪽, 그림·표 {}개"),
                          (r"(\d+) sections, (\d+) key points", "섹션 {}개, 핵심 문장 {}개"),
                          (r"(\d+) slides, (\d+) with a figure", "슬라이드 {}장 (그림 포함 {}장)"),
                          (r"(\d+) scripts, (\d+) words", "대본 {}개, {}단어")):
        m = re.fullmatch(pattern, text or "")
        if m:
            return form.format(*m.groups())
    return text or ""


def esc(text) -> str:
    return html.escape(str(text))


def bot(agent: str) -> str:
    color, tag = AGENTS[agent][2], AGENTS[agent][3]
    human = " human" if agent == "you" else ""
    return (f'<div class="bot{human}" style="--c:{color}"><div class="ant"></div><div class="ear l"></div>'
            f'<div class="ear r"></div><div class="head"><div class="face"><div class="eye l"></div>'
            f'<div class="eye r"></div><div class="mouth"></div></div></div><div class="tag">{tag}</div></div>')


def agent_strip(status: dict) -> None:
    default = {"idle": "대기", "working": "작업 중…", "submitted": "확인받는 중", "done": "완료 ✓",
               "rework": "다시 작업", "halted": "중단"}
    cells = []
    for name in AGENTS:
        state = status["agents"][name]
        label = status["labels"].get(name)
        css = {"submitted": "wait"}.get(state, state)
        if name == "verifier" and state == "done":
            css = "idle" if status["overall"] == "running" else "done"
        cell = (f'<div class="agent {css}">{bot(name)}<div class="nm">{AGENTS[name][0]}</div>'
                f'<div class="rl">{AGENTS[name][1]}</div><div class="st">{esc(label or default[state])}</div></div>')
        if name == "verifier":
            cells.append('<div class="vsep"></div>')
        elif cells:
            cells.append('<div class="arrow">→</div>')
        cells.append(cell)
    st.html(f'<div class="strip">{"".join(cells)}</div>')


def progress_bar(status: dict) -> None:
    tone = {"done": " ok", "halt": " bad", "error": " bad"}.get(status["overall"], "")
    st.html(f'<div class="prog"><div class="bar"><div class="fill{tone}" style="width:{status["percent"]}%"></div></div>'
            f'<div class="row"><span>{esc(status["message"])}</span><span class="pct">{status["percent"]}%</span></div></div>')


def card_head(agent: str, what: str, when: str, who: str = "") -> None:
    color, tag = AGENTS[agent][2], AGENTS[agent][3]
    st.html(f'<div class="fh"><div class="dot" style="--c:{color}40">{tag}</div><span class="who">{who or AGENTS[agent][0]}</span>'
            f'<span class="what">{what}</span><span class="time">{when}</span></div>')


def design_chips(spec: dict) -> str:
    items = [spec["style_name"], f"색: {spec['palette']}", f"글꼴: {spec['font_pairing']}",
             f"표지: {spec['cover_layout']}", f"본문: {spec['content_layout']}", f"글 양: {spec['density']}"]
    if spec.get("accent_color"):
        items.append(f"강조색 {spec['accent_color']}")
    return "".join(f'<span class="chip{" blue" if i == 0 else ""}">{esc(x)}</span>' for i, x in enumerate(items))


def images_row(paths: list[str], columns: int = 3) -> None:
    paths = [p for p in paths if Path(p).exists()]
    for column, path in zip(st.columns(columns), paths[:columns]):
        column.image(path, width="stretch")


def issue_boxes(issues: list[dict]) -> None:
    for issue in issues:
        fix = f'<br><i>↳ {esc(issue["suggestion"])}</i>' if issue.get("suggestion") else ""
        st.html(f'<div class="issue"><b>{esc(issue.get("target", ""))}</b> — {esc(issue.get("problem", ""))}{fix}</div>')


def feed_card(run_dir: str, r: dict, detail: bool, key: str) -> bool:
    """Render one run-log entry as a card; return False if there is nothing to show."""
    kind, stage, attempt, when = r["kind"], r.get("stage", ""), r.get("attempt", 1), r["time"]
    if kind == "tool" and r.get("name") != "load_skill":
        return False
    if kind not in ("output", "verdict", "tool", "answer", "done", "halt", "error") or (kind == "output" and not stage):
        return False
    with st.container(border=True, key=f"card_{key}"):
        if kind == "tool":
            card_head("designer", f"<b>{esc(r['args'].get('skill_name', ''))}</b> 스킬(SKILL.md)을 읽었어요", when)
        elif kind == "output" and stage == "extract":
            card_head("extractor", f"추출을 마쳤어요: {esc(ko_summary(r['summary']))}", when)
            data = stage_file(run_dir, stage, attempt) if detail else None
            if data:
                images_row([f["image_path"] for f in data["figures"]], 4)
        elif kind == "output" and stage == "design":
            spec = r["design"]
            card_head("designer", "디자인 시안을 냈어요" if attempt == 1 else "디자인 시안을 고쳤어요", when)
            st.html(f'<div class="ft">{design_chips(spec)}<br>{esc(spec.get("rationale", ""))}</div>')
            if detail:
                images_row(r.get("images", []))
        elif kind == "output" and stage == "organize":
            card_head("organizer", f"논문을 정리했어요: {esc(ko_summary(r['summary']))}", when)
            data = stage_file(run_dir, stage, attempt) if detail else None
            if data:
                titles = " · ".join(s["title"] for s in data["sections"])
                st.html(f'<div class="ft"><b>{esc(data["one_line"])}</b><br>{esc(titles)}</div>')
        elif kind == "output" and stage == "slides":
            card_head("slide_planner", f"슬라이드를 구성했어요: {esc(ko_summary(r['summary']))}", when)
            data = stage_file(run_dir, stage, attempt) if detail else None
            if data:
                titles = " → ".join(f"{s['number']}. {s['title']}" for s in data["slides"][1:])
                st.html(f'<div class="ft">{esc(titles)}</div>')
        elif kind == "output" and stage == "script":
            words = re.search(r"(\d+) words", r["summary"])
            minutes = f" (약 {int(words[1]) / 130:.1f}분)" if words else ""
            card_head("script_writer", f"대본을 썼어요: {esc(ko_summary(r['summary']))}{minutes}", when)
        elif kind == "verdict":
            who = "규칙 검사 (코드)" if r["checked_by"] == "rule" else "검증 담당"
            thing = STAGE_NAMES[stage]
            if r["passed"]:
                card_head("verifier", f'{thing}을(를) 확인했어요 <span class="chip green">통과</span>', when, who)
            else:
                action = {"retry": "다시 작업시킴", "halt": "사람에게 물어봄", "next": "페이지 전체로 대체"}[r["decision"]]
                card_head("verifier", f'{thing}을(를) 확인했어요 <span class="chip red">문제 {len(r["issues"])}개</span>'
                                      f'<span class="chip amber">{action}</span>', when, who)
                issue_boxes(r["issues"])
        elif kind == "answer" and stage == "design":
            if r["approve"]:
                card_head("you", '디자인을 승인했어요 <span class="chip green">승인</span>', when, "사람")
            else:
                card_head("you", f'수정을 요청했어요: “{esc(r.get("comment", ""))}”', when, "사람")
        elif kind == "answer":
            if r["approve"]:
                card_head("you", f'{STAGE_NAMES[stage]}에 문제가 남았지만 계속 진행하기로 했어요 '
                                 f'<span class="chip amber">계속</span>', when, "사람")
            else:
                card_head("you", '여기서 중단하기로 했어요 <span class="chip red">중단</span>', when, "사람")
        elif kind == "done":
            card_head("extractor", "검증된 결과로 <b>slides.pptx</b> 와 <b>script.md</b> 를 만들었어요", when, "빌더 (코드)")
        elif kind == "halt":
            card_head("verifier", f'<span class="chip red">중단</span> {esc(STAGE_NAMES.get(stage, stage))}이(가) '
                                  f'검증을 통과하지 못해 멈췄어요', when, "파이프라인")
        else:
            card_head("verifier", f'<span class="chip red">오류</span> {esc(r.get("message", ""))[:300]}', when, "파이프라인")
    return True


def send_answer(run_dir: str, status: dict, approve: bool, comment: str = "") -> None:
    """Write the human's answer to a file; the paused run picks it up."""
    (Path(run_dir) / ANSWER_FILE).write_text(
        json.dumps({"approve": approve, "comment": comment}, ensure_ascii=False), encoding="utf-8")
    st.session_state.answered = len(status["timeline"])
    st.rerun()


def approval_card(run_dir: str, status: dict) -> None:
    """Human-in-the-loop 1: approve the design sample or request changes."""
    ask = status["pending"]
    proposal = next(r for r in reversed(status["timeline"]) if r["kind"] == "output" and r.get("stage") == "design")
    spec = proposal["design"]
    with st.container(border=True, key="cardask_design"):
        card_head("you", "— 답할 때까지 실행이 멈춰 있어요", ask["time"], "내 차례: 디자인 승인")
        images_row(proposal.get("images", []))
        st.html(f'<div style="margin-top:.4rem">{design_chips(spec)}</div>'
                f'<div class="pa-hint">{esc(spec.get("rationale", ""))}</div>')
        if st.session_state.get("answered") == len(status["timeline"]):
            st.info("답을 보냈어요. 이어서 진행합니다…")
            return
        comment = st.text_input("바꿀 점", key=f"comment_{ask['attempt']}", label_visibility="collapsed",
                                placeholder="바꾸고 싶으면 원하는 점을 적고 Enter (예: 더 밝게, 글은 적게). 괜찮으면 바로 승인")
        left, right, _ = st.columns([1.2, 1.4, 4])
        if left.button("✅  승인", type="primary", width="stretch", key=f"ok_{ask['attempt']}"):
            send_answer(run_dir, status, True)
        if right.button("✏️  수정 요청", width="stretch", key=f"no_{ask['attempt']}", disabled=not comment.strip()):
            send_answer(run_dir, status, False, comment.strip())


def continue_card(run_dir: str, status: dict) -> None:
    """Human-in-the-loop 2: verification kept failing; continue or stop?"""
    ask = status["pending"]
    with st.container(border=True, key="cardask_continue"):
        card_head("you", f"— {STAGE_NAMES[ask['stage']]}이(가) 재작업 {MAX_RETRIES}번 뒤에도 검증을 통과하지 못했어요",
                  ask["time"], "내 차례: 계속할지 결정")
        issue_boxes(ask.get("issues", []))
        st.html('<div class="pa-hint" style="margin:.6rem 0 .2rem 40px">계속하면 위 문제가 남은 결과로 다음 단계를 진행해요.</div>')
        if st.session_state.get("answered") == len(status["timeline"]):
            st.info("답을 보냈어요. 이어서 진행합니다…")
            return
        left, right, _ = st.columns([1.7, 1.4, 4])
        if left.button("⚠️  그대로 계속 진행", type="primary", width="stretch", key=f"go_{ask['stage']}"):
            send_answer(run_dir, status, True)
        if right.button("🛑  여기서 중단", width="stretch", key=f"stop_{ask['stage']}"):
            send_answer(run_dir, status, False)


def result_block(run_dir: str) -> None:
    final = Path(run_dir) / "final"
    left, right, _ = st.columns([1.4, 1.5, 4])
    if (final / "slides.pptx").exists():
        left.download_button("⬇️  슬라이드 (PPTX)", (final / "slides.pptx").read_bytes(), "slides.pptx",
                             type="primary", width="stretch")
    if (final / "script.md").exists():
        right.download_button("⬇️  대본 (Markdown)", (final / "script.md").read_bytes(), "script.md", width="stretch")
    previews = sorted((final / "preview").glob("slide-*.png"), key=lambda p: int(p.stem.split("-")[1]))
    script = final_file(run_dir, "script") or {"scripts": []}
    notes = {s["slide_number"]: s["script"] for s in script["scripts"]}
    for row in range(0, len(previews), 2):
        for offset, (column, image) in enumerate(zip(st.columns(2), previews[row:row + 2])):
            with column:
                st.image(str(image), width="stretch")
                with st.expander(f"{row + offset + 1}번 슬라이드 대본"):
                    st.write(notes.get(row + offset + 1, ""))


def stage_details(run_dir: str, status: dict) -> None:
    """Final output and verification history of each stage."""
    names = {"extract": "1 · 추출", "organize": "2 · 내용 정리", "slides": "3 · 슬라이드 구성", "script": "4 · 대본"}
    keys = {"extract": "extraction", "organize": "summary", "slides": "slides", "script": "script"}
    decisions = {"next": "다음 단계로", "retry": "다시 작업", "halt": "사람에게 물어봄"}
    for tab, stage in zip(st.tabs([names[s] for s in STAGES]), STAGES):
        with tab:
            for v in status["stages"][stage]["verdicts"]:
                checker = "규칙 검사 (코드)" if v["checked_by"] == "rule" else "검증 에이전트"
                st.markdown(f"{'✅' if v['passed'] else '❌'} **{v['attempt']}번째 시도** · {checker} · "
                            f"문제 {len(v['issues'])}개 → {decisions[v['decision']]}")
                for issue in v["issues"]:
                    st.markdown(f"  - **{issue.get('target', '')}** — {issue.get('problem', '')}")
            attempts = sorted((Path(run_dir) / runlog.STAGE_DIRS[stage]).glob("attempt*_output.json"))
            data = final_file(run_dir, keys[stage]) or (json.loads(attempts[-1].read_text(encoding="utf-8")) if attempts else None)
            if not data:
                st.caption("아직 결과가 없어요.")
            elif stage == "extract":
                st.caption(f"{data['page_count']}쪽 · 그림·표 {len(data['figures'])}개")
                for row in range(0, len(data["figures"]), 2):
                    for column, fig in zip(st.columns(2), data["figures"][row:row + 2]):
                        if Path(fig["image_path"]).exists():
                            column.image(fig["image_path"], width="stretch")
                        column.caption(f"**{fig['id']}** · {fig['page']}쪽 · {fig['source']}")
            elif stage == "organize":
                st.info(data["one_line"])
                for section in data["sections"]:
                    st.markdown(f"**{section['title']}**\n" + "\n".join(
                        f"- {p['text']} :gray[(p. {', '.join(map(str, p['pages']))})]" for p in section["points"]))
            elif stage == "slides":
                for s in data["slides"]:
                    figure = f" · 🖼 {s['figure_id']}" if s.get("figure_id") else ""
                    layout = f" · 배치: {s['layout']}" if s.get("layout") else ""
                    labels = s.get("labels") or []
                    lines = [f"- **{labels[i]}** — {b}" if i < len(labels) else f"- {b}" for i, b in enumerate(s["bullets"])]
                    st.markdown(f"**{s['number']}. {s['title']}**{layout}{figure}\n" + "\n".join(lines))
            else:
                total = sum(len(s["script"].split()) for s in data["scripts"])
                st.caption(f"{total}단어 · 분당 130단어 기준 약 {total / 130:.1f}분")
                for s in data["scripts"]:
                    st.markdown(f"**{s['slide_number']}번 슬라이드**  \n{s['script']}")


def home() -> None:
    st.html('<p class="pa-title">논문 → 발표자료</p>'
            '<p class="pa-sub">논문 PDF를 넣으면 에이전트들이 내용을 뽑고, 디자인을 정하고, 슬라이드와 대본을 써요. '
            '단계마다 검증 담당이 확인해요.</p>')
    with st.container(border=True, key="card_home"):
        st.html('<div class="pa-h" style="margin-top:.2rem">1 · 논문</div>'
                '<div class="pa-hint">PDF 파일을 끌어다 놓거나 버튼을 눌러 고르세요.</div>')
        uploaded = st.file_uploader("논문 PDF", type="pdf", label_visibility="collapsed")

        st.html('<div class="pa-h">2 · 스타일</div><div class="pa-hint">하나를 고르거나, 원하는 스타일을 직접 적어 주세요. '
                '둘 다 비워 두면 디자이너 에이전트가 알아서 골라요.</div>')
        chosen = st.session_state.get("style_preset", "")
        for column, (skill, label, desc, palette) in zip(st.columns(len(STYLES)), STYLES):
            p = design.PALETTES[palette]
            with column:
                st.html(f'<div class="thumb"><div class="half" style="background:#{p["cover"]}">'
                        f'<span class="a" style="background:#{p["accent"]}"></span>'
                        f'<span style="background:#{p["cover_title"]}"></span>'
                        f'<span class="w60" style="background:#{p["cover_title"]}"></span></div>'
                        f'<div class="half" style="background:#{p["bg"]}"><span class="h" style="background:#{p["title"]}"></span>'
                        f'<span class="a" style="background:#{p["accent"]}"></span>'
                        f'<span class="l" style="background:#{p["text"]}"></span>'
                        f'<span class="l w70" style="background:#{p["text"]}"></span></div></div>'
                        f'<div class="sname">{label}</div><div class="sdesc">{desc}</div>')
                if st.button("✓ 선택됨" if chosen == skill else "선택", key=f"style_{skill}", width="stretch",
                             type="primary" if chosen == skill else "secondary"):
                    st.session_state.style_preset = "" if chosen == skill else skill
                    st.rerun()
        style_text = st.text_input("직접 적기", label_visibility="collapsed",
                                   placeholder="직접 적기 — 예: “깔끔하고 전문적으로, 초록색 포인트, 글은 적게”")

        if st.button("🚀  발표자료 만들기", type="primary", disabled=uploaded is None, width="stretch", key="generate"):
            open_run(start_pipeline(uploaded.getvalue(), None, uploaded.name, MINUTES, chosen, style_text.strip()))
            st.rerun()

    runs = saved_runs()
    if runs:
        st.html('<div class="pa-h" style="margin-top:1.8rem">지난 실행</div>'
                '<div class="pa-hint">끝난 실행을 열어 보거나, 모델을 부르지 않고 처음부터 다시 재생할 수 있어요.</div>')
        pick, a, b = st.columns([4, 1, 1.2], vertical_alignment="bottom")
        name = pick.selectbox("지난 실행", list(runs), format_func=run_label, label_visibility="collapsed")
        if a.button("열기", width="stretch"):
            open_run(runs[name])
            st.rerun()
        if b.button("▶  다시 보기", width="stretch"):
            open_run(runs[name], replay=True)
            st.rerun()


def load_view(run_dir: str, advance: bool):
    """Return the log and status to show; a replay reveals one more entry per tick."""
    timeline = runlog.read_timeline(run_dir)
    replay = st.session_state.get("replay")
    if replay:
        if advance and replay["pos"] < len(timeline) and time.time() >= replay.get("next", 0):
            replay["pos"] += 1
            shown = timeline[min(replay["pos"], len(timeline)) - 1]
            replay["next"] = time.time() + (2.8 if shown["kind"] in ("ask", "verdict", "answer") else 0.9)
        replaying = replay["pos"] < len(timeline)
        timeline = timeline[:replay["pos"]]
    else:
        replaying = False
    status = read_status(timeline)
    live = status["overall"] == "running" and st.session_state.get("live_run") == run_dir and not replay
    waiting = bool(status["pending"]) and st.session_state.get("answered") != len(timeline)
    tick = replaying or (live and not waiting)
    return timeline, status, live, replay, replaying, tick


def run_view(run_dir: str) -> None:
    timeline, status, live, replay, replaying, tick = load_view(run_dir, advance=True)
    if tick != st.session_state.get("ticking"):
        st.rerun()

    back, title, extra = st.columns([1.3, 5, 1.6], vertical_alignment="center")
    if back.button("←  처음으로", width="stretch"):
        st.session_state.run_dir = st.session_state.replay = None
        st.rerun()
    info = status["info"]
    chips = [f'<span class="chip">{esc(Path(info.get("pdf_path", "paper")).name)}</span>',
             f'<span class="chip">{info.get("minutes", "?")}분 발표</span>']
    if info.get("style_preset"):
        chips.append(f'<span class="chip">스타일: {esc(info["style_preset"])}</span>')
    if info.get("style_text"):
        chips.append(f'<span class="chip">“{esc(info["style_text"])}”</span>')
    if replay:
        chips.insert(0, '<span class="chip rec">⏺ 녹화된 실행 · 다시 보기</span>')
    title.html("".join(chips))
    if replaying and extra.button("끝으로 건너뛰기", width="stretch"):
        replay["pos"] = 10 ** 6
        st.rerun()

    agent_strip(status)
    progress_bar(status)
    if status["overall"] == "running" and not live and not replay:
        st.warning("이 실행은 끝나지 못하고 중간에 멈췄어요.")

    if status["overall"] == "running":
        if status["pending"]:
            if live:
                (approval_card if status["pending"]["stage"] == "design" else continue_card)(run_dir, status)
            else:
                st.html('<div class="pa-hint">⏸ 여기서 실행이 멈추고 사람의 답을 기다렸어요.</div>')
        shown = 0
        for i, r in reversed(list(enumerate(timeline))):
            shown += feed_card(run_dir, r, detail=shown < 4, key=f"live{i}")
    else:
        tabs = st.tabs(["발표자료", "만들어진 과정", "단계별 결과", "기록"])
        with tabs[0]:
            if status["overall"] == "done":
                result_block(run_dir)
            elif status["overall"] == "halt":
                st.error(f"{STAGE_NAMES.get(info.get('stage'), info.get('stage'))} 단계에서 중단했어요. "
                         "아래 문제를 사람이 검토해야 해요.")
                for issue in info.get("issues", []):
                    st.markdown(f"- **{issue.get('target', '')}** — {issue.get('problem', '')}")
            else:
                st.error(info.get("message", "실행에 실패했어요."))
        with tabs[1]:
            for i, r in enumerate(timeline):
                feed_card(run_dir, r, detail=True, key=f"story{i}")
        with tabs[2]:
            stage_details(run_dir, status)
        with tabs[3]:
            st.dataframe([{"시간": r["time"], "종류": r["kind"], "단계": r.get("stage", ""), "시도": r.get("attempt", ""),
                           "내용": r.get("summary") or r.get("decision") or r.get("comment") or r.get("message")
                                  or r.get("name") or ""} for r in timeline], hide_index=True)


if st.session_state.get("run_dir"):
    st.session_state.ticking = load_view(st.session_state.run_dir, advance=False)[-1]
    st.fragment(run_every=1.0 if st.session_state.ticking else None)(run_view)(st.session_state.run_dir)
else:
    home()
