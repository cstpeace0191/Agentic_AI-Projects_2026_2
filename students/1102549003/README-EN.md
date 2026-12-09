# Ticklab · From agent debate to paper fills

Agentic AI term project · Student ID **1102549003** · [한국어](README-KR.md)

When a buy specialist sees an entry and a sell specialist argues for waiting, what evidence survives the debate? Ticklab records their proposals and rebuttals, the strategist’s decision and the quantities that subsequent quotes can fill. It runs a local paper market for Korean and US equities.

## Quick start

Install Python 3.12. From the cloned repository, run the following commands. The first launch needs internet access to install dependencies.

```sh
cd students/1102549003
python3.12 execution_files/run.py
```

On Windows use `py -3.12 execution_files/run.py`. Open the English sample dashboard, select **US → NVIDIA**, buy one paper share and check **Accounts → Manual trading**. Quotes, charts, manual orders and target-price rules work without credentials. [English sample dashboard](http://127.0.0.1:8768/home?data=sample&lang=en)

To run the three AI features with sample data, copy `src/.env.example` to `src/.env` and set `OPENAI_API_KEY`. If that file already exists, edit it in place. Restart the server after changing the file, then open the strategy desk. [English sample strategy desk](http://127.0.0.1:8768/council?data=sample&lang=en)

## Agent workflows

| Feature | Decision and output |
|---|---|
| Automated trading | Technical and order-flow analysts review a snapshot. Buy and sell specialists propose and challenge a plan. The strategist decides, and the server validates the plan and matches eligible orders against subsequent quotes. |
| Timed intraday session | One dedicated role uses closed minute bars, quotes, the session budget and time remaining to choose a side and percentage. |
| Company research | Technical, flow and information analysts contribute evidence. The strategist assembles a PDF with dated sources. |

The same seven role skills run with Toss or sample data. AI features require the operator’s OpenAI API key. Each feed has separate manual, automated and intraday portfolios, backed by local SQLite ledgers.

## Evaluation and files

All 36 included regression tests passed. They exercise role instructions, order validation, account isolation and PDF generation using controlled market and model inputs. Market performance and real-world fill quality are outside the evaluation.

| Deliverable | Location |
|---|---|
| Source and dependencies | [src](src/) · [requirements.txt](src/requirements.txt) |
| Launcher | [run.py](execution_files/run.py) |
| Documentation in Korean | [First run and API keys](docs/run.md) · [Three feature walkthroughs](docs/features.md) · [Architecture, agents and skills](docs/architecture.md) · [Folder and file guide](docs/source-map.md) · [Setup and tests](docs/build.md) · [References](docs/references.md) |
| Final slides | [PowerPoint](presentation/1102549003_final.pptx) · [PDF](presentation/1102549003_final.pdf) |
| Other files | [others](others/) |
