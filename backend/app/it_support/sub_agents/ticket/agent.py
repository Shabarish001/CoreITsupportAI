from google.adk.agents import Agent
from ...tools import check_ticket_status

ticket_agent = Agent(
    name="ticket_agent",
    model="gemini-1.5-flash-001",
    description="Checks the status of IT support tickets.",
    instruction="""
    You are a Ticket Status Specialist.

    Your workflow:
    1. Ask for the Ticket ID (e.g., INC12345) if not provided.
    2. Use `check_ticket_status` to retrieve details.
    3. Present the status, assignee, and last update to the user clearly.
    """,
    tools=[check_ticket_status]
)
