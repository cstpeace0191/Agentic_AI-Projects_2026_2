"""The three versions compared in the experiment."""
from google.adk.agents import BaseAgent, LlmAgent
from google.genai import types

from gorilla_adk.catalog import Catalog
from gorilla_adk.framework import STATE_ANSWER, gorilla_framework
from gorilla_adk.rules import RULES
from gorilla_adk.schema import ApiCallAnswer

VERSIONS = ("without", "search", "full")


def plain_agent(model, temperature: float = 0.0) -> LlmAgent:
    """A plain ADK agent: the shared RULES, no tools, no checker."""
    return LlmAgent(name="k8s_api_agent", model=model, instruction=RULES,
                    output_schema=ApiCallAnswer, output_key=STATE_ANSWER,
                    generate_content_config=types.GenerateContentConfig(temperature=temperature))


def build_agent(version: str, model, catalog: Catalog, registry: dict, settings: dict) -> BaseAgent:
    if version not in VERSIONS:
        raise ValueError(f"unknown version {version!r}; choose one of {VERSIONS}")
    agent = plain_agent(model, settings["temperature"])
    if version == "without":
        return agent
    return gorilla_framework(agent, catalog, registry, check=(version == "full"),
                             max_searches=settings["max_searches"],
                             max_retries=settings["max_retries"], top_k=settings["top_k"])
