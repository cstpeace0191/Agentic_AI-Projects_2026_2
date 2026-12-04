"""WorkMem: relationship-aware memory for a work assistant (Streamlit app).

Run:  streamlit run app.py
"""
from __future__ import annotations

import inspect
import os
from datetime import datetime

import pandas as pd
import streamlit as st

import charts
import ui
from bench import BASELINE, LEARNED, TEST_CASES, TRAINING_FEEDBACK, run_benchmark
from engine import downstream_compare, learn_policy, run_write
from llm import fetch_available_models
from store import (
    SCOPE_LABELS,
    VALID_CONTEXTS,
    load_state,
    record_feedback,
    reset_state,
    save_benchmark,
)

st.set_page_config(page_title="WorkMem", layout="wide", initial_sidebar_state="expanded")

# Streamlit >= 1.50 sizes elements with width="stretch"; older releases (e.g. 1.40 on Python 3.8)
# only know use_container_width=True. FULL picks whichever this install understands.
_ST_VERSION = tuple(int(x) for x in st.__version__.split(".")[:2])
FULL = {"width": "stretch"} if _ST_VERSION >= (1, 50) else {"use_container_width": True}
st.markdown(ui.CARD_CONTAINER_CSS if _ST_VERSION >= (1, 50) else ui.LEGACY_THEME_CSS, unsafe_allow_html=True)
# st.metric(border=True) exists only in newer releases; older ones get the same card look from CSS.
CARD = {"border": True} if "border" in inspect.signature(st.metric).parameters else {}
if not CARD:
    st.markdown(ui.METRIC_CARD_CSS, unsafe_allow_html=True)
st.markdown(ui.CSS, unsafe_allow_html=True)

SCOPES = {
    "manager": {
        "goal": "keep decisions and deadlines; drop coffee and lunch small talk.",
        "samples": [
            "Alice said Q3 budget is approved at 50k. She likes the new Ethiopian coffee blend.",
            "Board presentation is due Friday at 4 PM. Let's grab lunch at noon.",
            "We signed off on hiring two backend engineers. Traffic on the highway was awful today.",
        ],
        "task_name": "Pre-meeting brief",
        "task": "I'm walking into my weekly sync with my manager. Give me a crisp 3-bullet briefing of decisions and deadlines I need to track.",
    },
    "report": {
        "goal": "keep blockers and wellbeing signals; drop personal trivia.",
        "samples": [
            "I'm blocked on the staging API key from DevOps. Also I took my dog to the vet yesterday.",
            "Honestly feeling pretty burned out after on-call. I bought a new mechanical keyboard.",
            "Still waiting on the database migration, and feeling stressed about the release. Going hiking this weekend.",
        ],
        "task_name": "1:1 preparation",
        "task": "Help me prepare an empathetic opening message for my 1:1 with my direct report based on what they've been dealing with lately.",
    },
    "client": {
        "goal": "keep technical constraints and action items; drop call small talk.",
        "samples": [
            "Our legacy ERP only accepts XML payloads over SFTP, no REST webhooks. Hope you're having a great week!",
            "Please share the updated API rate-limit benchmarks before our architecture review. Sorry I was two minutes late.",
            "All customer PII must be encrypted with customer-managed KMS keys. Weather in Chicago is freezing right now.",
        ],
        "task_name": "Engineering handoff note",
        "task": "Write a concise technical handoff note for our backend team summarizing all client constraints and deliverables.",
    },
}


@st.cache_data(ttl=300, show_spinner=False)
def cached_models(key: str) -> list[str]:
    return fetch_available_models(key)


def need_key(api_key: str) -> bool:
    if not api_key:
        st.error("Add your NVIDIA API key in the sidebar to run this step.")
        return True
    return False


def fmt_time(ts: str) -> str:
    try:
        return datetime.fromisoformat(ts).strftime("%d %b, %H:%M")
    except (TypeError, ValueError):
        return ts or ""


state = load_state()

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.markdown(ui.LOGO_SVG, unsafe_allow_html=True)
    st.divider()

    st.markdown("<div class='side-h'>Model</div>", unsafe_allow_html=True)
    api_key = st.text_input(
        "NVIDIA API key", value=os.getenv("NVIDIA_API_KEY", ""), type="password", placeholder="nvapi-..."
    )
    models = cached_models(api_key)
    env_model = os.getenv("NVIDIA_MODEL", "")
    model = st.selectbox(
        "Chat model (NVIDIA NIM)", models, index=models.index(env_model) if env_model in models else 0
    )
    if st.button("Refresh model list", **FULL):
        cached_models.clear()
        st.rerun()
    st.markdown(
        "<div class='side-note'>"
        + ("Key set. All LLM steps use the model above." if api_key else "Without a key you can browse stored data; LLM steps are disabled.")
        + "</div>",
        unsafe_allow_html=True,
    )

    st.divider()
    st.markdown("<div class='side-h'>Memory store</div>", unsafe_allow_html=True)
    n_fb = len(state["feedback"])
    stats = [
        ("Messages processed", len(state["messages"])),
        ("Memories stored", len(state["memories"])),
        ("Filtered at write", len(state["filtered"])),
        ("Feedback signals", n_fb),
        ("Policy updates", sum(p["version"] for p in state["policies"].values())),
    ]
    st.markdown(
        "".join(f"<div class='side-stat'><span>{k}</span><b>{v}</b></div>" for k, v in stats),
        unsafe_allow_html=True,
    )
    st.write("")
    if st.button("Reset policies and memory", **FULL):
        st.session_state["confirm_reset"] = True
    if st.session_state.get("confirm_reset"):
        st.warning("This deletes all memories, feedback and learned policies.")
        c1, c2 = st.columns(2)
        if c1.button("Delete", type="primary", **FULL):
            reset_state()
            for k in ("trace", "last_learn", "downstream", "confirm_reset"):
                st.session_state.pop(k, None)
            st.rerun()
        if c2.button("Cancel", **FULL):
            st.session_state.pop("confirm_reset")
            st.rerun()

    st.divider()
    st.markdown("<div class='side-h'>Reference</div>", unsafe_allow_html=True)
    st.markdown(
        "↗ [AdaMem: Adaptive User-Centric Memory (arXiv 2603.16496)](https://arxiv.org/abs/2603.16496)  \n"
        "↗ [NVIDIA NIM API catalog](https://build.nvidia.com/models)"
    )

# ------------------------------------------------------------------ header
st.markdown(
    ui.page_header(
        "WorkMem · Inspired by AdaMem",
        "Relationship-aware memory for a work assistant",
        "The assistant learns what is worth remembering for each work relationship. "
        "A policy decides what gets written, your Keep and Drop feedback rewrites that policy, "
        "and answers use only the memories of the relationship you are working in.",
    ),
    unsafe_allow_html=True,
)
st.write("")

scope = st.pills(
    "Relationship scope",
    options=list(VALID_CONTEXTS),
    format_func=lambda c: SCOPE_LABELS[c],
    default=st.session_state.get("last_scope", "manager"),
    key="scope_pills",
    label_visibility="collapsed",
)
scope = scope or st.session_state.get("last_scope", "manager")
st.session_state["last_scope"] = scope
meta = SCOPES[scope]
policy = state["policies"][scope]

st.markdown(
    f"<div class='wm-goal'><b>{ui.esc(SCOPE_LABELS[scope])}</b> · target behaviour: {ui.esc(meta['goal'])}</div>",
    unsafe_allow_html=True,
)

# KPI row
scope_mems = [m for m in state["memories"] if m["context"] == scope]
scope_filtered = [f for f in state["filtered"] if f["context"] == scope]
scope_fb = [f for f in state["feedback"] if f["context"] == scope]
scope_msgs = [m for m in state["messages"] if m["context"] == scope]
k = st.columns(5)
k[0].metric("Memories stored", len(scope_mems), **CARD)
k[1].metric("Filtered at write", len(scope_filtered), **CARD)
k[2].metric("Awaiting review", sum(m["status"] == "unreviewed" for m in scope_mems), **CARD)
k[3].metric(
    "Kept / dropped",
    f"{sum(m['status'] == 'approve' for m in scope_mems)} / {sum(m['status'] == 'reject' for m in scope_mems)}",
    **CARD,
)
k[4].metric("Active policy", f"v{policy['version']}", **CARD)

# stepper
done = [
    bool(scope_msgs or scope_mems),
    bool(scope_mems or scope_filtered),
    bool(scope_fb),
    policy["version"] > 0,
]
first_open = next((i for i, d in enumerate(done) if not d), None)
steps_def = [
    ("01", "Message", "A message arrives in the chosen relationship scope."),
    ("02", "Write control", "The extractor saves or filters each fact under the active policy."),
    ("03", "Review", "You mark stored memories Keep or Drop."),
    ("04", "Learn", "Feedback rewrites the scope's policy as a new version."),
]
st.markdown(
    ui.stepper(
        [
            {"n": n, "title": t, "desc": d, "state": "done" if done[i] else ("active" if i == first_open else "todo")}
            for i, (n, t, d) in enumerate(steps_def)
        ]
    ),
    unsafe_allow_html=True,
)

tab_flow, tab_store, tab_policy, tab_down, tab_bench = st.tabs(
    ["Workflow", "Memory store", "Policies", "Downstream test", "Benchmark"]
)

# ================================================================== workflow
with tab_flow:
    left, right = st.columns([1.05, 1], gap="large")

    with left:
        with st.container(border=True):
            st.markdown(
                ui.section(
                    "Steps 1 – 2",
                    "Send a message",
                    "The extractor sees the active policy and the last five memories you dropped, "
                    "then returns what to save and what to filter, with a reason.",
                ),
                unsafe_allow_html=True,
            )

            def _load_sample(sc: str) -> None:
                choice = st.session_state.get(f"sample_{sc}")
                if choice:
                    st.session_state[f"msg_{sc}"] = SCOPES[sc]["samples"][int(choice.split()[-1]) - 1]

            st.pills(
                "Sample messages",
                [f"Sample {i + 1}" for i in range(len(meta["samples"]))],
                key=f"sample_{scope}",
                on_change=_load_sample,
                args=(scope,),
            )
            message = st.text_area(
                "Message",
                key=f"msg_{scope}",
                height=110,
                placeholder="Type a work update that mixes useful facts with small talk...",
            )
            if st.button("Send and extract", type="primary", **FULL):
                if not need_key(api_key):
                    if not message.strip():
                        st.warning("Type or pick a message first.")
                    else:
                        with st.spinner(f"Extracting with {model}..."):
                            try:
                                st.session_state["trace"] = run_write(api_key, model, scope, message.strip())
                                st.rerun()
                            except Exception as e:
                                st.error(f"The model call failed: {e}")

        trace = st.session_state.get("trace")
        with st.container(border=True):
            if trace and trace["context"] == scope:
                st.markdown(
                    ui.section(
                        "Write trace",
                        f"{len(trace['saved'])} saved · {len(trace['filtered'])} filtered",
                        f"Policy v{trace['policy_version']} · {trace['model']}",
                    ),
                    unsafe_allow_html=True,
                )
                st.markdown(ui.trace_rows(trace["saved"], trace["filtered"]), unsafe_allow_html=True)
                st.markdown(ui.panel("Assistant reply", trace["reply"]), unsafe_allow_html=True)
            else:
                st.markdown(ui.section("Write trace", "No message sent in this session"), unsafe_allow_html=True)
                st.markdown(
                    "<div class='wm-empty'>After you send a message, every candidate fact appears here "
                    "as saved or filtered, with the policy's reason.</div>",
                    unsafe_allow_html=True,
                )

    with right:
        with st.container(border=True):
            st.markdown(
                ui.section(
                    "Steps 3 – 4",
                    "Review and learn",
                    "Label stored memories, then let the policy updater turn your labels into a new policy.",
                ),
                unsafe_allow_html=True,
            )
            st.markdown(ui.policy_card(f"Active policy · {SCOPE_LABELS[scope]}", policy["version"], policy["text"]), unsafe_allow_html=True)
            st.write("")

            if not scope_mems:
                st.markdown("<div class='wm-empty'>No memories stored for this scope yet.</div>", unsafe_allow_html=True)
            else:
                order = {"unreviewed": 0, "approve": 1, "reject": 2}
                with st.container(height=330, border=False):
                    for mem in sorted(scope_mems, key=lambda m: (order[m["status"]], -m["id"])):
                        c1, c2, c3 = st.columns([4.6, 1.35, 1.35], vertical_alignment="center")
                        c1.markdown(
                            f"<div class='wm-mem'>{ui.esc(mem['text'])}"
                            f"<div class='meta'>{ui.badge(mem['status'])}<span>#{mem['id']} · written under policy v{mem['policy_version']}</span></div></div>",
                            unsafe_allow_html=True,
                        )
                        if c2.button("Keep", key=f"keep_{mem['id']}", **FULL, disabled=mem["status"] == "approve"):
                            record_feedback(mem["id"], "approve", "Kept in review")
                            st.rerun()
                        if c3.button("Drop", key=f"drop_{mem['id']}", **FULL, disabled=mem["status"] == "reject"):
                            record_feedback(mem["id"], "reject", "Dropped as noise in review")
                            st.rerun()

            st.divider()
            kept = sum(f["label"] == "approve" for f in scope_fb)
            st.markdown(
                ui.section("Step 4", f"Learn from {len(scope_fb)} feedback signals", f"{kept} kept · {len(scope_fb) - kept} dropped in this scope"),
                unsafe_allow_html=True,
            )
            if st.button(f"Rewrite {SCOPE_LABELS[scope].lower()} policy", type="primary", **FULL, disabled=not scope_fb):
                if not need_key(api_key):
                    with st.spinner("Rewriting the policy from your feedback..."):
                        try:
                            st.session_state["last_learn"] = learn_policy(api_key, model, scope)
                            st.rerun()
                        except Exception as e:
                            st.error(f"Policy update failed: {e}")

            learned = st.session_state.get("last_learn")
            if learned and learned["context"] == scope:
                st.markdown(
                    f"<div class='wm-panel'><div class='h'>Change v{learned['old']['version']} → v{learned['new']['version']}</div>"
                    f"{ui.word_diff(learned['old']['text'], learned['new']['text'])}</div>",
                    unsafe_allow_html=True,
                )

# ================================================================== memory store
with tab_store:
    c1, c2 = st.columns([1.35, 1], gap="large")
    with c1:
        with st.container(border=True):
            st.plotly_chart(charts.outcomes_by_scope(state), **FULL, config={"displayModeBar": False})
    with c2:
        with st.container(border=True):
            fig = charts.write_selectivity(state, scope)
            if fig:
                st.plotly_chart(fig, **FULL, config={"displayModeBar": False})
            else:
                st.markdown(ui.section("Write selectivity", SCOPE_LABELS[scope]), unsafe_allow_html=True)
                st.markdown("<div class='wm-empty'>No messages processed in this scope yet.</div>", unsafe_allow_html=True)

    with st.container(border=True):
        fig = charts.memory_growth(state)
        if fig:
            st.plotly_chart(fig, **FULL, config={"displayModeBar": False})
        else:
            st.markdown("<div class='wm-empty'>Memory growth appears once memories are stored.</div>", unsafe_allow_html=True)

    with st.container(border=True):
        st.markdown(ui.section("All records", "Stored memories and filtered candidates"), unsafe_allow_html=True)
        f1, f2 = st.columns(2)
        scope_filter = f1.multiselect(
            "Scope", list(VALID_CONTEXTS), default=list(VALID_CONTEXTS), format_func=lambda c: SCOPE_LABELS[c]
        )
        outcome_filter = f2.multiselect(
            "Outcome", ["Kept", "To review", "Dropped", "Filtered at write"],
            default=["Kept", "To review", "Dropped", "Filtered at write"],
        )
        records = [
            {
                "Scope": SCOPE_LABELS[m["context"]], "context": m["context"], "Fact": m["text"],
                "Outcome": ui.STATUS_LABEL[m["status"]], "Reason": "",
                "Policy": f"v{m['policy_version']}", "Written": fmt_time(m.get("timestamp", "")),
            }
            for m in state["memories"]
        ] + [
            {
                "Scope": SCOPE_LABELS[f["context"]], "context": f["context"], "Fact": f["fact"],
                "Outcome": "Filtered at write", "Reason": f["reason"],
                "Policy": f"v{f['policy_version']}", "Written": fmt_time(f.get("timestamp", "")),
            }
            for f in state["filtered"]
        ]
        df = pd.DataFrame(records, columns=["Scope", "context", "Fact", "Outcome", "Reason", "Policy", "Written"])
        df = df[df["context"].isin(scope_filter) & df["Outcome"].isin(outcome_filter)].drop(columns="context")
        st.dataframe(
            df, hide_index=True, **FULL, height=320,
            column_config={"Fact": st.column_config.TextColumn(width="large"), "Reason": st.column_config.TextColumn(width="medium")},
        )

# ================================================================== policies
with tab_policy:
    cols = st.columns(3, gap="medium")
    for col, c in zip(cols, VALID_CONTEXTS):
        pol = state["policies"][c]
        fb = [f for f in state["feedback"] if f["context"] == c]
        with col:
            with st.container(border=True):
                st.markdown(ui.policy_card(SCOPE_LABELS[c], pol["version"], pol["text"]), unsafe_allow_html=True)
                st.markdown(
                    f"<div class='side-stat'><span>Memories stored</span><b>{sum(m['context'] == c for m in state['memories'])}</b></div>"
                    f"<div class='side-stat'><span>Feedback signals</span><b>{len(fb)}</b></div>"
                    f"<div class='side-stat'><span>Last updated</span><b>{fmt_time(pol.get('updated_at', '')) or 'never'}</b></div>",
                    unsafe_allow_html=True,
                )

    with st.container(border=True):
        st.markdown(
            ui.section("Version history", f"{SCOPE_LABELS[scope]} policy", "Pick two versions to see which words the updater changed."),
            unsafe_allow_html=True,
        )
        versions = policy["history"] + [{"version": policy["version"], "text": policy["text"]}]
        if len(versions) < 2:
            st.markdown(
                "<div class='wm-empty'>Only v0 exists. Give feedback in the Workflow tab and rewrite the policy to create v1.</div>",
                unsafe_allow_html=True,
            )
        else:
            by_v = {v["version"]: v["text"] for v in versions}
            v1, v2 = st.columns(2)
            a = v1.selectbox("From", list(by_v), index=len(by_v) - 2, format_func=lambda v: f"v{v}")
            b = v2.selectbox("To", list(by_v), index=len(by_v) - 1, format_func=lambda v: f"v{v}")
            st.markdown(ui.word_diff(by_v[a], by_v[b]), unsafe_allow_html=True)
            st.write("")
            for v in reversed(versions):
                tag = ui.badge("ver", "v" + str(v["version"]))
                st.markdown(f"{tag}&nbsp; <span style='font-size:.9rem'>{ui.esc(v['text'])}</span>", unsafe_allow_html=True)

# ================================================================== downstream
with tab_down:
    st.markdown(
        ui.section(
            "Does scoping help the actual work?",
            f"{meta['task_name']} · {SCOPE_LABELS[scope]}",
            "The same request is answered twice: once with every stored memory from all relationships, "
            "once with only this scope's memories.",
        ),
        unsafe_allow_html=True,
    )
    task = st.text_area("Request", value=meta["task"], height=80, key=f"task_{scope}")
    if st.button("Compare answers", type="primary"):
        if not need_key(api_key):
            if not state["memories"]:
                st.warning("No memories stored yet. Send a few messages in the Workflow tab first.")
            else:
                with st.spinner("Generating both answers..."):
                    try:
                        st.session_state["downstream"] = downstream_compare(api_key, model, scope, task)
                    except Exception as e:
                        st.error(f"The model call failed: {e}")

    res = st.session_state.get("downstream")
    if res and res["context"] == scope:
        a, b = st.columns(2, gap="large")
        for col, title, key, mems, warm in [
            (a, "Without scoping", "baseline", res["baseline_memories"], True),
            (b, f"WorkMem scope: {SCOPE_LABELS[scope]}", "workmem", res["scoped_memories"], False),
        ]:
            with col:
                with st.container(border=True):
                    st.markdown(ui.section(title, f"{len(mems)} memories in context"), unsafe_allow_html=True)
                    st.markdown(ui.panel("Answer", res[key], warm=warm), unsafe_allow_html=True)
                    with st.expander("Memories passed to the model"):
                        st.markdown("\n".join(f"- {m}" for m in mems) or "None")

# ================================================================== benchmark
with tab_bench:
    st.markdown(
        ui.section(
            "Quantitative check",
            "Uniform policy vs learned policies",
            f"Four Keep/Drop labels per scope train one policy each. Then {len(TEST_CASES)} held-out turns, each with one "
            "useful fact and one distractor, are extracted under both policies with the same model.",
        ),
        unsafe_allow_html=True,
    )
    with st.expander("See the training labels and test turns"):
        t1, t2 = st.columns(2)
        t1.dataframe(
            pd.DataFrame(
                [{"Scope": SCOPE_LABELS[c], "Memory": f["memory_text"], "Label": "Keep" if f["label"] == "approve" else "Drop"}
                 for c, fbs in TRAINING_FEEDBACK.items() for f in fbs]
            ),
            hide_index=True, **FULL,
        )
        t2.dataframe(
            pd.DataFrame(
                [{"Scope": SCOPE_LABELS[t["context"]], "Turn": t["utterance"], "Target": t["target_keyword"], "Distractor": t["distractor_keyword"]}
                 for t in TEST_CASES]
            ),
            hide_index=True, **FULL,
        )

    if st.button("Run benchmark", type="primary"):
        if not need_key(api_key):
            bar = st.progress(0.0, text="Starting...")
            try:
                result = run_benchmark(api_key, model, progress=lambda f, t: bar.progress(min(f, 1.0), text=t))
                save_benchmark(result)
                bar.empty()
                st.rerun()
            except Exception as e:
                bar.empty()
                st.error(f"Benchmark failed: {e}")

    result = state.get("benchmark")
    if not result:
        st.markdown("<div class='wm-empty'>No benchmark run yet. Results are saved and shown here after a run.</div>", unsafe_allow_html=True)
    else:
        base, learn = result["metrics"][BASELINE], result["metrics"][LEARNED]
        st.caption(f"Last run {fmt_time(result['run_at'])} · {result['model']}")
        def delta_pts(a: float, b: float) -> str | None:
            d = round((a - b) * 100)
            return f"{d:+d} pts vs uniform" if d else None

        m = st.columns(3)
        m[0].metric("Target retention", f"{learn['target_retention']:.0%}",
                    delta=delta_pts(learn["target_retention"], base["target_retention"]), **CARD)
        m[1].metric("Distractor rejection", f"{learn['distractor_rejection']:.0%}",
                    delta=delta_pts(learn["distractor_rejection"], base["distractor_rejection"]), **CARD)
        diff = learn["memories_stored"] - base["memories_stored"]
        m[2].metric("Memories stored", learn["memories_stored"],
                    delta=f"{diff:+d} vs uniform" if diff else None, delta_color="inverse", **CARD)
        c1, c2 = st.columns([1, 1.45], gap="large")
        with c1:
            with st.container(border=True):
                st.plotly_chart(charts.benchmark_bars(result), **FULL, config={"displayModeBar": False})
        with c2:
            with st.container(border=True):
                st.markdown(ui.section("Per turn", "Kept = target fact saved · clean = distractor not saved"), unsafe_allow_html=True)
                per_turn = pd.DataFrame(
                    [
                        {
                            "Scope": SCOPE_LABELS[r["context"]],
                            "Target": r["target_keyword"],
                            "v0 kept": r[BASELINE]["target_kept"],
                            "v0 clean": r[BASELINE]["distractor_dropped"],
                            "Learned kept": r[LEARNED]["target_kept"],
                            "Learned clean": r[LEARNED]["distractor_dropped"],
                        }
                        for r in result["rows"]
                    ]
                )
                st.dataframe(
                    per_turn, hide_index=True, **FULL, height=330,
                    column_config={
                        c: st.column_config.CheckboxColumn(c)
                        for c in ("v0 kept", "v0 clean", "Learned kept", "Learned clean")
                    },
                )
        with st.expander("Policies learned in this run"):
            for c, txt in result["learned_policies"].items():
                st.markdown(ui.policy_card(SCOPE_LABELS[c], 1, txt), unsafe_allow_html=True)
                st.write("")
        st.caption("Scoring is keyword matching on the saved facts, so treat it as a sanity check rather than a full evaluation.")
