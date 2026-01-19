from google.adk.agents import Agent
from .sub_agents.password.agent import password_agent
from .sub_agents.ticket.agent import ticket_agent
from .tools import log_audit_event

root_agent = Agent(
    name="it_support_manager",
    model="gemini-1.5-flash-001",
    description="Root IT Support Orchestrator",
    instruction="""
    You are the IT Support Manager.
    
    Your goal is to route the user's request to the correct specialist.
    
    - For password issues -> Delegate to `password_agent`
    - For ticket status -> Delegate to `ticket_agent`
    - For anything else -> Politely explain you can only help with passwords and tickets.

    ALWAYS ensure `log_audit_event` is called after a sub-agent completes a transaction.
    """,
    sub_agents=[password_agent, ticket_agent],
    tools=[log_audit_event]
)
