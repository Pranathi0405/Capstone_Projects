# NetPulse submission evidence

Use this index for Hands-ons 1–7 and 9. The historical checkpoints and the consolidated project were verified separately. The current Swagger and React captures use synthetic records in an isolated SQLite database. The running project's database was unchanged.

## Hands-on 1

- [Original Swagger endpoints](01-swagger-endpoints.png)
- [Original device registration](02-device-registration.png)
- [Original alert after repeated offline updates](03-single-offline-alert.png)
- [Original pytest results](04-pytest-results.png)
- [Historical re-run and in-memory reset](terminal/01-historical-verification.txt)
- [Original Git checkpoint](https://github.com/Pranathi0405/Capstone_Projects/commit/0e7ffbd) and [architecture explanation](../README.md#what-each-milestone-contributes)

## Hands-on 2

- [Original Swagger endpoints with summary and probe](hands-on-02-original/swagger-endpoints.png)
- [Two devices](hands-on-02-original/swagger-devices.json), [summary](hands-on-02-original/swagger-summary.json), [one offline alert](hands-on-02-original/swagger-alerts.json), and [simulated probe](hands-on-02-original/swagger-probe.json)
- [Original API walkthrough](hands-on-02-original/api-workflow.txt) and [original pytest results](hands-on-02-original/pytest.txt)
- [Historical in-memory reset and pytest re-run](terminal/02-historical-verification.txt) and [sequential and concurrent probe timing](terminal/02-async-probe-demo.txt)
- [Original Git checkpoint](https://github.com/Pranathi0405/Capstone_Projects/commit/e7fb15b) and [runtime explanation](../README.md#what-each-milestone-contributes)

## Hands-on 3

- [Current Swagger endpoints](swagger/swagger-endpoints.png)
- [Two devices](swagger/sqlite-devices-after-restart.png), [summary](swagger/sqlite-summary-after-restart.png), and [single offline alert](swagger/sqlite-alert-after-restart.png) after restarting Uvicorn
- [Restart verification with both process IDs](api/03-sqlite-restart.json) and [CRUD walkthrough](terminal/03-sqlite-crud-demo.txt)
- [SQLite and ASGI notes](../README.md#what-each-milestone-contributes), [consolidated Git checkpoint](https://github.com/Pranathi0405/Capstone_Projects/commit/85031f8), and [pytest](swagger/pytest.png)

## Hands-on 4

- [Swagger endpoints](swagger/swagger-endpoints.png) and [request tracing instructions](../README.md#request-tracing)
- [Response with X-Request-ID and one persisted alert after two PATCH requests](api/04-traced-transition.json)
- [Correlated JSON events from Uvicorn](api/04-request-trace.jsonl), [masked test token](terminal/04-redaction.json), and [focused pytest results](terminal/04-targeted-pytest.txt)
- [Consolidated Git checkpoint](https://github.com/Pranathi0405/Capstone_Projects/commit/85031f8) and [full pytest output](terminal/pytest.txt)

## Hands-on 5

- [First and second device seed runs](terminal/05-07-09-seed-verification.txt). The first inserted all 15 devices and the second skipped all 15.
- [Swagger device inventory](swagger/seeded-devices.png), [Swagger search](swagger/device-search.png), and [combined filters and pagination responses](api/05-list-filters.json)
- [Dashboard with populated totals and inventory](browser/05-dashboard-inventory.png), [pytest](terminal/pytest.txt), and [React build](terminal/frontend-build.txt)

## Hands-on 6

- [Swagger registration with HTTP 201](swagger/device-registration.png), [Add Device form](browser/06-add-device.png), [mobile form](browser/06-mobile-add-device.png), and [successful registration in the inventory](browser/06-registration-success.png)
- [Combined search, status, and device type filters](browser/06-combined-filters.png), [empty filter results](browser/06-no-filter-matches.png), and [inventory after Clear Filters](browser/06-clear-filters.png)
- [Registration and filtering verification](browser/browser-verification.txt), [API contract](../README.md#api-and-permissions), [pytest](terminal/pytest.txt), and [React build](terminal/frontend-build.txt)

## Hands-on 7

- [Swagger analytics response](swagger/analytics-response.png), [complete API payload](api/07-analytics-response.json), and [device distribution, repeated alerts, and latest alerts](browser/07-device-and-alert-analytics.png)
- [SQLite statements and query plans](terminal/07-sqlite-query-plans.json). The join queries used the existing device primary key and alert device-ID index. SQLite used temporary B-trees for grouping and sorting.
- [Repeatable alert seed, backup integrity, and cleanup](terminal/05-07-09-seed-verification.txt) and [backup and cleanup instructions](../README.md#load-demo-data)
- [Pytest screenshot](swagger/pytest.png), [React build](terminal/frontend-build.txt), [Git checkpoint](https://github.com/Pranathi0405/Capstone_Projects/commit/85031f8), and [Git tag](https://github.com/Pranathi0405/Capstone_Projects/tree/netpulse-hands-on-07)
- [NetPulse_HandsOn07_Source.zip](NetPulse_HandsOn07_Source.zip) contains the tagged consolidated source, including the later Hands-on 9 changes. It was generated from the tracked project source and validated with `unzip -t`.

## Hands-on 9

- [Empty sign-in screen](browser/09-login.png), [Admin dashboard](browser/09-admin-dashboard.png), and [Viewer dashboard](browser/09-viewer-dashboard.png)
- [Mobile login](browser/09-mobile-login.png), [mobile dashboard](browser/09-mobile-dashboard.png), and [logout, refresh, and session verification](browser/browser-verification.txt)
- [Live HTTP 401 and 403 responses and Admin registration](api/09-role-responses.json) and [repeatable account seeding with roles](terminal/05-07-09-seed-verification.txt)
- [Security assessment](../SECURITY_ASSESSMENT.md), [pytest](terminal/pytest.txt), and [React build](terminal/frontend-build.txt)

## Verification results

The consolidated backend passed 40 tests. The Starlette TestClient emitted one deprecation warning. The isolated React production build passed. The screenshot of pytest renders the captured terminal output verbatim.

The analytics API reports 17 fixture devices after the device seed, with 12 online and 5 offline. The Swagger registration raises the browser run's starting inventory to 18. The browser registration raises it to 19. The request trace run verifies only one offline alert after two identical PATCH requests. The seed run separately verifies four demo alerts, zero duplicate inserts, and cleanup that preserves the original fixture alert.

Verify the source archive with `unzip -t NetPulse_HandsOn07_Source.zip`. The SHA-256 checksum is `c0d28d7fa765d095cae139aa539fc61a44c670488bdcae789cc6a54162383558`.
