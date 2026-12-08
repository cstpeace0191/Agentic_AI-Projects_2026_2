"""Demo step 2: the same plain agent plus our framework, in one line."""
import os

from gorilla_adk.agents import plain_agent
from gorilla_adk.catalog import Catalog
from gorilla_adk.config import model_name
from gorilla_adk.framework import gorilla_framework
from gorilla_adk.models import make_model

agent = plain_agent(make_model(os.environ.get("GORILLA_MODEL") or model_name()))
root_agent = gorilla_framework(agent, Catalog.from_env())     # <- our framework
