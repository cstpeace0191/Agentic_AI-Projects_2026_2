# Build and setup

**Course:** Agentic AI (Prof. 정선태), Soongsil University, Fall 2026
**Student:** Nguyen The Quy (1102649007)
**Date:** 2026-12-02

## Contents

1. [Development environment](#1-development-environment)
2. [Setup steps](#2-setup-steps)
3. [Check the installation](#3-check-the-installation)
4. [The files in execution_files/](#4-the-files-in-execution_files)
5. [Problems met during setup](#5-problems-met-during-setup)

## 1. Development environment

- **Operating system:** Ubuntu Linux 24.04 (x86-64). The scripts are Bash scripts. The Python code itself is not tied to Linux.
- **Language:** Python 3.11 (3.11.7 was used).
- **Main libraries:** Google ADK 2.14.1, Google GenAI SDK 2.34.0, SciPy 1.17.1, python-dotenv 1.2.4. The exact list is in `src/requirements.txt`.
- **Model access:** a free Google AI Studio API key. No payment details and no Google Cloud project are needed.
- **Disk:** about 150 MB for the authors' repository, which holds the benchmark data, and about 350 MB for the Python environment.

There is nothing to compile. "Building" this project means creating the Python environment and fetching the benchmark data.

## 2. Setup steps

**1. Create the Python environment.** This installs the ADK and the other libraries in a folder inside `src/`. After it, the `adk` command and the Python scripts can run.

```bash
cd src
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

**2. Fetch the authors' repository.** The benchmark questions, the prompt texts and the authors' released answers come from the paper's repository. It has no licence file, so it is not copied here. This clones it to the folder the code expects. After it, the datasets are available locally.

```bash
git clone https://github.com/AGI-Edgerunners/Plan-and-Solve-Prompting.git external/Plan-and-Solve-Prompting
git -C external/Plan-and-Solve-Prompting checkout 9d5a176   # the version used (2023-05-23)
```

The `external/` folder is listed in `src/.gitignore`, so it is never uploaded by mistake.

**3. Add the API key.** Create a key at Google AI Studio (https://aistudio.google.com/apikey). Then copy the example file and fill it in. After it, real model calls work. Steps that use the fake model or the saved results do not need a key.

```bash
cp .env.example .env
# edit .env:  GOOGLE_API_KEY=<your key>
```

`.env` is ignored by git. Never upload it.

## 3. Check the installation

Run these from `src/`. None of them calls the model.

```bash
.venv/bin/python run_experiment.py --fake --dataset gsm8k --trigger 201 --n 3   # whole pipeline on a fake model
.venv/bin/python step1_check_scorer.py                                          # scorer check on the authors' answers
.venv/bin/python summarize.py                                                   # tables from the saved results
```

The fake run ends with "Stopped: finished" and 6 calls. It prints 0 percent accuracy, which is expected, because the fake model gives fixed answers. It also prints six lines "Skipping missing token usage metadata ... model fake". These are warnings from the ADK library, because the fake model reports no token counts. They are not errors. The summary's first table should show 76.8, 74.8 and 72.4 percent strict accuracy on AQuA for Flash Lite.

## 4. The files in execution_files/

There is no compiled program. `execution_files/` holds two launch scripts that call the scripts in `src/`. They are copied by hand, not produced by a build step. Setup steps 1 to 3 must be done first. See [run.md](run.md), section 5.

## 5. Problems met during setup

- **Problem:** the system Python 3.12 on Ubuntu could not create a virtual environment. **Cause:** its `venv` package was not installed. **Fix:** a separate Python 3.11.7 install (through the asdf version manager) was used. Installing `python3.12-venv` would also work.
- **Problem:** the installation check (`execution_files/check_install.sh`) stopped with an error at its last step, although the values it printed were right. Reported by the professor on 2026-12-16. **Cause:** the last step sent the summary to `head -8`. `head` stops reading after eight lines, so the summary program wrote into a closed pipe and failed. The script stops on any failed pipe step, so it ended with an error. **Fix:** the script now keeps the whole summary first and then prints its first eight lines, without a pipe. The other places where a pipe could end early in the same way (the port check in the demo launcher and the two daily run scripts) were changed the same way. The scripts that only print (`summarize.py`, `step1_check_scorer.py`, `dryrun_fake.py`, `list_models.py`) now end quietly when their output is cut short by `| head`, instead of printing an error. The whole folder was then rebuilt from a fresh copy, following this page, and every command in section 3 and the check script ended without an error.
- **Problem:** the original code read the API key from a file outside the project folder. **Cause:** the key was kept out of the repository that way during the experiment. **Fix:** for this submission the code reads `GOOGLE_API_KEY` from the environment or from `src/.env`, as the course's upload rules ask. The results were produced before this change. The change affects only where the key comes from.
