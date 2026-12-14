# Software architecture

This project has two layers: **RAND ROMANCER** (the model I analyzed and fixed) and **my scripts** (fixes, checks, experiments, summary). ROMANCER does not call an LLM. Its agents decide with rules, an emotion model, and case-based reasoning.

## 1. ROMANCER: one decision cycle

ROMANCER is a discrete-event simulation. A **Supervisor** keeps a time-ordered watch list of events and moves time forward. The **Environment** turns events into percepts. Each **agent** (a national leader: Red or Blue) runs the same cycle.

```mermaid
flowchart LR
    E[Event<br/>action or message] --> P[Perception filter<br/>may read it as more threatening]
    P --> A[Amygdala<br/>stress PBF, fight / flight / freeze]
    A --> D{Who leads?<br/>PBF > θ ?}
    D -- reason --> R[Reasoner<br/>ladder rules + resolve estimate R̂]
    D -- emotion --> X[Dominant response<br/>changes the rational choice]
    R --> C[Case-based reasoner<br/>past scenarios]
    X --> N[Next rung and actions]
    C --> N
    N --> S[Supervisor<br/>schedules actions, messages,<br/>re-deliberation]
    S --> E
```

| Step | Component | Main file (commit `8c939e2`) |
|---|---|---|
| Time and events | `SingleThreadSupervisor`, watch list | `romancer/romancer/supervisor/` |
| Percepts | `HotlinePerceptionEngine` | `demo/hotline/hotline_percept.py` |
| Perception filter | `HotlinePerceptionFilter` (substitution table) | `demo/hotline/hotline_percept.py` |
| Stress and emotion | `Amygdala`: PBF halves every H seconds; above θ the strongest response dominates | `romancer/romancer/agent/amygdala.py` |
| Ladder and rules | `HotlineLadderReasoner`, matching rules, `update_resolve` (R̂) | `demo/hotline/hotline_reasoner.py`, `hotline_rules.py` |
| Case-based reasoning | `EscalationLadderCBR`, MOPs | `casebasedreasoner/casebasedreasoner/` |
| Actions and messages | `HotlineAction`, `HotlineMessage` | `demo/hotline/hotline_actions.py` |

**Three key mechanisms**

1. **Stress (PBF)** cools down like hot coffee: *P(t) = P₀ · 2^(−Δt / H)*. In the demo Blue's stress halves about every 2.8 hours (H = 10,000 s).
2. **Emotional dominance**: when *P > θ*, fight moves the choice up, freeze keeps it, flight moves it down. Then the agent schedules a new decision for when emotion calms.
3. **Resolve estimate R̂**: R̂ += 0.3 · (threats kept) − 0.1 · (threats expired) − 0.3 · (concessions). The nuclear war rule needs R̂ ≥ 0.85.

## 2. My scripts

```mermaid
flowchart TB
    G[(RAND ROMANCER<br/>GitHub, commit 8c939e2)] --> O[original copy]
    G --> F[fixed copy]
    PA[romancer_fixes.patch<br/>or apply_fixes.py] --> F
    O --> DC[defect_checks.py]
    F --> DC
    O --> ER[exp_runner.py<br/>setting + θ]
    F --> ER
    ER --> J[(result.json<br/>log.txt, plots)]
    J --> SM[summarize.py]
    SM --> MD[summary.md]
    RA[run_all.bat / run_all.sh] -.runs.-> PA & DC & ER & SM
```

| File | Role |
|---|---|
| `src/romancer_fixes.patch` | The eight fixes as a git diff against commit `8c939e2` |
| `src/apply_fixes.py` | Makes the same edits by exact text replacement; stops if a target is not found, so it never edits a different version |
| `src/exp_runner.py` | Loads one ROMANCER copy ahead of any installed one, swaps in the perception filter for the chosen setting, wraps `_push_rung_change_action`, `update_resolve`, and `take_next_action` to record events, runs one day, and writes `result.json` |
| `src/defect_checks.py` | Calls the real Amygdala, CBR, and message classes to show defects 4, 6, and 10 |
| `src/summarize.py` | Reads all `result.json` files and writes the tables of report chapter 7 |
| `src/fixed_files/` | The 8 changed RAND files, only for reading on the web |
| `execution_files/run_all.*` | Clones RAND ROMANCER, builds both copies, makes a virtual environment, runs everything |

**How the misperception works** (`exp_runner.py`): `ReadingFilter` keeps the real action and changes only the action the agent *perceives*. In the hotline action list, Red's threat *k* is action 6(*k*−1)+1, so reading one level higher means adding 6 (for example, action 31 is read as 37). With the fixed code, the same table is also applied to messages, because the translation call is restored (defect 5).

**Data recorded per run** (`result.json`): every rung change (time, side, from, to, reason), every R̂ update, every item carried out (actions, messages, rung changes, re-deliberations), the number of misreadings, and a summary per side.

## 3. Agentic AI view (harness: ETCLOVG)

An agent is a model plus a harness. In ROMANCER, the *model* is the decision policy of the amygdala and the reasoner; the *harness* is everything around it: supervisor, environment, perception engine, data loaders, logging, and plots. Rated with the seven ETCLOVG layers from the course (Li et al., 2026):

| Layer | ROMANCER | Rating |
|---|---|---|
| E Execution environment | Single-thread supervisor and environment; objects can be rewound | Strong (rewind), no isolation |
| T Tool interface & protocol | String-key dispatch tables, action lexicon CSV | Medium |
| C Context & memory | Digested percept history, MOP case memory, ladder CSV | Medium (no memory management) |
| L Lifecycle & orchestration | Next-event loop, re-deliberation scheduling, message delivery | Strong |
| O Observability & operations | Verbose print, matplotlib plots, SQLite export | Weak (no structured trace, no seed or version record) |
| V Verification & evaluation | 19 files in `test/`; only 2 of the 9 tests that run pass (report 6.3) | Weak (no tests on the core decision path) |
| G Governance & security | No permission concept; uses pickle and exec | Weak |

The lifecycle is strong, but the O · V · G planes are thin. That is why the silent failures were not noticed. My scripts add only a small part of the missing layers for this project: **V** (regression runs of the original and fixed code with the same seed) and **O** (structured records of rungs, R̂, and misreadings). They do not fix the harness as a whole (isolation, governance, standing regression tests).
