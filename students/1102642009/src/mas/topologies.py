"""The MAS topology from the paper, instantiated for math word problems.

``HIERARCHICAL`` is MASPO's "Hierarchical MAS" baseline (Appendix D):
an Analyzer breaks the problem down in detail (a single reflector-style
agent, not a plan-then-critique chain), then three independent
specialist Predictors solve it by different methods in parallel, and
an Aggregator reconciles them into the final answer -- "agent-based
solutions for different ... tasks in the first layer, followed by an
aggregation agent in the second layer".
"""

from __future__ import annotations

from .topology import AgentRole, Topology

HIERARCHICAL = Topology(
    name="hierarchical",
    agent_order=[
        "analyzer",
        "specialist_algebra",
        "specialist_arithmetic",
        "specialist_sanity",
        "aggregator",
    ],
    predecessors={
        "analyzer": [],
        "specialist_algebra": ["analyzer"],
        "specialist_arithmetic": ["analyzer"],
        "specialist_sanity": ["analyzer"],
        "aggregator": ["specialist_algebra", "specialist_arithmetic", "specialist_sanity"],
    },
    parallel_groups=[
        ["analyzer"],
        ["specialist_algebra", "specialist_arithmetic", "specialist_sanity"],
        ["aggregator"],
    ],
    final_agent="aggregator",
    default_prompts={
        "analyzer": (
            "You are the Problem Analyzer in a multi-agent math reasoning "
            "system. Read the question carefully and produce a detailed "
            "analysis for the specialists who will solve it: identify what is "
            "being asked, list every given quantity and constraint, call out "
            "any hidden traps, edge cases, or easy-to-miss conditions "
            "(boundary effects, exceptions, off-by-one issues), and lay out "
            "the key relationships or formulas needed. Do not compute the "
            "final answer yourself -- just produce the analysis.\n\n"
            "Question: {question}\n\n"
            "Detailed analysis:"
        ),
        "specialist_algebra": (
            "You are the Algebraic Specialist in a multi-agent math reasoning "
            "system. Using the analysis below, solve the problem by setting "
            "up and solving explicit equations or formulas. Show your "
            "work.\n\n"
            "Question: {question}\n"
            "Analysis:\n{analyzer_output}\n\n"
            "Reasoning:"
        ),
        "specialist_arithmetic": (
            "You are the Arithmetic Specialist in a multi-agent math reasoning "
            "system. Using the analysis below, solve the problem with direct "
            "step-by-step numeric computation or simulation (e.g. track "
            "quantities one step at a time) rather than algebra. Show your "
            "work.\n\n"
            "Question: {question}\n"
            "Analysis:\n{analyzer_output}\n\n"
            "Reasoning:"
        ),
        "specialist_sanity": (
            "You are the Sanity-Check Specialist in a multi-agent math "
            "reasoning system. Using the analysis below, pay special "
            "attention to the traps and edge cases it flagged, re-read the "
            "problem carefully for anything the analysis may have missed, "
            "then give your own best solution.\n\n"
            "Question: {question}\n"
            "Analysis:\n{analyzer_output}\n\n"
            "Reasoning:"
        ),
        "aggregator": (
            "You are the Aggregator in a multi-agent math reasoning system. "
            "Three independent specialists solved the same problem using "
            "different methods, guided by the same problem analysis. Compare "
            "their solutions, resolve any disagreement by re-checking the "
            "problem yourself, and give the definitive final answer.\n\n"
            "Question: {question}\n"
            "Analysis:\n{analyzer_output}\n\n"
            "Algebraic specialist's solution:\n{specialist_algebra_output}\n\n"
            "Arithmetic specialist's solution:\n{specialist_arithmetic_output}\n\n"
            "Sanity-check specialist's solution:\n{specialist_sanity_output}\n\n"
            "Final comparison and answer. Show your final answer wrapped in "
            "<answer></answer> tags, with no extra text inside the tags -- "
            "a bare number or fraction only, matching the question's own "
            "expected-answer style exactly: no units, no words, no labels. "
            "Write fractions as numerator/denominator (never use LaTeX "
            "fraction notation), and never use commas as thousands "
            "separators (write 270725, not 270,725). For example: "
            "<answer>42</answer>, <answer>4.4</answer>, or "
            "<answer>5/12</answer> -- never <answer>4.4 hours</answer> or "
            "<answer>x = 42</answer>."
        ),
    },
    roles={
        "analyzer": AgentRole("\U0001F50D", "Problem Analyzer", "Breaks down the problem, flags traps & key relationships"),
        "specialist_algebra": AgentRole("\U0001F9EE", "Algebra Specialist", "Solves via explicit equations/formulas"),
        "specialist_arithmetic": AgentRole("\U0001F522", "Arithmetic Specialist", "Solves via direct step-by-step computation"),
        "specialist_sanity": AgentRole("\U0001F50E", "Sanity-Check Specialist", "Hunts for traps, edge cases & off-by-one errors"),
        "aggregator": AgentRole("✅", "Aggregator", "Compares all three & emits the final answer"),
    },
)

TOPOLOGIES = {"hierarchical": HIERARCHICAL}


def get_topology(name: str) -> Topology:
    try:
        return TOPOLOGIES[name]
    except KeyError as exc:
        raise ValueError(f"Unknown topology {name!r}; choose from {list(TOPOLOGIES)}") from exc
