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

Open http://localhost:8000/ and http://localhost:8000/docs (OpenAPI). No npm build is required. The existing deterministic APIs and manual ride planner work without credentials; the new location-based onboarding requires Google Maps configuration below. The frontend is dependency-free HTML/CSS/ES modules served by FastAPI for same-origin development. For a separate frontend origin, configure a reverse proxy for `/api/*` and serve `frontend/` as static assets; don't expose the test folder in a production static build. `CORS_ORIGINS` accepts a comma-separated explicit list if needed. Infrastructure and CI/CD intentionally omitted (owner's scope).

## Features

- Location-first onboarding: basic rider details, starting area, optional office and weekend destination. Finance, preferences and riding frequency are optional adjustments. No manually entered kilometre totals or terrain percentages in onboarding.
- Google Maps place lookup with user-confirmed matches and consent; separate outbound/return motorcycle routes with traffic forecasts. Derived monthly distance feeds ownership costs and commute/leisure usage scoring. Basic profile persists locally; Google place/route results do not.
- Existing manual rider-profile API remains available, including terrain weights and optional inseam proxy.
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
| `GOOGLE_MAPS_API_KEY` | Server-side credential for Geocoding API and Routes API; enables location-based onboarding |
| `GOOGLE_MAPS_ENABLE_ELEVATION` | Optional `true` enables 32 elevation samples per route; requires Elevation API and adds billed requests; default `false` |
| `OSRM_BASE_URL` | Approved/self-hosted OSRM endpoint; blank disables routing |
| `ENABLE_OPEN_METEO` | `true` enables current weather; review terms for commercial usage |
| `CORS_ORIGINS` | Optional exact origins (comma-separated) |

Automated tests mock external providers. Google Geocoding and motorcycle/traffic routing passed one authorized live commute check on 2026-12-01; AI, OSRM, weather and elevation remain unverified against live providers. Real AI requests send the profile and question to the chosen model provider; add consent/privacy disclosures before public launch. The API does not store profiles in a database.

### Google Maps setup and route assumptions

The owner enables billing, Geocoding API and Routes API in their Google project and supplies a restricted server-side key in the ignored `.env` file. Enable Elevation API separately if using the optional elevation overview. Source `.env` into the server environment before starting/restarting Uvicorn; the application does not automatically load it. Never put the key in frontend code or commit it.

Location search is initially restricted to India. The rider searches areas/landmarks and confirms the returned places. An explicit checkbox permits sending queries/place IDs to Google. Requests use `TWO_WHEELER` and `TRAFFIC_AWARE`, with no silent car-route substitution. A commute is two independently calculated legs; a weekend trip adds two more. There are at most four Routes calls per analysis, plus one Geocoding request per explicit search and (if enabled) one Elevation request per leg. No automatic retries or background searches. Restrict private-demo access and configure provider quotas; this is not yet a public service with authentication or comprehensive rate limiting.

The editable defaults are five office days/week, a 09:00/18:00 commute, and one weekend return trip/month. Traffic is forecast for the next weekday at those times in Asia/Kolkata. Weekend estimates use the next Saturday 08:00 and Sunday 17:00. These are displayed planning assumptions, not detected schedules or monthly-average traffic. Monthly office days are rounded from `days/week × 52/12`. Existing planner limits are 250 km/day commuting and 5,000 km/month leisure travel; out-of-range results produce an actionable error.

Traffic delay is the non-negative difference between traffic-aware and baseline duration. Missing baseline or fallback routing leaves the delay unknown. A failed leg prevents the complete recommendation, rather than silently undercounting fuel costs. Missing elevation does not prevent usable distance/traffic results. Elevation samples describe a coarse elevation range only. Road classes, road surfaces and potholes are **not** supplied by this integration; they remain unknown. No city/highway/rough-road percentages are inferred from place names, distance or speed. Usage scoring weights the illustrative everyday/touring catalog ratings by commute/leisure distance; a bounded handling heuristic can respond to forecast traffic delay. This is not a verified road-type suitability model.

Google's motorcycle routing is in beta; displayed routes may miss suitable roads and need independent verification. Route results show Google Maps attribution and are not persistently cached. One authorized live Google geocoding/routing check passed on 2026-12-01; see TEST_REPORT.md. Optional elevation remains unverified live. Provider references: [Geocoding](https://developers.google.com/maps/documentation/geocoding/requests-geocoding), [motorcycle routes](https://developers.google.com/maps/documentation/routes/route_two_wheel), [traffic options](https://developers.google.com/maps/documentation/routes/traffic-opt), [Elevation](https://developers.google.com/maps/documentation/elevation/requests-elevation), [Routes policies](https://developers.google.com/maps/documentation/routes/policies).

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
| POST | `/api/locations/search` | Consent-gated Indian place lookup; returns candidate place IDs/labels |
| POST | `/api/discover` | Selected places + rider details → routes, derived rider, shortlist, scenarios and assumptions |
| POST | `/api/recommend` | Shortlist, exclusions and favourite audit |
| POST | `/api/scenarios` | Five baseline/counterfactual scenarios |
| POST | `/api/ride` | Ride estimate, gear, optional weather/route |
| POST | `/api/chat` | AI tool loop or deterministic response |

## Handoff / limitations

- Catalog contains 12 **unverified illustrative** motorcycle entries; price, mileage, geometry and ratings are assumptions, and the T4 entry is a classic-bike placeholder, not a verified variant. Replace with licensed, cited, dated dealer/OEM data before publishing a purchase recommendation. Do not treat scores as probabilities or safety ratings.
- No verified load limits, seat width, posture geometry or tyre/braking data. Height and weight are collected for future fit/payload analysis, but not used to invent suitability; only optional inseam proxy and experience/weight-of-bike heuristic are scored. Test ride is mandatory for real fit assessment.
- Location-based discovery supports geocoding and Google motorcycle/traffic estimates when configured. There is no verified road-surface classification, pothole/closure feed, map tiles, route-level weather forecast or turn-by-turn navigation. The separate manual ride planner still uses entered distances/terrain and optional OSRM driving routes. Current destination weather is not a ride forecast.
- Cost reserves are illustrative; no taxes, depreciation, resale, inflation or gear included in ownership estimate. Gear list is generic, not specific product recommendations or sizing.
- LLM outputs are not independently fact-checked. Tool allowlisting, limits and fallback are basic safeguards, not comprehensive prompt-injection defence. No RAG, vector DB, LangGraph, MCP server, multimodal fit or learning model yet. Add evaluation datasets, citation retrieval and tracing next.
- No login, shared database, deployment config, API authentication/rate limiting, public privacy controls or load tests; live provider coverage is limited to one Google geocoding/routing check. Use restricted private demo only until these are added. Use HTTPS, secrets manager, API quotas, logging/metrics and rate limiting before opening `/api/chat` to the public.

## Suggested next milestone for AI portfolio

1. Replace demo catalog with provenance-tagged data and retrieval of verified manuals/reviews (RAG).
2. Add route/weather/finance tools to a stateful graph, structured outputs with evidence IDs and source-aware evaluator.
3. Add golden evaluation set, budget/latency metrics, prompt injection red-team cases, and an observable demo trace.
4. Add persistence and authentication only after agreeing on data privacy and deployment design.
