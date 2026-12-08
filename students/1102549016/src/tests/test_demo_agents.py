"""adk web must find the three demo agents (no model call is made)."""
import inspect

from google.adk.cli.utils.agent_loader import AgentLoader

from gorilla_adk.agents import build_agent, plain_agent
from gorilla_adk.catalog import Catalog, load_apis, load_registry
from gorilla_adk.config import ROOT, load_settings
from gorilla_adk.framework import CheckedAgent, gorilla_framework
from gorilla_adk.models import make_model


def test_adk_web_loads_demo_agents(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "not-a-real-key")
    monkeypatch.delenv("GORILLA_WITHHOLD", raising=False)
    loader = AgentLoader(str(ROOT / "demo_agents"))
    assert not loader.load_agent("without").tools
    assert {t.__name__ for t in loader.load_agent("search_only").tools} == {"search_k8s_apis"}
    assert isinstance(loader.load_agent("with_framework"), CheckedAgent)


def shape(agent):
    """What the model sees and what the framework does, without object identities."""
    if isinstance(agent, CheckedAgent):
        return ("checked", agent.max_retries, shape(agent.sub_agents[0]))
    return (agent.name, agent.instruction, sorted(t.__name__ for t in agent.tools),
            agent.generate_content_config.temperature, agent.output_schema, agent.output_key)


def test_demo_agents_match_the_counted_versions(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "not-a-real-key")
    monkeypatch.delenv("GORILLA_WITHHOLD", raising=False)
    s = load_settings()
    defaults = inspect.signature(gorilla_framework).parameters   # the demo relies on these defaults
    assert [defaults[k].default for k in ("max_searches", "max_retries", "top_k")] == \
        [s["max_searches"], s["max_retries"], s["top_k"]]
    assert inspect.signature(plain_agent).parameters["temperature"].default == s["temperature"]
    loader = AgentLoader(str(ROOT / "demo_agents"))
    model = make_model(s["model"])
    for demo, version in (("without", "without"), ("search_only", "search"), ("with_framework", "full")):
        counted = build_agent(version, model, Catalog(load_apis()), load_registry(), s)
        assert shape(loader.load_agent(demo)) == shape(counted), demo
