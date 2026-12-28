# QueryPilot — natural-language analytics

An independent, local-first Text-to-SQL portfolio application with a browser interface and a synthetic B2B dataset. Inspired by internship skills; this is **not company source code or company data**.

## Capabilities

- Seeded relational data: 120 fictional customers, 2,400 sales records, 12 months.
- Five offline natural-language intents, optional DeepSeek planner, SQL preview, tabular output and charts.
- Read-only SQLite connection, SQL authorizer, table/function allowlist, single statement execution, row and instruction limits.
- FastAPI endpoints, typed request validation, automated tests and Docker.

```mermaid
flowchart LR
 A[Browser] --> B[FastAPI]
 B --> C[Template or optional LLM]
 C --> D[Read-only SQL sandbox]
 D --> E[(Synthetic SQLite)]
 E --> F[Table and chart]
```

## Run locally

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.api:app --reload
```

Open http://localhost:8000. API docs: http://localhost:8000/docs.

Try **revenue by region**, **monthly revenue**, **top products**, **customer segments**, or **total revenue**. Offline planning is deterministic; it is not a general language model. Optional DeepSeek mode needs a server-side `DEEPSEEK_API_KEY`; only the question and schema hint go to the provider, so do not submit confidential questions. Never commit keys. The external planner has not been live-tested.

```bash
python -m unittest discover -s tests -v
docker build -t querypilot .
docker run --rm -p 8000:8000 querypilot
```

## Scope and limitations

SQLite provides a portable demonstration, not production PostgreSQL; the frontend is dependency-free HTML/JS rather than React. SQL guardrails reduce risks but are not a certified hostile multi-tenant sandbox. Real deployments need authentication, network controls, isolation, monitoring and independent security review. No claims are made about employer performance or LLM accuracy.

See [provenance](docs/PROVENANCE.md).

## Attribution

Portfolio owner: Subrina Rahman Faria. Newly developed with AI assistance; see the provenance note for the distinction from original internship work.
