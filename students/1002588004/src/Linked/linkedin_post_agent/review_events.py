"""Validated reviewer output for ADK chat and chart events."""
from google.adk.agents import LlmAgent


class ReviewMessage(str):
    """Display text with the review agent that produced the validated result."""

    def __new__(cls, agent: LlmAgent | None, text: str, *, state_delta=None, chart=None):
        message = super().__new__(cls, text)
        message.author = agent.name if agent else None
        message.state_delta = state_delta or {}
        message.chart = chart
        return message
