# CoreIT ADK Web Demo

This is a minimal ADK Web demo that uses the system prompt in `agent.md`.

## Run locally

1) Activate your virtual environment.

2) Launch the ADK Web UI (use the repo `backend/` directory, not `backend/venv`):

```bash
adk web --host 127.0.0.1 --port 8000 backend
```

Open `http://127.0.0.1:8000` and try: "my password forgot".

## Notes

- The agent is defined in `backend/app/antea/agent.py`.
- The system prompt is loaded from `agent.md` at runtime.
- All actions are simulated and must be confirmed before execution.

## Slack bot

Set the required env vars in `.env` or your shell:

- `SLACK_BOT_TOKEN`
- `SLACK_APP_TOKEN`
- Entra + SMTP variables used by the Graph/email services

Run the Socket Mode bot:

```bash
python3 -m backend.app.antea.integrations.slack_bot
```

Health check:

- DM the bot with `health` or `/health` and expect `ok`.

## API quick test

Start the API from `backend/`:

```bash
python -m uvicorn app.main:app --reload
```

Identity check:

```bash
curl -X POST http://127.0.0.1:8000/identity-check \
  -H "Content-Type: application/json" \
  -d '{"email":"user@company.com"}'
```

Password reset:

```bash
curl -X POST http://127.0.0.1:8000/reset-password \
  -H "Content-Type: application/json" \
  -d '{"email":"user@company.com"}'
```


## Vertex RAG Tests

Required env vars (set in `.env` or via ADC):
- `GOOGLE_CLOUD_PROJECT`
- `GOOGLE_CLOUD_REGION`
- `VERTEX_INDEX_ENDPOINT_ID`
- `VERTEX_DEPLOYED_INDEX_ID`
- `VERTEX_PUBLIC_ENDPOINT_DOMAIN`
- `VERTEX_EMBED_MODEL` (optional, defaults to `text-embedding-004`)

Smoke test (single query):
```bash
python scripts/test_vertex_rag_smoke.py
```

Scenario test (3 queries + PASS/FAIL):
```bash
python scripts/test_vertex_rag_scenarios.py
```
