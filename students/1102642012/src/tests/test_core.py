import asyncio
import random
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "demo")]

from google.adk.agents import BaseAgent, LlmAgent  # noqa: E402

from data.scenario import TEST, VAL  # noqa: E402
from mass import Config, MassSearch  # noqa: E402
from mass.blocks import build_workflow  # noqa: E402
from mass.llm import MockLlm, Runtime  # noqa: E402
from mass.memory import EvalCache  # noqa: E402
from mass.optimization import keep_probs, sample_configs  # noqa: E402
from mass.tools import build_evidence  # noqa: E402
from mass.verification.verifier import format_checks  # noqa: E402

CFGS = [Config(), Config(aggregate=3), Config(reflect=2), Config(debate=2), Config(summarize=1, tools=1, reflect=1, debate=1)]


def leaves(a):
    return [a] if not getattr(a, "sub_agents", None) else [l for s in a.sub_agents for l in leaves(s)]


def test_agent_count_matches_tree():
    for c in CFGS:
        root, _, graph = build_workflow(c, {r: "x" for r in ["summarizer", "predictor", "critic", "refiner", "debator", "aggregator"]},
                                        MockLlm(), Runtime("mock").gen_config())
        assert len(leaves(root)) == c.n_agents, c.label
        assert len(graph["nodes"]) == c.n_agents + 1    # + input node


def test_config_canonical_ids():
    assert Config(debate=1, aggregate=1).id == Config(debate=1, aggregate=3).id


def test_keep_probs_best_always_kept():
    p = keep_probs({"summarize": 1.0, "tools": 1.02, "reflect": 1.2, "debate": 1.3, "aggregate": 1.1})
    assert p["debate"]["keep"] == 1.0 and all(v["keep"] >= 0.35 for v in p.values())


def test_sampling_respects_budget_and_uniqueness():
    probs = {d: {"keep": 1.0} for d in ["summarize", "tools", "reflect", "debate", "aggregate"]}
    out = sample_configs(probs, 8, random.Random(1), budget=8)
    assert all(c.n_agents <= 8 for c in out) and len({c.id for c in out}) == len(out)


def test_evidence_tool():
    ev = build_evidence(VAL[0]["feedback"])
    assert "payment/billing" in ev and "praise" in ev.lower()


def test_eval_cache(tmp_path):
    c = EvalCache(tmp_path / "c.json")
    k = EvalCache.key("m", "id", {"predictor": "p"}, ["predictor"], "item")
    assert c.get(k) is None
    c.put(k, 0.5); c.flush()
    assert EvalCache(tmp_path / "c.json").get(k) == 0.5


def test_format_checks():
    assert format_checks("1. a fix\n2. b action\n3. c recommend " + "x" * 200)["has_numbered_list"]


def test_end_to_end_mock(tmp_path):
    events = []

    async def emit(e):
        events.append(e)
    asyncio.run(MassSearch(emit, VAL[:1], TEST, n_topologies=3, memory_dir=tmp_path, use_cache=True).run(VAL[0]["feedback"]))
    types = [e["type"] for e in events]
    assert types[0] == "start" and types[-1] == "final"
    assert {"influence", "candidate", "selected", "prompt"} <= set(types)
    final = events[-1]
    assert final["verification"]["passed"] and final["telemetry"]["calls"] > 0
    # second run with cache: far fewer LLM calls
    ev2 = []

    async def emit2(e):
        ev2.append(e)
    asyncio.run(MassSearch(emit2, VAL[:1], TEST, n_topologies=3, memory_dir=tmp_path, use_cache=True, warm_start=True).run(VAL[0]["feedback"]))
    assert ev2[-1]["telemetry"]["cache"]["hits"] > 0
