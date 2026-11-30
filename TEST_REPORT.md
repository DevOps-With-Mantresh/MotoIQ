# Test report — v0.1

Executed in the development container using Python 3.13.5, Node 22.16.0 and installed Chromium.

| Test category | Result |
|---|---|
| Python engine and API | 14 passed |
| JS frontend unit tests | 4 passed |
| Chromium desktop + mobile DOM integration (one test, two viewports) | 1 passed |
| Chromium live HTTP browser smoke test | Blocked by environment policy (`ERR_BLOCKED_BY_ADMINISTRATOR`), retained as opt-in; skipped on final run |

Final combined Python run: **15 passed, 1 skipped**. JavaScript run: **4 passed, 0 failed**. The DOM integration invokes real FastAPI TestClient responses via an in-memory bridge, not a live network browser connection. Mock AI tool-loop test verifies tool execution and returned token counters; mocked route/weather tests verify success and failure paths. No real external service credentials used. No load or security penetration tests performed.
