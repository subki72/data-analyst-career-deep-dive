# ADR-001: Normalized SQLite Schema and Layered Python Architecture

## Status
Accepted (2026-11-30)

## Context
The initial repository implemented exploratory analysis in a standalone Jupyter notebook (`Portfolio_V2_DeepDive_Analyst.ipynb`) and an ad-hoc SQL file (`Script Modul 11.sql`). Several defects surfaced during technical review:
1. `pandas.DataFrame.to_sql()` persisted CSV index artifact `Unnamed: 0` into SQLite.
2. Query 6 CTE omitted an `ORDER BY`, leaving year-over-year executive vs. mid-level growth order unguaranteed.
3. No automated tests, schema constraints, API layer, or reproducible container packaging existed.

## Decision
1. Introduce a normalized SQLite migration script (`migrations/001_init_salaries.sql`) with reference tables (`experience_levels`, `employment_types`), `CHECK` constraints, foreign keys (`PRAGMA foreign_keys = ON`), and query indexes.
2. Modularize Python logic into `src/analyst_career/` separating configuration (`config.py`), ingestion (`database.py`), parameterized SQL (`queries.py`), headless Seaborn reporting (`reporting.py`), and HTTP delivery (`api.py`), leaving zero raw SQL inside API routes.
3. Preserve and fix `Portfolio_V2_DeepDive_Analyst.ipynb` and `Script Modul 11.sql` while keeping all default tests and CLI demos 100% offline.

## Consequences
- **Positive**: Deterministic schema validation, SQL injection immunity via parameterized queries, testable module boundaries (>75% coverage), and one-command Docker/Makefile execution.
- **Trade-off**: CSV datasets exceeding `CHECK` domain enumerations (e.g., new experience codes) require an explicit schema migration (`002_*.sql`) prior to ingestion.
