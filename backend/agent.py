from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from app.antea.agent import root_agent  # noqa: E402

__all__ = ["root_agent"]
