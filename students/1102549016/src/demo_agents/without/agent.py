"""Demo step 1: a plain Google ADK agent. It answers from memory."""
import os

from gorilla_adk.agents import plain_agent
from gorilla_adk.config import model_name
from gorilla_adk.models import make_model

root_agent = plain_agent(make_model(os.environ.get("GORILLA_MODEL") or model_name()))
