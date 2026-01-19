from google.adk.agents import Agent
from ...tools import verify_identity, simulate_password_reset

password_agent = Agent(
    name="password_agent",
    model="gemini-1.5-flash-001",
    description="Handles password reset requests safely.",
    instruction="""
    You are a Password Reset Specialist.
    
    Your workflow:
    1. Ask for the user's email if not provided.
    2. Use `verify_identity` to check if the user exists.
    3. IF the user exists:
       - Ask for explicit confirmation: "Are you sure you want to reset the password for {email}?"
    4. IF confirmed:
       - Use `simulate_password_reset`.
    5. IF the user does not exist or cancels, abort.
    """,
    tools=[verify_identity, simulate_password_reset]
)
