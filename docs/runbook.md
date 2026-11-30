# Operational Runbook

## 1. Service Overview

- **Package**: `src/analyst_career/`
- **CLI Entrypoint**: `main.py`
- **HTTP Service**: FastAPI app (`src.analyst_career.api:app`) on port `8000`
- **Persistence**: Ephemeral or file-backed SQLite initialized via `migrations/001_init_salaries.sql`

## 2. Health & Readiness Checks

### CLI Health Probe

```bash
python main.py --health
```

Expected exit code `0` and JSON payload:
`{"status": "ok", "dataset": "ds_salaries.csv", "dataset_rows": 607, "null_rows": 0}`

### HTTP Health Probe

```bash
curl -fsS http://127.0.0.1:8000/health
```

Expected HTTP `200` with `"status": "ok"` and `"dataset_available": true`.

## 3. Standard Operations

- **Offline Demo + Artifact Export**:
  ```bash
  python main.py --demo --fx-rate 15000 --output-dir artifacts/
  ```
- **Start API Container**:
  ```bash
  docker compose up --build -d
  ```

## 4. Incident Triage & Common Failure Modes

| Symptom | Root Cause | Resolution |
|---|---|---|
| `GET /health` returns `status: degraded` | Bundled `ds_salaries.csv` missing or unreadable | Verify `ds_salaries.csv` exists in `/app` (`COPY` in `Dockerfile`). |
| `HTTP 400` on `POST /analyze` with `escapes` | Client sent path traversal or absolute path | Supply a workspace-relative `.csv` filename only. |
| `CareerDataError: constraint violation` | CSV violates `CHECK` / foreign key codes (`EN/MI/SE/EX`, `PT/FT/CT/FL`) | Inspect offending CSV rows against `migrations/001_init_salaries.sql`. |
| `HTTP 500 Internal server error` | Unhandled runtime exception | Inspect structured container logs (`docker compose logs api`); traceback is logged internally and masked externally. |

## 5. Rollback Procedure

1. Identify last healthy release tag (`git tag -l`).
2. Re-deploy previous container image tag or checkout tag (`git checkout v1.0.0`).
3. Re-run `python main.py --health` and `curl -fsS http://127.0.0.1:8000/health`.
