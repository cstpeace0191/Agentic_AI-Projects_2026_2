"""Config -> real ADK agent tree (+ UI graph). Block order is fixed: summarize, tools, predict, reflect, debate, aggregate."""
from __future__ import annotations

from google.adk.agents import LlmAgent, ParallelAgent, SequentialAgent
from google.adk.agents.readonly_context import ReadonlyContext
from google.genai import types

from ..config import Config
from ..tools import ToolAgent
from .graph import Graph


def _provider(role: str, prompts: dict, reads: list[tuple[str, str]], name: str = ""):
    """ADK InstructionProvider (callable): braces inside evolved prompts are never treated as state templates."""
    def f(ctx: ReadonlyContext) -> str:
        body = "\n\n".join(f"[{title}]\n{ctx.state.get(key, '')}" for title, key in reads)
        return f"ROLE: {role}\nAGENT: {name}\n{prompts[role]}\n\n### Input\n{body}"
    return f


def build_workflow(cfg: Config, prompts: dict, model, gen_config: types.GenerateContentConfig):
    """Return (root agent, state key of the final brief, graph dict)."""
    g, W, steps = Graph(), cfg.width, []

    def agent(name, role, reads, out):
        return LlmAgent(name=name, model=model, instruction=_provider(role, prompts, reads, name), output_key=out,
                        include_contents="none", generate_content_config=gen_config)

    ctx = "feedback"
    if cfg.summarize:
        steps.append(agent("summarizer", "summarizer", [("Raw feedback", "feedback")], "context"))
        g.add([("summarizer", "Summarizer", "SUMMARIZE", "sequential")], "full", "Summarize")
        g.explain.append("A summarizer first condenses the raw feedback.")
        ctx = "context"
    extra = []
    if cfg.tools:
        steps.append(ToolAgent(name="feedback_tools"))
        g.add([("feedback_tools", "Feedback tools", "TOOL (no LLM)", "tool")], "full", "Tools")
        g.explain.append("A deterministic tool tags every line (category, severity) and hands the evidence to the analysts.")
        extra = [("Tool evidence", "evidence")]

    par = [agent(f"predictor_{i + 1}", "predictor", [("Feedback", ctx)] + extra, f"a0_{i}") for i in range(W)]
    steps.append(par[0] if W == 1 else ParallelAgent(name="predictors", sub_agents=par))
    g.add([(f"predictor_{i + 1}", f"Predictor {i + 1}" if W > 1 else "Predictor", "PREDICT",
            "parallel" if W > 1 else "sequential") for i in range(W)], "full", "Parallel analysts" if W > 1 else "Predict")
    g.explain.append(f"{W} analysts draft a brief independently, in parallel." if W > 1 else "One analyst drafts the brief.")
    cur = [f"a0_{i}" for i in range(W)]
    grp = "parallel" if W > 1 else "sequential"

    for r in range(1, cfg.reflect + 1):
        chains, new = [], []
        for i in range(W):
            crit = agent(f"critic_r{r}_{i + 1}", "critic", [("Feedback", ctx), ("Draft brief", cur[i])] + extra, f"crit_{r}_{i}")
            ref = agent(f"refiner_r{r}_{i + 1}", "refiner",
                        [("Feedback", ctx), ("Draft brief", cur[i]), ("Critique", f"crit_{r}_{i}")], f"ref_{r}_{i}")
            chains.append(SequentialAgent(name=f"reflect_r{r}_{i + 1}", sub_agents=[crit, ref]))
            new.append(f"ref_{r}_{i}")
        steps.append(chains[0] if W == 1 else ParallelAgent(name=f"reflect_round_{r}", sub_agents=chains))
        sfx = lambda i: f".{i + 1}" if W > 1 else ""
        g.add([(f"critic_r{r}_{i + 1}", f"Critic r{r}{sfx(i)}", "REFLECT", grp) for i in range(W)], "zip", f"Reflect round {r}")
        g.add([(f"refiner_r{r}_{i + 1}", f"Refiner r{r}{sfx(i)}", "REVISE", grp) for i in range(W)], "zip", f"Reflect round {r}")
        g.explain.append(f"Reflect round {r}: each draft is critiqued, then rewritten by a refiner.")
        cur = new

    for r in range(1, cfg.debate + 1):
        reads = [("Feedback", ctx)] + [(f"Analyst {j + 1} brief", cur[j]) for j in range(W)]
        ds = [agent(f"debator_r{r}_{i + 1}", "debator", reads, f"deb_{r}_{i}") for i in range(W)]
        steps.append(ParallelAgent(name=f"debate_round_{r}", sub_agents=ds))
        g.add([(f"debator_r{r}_{i + 1}", f"Debator r{r}.{i + 1}", "DEBATE", "parallel") for i in range(W)], "full", f"Debate round {r}")
        g.explain.append(f"Debate round {r}: every agent reads ALL other agents' answers and revises its own.")
        cur = [f"deb_{r}_{i}" for i in range(W)]

    final = cur[0]
    if W > 1:
        reads = [("Feedback", ctx)] + [(f"Analyst {j + 1} brief", cur[j]) for j in range(W)] + extra
        steps.append(agent("aggregator", "aggregator", reads, "brief"))
        g.add([("aggregator", "Aggregator", "AGGREGATE", "final")], "full", "Aggregate")
        g.explain.append("An aggregator merges all answers into the final brief.")
        final = "brief"
    else:
        g.mark_final()
    return SequentialAgent(name="mass_workflow", sub_agents=steps), final, g.export()
