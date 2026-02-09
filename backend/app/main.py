from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

from .gcp import init_vertex  # noqa: E402
from .routes.identity import router as identity_router  # noqa: E402

app = FastAPI()
app.include_router(identity_router)


@app.on_event("startup")
def initialize_services() -> None:
    init_vertex()


@app.get("/")
def health_check() -> dict:
    return {"status": "ok"}
