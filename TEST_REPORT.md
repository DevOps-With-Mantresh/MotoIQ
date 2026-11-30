# Test report

## Location-first onboarding — 2026-12-01

Executed locally on macOS with Python 3.14.8, Node 26.10.0 and installed Playwright Chromium. Automated tests use mocked external providers. A separately authorized live Google check is recorded below.

| Test category | Actual result |
|---|---|
| Default Python engine/API/Maps adapter run | 31 passed, 2 opt-in browser tests skipped |
| Frontend JavaScript unit tests | 6 passed, 0 failed |
| Opt-in live HTTP browser smoke test, desktop + mobile | 1 passed |
| Opt-in DOM/TestClient browser test, desktop + mobile | 1 passed |

The browser checks initially failed because the sandbox prohibited loopback binding and Chromium startup. Both passed outside the sandbox with approval. They exercised location selection, calculated mileage, favourite exclusion, scenarios, manual ride estimates, offline chat, persistence and mobile overflow. The DOM test also checked stale-result invalidation and reset. Screenshots were inspected. A later browser rerun after small frontend label and asynchronous-response changes was declined, so those final changes have syntax/unit validation but were not rechecked in Chromium.

New backend tests cover consent, missing credentials, outward/return routes, commute/weekend mileage, increased fuel costs with more trips, missing traffic, Google fallback routing, provider errors, malformed data, geocoding statuses, secret-safe responses, elevation parsing and future departure times. Legacy API tests still pass. One dependency deprecation warning from Starlette's use of `anyio.abc.BlockingPortal` remains.

Commands: `../.venv/bin/python -m pytest -q` from `backend/`, `npm test` from `frontend/`, and `MOTOIQ_BROWSER_TEST=1 MOTOIQ_HTTP_BROWSER_TEST=1 ../.venv/bin/python -m pytest -q tests/test_browser.py tests/test_browser_memory.py` for the browser checks.

### Authorized live Google check — 2026-12-01

The saved server-side key successfully authenticated two Geocoding lookups and two Routes requests for the owner-specified Bengaluru commute. The apartment search returned two listings of the same named complex; the listing with the full street address was selected. Office geocoding returned one matching destination. Exact addresses and credentials are intentionally omitted from this report.

Both Routes requests returned HTTP 200 using `TWO_WHEELER` with `TRAFFIC_AWARE`. For 09:00 and 18:00 IST departures on 2026-12-01, the provider returned 16.01 km / 64.7 minutes outbound and 17.01 km / 59.1 minutes returning. These are forecasts for the selected times, not observed trip times or guarantees. Both legs included a restricted/private-road warning.

The actual discovery service generated the route-based profile and recommendations. Assertions verified that the 33.02 km daily return trip flowed into the monthly mileage (726.4 km displayed at 22 days), all recommended bikes' ownership calculations used that mileage, hard eligibility remained enforced, and unknown terrain was not scored. The recommendation check used demo financial defaults, not the owner's personal affordability profile. Four successful Google requests total were made; an initial sandbox-blocked connection produced no provider response. No elevation or LLM calls were made.

This verifies one live geocoding/routing path. Elevation, other locations, recommendation calibration, verified road classification, load testing and a public security review remain outstanding.

## Historical v0.1 baseline

Executed in the development container using Python 3.13.5, Node 22.16.0 and installed Chromium.

| Test category | Result |
|---|---|
| Python engine and API | 14 passed |
| JS frontend unit tests | 4 passed |
| Chromium desktop + mobile DOM integration (one test, two viewports) | 1 passed |
| Chromium live HTTP browser smoke test | Blocked by environment policy (`ERR_BLOCKED_BY_ADMINISTRATOR`), retained as opt-in; skipped on final run |

Final combined Python run: **15 passed, 1 skipped**. JavaScript run: **4 passed, 0 failed**. The DOM integration invokes real FastAPI TestClient responses via an in-memory bridge, not a live network browser connection. Mock AI tool-loop test verifies tool execution and returned token counters; mocked route/weather tests verify success and failure paths. No real external service credentials used. No load or security penetration tests performed.
