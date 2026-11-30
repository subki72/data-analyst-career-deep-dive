# Data Analyst Career Deep Dive: Salary & Growth Analysis

![CI](https://github.com/subki72/data-analyst-career-deep-dive/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![SQLite](https://img.shields.io/badge/SQL-SQLite%203-003B57)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688)
![License](https://img.shields.io/badge/License-MIT-green)

## Project Overview

This repository provides a **targeted, production-ready analytics pipeline** into the **Data Analyst** career trajectory using the `ds_salaries.csv` dataset (`607` records). Originally built as an exploratory SQLite notebook and SQL script, it has been remediated and modularized into a schema-validated SQLite analytical engine, CLI runner, headless chart exporter, and FastAPI microservice while preserving the cleaned reference notebook and SQL workbook.

## Key Objectives

* **Data Quality & Referential Integrity:** Normalize `ds_salaries` with `CHECK` constraints, lookup foreign keys (`experience_levels`, `employment_types`), and strip CSV index artifacts (`Unnamed: 0`).
* **Role-Specific Scope:** Isolate `"data analyst"` roles (`9` distinct job titles, `119` analyst rows) to avoid market generalization bias.
* **Monthly Compensation Estimation (IDR):** Convert annual USD salaries into monthly Indonesian Rupiah estimates using configurable, SQL-parameterized FX multipliers.
* **Early-Career Global Hotspots:** Rank countries offering `>= $20,000` USD average annual compensation for full-time Entry (`EN`) and Mid-level (`MI`) analysts.
* **Executive vs. Mid-Level Career Growth:** Compute chronological year-over-year salary gaps (`ORDER BY t_year.work_year ASC`) via Common Table Expressions (CTEs).

## Architecture & Repository Layout

```text
data-analyst-career-deep-dive/
├── main.py                                  # CLI (--health, --demo, --serve)
├── ds_salaries.csv                          # Bundled 607-row salary dataset
├── migrations/
│   └── 001_init_salaries.sql                # Normalized DDL, CHECKs & indexes
├── src/analyst_career/
│   ├── config.py                            # Externalized settings & path guard
│   ├── database.py                          # Context-managed CSV -> SQLite loader
│   ├── queries.py                           # Parameterized SQL analytical queries
│   ├── reporting.py                         # Headless Seaborn PNG & MD/JSON export
│   └── api.py                               # FastAPI service & Pydantic v2 schemas
├── tests/                                   # 6 offline unit & integration suites
├── docs/
│   ├── runbook.md                           # Operations & troubleshooting guide
│   └── adr/001-sqlite-career-analytics.md   # Architecture Decision Record
├── Portfolio_V2_DeepDive_Analyst.ipynb      # Remediated exploratory notebook
├── Script Modul 11.sql                      # Remediated standalone SQL script
├── Dockerfile                               # Multi-stage non-root python:3.11-slim
└── docker-compose.yml                       # Local API container orchestration
```

## Quickstart

### 1. Clone and Install

```bash
git clone https://github.com/subki72/data-analyst-career-deep-dive.git
cd data-analyst-career-deep-dive
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env
```

### 2. Run Offline CLI Health & Demo Analysis

```bash
# Verify SQLite migration + 607-row CSV integrity
python main.py --health

# Run full offline analysis and export Markdown/JSON/PNG charts
python main.py --demo --fx-rate 15000 --output-dir artifacts/
```

### 3. Run FastAPI Service

```bash
python main.py --serve
# Or via Makefile:
make run
```

Available HTTP endpoints:

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Liveness probe verifying bundled CSV ingestion (`607` rows) |
| `GET` | `/analyze` | Full deep-dive payload (`fx_rate_idr`, `min_salary_usd`, `keyword`) |
| `POST` | `/analyze` | Workspace-safe CSV analysis with Pydantic v2 validation |
| `GET` | `/career-growth` | Chronological CTE compensation trend (`EX` vs. `MI`) |
| `GET` | `/countries/top` | Ranked early-career full-time locations |

### 4. Run via Docker

```bash
docker compose up --build
curl http://127.0.0.1:8000/health
```

## Development Quality & Testing

All checks run 100% offline with zero external HTTP dependencies:

```bash
make lint       # ruff check, ruff format --check, flake8
make typecheck  # mypy --explicit-package-bases src main.py
make test       # pytest with coverage gate (--cov-fail-under=75)
```

## Key Analytical Findings (`ds_salaries.csv`)

* **Data Integrity:** `607` total rows (`119` Data Analyst rows across `9` titles) with `0` NULL fields.
* **Compensation Progression:** Executive (`EX`) full-time analysts average `$130,000` USD/year (`~162.5M IDR/month` at `15,000 IDR/USD`), compared to `$77,940.76` USD/year for Mid-level (`MI`) and `$57,111.88` USD/year for Entry-level (`EN`).
* **Top Early-Career Hotspots (`>= $20k` FT):** `US` (`$101,397.21`), `CA` (`$70,818.67`), `LU` (`$59,102.00`), `FR` (`$52,930.50`), and `GB` (`$50,875.60`).
* **Historical CTE Trend (`2020–2022`):** Chronological ordering reveals zero `EX` analyst records in `2020`, followed by a `$41,601.18` gap in `2021` and `$51,029.41` gap in `2022`.

## License

Licensed under the [MIT License](LICENSE).
