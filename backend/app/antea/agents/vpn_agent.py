from google.adk.agents import Agent

from ..audit import audited_tool
from ..prompts import load_prompt
from ..tools.rag_tools import rag_retrieve


def build_vpn_agent(model: str) -> Agent:
    agent_name = "vpn_agent"
    return Agent(
        name=agent_name,
        model=model,
        instruction=load_prompt("vpn.md"),
        tools=[
            audited_tool(rag_retrieve, agent_name=agent_name),
        ],
    )
