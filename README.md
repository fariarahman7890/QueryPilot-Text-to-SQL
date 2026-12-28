# QueryPilot Enterprise

Full-stack portfolio analytics: React + TypeScript + Tailwind, FastAPI, PostgreSQL, JWT and role-based access control.

> Independent portfolio implementation using synthetic data. Not employer source code or customer data.

## Architecture

```mermaid
flowchart LR
Browser --> React --> FastAPI --> RBAC --> Planner --> SQLCatalog --> PostgreSQL
FastAPI --> AuditLog
```

## Features
- Responsive React dashboard.
- Argon2 password hashing and signed short-lived JWTs.
- Admin, analyst and viewer roles; server-side permission checks.
- Separate app and read-only analytics database connections.
- Fixed, reviewed SQL templates; natural-language input is never interpolated into SQL.
- Query audit events and deterministic synthetic seed data.
- Docker Compose and GitHub Actions.

## Run
Copy `.env.example` to `.env`, replace all placeholder secrets (use independent 64-character random hex strings), then run `docker compose up --build`. Open `http://localhost:8080`. API docs: `http://localhost:8000/docs`.

Supported questions: total revenue, monthly revenue, revenue by region, top products, customer segments. Unsupported questions are rejected.

## Limitations
This is a learning reference implementation, not a certified production service. The query catalog is intentionally limited. A real deployment requires managed secrets, TLS, rate limiting, token revocation, backups, monitoring, tenant isolation and independent security review.

Portfolio owner: Subrina Rahman Faria. Developed with AI assistance; scope and limitations are explicit.

Full-stack CI deploys a disposable Compose stack, signs in through the frontend proxy and executes all five queries. To repeat the smoke test locally, run `python scripts/smoke.py` against a fresh running stack with an unquoted .env file. No persistent cloud service is provisioned.
