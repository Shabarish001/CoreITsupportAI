from fastapi import FastAPI
from backend.app.api.routes import agent_chat
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="ITsupportAI Backend")

app.include_router(agent_chat.router, prefix="/api/v1")

@app.get("/health")
def health_check():
    return {"status": "ok"}
