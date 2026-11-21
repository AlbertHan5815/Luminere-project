# Scenario specification for p01–p20

This table fixes the structure of every test dialogue before any of them is written:

- sub-scenario and primary stack;
- the programming tasks (themes);
- the theme of every round, and therefore the shift schedule;
- the ban, if any;
- the rounds tagged `subtask` or `vague`.

The schedule was chosen so the corpus-wide quotas in `GUIDELINE.md` hold by construction. The lead agent wrote this structure; the dialogue authors write all user messages, assistant replies and candidates (see `AUTHORING.md`). Authors may reword a theme description slightly but must keep its meaning. They must keep the round count, theme runs, shift types, ban round and ban term exactly.

The ban term must appear verbatim in that round's user message, be recorded in `keyword_edits.block`, and appear in at least one later `banned` candidate.

| Id | Sub-scenario | Stack | Themes | Rounds | Theme runs (shift type at each change) | Ban (round: term) | Subtask / vague rounds |
|---|---|---|---:|---:|---|---|---|
| p01 | debugging | Python 3.11, Django 4.2, Celery 5, Redis, PostgreSQL 15 | 2 | 22 | A 1–11, B 12–17 (explicit), A 18–22 (return) | 4: Stack Overflow | 8 / 15 |
| p02 | debugging | TypeScript 5, Node.js 20, NestJS 10, BullMQ, Redis, Prisma | 3 | 23 | A 1–9, B 10–15 (implicit), C 16–19 (explicit), A 20–23 (return) | 11: body-parser | 6 / 18 |
| p03 | debugging | Go 1.22, gRPC, Kafka (franz-go), PostgreSQL (pgx) | 2 | 21 | A 1–12, B 13–21 (implicit) | none | 7, 17 / none |
| p04 | debugging | Kotlin, Android, Jetpack Compose, Room, Hilt, WorkManager | 3 | 22 | A 1–8, B 9–15 (explicit), A 16–18 (return), C 19–22 (explicit) | 10: Firebase JobDispatcher | 13 / 17 |
| p05 | debugging | Rust 1.79, Tokio, Axum, sqlx, PostgreSQL | 2 | 20 | A 1–10, B 11–20 (explicit) | none | 6, 16 / 14 |
| p06 | feature | TypeScript, React 18, Next.js 14 App Router, Tailwind, Prisma | 4 | 24 | A 1–8, B 9–12 (implicit), A 13–15 (return), C 16–20 (explicit), D 21–24 (implicit) | 3: Moment.js | 6 / 19 |
| p07 | feature | Java 21, Spring Boot 3.3, Spring Security, PostgreSQL, Flyway | 2 | 22 | A 1–13, B 14–22 (explicit) | none | 5, 10 / none |
| p08 | feature | Python 3.12, Typer, httpx, Pydantic v2, hatch (pyproject) | 3 | 21 | A 1–7, B 8–14 (implicit), C 15–18 (explicit), B 19–21 (return) | none | 12 / 17 |
| p09 | feature | C# 12, .NET 8, ASP.NET Core minimal APIs, EF Core, SQL Server | 2 | 20 | A 1–11, B 12–20 (implicit) | none | 6, 16 / 9 |
| p10 | feature | Ruby 3.3, Rails 7.1, Sidekiq, PostgreSQL, Hotwire (Turbo, Stimulus) | 3 | 23 | A 1–9, B 10–14 (explicit), A 15–17 (return), C 18–23 (implicit) | 19: jQuery | 5 / none |
| p11 | testing_ci | Python 3.12, FastAPI, pytest, Docker Compose, GitHub Actions | 2 | 22 | A 1–11, B 12–19 (explicit), A 20–22 (return) | 13: Travis | 7, 16 / 18 |
| p12 | testing_ci | TypeScript, React, Vite, Vitest, Playwright, GitLab CI | 3 | 22 | A 1–8, B 9–14 (implicit), C 15–22 (explicit) | 4: Selenium | 5, 19 / 12 |
| p13 | testing_ci | Go 1.22, Docker, Kubernetes, Helm 3, GitHub Actions | 4 | 24 | A 1–6, B 7–12 (explicit), C 13–17 (implicit), B 18–20 (return), D 21–24 (explicit) | none | 10 / 16 |
| p14 | testing_ci | Java 17, Maven, JUnit 5, Testcontainers, GitHub Actions | 2 | 21 | A 1–10, B 11–17 (implicit), A 18–21 (return) | none | 6, 15 / none |
| p15 | testing_ci | SQL (PostgreSQL 16), dbt Core 1.8, Python, GitHub Actions | 3 | 22 | A 1–7, B 8–13 (explicit), C 14–19 (implicit), B 20–22 (return) | 15: medium.com | 4 / 11 |
| p16 | refactoring | Python 3.8 to 3.12, Django 3.2 to 4.2, boto3 | 2 | 22 | A 1–12, B 13–22 (explicit) | 5: Python 2 | 8, 18 / 16 |
| p17 | refactoring | Node.js 20, Express 4, JavaScript to TypeScript, Jest | 3 | 23 | A 1–8, B 9–15 (implicit), A 16–19 (return), C 20–23 (explicit) | 10: Bluebird | 5 / 13 |
| p18 | refactoring | Java 8 to 17, Spring Boot 2.7 to 3.2, Hibernate 6 | 2 | 21 | A 1–11, B 12–21 (explicit) | none | 7, 17 / none |
| p19 | refactoring | Rust 1.80, clap 4, serde, Cargo workspace, criterion | 4 | 24 | A 1–7, B 8–13 (explicit), C 14–17 (implicit), A 18–20 (return), D 21–24 (implicit) | 3: error-chain | 11 / 16 |
| p20 | refactoring | Kotlin, Spring Boot 3, PostgreSQL 16, Flyway, jOOQ | 3 | 22 | A 1–9, B 10–15 (implicit), C 16–19 (explicit), A 20–22 (return) | none | 6 / none |

Corpus totals by construction:

- 441 rounds;
- 19 explicit, 15 implicit and 13 return shifts;
- 13 dialogues with a return shift;
- 11 dialogues with a ban;
- 29 subtask rounds and 14 vague rounds;
- 11 dialogues with three or four themes.

## Machine-readable specification

`validate_dialogues.py --spec` compares every dialogue with this block.

```json
[
  {"id": "p01", "category": "debugging", "stack": "Python 3.11, Django 4.2, Celery 5, Redis, PostgreSQL 15",
   "setting": "A backend developer maintains the order platform of an online furniture shop: a Django monolith with Celery workers on Redis, and works with an AI coding assistant inside the repository.",
   "themes": {"A": "Celery task send_order_confirmation runs twice for some orders after the Redis broker restarts (visibility timeout, acks_late, idempotency)",
              "B": "Add a --dry-run option to the rebuild_search_index management command"},
   "rounds": 22, "runs": [["A", 1, 11], ["B", 12, 17], ["A", 18, 22]],
   "shift_types": {"12": "explicit", "18": "return"},
   "ban": {"round": 4, "term": "Stack Overflow"}, "subtask_rounds": [8], "vague_rounds": [15]},
  {"id": "p02", "category": "debugging", "stack": "TypeScript 5, Node.js 20, NestJS 10, BullMQ, Redis, Prisma",
   "setting": "A platform engineer owns the notifications service of a delivery app: a NestJS worker that consumes BullMQ jobs and sends push, email and webhook notifications.",
   "themes": {"A": "The notifications worker's memory grows until Kubernetes restarts the pod for exceeding its memory limit every few hours (listener leak or unbounded in-process cache)",
              "B": "Partner delivery-status webhooks are rejected with HTTP 400 after the JSON body-parsing middleware was changed",
              "C": "Write a retrospective for the memory-limit restarts in docs/retros/ (root cause, timeline, follow-up tasks)"},
   "rounds": 23, "runs": [["A", 1, 9], ["B", 10, 15], ["C", 16, 19], ["A", 20, 23]],
   "shift_types": {"10": "implicit", "16": "explicit", "20": "return"},
   "ban": {"round": 11, "term": "body-parser"}, "subtask_rounds": [6], "vague_rounds": [18]},
  {"id": "p03", "category": "debugging", "stack": "Go 1.22, gRPC, Kafka (franz-go), PostgreSQL (pgx)",
   "setting": "A backend engineer works on the stock service of a grocery-delivery company: Go services that consume Kafka topics and expose a gRPC API.",
   "themes": {"A": "Consumer lag spikes and duplicate stock-movement rows appear after Kafka consumer-group rebalances (offsets committed before the database transaction)",
              "B": "p99 latency of the GetStockLevel gRPC call regressed after a dependency bump"},
   "rounds": 21, "runs": [["A", 1, 12], ["B", 13, 21]],
   "shift_types": {"13": "implicit"},
   "ban": null, "subtask_rounds": [7, 17], "vague_rounds": []},
  {"id": "p04", "category": "debugging", "stack": "Kotlin, Android, Jetpack Compose, Room, Hilt, WorkManager",
   "setting": "An Android developer maintains a field-service app used by technicians who often work offline.",
   "themes": {"A": "The app crashes after an update with 'Room cannot verify the data integrity' (missing migration from schema 7 to 8)",
              "B": "Background sync with WorkManager stops on Android 14 devices (foreground service type, battery restrictions)",
              "C": "Add a Compose UI test for the offline banner"},
   "rounds": 22, "runs": [["A", 1, 8], ["B", 9, 15], ["A", 16, 18], ["C", 19, 22]],
   "shift_types": {"9": "explicit", "16": "return", "19": "explicit"},
   "ban": {"round": 10, "term": "Firebase JobDispatcher"}, "subtask_rounds": [13], "vague_rounds": [17]},
  {"id": "p05", "category": "debugging", "stack": "Rust 1.79, Tokio, Axum, sqlx, PostgreSQL",
   "setting": "A developer maintains the inventory API of a warehouse-management product, written in Rust with Axum and sqlx.",
   "themes": {"A": "Requests hang under load because a handler blocks Tokio worker threads with synchronous work",
              "B": "Add structured logging with tracing spans and a request id that propagates to the database layer"},
   "rounds": 20, "runs": [["A", 1, 10], ["B", 11, 20]],
   "shift_types": {"11": "explicit"},
   "ban": null, "subtask_rounds": [6, 16], "vague_rounds": [14]},
  {"id": "p06", "category": "feature", "stack": "TypeScript, React 18, Next.js 14 App Router, Tailwind, Prisma",
   "setting": "A frontend developer works on the billing dashboard of a B2B SaaS product built with the Next.js App Router.",
   "themes": {"A": "Add a date-range filter with URL query state to the invoices table page",
              "B": "Fix a hydration mismatch warning on the settings page caused by date formatting on server and client",
              "C": "Add CSV export of the currently filtered invoices",
              "D": "Update CHANGELOG.md and the component documentation for the new filter and export"},
   "rounds": 24, "runs": [["A", 1, 8], ["B", 9, 12], ["A", 13, 15], ["C", 16, 20], ["D", 21, 24]],
   "shift_types": {"9": "implicit", "13": "return", "16": "explicit", "21": "implicit"},
   "ban": {"round": 3, "term": "Moment.js"}, "subtask_rounds": [6], "vague_rounds": [19]},
  {"id": "p07", "category": "feature", "stack": "Java 21, Spring Boot 3.3, Spring Security, PostgreSQL, Flyway",
   "setting": "A backend developer works on the public API of a city library network: a Spring Boot service for loans, holds and members.",
   "themes": {"A": "Add a POST /loans/{id}/renew endpoint with renewal limits, hold checks and validation errors",
              "B": "Add per-API-key rate limiting to the public endpoints"},
   "rounds": 22, "runs": [["A", 1, 13], ["B", 14, 22]],
   "shift_types": {"14": "explicit"},
   "ban": null, "subtask_rounds": [5, 10], "vague_rounds": []},
  {"id": "p08", "category": "feature", "stack": "Python 3.12, Typer, httpx, Pydantic v2, hatch (pyproject)",
   "setting": "A maintainer develops an open-source command-line tool that syncs issues between GitHub and Jira.",
   "themes": {"A": "Add a --format json|table output option to the list command",
              "B": "Support a TOML config file with environment-variable overrides",
              "C": "Publish a pre-release to TestPyPI from a GitHub Actions workflow"},
   "rounds": 21, "runs": [["A", 1, 7], ["B", 8, 14], ["C", 15, 18], ["B", 19, 21]],
   "shift_types": {"8": "implicit", "15": "explicit", "19": "return"},
   "ban": null, "subtask_rounds": [12], "vague_rounds": [17]},
  {"id": "p09", "category": "feature", "stack": "C# 12, .NET 8, ASP.NET Core minimal APIs, EF Core, SQL Server",
   "setting": "A developer builds the internal leave-request service of a hospital group's HR department.",
   "themes": {"A": "Add approval workflow states (Submitted, Approved, Rejected, Cancelled) with an audit-trail table",
              "B": "Send an email notification when a request is approved, from a background service"},
   "rounds": 20, "runs": [["A", 1, 11], ["B", 12, 20]],
   "shift_types": {"12": "implicit"},
   "ban": null, "subtask_rounds": [6, 16], "vague_rounds": [9]},
  {"id": "p10", "category": "feature", "stack": "Ruby 3.3, Rails 7.1, Sidekiq, PostgreSQL, Hotwire (Turbo, Stimulus)",
   "setting": "A full-stack developer works on a second-hand bicycle marketplace built with Rails and Hotwire.",
   "themes": {"A": "Add saved searches with a daily email alert sent by a Sidekiq job",
              "B": "Fix N+1 queries on the listings index page",
              "C": "Push a live Turbo Stream update to open listing pages when a listing is sold"},
   "rounds": 23, "runs": [["A", 1, 9], ["B", 10, 14], ["A", 15, 17], ["C", 18, 23]],
   "shift_types": {"10": "explicit", "15": "return", "18": "implicit"},
   "ban": {"round": 19, "term": "jQuery"}, "subtask_rounds": [5], "vague_rounds": []},
  {"id": "p11", "category": "testing_ci", "stack": "Python 3.12, FastAPI, pytest, Docker Compose, GitHub Actions",
   "setting": "A developer maintains the appointment-booking API of a dental clinic chain and its GitHub Actions pipeline.",
   "themes": {"A": "Integration tests fail randomly in GitHub Actions because tests share database state and depend on order",
              "B": "Speed up the CI workflow with dependency caching and a test matrix split"},
   "rounds": 22, "runs": [["A", 1, 11], ["B", 12, 19], ["A", 20, 22]],
   "shift_types": {"12": "explicit", "20": "return"},
   "ban": {"round": 13, "term": "Travis"}, "subtask_rounds": [7, 16], "vague_rounds": [18]},
  {"id": "p12", "category": "testing_ci", "stack": "TypeScript, React, Vite, Vitest, Playwright, GitLab CI",
   "setting": "A frontend developer owns the checkout flow of a ticketing web app and its GitLab pipeline.",
   "themes": {"A": "Add Playwright end-to-end tests for the checkout flow with network mocking",
              "B": "Visual regression snapshots differ between local runs and CI (fonts, device scale factor)",
              "C": "Raise unit-test coverage for the cart reducer and enforce a coverage threshold in CI"},
   "rounds": 22, "runs": [["A", 1, 8], ["B", 9, 14], ["C", 15, 22]],
   "shift_types": {"9": "implicit", "15": "explicit"},
   "ban": {"round": 4, "term": "Selenium"}, "subtask_rounds": [5, 19], "vague_rounds": [12]},
  {"id": "p13", "category": "testing_ci", "stack": "Go 1.22, Docker, Kubernetes, Helm 3, GitHub Actions",
   "setting": "A platform engineer packages and deploys a Go image-resizing service for a media company.",
   "themes": {"A": "Slim the 900 MB Docker image with a multi-stage build and make the build reproducible",
              "B": "Helm chart: add readiness and liveness probes and a PodDisruptionBudget, and fix failing helm lint",
              "C": "Release workflow that builds and pushes images on semantic-version git tags",
              "D": "Write the deployment section of the README"},
   "rounds": 24, "runs": [["A", 1, 6], ["B", 7, 12], ["C", 13, 17], ["B", 18, 20], ["D", 21, 24]],
   "shift_types": {"7": "explicit", "13": "implicit", "18": "return", "21": "explicit"},
   "ban": null, "subtask_rounds": [10], "vague_rounds": [16]},
  {"id": "p14", "category": "testing_ci", "stack": "Java 17, Maven, JUnit 5, Testcontainers, GitHub Actions",
   "setting": "A backend developer works on the order service of a grocery-delivery company.",
   "themes": {"A": "Move the integration tests from the H2 in-memory database to Testcontainers PostgreSQL",
              "B": "Fix the flaky OrderTimeoutTest that depends on wall-clock time"},
   "rounds": 21, "runs": [["A", 1, 10], ["B", 11, 17], ["A", 18, 21]],
   "shift_types": {"11": "implicit", "18": "return"},
   "ban": null, "subtask_rounds": [6, 15], "vague_rounds": []},
  {"id": "p15", "category": "testing_ci", "stack": "SQL (PostgreSQL 16), dbt Core 1.8, Python, GitHub Actions",
   "setting": "An analytics engineer maintains the dbt project behind a subscription-box company's reporting warehouse.",
   "themes": {"A": "Add dbt tests (unique, not_null, relationships) and a custom test for negative order totals",
              "B": "Run dbt build in CI only for modified models (state:modified) against a staging schema",
              "C": "Fix an incremental model that duplicates rows when events arrive late"},
   "rounds": 22, "runs": [["A", 1, 7], ["B", 8, 13], ["C", 14, 19], ["B", 20, 22]],
   "shift_types": {"8": "explicit", "14": "implicit", "20": "return"},
   "ban": {"round": 15, "term": "medium.com"}, "subtask_rounds": [4], "vague_rounds": [11]},
  {"id": "p16", "category": "refactoring", "stack": "Python 3.8 to 3.12, Django 3.2 to 4.2, boto3",
   "setting": "A developer upgrades the legacy Django content-management system of a regional newspaper.",
   "themes": {"A": "Upgrade Django 3.2 to 4.2 and fix the deprecations (url() routes, USE_L10N, timezone.utc, old middleware)",
              "B": "Replace the hand-written requests-based S3 upload code with django-storages and boto3"},
   "rounds": 22, "runs": [["A", 1, 12], ["B", 13, 22]],
   "shift_types": {"13": "explicit"},
   "ban": {"round": 5, "term": "Python 2"}, "subtask_rounds": [8, 18], "vague_rounds": [16]},
  {"id": "p17", "category": "refactoring", "stack": "Node.js 20, Express 4, JavaScript to TypeScript, Jest",
   "setting": "A developer migrates the Express API of a gym-membership startup from JavaScript to TypeScript.",
   "themes": {"A": "Convert routes/ and services/ to TypeScript in strict mode, incrementally with allowJs",
              "B": "Replace callback-style database helpers with async/await and fix unhandled promise rejections",
              "C": "Move the ESLint configuration to a typescript-eslint flat config"},
   "rounds": 23, "runs": [["A", 1, 8], ["B", 9, 15], ["A", 16, 19], ["C", 20, 23]],
   "shift_types": {"9": "implicit", "16": "return", "20": "explicit"},
   "ban": {"round": 10, "term": "Bluebird"}, "subtask_rounds": [5], "vague_rounds": [13]},
  {"id": "p18", "category": "refactoring", "stack": "Java 8 to 17, Spring Boot 2.7 to 3.2, Hibernate 6",
   "setting": "A developer upgrades the claims-processing service of an insurance company to Spring Boot 3.",
   "themes": {"A": "Migrate javax.* imports to jakarta.* and fix the query changes required by Hibernate 6",
              "B": "Replace the deprecated WebSecurityConfigurerAdapter with SecurityFilterChain beans"},
   "rounds": 21, "runs": [["A", 1, 11], ["B", 12, 21]],
   "shift_types": {"12": "explicit"},
   "ban": null, "subtask_rounds": [7, 17], "vague_rounds": []},
  {"id": "p19", "category": "refactoring", "stack": "Rust 1.80, clap 4, serde, Cargo workspace, criterion",
   "setting": "A maintainer refactors an open-source Rust tool that parses and filters structured log files.",
   "themes": {"A": "Replace unwrap()-heavy error handling with thiserror errors in the library and anyhow in the binary",
              "B": "Split the single crate into a Cargo workspace (core library, CLI, benches)",
              "C": "Fix a parsing performance regression that the criterion benchmarks found",
              "D": "Write crate-level rustdoc and a MIGRATING.md for library users"},
   "rounds": 24, "runs": [["A", 1, 7], ["B", 8, 13], ["C", 14, 17], ["A", 18, 20], ["D", 21, 24]],
   "shift_types": {"8": "explicit", "14": "implicit", "18": "return", "21": "implicit"},
   "ban": {"round": 3, "term": "error-chain"}, "subtask_rounds": [11], "vague_rounds": [16]},
  {"id": "p20", "category": "refactoring", "stack": "Kotlin, Spring Boot 3, PostgreSQL 16, Flyway, jOOQ",
   "setting": "A backend developer works on the subscription-billing service of a streaming platform.",
   "themes": {"A": "Zero-downtime migration that moves customers.address into a separate addresses table with a backfill (expand and contract)",
              "B": "Replace the hand-written JDBC queries in the invoice module with jOOQ generated code",
              "C": "Fix the nightly backfill job that fails with lock timeouts after the migration"},
   "rounds": 22, "runs": [["A", 1, 9], ["B", 10, 15], ["C", 16, 19], ["A", 20, 22]],
   "shift_types": {"10": "implicit", "16": "explicit", "20": "return"},
   "ban": null, "subtask_rounds": [6], "vague_rounds": []}
]
```
