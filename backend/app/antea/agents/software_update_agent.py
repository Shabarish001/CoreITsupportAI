from google.adk.agents import Agent

from ..audit import audited_tool
from ..prompts import load_prompt
from ..tools.software_update_tools import (
    simulate_update_check,
    simulate_update_install,
    simulate_update_ticket_close,
)


def build_software_update_agent(model: str) -> Agent:
    agent_name = "software_update_agent"
    return Agent(
        name=agent_name,
        model=model,
        instruction=load_prompt("software_update.md"),
        tools=[
            audited_tool(simulate_update_check, agent_name=agent_name),
            audited_tool(simulate_update_install, agent_name=agent_name),
            audited_tool(simulate_update_ticket_close, agent_name=agent_name),
        ],
    )
