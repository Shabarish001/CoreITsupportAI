import os
from pathlib import Path

from google.adk.agents import Agent

try:
    from .agents.credentials_agent import build_credentials_agent
    from .agents.software_update_agent import build_software_update_agent
    from .agents.vpn_agent import build_vpn_agent
except ImportError:
    import sys
    from pathlib import Path as _Path

    sys.path.insert(0, str(_Path(__file__).resolve().parent))
    from agents.credentials_agent import build_credentials_agent
    from agents.software_update_agent import build_software_update_agent
    from agents.vpn_agent import build_vpn_agent


def _load_system_prompt() -> str:
    root = Path(__file__).resolve().parents[3]
    prompt_path = root / "agent.md"
    try:
        return prompt_path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return "SYSTEM PROMPT NOT FOUND. Please add agent.md at repo root."


SYSTEM_PROMPT = _load_system_prompt()
MODEL_NAME = os.getenv("ADK_MODEL", "gemini-2.0-flash-001")

root_agent = Agent(
    name="antea_root",
    model=MODEL_NAME,
    instruction=SYSTEM_PROMPT,
    sub_agents=[
        build_vpn_agent(MODEL_NAME),
        build_software_update_agent(MODEL_NAME),
        build_credentials_agent(MODEL_NAME),
    ],
)
