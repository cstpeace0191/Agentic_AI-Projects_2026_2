
from google.adk.agents import Agent

from .tools.get_data import get_engine_data_json
from .tools.predict_rul import predict_engine_rul
from .tools.safe_stop_engine import safe_stop_engine
from .tools.check_temperature import check_engine_temperature

from .tools.manage_approvals import (
    show_pending_approvals,
    approve_shutdown,
    reject_shutdown
)

from .memory.memory_manager import get_engine_history_context

from .tools.maintanance import (
    suggest_maintenance_action,
    schedule_maintenance_task,
    assign_maintenance_staff,
    estimate_maintenance_cost
)

from .prompts import (
    root_agent_instruction,
    root_agent_description,
    data_agent_instruction,
    data_agent_description,
    maintenance_agent_instruction,
    maintenance_agent_description
)


# Data Agent
data_agent = Agent(
    name="data_agent",
    model="gemini-3.5-flash-lite",
    instruction=data_agent_instruction(),
    description=data_agent_description(),
    tools=[
        get_engine_data_json,
        predict_engine_rul,
        get_engine_history_context,
        check_engine_temperature
    ]
)


# Maintenance Agent
maintenance_agent = Agent(
    name="maintenance_agent",
    model="gemini-3.5-flash-lite",
    instruction=maintenance_agent_instruction(),
    description=maintenance_agent_description(),
    tools=[
        suggest_maintenance_action,
        estimate_maintenance_cost,
        assign_maintenance_staff,
        schedule_maintenance_task
    ]
)


# Root Agent
root_agent = Agent(
    name="root_agent",
    model="gemini-3.5-flash-lite",
    instruction=root_agent_instruction(),
    description=root_agent_description(),
    tools=[
        safe_stop_engine,
        show_pending_approvals,
        approve_shutdown,
        reject_shutdown
    ],
    sub_agents=[
        data_agent,
        maintenance_agent
    ]
)
