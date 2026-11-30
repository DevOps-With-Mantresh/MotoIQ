# MotoIQ / v0.1

Rider-first motorcycle decision intelligence. A runnable, account-free MVP with an optional real LLM tool-calling loop. This is a prototype, not a production-ready buying or navigation service.

## Run locally

Python 3.11+ recommended (tested on 3.13.5), Node 22+ for frontend unit tests. From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements-dev.txt
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open http://localhost:8000/ and http://localhost:8000/docs (OpenAPI). No npm build or API credentials are required. The frontend is dependency-free HTML/CSS/ES modules served by FastAPI for same-origin development. For a separate frontend origin, configure a reverse proxy for `/api/*` and serve `frontend/` as static assets; don't expose the test folder in a production static build. `CORS_ORIGINS` accepts a comma-separated explicit list if needed. Infrastructure and CI/CD intentionally omitted (owner's scope).

## Features

- Rider profile with browser-local persistence, terrain weights, inseam proxy, experience, budget, commute, pillion and favourite.
- Ranked shortlist with hard purchase/monthly cost limits; favourite bike evaluated even when excluded.
- EMI, fuel, insurance/service reserves and loan-term cash outlay; deterministic what-if scenarios.
- Ride planning using manual route assumptions, optional OSRM driving route (coordinates), optional Open-Meteo current destination weather, external Google Maps directions link, range estimate and safety gear.
- AI copilot with real OpenAI-compatible Chat Completions function calling, three whitelisted tools, bounded rounds and token usage reporting. If no key or provider errors, clearly labelled deterministic mode. The copilot does not yet call routing/weather tools; those use a separate ride API.

## Optional accounts and providers

Copy `.env.example` to `.env`, edit locally, then export variables before starting the application (`set -a; source .env; set +a` in Bash). Never commit `.env` or place a key in frontend code. API credentials are optional for local operation.

| Variable | Purpose |
|---|---|
| `AI_API_KEY` | Server-side API credential |
| `AI_MODEL` | Model ID supporting Chat Completions tools and `max_completion_tokens` |
| `AI_BASE_URL` | Defaults to `https://api.openai.com/v1`; must be an administrator-controlled URL |
| `OSRM_BASE_URL` | Approved/self-hosted OSRM endpoint; blank disables routing |
| `ENABLE_OPEN_METEO` | `true` enables current weather; review terms for commercial usage |
| `CORS_ORIGINS` | Optional exact origins (comma-separated) |

These external calls are mocked in tests, not verified against a paid/live provider. Real AI requests send the profile and question to the chosen model provider; add consent/privacy disclosures before public launch. The API does not store profiles in a database.

## Tests

```bash
cd backend
python -m pytest -q                 # unit + API, browser tests opt-in
MOTOIQ_BROWSER_TEST=1 python -m pytest -q  # Chromium DOM + actual TestClient bridge
MOTOIQ_HTTP_BROWSER_TEST=1 python -m pytest -q  # full HTTP browser smoke test, requires browser localhost access
cd ../frontend
npm test
```

Install Chromium with `python -m playwright install chromium` if not already installed; `CHROMIUM_PATH` can specify an existing executable. Optional `MOTOIQ_SCREENSHOT_DIR` enables screenshots. Tests use mocks, never send billable API calls.

## Architecture and API

```text
Browser (HTML/CSS/JS) -> FastAPI -> Pydantic input validation
                                 -> deterministic ranking / finance / scenarios
                                 -> optional route/weather provider adapters
                                 -> bounded LLM function calls -> allowlisted tools
```

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Liveness and provider configuration flags |
| GET | `/api/bikes` | Demo catalog |
| POST | `/api/recommend` | Shortlist, exclusions and favourite audit |
| POST | `/api/scenarios` | Five baseline/counterfactual scenarios |
| POST | `/api/ride` | Ride estimate, gear, optional weather/route |
| POST | `/api/chat` | AI tool loop or deterministic response |

## Handoff / limitations

- Catalog contains 12 **unverified illustrative** motorcycle entries; price, mileage, geometry and ratings are assumptions, and the T4 entry is a classic-bike placeholder, not a verified variant. Replace with licensed, cited, dated dealer/OEM data before publishing a purchase recommendation. Do not treat scores as probabilities or safety ratings.
- No verified load limits, seat width, posture geometry or tyre/braking data. Height and weight are collected for future fit/payload analysis, but not used to invent suitability; only optional inseam proxy and experience/weight-of-bike heuristic are scored. Test ride is mandatory for real fit assessment.
- Route coordinates and terrain are manually provided; no live pothole/closure data, map tiles, automatic geocoding, route-level forecast, or turn-by-turn navigation. OSRM uses a driving profile, not a verified motorcycle-legal route. Current destination weather is not a ride forecast.
- Cost reserves are illustrative; no taxes, depreciation, resale, inflation or gear included in ownership estimate. Gear list is generic, not specific product recommendations or sizing.
- LLM outputs are not independently fact-checked. Tool allowlisting, limits and fallback are basic safeguards, not comprehensive prompt-injection defence. No RAG, vector DB, LangGraph, MCP server, multimodal fit or learning model yet. Add evaluation datasets, citation retrieval and tracing next.
- No login, shared database, deployment config, API authentication/rate limiting, public privacy controls, load tests or live external provider validation. Use restricted private demo only until these are added. Use HTTPS, secrets manager, API quotas, logging/metrics and rate limiting before opening `/api/chat` to the public.

## Suggested next milestone for AI portfolio

1. Replace demo catalog with provenance-tagged data and retrieval of verified manuals/reviews (RAG).
2. Add route/weather/finance tools to a stateful graph, structured outputs with evidence IDs and source-aware evaluator.
3. Add golden evaluation set, budget/latency metrics, prompt injection red-team cases, and an observable demo trace.
4. Add persistence and authentication only after agreeing on data privacy and deployment design.
