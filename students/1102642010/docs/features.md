# Features

## The problem

A personal assistant that plans your calendar and tasks should know how you like to work: "I study in the evening, 7–9 PM", "work tasks are high priority". Common designs fail in one of three ways:

| Design | What goes wrong |
|---|---|
| No memory (a plain chatbot or a standard agent) | Every new session starts blank, so the user repeats the same preferences again and again. |
| A static profile | It stores the first answer forever. After "from now on, mornings", it keeps booking evenings. |
| The whole history in the prompt | It remembers, but every turn costs more tokens and calls. On the Gemini free tier (500 requests per day) that does not scale. |

LitePersonal remembers preferences, applies them when it acts, and **updates them when they change**, while spending almost no extra LLM calls on memory.

## Main features

- **Calendar and task agent.** One Google ADK agent with function tools that create calendar events (with a time-conflict check), list a day's events, and create tasks with a due date and priority. The calendar and task list are simulated in SQLite; no real account is touched.
- **Adaptive long-term memory, at zero LLM calls.** Memory management follows the LightMem paper, simplified (see [architecture.md](architecture.md)):
  - a rule-based intent router picks the topics a message is about;
  - two-stage retrieval keeps a fixed budget: lexical scoring finds 2K candidates, then an intent re-rank keeps K = 3, which are injected into the prompt;
  - the model saves a preference with one structured tool call; Python merges duplicates, and a newer value on the same topic **supersedes** the old one, which is kept as history;
  - offline consolidation after every turn trims old versions and enforces a capacity bound.
- **Short-term vs long-term memory.** The ADK session is the short-term memory. A new session clears it, but long-term memory stays.
- **Bounded cost.** `skip_summarization` turns a tool's confirmation into the reply, so a typical turn is one LLM call. `RunConfig(max_llm_calls=3)` is a hard cap per turn, and a rate limiter keeps within the free tier.
- **Three methods to compare.** B1 (standard ADK agent, no memory), B2 (static write-once memory) and LitePersonal (adaptive memory), sharing the same agent, model, tools and prompt.
- **Reproducible benchmark.** Seeded simulated users with 10-turn conversations, scored by a rule-based checker (no LLM judge). Runs can be resumed after a quota stop.
- **Several model backends.** Gemini through Google ADK by default; OpenAI or local Ollama models through ADK's LiteLLM wrapper; an offline mock model for tests and demos without a key.
- **Web app with a step-by-step trace.** Chat with any method, see every memory retrieval, LLM call and tool call as it happens, watch memory, calendar and tasks change, and replay every benchmark case.

## Usage scenarios

**1. Learning a preference and using it in a later session**

```
User:  I prefer studying in the evening, from 7 PM to 9 PM.
Agent: Remembered: study = 19:00-21:00.                         tool: remember_preference   (1 LLM call)

[new session]
User:  Schedule a study session for tomorrow.
       memory retrieval (local): intent = study → "study: 19:00-21:00" injected into the prompt
Agent: Scheduled 'Study session' on 2026-03-03 from 19:00 to 21:00.     tool: create_schedule   (1 LLM call)
```

**2. Changing a preference**

```
User:  From now on, I prefer studying in the morning, 8 AM to 10 AM.
Agent: Updated preference: study = 08:00-10:00 (was 19:00-21:00).      m1 superseded by m2      (1 LLM call)

[new session]
User:  Book a study session on Friday.
Agent: Scheduled 'Study session' on 2026-03-06 from 08:00 to 10:00.                             (1 LLM call)
```

The static-memory agent (B2) answers the change with "'study' is already stored; stored preferences cannot be changed" and keeps booking the evening.

**3. Task priorities**

```
User:  Mark my work tasks as high priority.
User:  Add a task: finish the client report by Thursday.
Agent: Added task 'finish the client report' due 2026-03-05 (high priority).
```

**4. Comparing the methods**

Run the benchmark (`python main.py evaluate --cases 10`) and open the **Experiments** tab of the web app to compare B1, B2 and LitePersonal and to replay each test case.

## Screenshots

![Live agent tab: chat, agent action timeline, memory, calendar and tasks](images/screenshot-live.png)

The **Live agent** tab, here running on the offline mock model (with a key it runs on Gemini). Left: the chat, each turn in a new session. Middle: the steps of the selected turn (memory retrieval with scores, LLM call with tokens, tool call and result). Right: memory (superseded items struck through), calendar, tasks and the session's cost.

![Experiments tab: results per method, chart by phase and case replay](images/screenshot-experiments.png)

The **Experiments** tab, showing the real Gemini run: a summary card per method, the results table, preference accuracy by phase, and a replay of each test case.
