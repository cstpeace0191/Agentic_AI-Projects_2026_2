"""MASS (arXiv:2502.02533) on Google ADK — core library. Scenario-agnostic; the demo lives in /demo."""
from .config import Config, DIMS, MAX_AGENTS
from .search import MassSearch

__all__ = ["Config", "DIMS", "MAX_AGENTS", "MassSearch"]
