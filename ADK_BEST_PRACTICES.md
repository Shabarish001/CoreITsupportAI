# Google ADK Best Practices & Architecture Guide

This document serves as a comprehensive guide to building production-ready Agentic AI systems using the Google Agent Development Kit (ADK). It is based on an analysis of the `agent-development-kit-crash-course` patterns.

## 1. Core Architecture Components

A robust ADK application consists of four main layers:
1.  **Agents**: The decision-making entities (`Agent`, `LlmAgent`).
2.  **Session Service**: Manages state and persistence (`InMemorySessionService`, `DatabaseSessionService`).
3.  **Runners**: The execution engine that binds agents to sessions.
4.  **Tools**: The capabilities provided to agents.

## 2. Agent Definition

### Basic Agent
Use `Agent` or `LlmAgent`. Define clear instructions.

```python
from google.adk.agents import Agent

root_agent = Agent(
    name="my_agent",
    model="gemini-2.0-flash",
    description="A helpful assistant",
    instruction="You are a helpful assistant. User name is: {user_name}",
)
```

### Structured Outputs
Use Pydantic models to enforce strict output formats, crucial for integration with other systems.

```python
from google.adk.agents import LlmAgent
from pydantic import BaseModel, Field

class EmailContent(BaseModel):
    subject: str = Field(description="Email subject")
    body: str = Field(description="Email body")

root_agent = LlmAgent(
    name="email_writer",
    model="gemini-2.0-flash",
    instruction="Generate an email based on the request.",
    output_schema=EmailContent,
    output_key="email_data"
)
```

## 3. State Management & Persistence

### Session Services
*   **Development**: Use `InMemorySessionService` for fast prototyping.
*   **Production**: Use `DatabaseSessionService` with a proper database (PostgreSQL, SQLite).

```python
from google.adk.sessions import DatabaseSessionService

# Use a SQLAlchemy-compatible connection string
db_url = "postgresql+asyncpg://user:pass@localhost/dbname" 
# or "sqlite:///./production.db"
session_service = DatabaseSessionService(db_url=db_url)
```

### Initializing & Retrieving Sessions
Always check for an existing session before creating a new one to maintain context.

```python
APP_NAME = "EnterpriseIT"
USER_ID = "user_123"

# 1. Check for existing session
existing = session_service.list_sessions(app_name=APP_NAME, user_id=USER_ID)

if existing and existing.sessions:
    session_id = existing.sessions[0].id
else:
    # 2. Create new session with initial state
    new_session = session_service.create_session(
        app_name=APP_NAME, 
        user_id=USER_ID,
        state={"user_name": "Alice", "ticket_history": []}
    )
    session_id = new_session.id
```

## 4. Multi-Agent Orchestration

The "Router" or "Manager" pattern is the standard for complex applications. A root agent delegates tasks to specialized sub-agents.

```python
from google.adk.agents import Agent
from .sub_agents.network import network_agent
from .sub_agents.database import db_agent

root_agent = Agent(
    name="it_manager",
    model="gemini-2.0-flash",
    instruction="""
    You are an IT Manager. Delegate tasks to the appropriate specialist:
    - Network issues -> network_agent
    - Database issues -> db_agent
    """,
    sub_agents=[network_agent, db_agent]
)
```

## 5. Observability with Callbacks

Use callbacks for logging, metrics, and auditing. This is critical for enterprise compliance.

```python
from google.adk.agents.callback_context import CallbackContext

def audit_log_callback(context: CallbackContext):
    state = context.state
    agent_name = context.agent.name
    print(f"[AUDIT] Agent {agent_name} started processing. State: {state}")
    return None

root_agent = Agent(
    ...,
    before_agent_callback=audit_log_callback
)
```

## 6. Execution Pattern (Runner)

The `Runner` orchestrates the flow.

```python
from google.adk.runners import Runner

runner = Runner(
    agent=root_agent,
    app_name=APP_NAME,
    session_service=session_service
)

# Execute
response = await runner.run_async(
    session_id=session_id, 
    user_input="My internet is down"
)
```

## 7. Recommended Project Structure

```
backend/
├── app/
│   ├── agents/
│   │   ├── root_agent.py
│   │   ├── sub_agents/
│   │   │   ├── network/
│   │   │   └── database/
│   ├── tools/
│   │   └── enterprise_tools.py
│   ├── main.py (FastAPI or CLI entry point)
│   └── database.py (SessionService setup)
├── .env
└── requirements.txt
```
