# Features

## The problem

ROMANCER (RAND Ontological Model for Assessing Nuclear Crisis Escalation Risk) simulates national leaders in a nuclear crisis as agents. Each agent climbs or descends a five-step escalation ladder:

**Peace → Agitation → Bellicosity → Hot War → Nuclear War**

The theory behind it (Schelling on coercion, Jervis on misperception, dual-process theory) says that **a crisis can grow even when nobody wants war**, because leaders misread each other and judge badly under stress. The other side reacts not to what I did, but to how it read what I did.

This project asks three questions:

1. What theory is ROMANCER built on?
2. How faithfully does the Python code implement it?
3. If I fix the errors and add misperception, how do the results change?

## What this project provides

| # | Feature | File |
|---|---|---|
| 1 | **Defect checks**: small tests that call the real ROMANCER code and show defects 4, 6, and 10 on the original and their fix on the fixed copy | [`src/defect_checks.py`](../src/defect_checks.py) |
| 2 | **Eight minimal fixes** (8 files, +28 / −19 lines), as a git patch and as a Python script that makes the same edits | [`src/romancer_fixes.patch`](../src/romancer_fixes.patch), [`src/apply_fixes.py`](../src/apply_fixes.py) |
| 3 | **Experiment runner**: runs one simulated day with a chosen perception setting and records rung changes, the resolve estimate R̂, every item each agent carried out, and the number of misreadings | [`src/exp_runner.py`](../src/exp_runner.py) |
| 4 | **Three perception settings**: normal; Blue always reads Red's threat *k* as *k*+1; both sides read one level higher only while their own amygdala is dominant | `exp_runner.py` (`ReadingFilter`, `up_one`) |
| 5 | **Summary tables** that match report chapter 7 | [`src/summarize.py`](../src/summarize.py) |
| 6 | **One-click reproduction** on Windows, Linux, and macOS | [`execution_files/`](../execution_files/) |

The experiment does not edit the demo. It only replaces the place where the demo builds its perception filters and wraps three reasoner methods to record what happens.

## The eight fixes

| Defect | Where | Problem | Fix |
|---|---|---|---|
| 1 | `environment.py:6` | Wrong import path; the demo stops at once after installing as the README says | Remove the extra `romancer.` prefix |
| 2 | `escalationladderreasoner.py:379` | A tuple of messages is passed where a list is expected | Pass `list(messages)` |
| 5 | `hotline_percept.py` | The call that translates messages through the perception filter is commented out, so misperception never runs | Restore the translation and make it work with NamedTuples |
| 6 | CBR `escalationladderreasoner.py:254`, `mop.py:220` | Peace has the value 0, and `if next_rung:` treats 0 as False, so a Peace decision is quietly dropped. Separately, −1 can point to the last rung, Nuclear War | Test `is not None`; keep the next rung inside [0, K−1] |
| 8 (part) | `hotline_rules.py:135` | Deadline compared with the wrong object | Use the matched threat's deadline |
| 9 | `hotline_reasoner.py:172` | The resolve estimate keeps adding old counts, so it falls to 0 even when the other side keeps its threats | Update the baseline to the current count |
| 10 | `hotline_percept.py`, `hotline_actions.py` | Private messages are delivered as public; a public message with a deadline crashes | Keep private messages private; fix recipients and deadlines |
| 11 | `hotline_reasoner.py:219` | The current time is added twice to the re-deliberation time (whether this was an intended delay needs more checking) | Add it once |

Defect 4 (with default settings emotion can never take control, because θ = Pmax = 1.0) is **not** changed: RAND's own experiments set θ below 1, so it is treated as an experiment setting.

## Usage scenario

1. A reader wants to see whether a model's "human errors" really run. They run `run_all.bat` or `run_all.sh`.
2. The defect checks print the original and fixed behavior side by side.
3. Twelve one-day simulations run: original and fixed code, three perception settings, and Blue θ = 0.2, 0.25, 0.3.
4. `summary.md` shows the tables; each `result.json` keeps the full record for further analysis.

## Run screens

Defect checks (from `results/checks_original.txt` and `results/checks_fixed.txt`):

```text
original [6] at Peace, precedent 3 -> 1, moderate distance: next rung = -1 -> ladder[-1] = 'Nuclear War'
original [6] a 1 -> 0 de-escalation keeps next_rung in its slots? False
original [10] public message with deadline: AttributeError: 'DeterrentThreat' object has no attribute 'class_of'
original [10] private message is delivered as HotlinePublicROMANCERMessage (PUBLIC)
fixed    [6] at Peace, precedent 3 -> 1, moderate distance: next rung = 0 -> ladder[0] = 'Peace'
fixed    [6] a 1 -> 0 de-escalation keeps next_rung in its slots? True
fixed    [10] public message with deadline: ok, deadline = 1500.0
fixed    [10] private message is delivered as HotlinePrivateROMANCERMessage (private)
```

Part of a one-day log (fixed code, Blue misreads Red's threats):

```text
(Day 0.068) BLUE: I'm escalating from Peace to Agitation. (because reasoning)
(Day 0.091) RED: I'm escalating from Peace to Agitation. (because reasoning)
(Day 0.299) RED: I'm escalating from Agitation to Bellicosity. (because reasoning)
(Day 0.457) BLUE: I'm escalating from Agitation to Bellicosity. (because reasoning)
...
Simulation terminated at time =  86400
```

Rung paths of both sides (fixed code):

![Rung paths](images/rung_paths.png)

## Main results

| Measure | Original | Fixed |
|---|---|---|
| Blue first escalation (Agitation) | 6,859.6 s | 5,859.6 s |
| Red first escalation (Agitation) | 8,859.6 s | 7,859.6 s |
| Highest rung (Blue / Red) | Bellicosity / Bellicosity | Bellicosity / Bellicosity |
| R̂ path | 0.5 → 0.8 → 0.5 → 0.0 | 0.5 → 0.8 → 1.0 |

| Measure | Normal (fixed) | Misperception (fixed) | Misperception (original) |
|---|---|---|---|
| Red actions Blue misread | 0 | 7 | 6 |
| Blue highest rung | Bellicosity | Nuclear War (79,104.6 s) | Nuclear War (66,859.6 s) |
| Red highest rung | Bellicosity | Nuclear War (63,104.6 s) | Hot War (48,859.6 s) |
| Last R̂ of Red | 1.0 | 1.0 | 0.0 |

**A same ending does not mean the errors are harmless.** In the original code, defect 9 cut Red's resolve estimate to 0, so the nuclear war rule (needs R̂ ≥ 0.85) could not fire. The implementation error was hiding a dangerous escalation path.

**Limits.** These are single paths of a one-day demo with mirror-image ladders and a fixed supervisor seed. The next step is to repeat the five RAND experiments with many seeds and compare distributions.
