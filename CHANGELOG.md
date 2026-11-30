# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-11-30

### Added
- Normalized SQLite migration (`migrations/001_init_salaries.sql`) with `experience_levels` and `employment_types` lookup tables, `CHECK` constraints, and analytical indexes.
- Modular Python package `src/analyst_career/` (`config.py`, `database.py`, `queries.py`, `reporting.py`, `api.py`).
- CLI entrypoint (`main.py`) supporting `--health`, `--demo`, `--fx-rate`, `--min-salary-usd`, `--output-dir`, `--json`, and `--serve`.
- FastAPI service (`GET /health`, `GET /analyze`, `POST /analyze`, `GET /career-growth`, `GET /countries/top`) with Pydantic v2 validation and global exception boundaries.
- Headless Seaborn v0.13+ chart exporters and Markdown/JSON report generators.
- Comprehensive unit and integration test suite (`6` test files) verifying schema integrity, SQL parameterization, API behavior, CLI commands, and notebook fixes.
- Multi-stage non-root `Dockerfile`, `docker-compose.yml`, `Makefile`, pre-commit hooks, Dependabot config, and GitHub Actions CI/Release workflows.
- Governance documentation (`LICENSE`, `SECURITY.md`, `CONTRIBUTING.md`, `docs/runbook.md`, `docs/adr/001-sqlite-career-analytics.md`).

### Fixed
- Stripped CSV index artifact column (`Unnamed: 0`) during SQLite ingestion in both `Portfolio_V2_DeepDive_Analyst.ipynb` and `src/analyst_career/database.py`.
- Added explicit `ORDER BY t_year.work_year ASC` to Query 6 CTE in both `Portfolio_V2_DeepDive_Analyst.ipynb` and `Script Modul 11.sql`.
- Corrected misleading Query 6 SQL comment in `Script Modul 11.sql` (`mid ('MI') ke executive ('EX')`).
- Added explicit `conn.close()` lifecycle cleanup cell in `Portfolio_V2_DeepDive_Analyst.ipynb`.
- Added `.gitignore` excluding `.env`, `.env.*`, key material, caches, and runtime databases.
