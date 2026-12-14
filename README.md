# Magicpin Vera AI Bot

Vera is a FastAPI backend for context-aware merchant and customer conversations. It accepts versioned context updates, selects eligible triggers, and returns WhatsApp-style messages without performing external actions.

## Features

- Category, merchant, customer, and trigger context storage.
- Idempotent context updates and stale-version rejection.
- Urgency-based trigger selection, expiry checks, suppression, and consent checks.
- Stateful replies with duplicate-turn handling, intent detection, opt-out, and auto-reply detection.
- Gemini message generation with a deterministic fallback.
- Health, metadata, and teardown endpoints.

## Technology

Python, FastAPI, Pydantic, and optional Gemini API access over HTTP. State is held in memory.

## Project structure

```text
main.py
config.py
routes/       API endpoints
schemas/      Request and response models
services/     Context, trigger, conversation, intent, and AI logic
storage/      In-memory state
utils/        Shared validation and helpers
tests/        Endpoint and behavior tests
```

## Local installation

PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn main:app --reload
```

## Configuration

Set environment variables in `.env` or the deployment environment:

| Variable | Purpose |
| --- | --- |
| `GEMINI_API_KEY` | Optional Gemini API key; empty uses rule-based responses. |
| `MODEL_NAME` | Gemini model name; defaults to `gemini-2.5-flash`. |
| `TEAM_NAME` | Name returned by `/v1/metadata`. |
| `TEAM_MEMBER` | Team member returned by `/v1/metadata`. |
| `CONTACT_EMAIL` | Contact returned by `/v1/metadata`. |
| `SUBMITTED_AT` | Optional submission timestamp returned by `/v1/metadata`. |

Never commit `.env` or share API keys. Gemini receives only the conversation context needed for message generation; customer phone fields are removed.

## API endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/v1/context` | Store or update one of the four context scopes. |
| `POST` | `/v1/tick` | Evaluate active triggers and return up to 20 actions. |
| `POST` | `/v1/reply` | Handle a merchant or customer reply. |
| `GET` | `/v1/healthz` | Liveness and context counts. |
| `GET` | `/v1/metadata` | Team and model metadata. |
| `POST` | `/v1/teardown` | Clear in-memory challenge state. |

Interactive API documentation is available at `/docs`.

## Testing

```powershell
python -m unittest discover -s tests -v
```

The original challenge judge simulator and its dataset are not included in this project. The local tests cover the documented endpoint formats and key state transitions.

## Render deployment

The included `render.yaml` configures the service. In Render, set the optional `GEMINI_API_KEY` and required metadata values as needed.

- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- Health check path: `/v1/healthz`

## Known limitations

- State is in memory and is lost on restart; deploy one instance/worker for a single judging session.
- Gemini use depends on network access, quota, and API availability; rule-based output is used when unavailable.
- Messages are simulated. The service does not send WhatsApp messages, make bookings, or update merchant accounts.
