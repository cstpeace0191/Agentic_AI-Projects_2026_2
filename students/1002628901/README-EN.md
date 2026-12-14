# ROMANCER: Code Analysis and Improvement

> One-line summary: I analyzed the open-source code of RAND's nuclear crisis escalation model ROMANCER, fixed eight defects in the parts that create "human errors", and showed that in this model one repeated misreading turns a stalemate into mutual nuclear war.

- **Student ID**: 1002628901
- **Name**: Seongwon Hwang (Ph.D. student, Korea National Defense University)
- **Course**: Agentic AI, Fall 2026

## 📌 Overview

- **Problem**: ROMANCER is a multi-agent model of nuclear crisis escalation. Its theory says a crisis can grow even when nobody wants war, because leaders misread each other and judge badly under stress. **Does the Python code really implement those human errors?**
- **What I did**
  1. Read the two RAND reports and the code (commit `8c939e2`), and matched 14 theory elements to the code.
  2. Found 18 defects. Several are *silent failures*: the program keeps running with wrong results and no error message.
  3. Fixed 8 of them with minimal changes (8 files, +28 / −19 lines) and compared the original and fixed code under the same settings.
  4. Turned the misperception path back on and gave Blue a "reading table" that reads Red's threat *k* as threat *k*+1.
- **Agentic AI view**: an agent is a model plus a harness. ROMANCER's event flow is strong, but observability, verification, and governance are thin, so silent failures went unnoticed.

## 📊 Key results (Blue θ = 0.2, Red θ = 0.7, one simulated day, fixed seed)

| | Original code | Fixed code |
|---|---|---|
| Normal perception | Both sides stop at Bellicosity; resolve estimate R̂ falls 0.5 → 0.8 → 0.5 → 0.0 | Both sides stop at Bellicosity; first escalation 1,000 s earlier; R̂ rises 0.5 → 0.8 → 1.0 |
| Blue reads Red's threats one level higher | Blue: Nuclear War; Red stops at Hot War (R̂ had fallen to 0) | **Both sides reach Nuclear War** (7 misreadings by Blue) |

![Rung paths: normal perception vs. misperception](docs/images/rung_paths.png)

This is one setting of a one-day demo. It shows that such an escalation path *exists in this model*, not that misperception causes nuclear war.

## 📁 Folder guide

| Folder | What is inside |
|---|---|
| [`src/`](src/) | My code: the fixes (`romancer_fixes.patch`, `apply_fixes.py`), the experiment runner, the defect checks, the summary script, and the 8 changed RAND files for easy reading |
| [`presentation/`](presentation/) | Final slides, 20 each, with speaker notes: English `1002628901_final.pptx` / `.pdf` and Korean `1002628901_final_KR.pptx` / `.pdf` |
| [`docs/`](docs/) | [features](docs/features.md) · [architecture](docs/architecture.md) · [build](docs/build.md) · [run](docs/run.md) · [references](docs/references.md) |
| [`execution_files/`](execution_files/) | `run_all.bat` (Windows) and `run_all.sh` (Linux/macOS): one click reproduces every check and experiment |
| [`others/`](others/) | The full report (Korean, PDF), presenter scripts, and the result files of my runs |

## ⚙️ How to run (about 5 minutes)

1. Install [Git](https://git-scm.com/downloads) and [Python 3.12 or newer](https://www.python.org/downloads/) (on Windows, check **"Add python.exe to PATH"**).
2. Download this folder:

   ```bash
   git clone --filter=blob:none --sparse https://github.com/cstpeace0191/Agentic_AI-Projects_2026_2.git
   cd Agentic_AI-Projects_2026_2
   git sparse-checkout set students/1002628901
   ```

3. Run everything:
   - **Windows**: double-click `students/1002628901/execution_files/run_all.bat`
   - **Linux / macOS**: `bash students/1002628901/execution_files/run_all.sh`

The check scripts of report ch. 6 / appendix C are the originals, in `src/report_checks/`. The fix and experiment scripts of ch. 7 were rebuilt on 6 Dec 2026 from appendix D and reproduce every number in ch. 7 (mapping: [src/README.md](src/README.md)).

The script downloads RAND ROMANCER (commit `8c939e2`), makes a fixed copy, installs the packages, runs the checks and 12 one-day simulations, and writes `summary.md`. No API key is needed. Details: [docs/run.md](docs/run.md).

## 🤖 Use of AI

I used the AI coding agent **Claude (Anthropic)** heavily for code analysis, run checks, the fix experiments, and drafting the slides and documents. I set the research questions and the direction, and I reviewed and interpreted the results. See [docs/references.md](docs/references.md#ai-tools-used).

## 📄 License

My scripts are for this course. The files in `src/fixed_files/` are modified RAND ROMANCER files under the MIT License ([`src/fixed_files/LICENSE-RAND-ROMANCER.txt`](src/fixed_files/LICENSE-RAND-ROMANCER.txt)).
