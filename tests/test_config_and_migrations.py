"""Unit tests for externalized configuration, path safety, and SQL migrations."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from src.analyst_career.config import Settings, get_settings, resolve_workspace_csv_path
from src.analyst_career.database import (
    CareerDataError,
    apply_migrations,
    open_db_connection,
)


def test_get_settings_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify default Settings values load cleanly when env overrides are absent."""
    # Arrange
    for var in (
        "ANALYST_DB_PATH",
        "ANALYST_FX_RATE_IDR",
        "ANALYST_MIN_SALARY_USD",
        "ANALYST_DB_TIMEOUT_SECONDS",
        "ANALYST_API_PORT",
    ):
        monkeypatch.delenv(var, raising=False)
    get_settings.cache_clear()

    # Act
    settings = get_settings()

    # Assert
    assert settings.db_path == ":memory:"
    assert settings.fx_rate_idr == 15000.0
    assert settings.min_salary_usd == 20000.0
    assert settings.db_timeout_seconds == 10.0
    assert settings.default_csv_path.name == "ds_salaries.csv"
    assert settings.migration_path.name == "001_init_salaries.sql"
    get_settings.cache_clear()


def test_get_settings_invalid_fx_rate_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify non-positive FX rate configuration raises ValueError."""
    # Arrange
    monkeypatch.setenv("ANALYST_FX_RATE_IDR", "-100")
    get_settings.cache_clear()

    # Act & Assert
    with pytest.raises(ValueError, match="greater than zero"):
        get_settings()
    get_settings.cache_clear()


def test_get_settings_invalid_port_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify out-of-range TCP port configuration raises ValueError."""
    # Arrange
    monkeypatch.setenv("ANALYST_API_PORT", "70000")
    get_settings.cache_clear()

    # Act & Assert
    with pytest.raises(ValueError, match="between 1 and 65535"):
        get_settings()
    get_settings.cache_clear()


def test_resolve_workspace_csv_path_guards_traversal(tmp_path: Path) -> None:
    """Verify workspace CSV resolver blocks path traversal, absolute paths, and non-CSV files."""
    # Arrange
    csv_file = tmp_path / "salaries.csv"
    csv_file.write_text("work_year\n2022\n", encoding="utf-8")
    readme_file = tmp_path / "README.md"
    readme_file.write_text("# readme\n", encoding="utf-8")
    settings = Settings(
        project_root=tmp_path,
        default_csv_path=csv_file,
        migration_path=tmp_path / "001.sql",
        db_path=":memory:",
        fx_rate_idr=15000.0,
        min_salary_usd=20000.0,
        db_timeout_seconds=10.0,
        log_level="INFO",
        cors_origins=("http://localhost:3000",),
        api_host="0.0.0.0",
        api_port=8000,
    )

    # Act & Assert
    assert resolve_workspace_csv_path(None, settings=settings) == csv_file
    assert resolve_workspace_csv_path("salaries.csv", settings=settings) == csv_file.resolve()
    with pytest.raises(ValueError, match="escapes"):
        resolve_workspace_csv_path("../outside.csv", settings=settings)
    with pytest.raises(ValueError, match="Absolute"):
        resolve_workspace_csv_path(str(csv_file), settings=settings)
    with pytest.raises(ValueError, match=".csv"):
        resolve_workspace_csv_path("README.md", settings=settings)
    with pytest.raises(ValueError, match="not found"):
        resolve_workspace_csv_path("missing.csv", settings=settings)


def test_migration_creates_normalized_tables_and_indexes() -> None:
    """Verify SQL migration establishes lookup tables, main table, and performance indexes."""
    # Arrange & Act
    with open_db_connection(":memory:") as conn:
        apply_migrations(conn)
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()}
        indexes = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='index';").fetchall()}
        fk_enabled = conn.execute("PRAGMA foreign_keys;").fetchone()[0]

    # Assert
    assert {"experience_levels", "employment_types", "ds_salaries"}.issubset(tables)
    assert {
        "idx_ds_salaries_work_year",
        "idx_ds_salaries_experience_level",
        "idx_ds_salaries_employment_type",
        "idx_ds_salaries_company_location",
        "idx_ds_salaries_job_title",
    }.issubset(indexes)
    assert fk_enabled == 1


def test_apply_migrations_missing_file_raises(tmp_path: Path) -> None:
    """Verify missing migration SQL script raises CareerDataError."""
    # Arrange
    missing_sql = tmp_path / "missing.sql"
    conn = sqlite3.connect(":memory:")

    # Act & Assert
    try:
        with pytest.raises(CareerDataError, match="Migration file not found"):
            apply_migrations(conn, migration_path=missing_sql)
    finally:
        conn.close()
