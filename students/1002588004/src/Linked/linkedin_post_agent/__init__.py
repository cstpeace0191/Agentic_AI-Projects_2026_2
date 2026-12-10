"""
LinkedIn Post Generator Agent Package

This package provides a LinkedIn post generator system with automated review and feedback.
It uses a loop agent for iterative refinement until quality requirements are met.
"""

__all__ = ["root_agent"]


def __getattr__(name):
    # CLI imports can supply their own limits without constructing the ADK Web graph.
    if name == "root_agent":
        from .agent import root_agent
        return root_agent
    raise AttributeError(name)
