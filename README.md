# SuperAgent Polling Backend

FastAPI-based SuperAgent layer that:

- Receives user queries from the frontend
- Selects an Agent (SME/DQ/OPS/etc., or Auto) using an internal LLM
- Calls external Agent services via their `/SuperAgent` endpoints
- Tracks multi-stage agent output in Redis (reasoning, planning, execution, summary)
- Persists completed conversations to MongoDB
- Exposes polling and session endpoints for the frontend

## Local development

1. Create a virtual environment and install dependencies:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
```

2. Copy `.env.example` to `.env` and adjust values as needed (Redis, MongoDB, LLM endpoint, CORS origins).

3. Run the FastAPI app:

```bash
uvicorn app.main:app --reload
```

