"""ADK graph node and dispatch keys for the parallel reviewers."""
from google.adk.agents import ParallelAgent

from .reader import reader_agent
from .utility import utility_agent
from .company_review import company_review_agent


REVIEW_AGENTS = {
    "privacy_review": reader_agent,
    "topic_review": utility_agent,
    "company_review": company_review_agent,
}

parallel_review = ParallelAgent(
    name="ParallelReview",
    sub_agents=list(REVIEW_AGENTS.values()),
    description="Reader checks identity clues. YB projects add a public-fact Utility check and CompanyReview.",
)
