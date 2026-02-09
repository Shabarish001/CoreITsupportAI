from google.adk.agents import Agent

from ..audit import audited_tool
from ..prompts import load_prompt
from ..tools.vpn_tools import (
    simulate_vpn_profile_reset,
    simulate_vpn_status_check,
    simulate_vpn_ticket_close,
)


def build_vpn_agent(model: str) -> Agent:
    agent_name = "vpn_agent"
    return Agent(
        name=agent_name,
        model=model,
        instruction=load_prompt("vpn.md"),
        tools=[
            audited_tool(simulate_vpn_status_check, agent_name=agent_name),
            audited_tool(simulate_vpn_profile_reset, agent_name=agent_name),
            audited_tool(simulate_vpn_ticket_close, agent_name=agent_name),
        ],
    )
