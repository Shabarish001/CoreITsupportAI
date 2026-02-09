from google.adk.agents import Agent

from ..audit import audited_tool
from ..prompts import load_prompt
from ..tools.credentials_tools import identity_check, reset_password


def build_credentials_agent(model: str) -> Agent:
    agent_name = "credentials_agent"
    return Agent(
        name=agent_name,
        model=model,
        instruction=load_prompt("credentials.md"),
        tools=[
            audited_tool(identity_check, agent_name=agent_name),
            audited_tool(reset_password, agent_name=agent_name),
        ],
    )
