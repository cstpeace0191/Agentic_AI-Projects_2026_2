# When Lessons Aren't Enough: ACE and RRSI on Google ADK

> One-line summary: an academic advising agent that tries to learn from its own mistakes. We compare a base agent, ACE, and ACE with RRSI-style limits.

- **Student ID**: 1002686001
- **GitHub ID**: @inwoong32

## 📌 Overview

- **Problem**: Can an agent learn from its own mistakes without changing the model? The agent answers questions about GPA, maximum credits, scholarships, graduation and leave at a fictional university.
- **Agentic behavior**: The agent decides which tools to call (student record, rules, calculator) and how to solve the question. During training, a Reflector studies its work and a Curator writes lessons into a playbook.
- **What we tried to improve**: With ACE, the playbook became long and used many tokens. So we added RRSI-style limits to keep it short. We also tested a code tool instead of lessons.

| Version | What it is |
|---|---|
| A | Base agent, no playbook |
| B | ACE: learns lessons and keeps them in a playbook |
| C | ACE + RRSI-style limits: a much shorter playbook |

## 🏗️ Architecture

- LLM / framework: gemini-3.5-flash-lite, Google ADK
- Agent design: one ADK agent (the Generator), plus a Reflector and a Curator that call the same model
- Tools: `get_student_record`, `get_rules`, `calculate`, and `analyze_courses` (extra test only)
- Memory / RAG: a playbook of lessons, saved in `src/playbooks.db` and added to the prompt. No RAG.

Diagram and details: [docs/architecture.md](docs/architecture.md)

## ⚙️ How to run

**Windows 11: follow these steps in order.** For macOS or Linux, see the [command line](#macos-linux-or-command-line) part below.

### Step 1. Download this folder

Install [Git](https://git-scm.com/downloads). Then run:

```bash
git clone --filter=blob:none --sparse https://github.com/cstpeace0191/Agentic_AI-Projects_2026_2.git
cd Agentic_AI-Projects_2026_2
git sparse-checkout set students/1002686001
```

### Step 2. Install Python

Install Python **3.12 or newer** from [python.org](https://www.python.org/downloads/). Check **"Add python.exe to PATH"** on the first install screen. You do not need to install any packages. The scripts do it the first time (in `%LOCALAPPDATA%\ace1002686001`).

### Step 3. Get an API key

1. Open [Google AI Studio](https://aistudio.google.com/apikey) and sign in with a Google account.
2. Click **Create API key** and copy the key.

### Step 4. Open the web page

1. In `students/1002686001/execution_files/`, double-click **`run_web.bat`**.
2. The first time, Notepad opens the file `src/.env`. Paste the key after `GOOGLE_API_KEY=`, so it looks like this:

   ```text
   GOOGLE_API_KEY=paste_your_key_here
   ```

   Do not add spaces or quotation marks. Save, close Notepad, go back to the black window, and press any key.
3. The browser opens http://127.0.0.1:8765. **Keep the black window open** while you use the page.
4. Click an example button, then press **Send**. After about 20 to 30 seconds, the answers of A, B and C appear side by side. You can also type your own question with a student ID.

To change the key later, open `src/.env` in Notepad. Then close the black window and start `run_web.bat` again. Never upload `.env`.

**No training is needed.** The playbooks from our presentation are already included.

**No API key?** Leave `GOOGLE_API_KEY=` empty. You can still click an example and press **Saved result**.

### Step 5. Make a new playbook (optional)

1. Double-click **`train_quick.bat`** (4 questions, about 3 minutes) or **`train.bat`** (full training, about 1 hour 20 minutes and 9 million tokens, which can cost money). Type `y` and press Enter.
2. You can stop and continue at any time. New playbooks are saved **only after B and C are both finished**.
3. See the result: after `train.bat`, refresh the web page and choose the new set in the **Playbook** menu. After `train_quick.bat`, double-click `run_web_quick.bat`.

### macOS, Linux, or command line

```bash
cd students/1002686001/src
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env  (then write your key in .env)
python app.py                    # web page: http://127.0.0.1:8765
```

| Environment variable | Description |
|---|---|
| `GOOGLE_API_KEY` | Gemini API key (needed for new runs and training) |

**If something goes wrong**, see [docs/run.md](docs/run.md#if-something-goes-wrong). All commands, options and known issues are there too.

## 🎬 Demo

- Demo video: [YouTube](https://youtu.be/mTF4YSX9HNA) (1 min 14 s). The original file is [others/1002686001_demo.mp4](others/1002686001_demo.mp4).
- Example run (from the video, one new run; answers can change between runs):

| Input | Correct | A | B | C |
|---|---|---|---|---|
| `학번 20260070 학생이 앞으로 사용할 수 있는 일반휴학은 몇 학기인가요?` (How many leave semesters are left?) | 3 | 3 | 3 | 3 |
| `학번 20260027 학생이 다음 정규학기에 신청할 수 있는 최대 학점은 몇 학점인가요?` (Maximum credits next semester?) | 18 | 18 | 18 | 18 |

Tokens used (A / B / C): 4,718 / 21,635 / 6,238 for the first question, and 8,206 / 22,538 / 8,443 for the second.

Two easy questions do not show which version is better. The full test is below.

## 📊 Results and evaluation

Main test: 50 questions × 2 runs. Code checks each answer.

| Version | Accuracy | Lessons | Test tokens vs A | Compared with A (sign test) |
|---|---|---|---|---|
| A. Baseline | 0.74 | 0 | 1.00× | - |
| B. ACE | 0.66 | 57 | 4.25× | p = 0.057 |
| C. ACE + RRSI limits | 0.74 | 4 | 1.33× | p = 1.00 |

Extra test: 50 other questions × 2 runs.

| Version | Accuracy | GPA questions | Compared with A (sign test) |
|---|---|---|---|
| A. Baseline | 0.70 | 0.15 | - |
| A + code tool | 0.96 | 0.90 | p < 0.001 |

To check these numbers without an API key, run `python experiment.py report` and `python experiment_tool.py report` in `src/` after installing the packages (see [macOS, Linux, or command line](#macos-linux-or-command-line)). They rebuild both tables from our saved results in `src/results/`.

**Limitations**

- C trained far less than B (B: 143 of 150 steps, C: 30 questions once). So we cannot say that RRSI is the reason for the difference.
- API tokens were limited, so the data is small and only one small model was used.
- A was measured earlier than B and C.
- We had already studied the errors on the 50 questions used for the tool test.
- The data is fictional. This is our own code based on the papers, not the official code. So these results do not show that the ACE paper is wrong.

## 📂 Deliverables

| Item | Location |
|---|---|
| Source code | [`src/`](src/) |
| Slides (PPTX, PDF) | [`presentation/`](presentation/) |
| Documentation | [features](docs/features.md), [architecture](docs/architecture.md), [build](docs/build.md), [run](docs/run.md), [references](docs/references.md) |
| Executables | [`execution_files/`](execution_files/): `run_web.bat` (web page), `train.bat` and `train_quick.bat` (training) |
| Other files | [`others/`](others/): demo video |

## 📚 References

- ACE: *Agentic Context Engineering: Evolving Contexts for Self-Improving Language Models*, ICLR 2026, arXiv 2510.04618
- RRSI: *Regularized Recursive Self-Improvement of Agent Harnesses*, arXiv 2609.24972

Full list: [docs/references.md](docs/references.md)
