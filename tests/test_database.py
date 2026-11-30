"""Unit tests for SQLite CSV ingestion, schema validation, and connection safety."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from src.analyst_career.config import get_settings
from src.analyst_career.database import (
    REQUIRED_COLUMNS,
    CareerDataError,
    ingest_salaries_csv,
    open_db_connection,
)


def _write_csv(path: Path, header: str, rows: list[str]) -> Path:
    """Write a UTF-8 LF CSV fixture file."""
    content = "\n".join([header, *rows]) + "\n"
    path.write_text(content, encoding="utf-8", newline="\n")
    return path


def test_ingest_salaries_csv_strips_unnamed_index_column(tmp_path: Path) -> None:
    """Verify leading CSV index column (`Unnamed: 0`) is stripped prior to SQLite load."""
    # Arrange
    csv_path = _write_csv(
        tmp_path / "salaries_with_index.csv",
        ",work_year,experience_level,employment_type,job_title,salary,salary_currency,"
        "salary_in_usd,employee_residence,remote_ratio,company_location,company_size",
        [
            "0,2021,MI,FT,Data Analyst,75000,USD,75000,US,100,US,M",
            "1,2022,EX,FT,Lead Data Analyst,150000,USD,150000,US,100,US,L",
        ],
    )

    # Act
    with open_db_connection(":memory:") as conn:
        inserted = ingest_salaries_csv(conn, csv_path)
        cols = [row["name"] for row in conn.execute("PRAGMA table_info(ds_salaries);").fetchall()]

    # Assert
    assert inserted == 2
    assert "Unnamed: 0" not in cols
    assert all(col in cols for col in REQUIRED_COLUMNS)


def test_ingest_bundled_dataset_loads_all_607_rows() -> None:
    """Verify bundled ds_salaries.csv ingests completely without Unnamed: 0 column."""
    # Arrange
    csv_path = get_settings().default_csv_path

    # Act
    with open_db_connection(":memory:") as conn:
        inserted = ingest_salaries_csv(conn, csv_path)
        cols = [row["name"] for row in conn.execute("PRAGMA table_info(ds_salaries);").fetchall()]
        db_count = conn.execute("SELECT COUNT(*) FROM ds_salaries;").fetchone()[0]

    # Assert
    assert inserted == 607
    assert db_count == 607
    assert not any(col.startswith("Unnamed") for col in cols)


def test_ingest_missing_required_column_raises(tmp_path: Path) -> None:
    """Verify CSV files lacking required columns fail explicitly with CareerDataError."""
    # Arrange
    csv_path = _write_csv(
        tmp_path / "missing_col.csv",
        "work_year,experience_level,employment_type,job_title",
        ["2022,MI,FT,Data Analyst"],
    )

    # Act & Assert
    with open_db_connection(":memory:") as conn, pytest.raises(CareerDataError, match="missing required columns"):
        ingest_salaries_csv(conn, csv_path)


def test_ingest_empty_csv_raises(tmp_path: Path) -> None:
    """Verify empty CSV file raises CareerDataError."""
    # Arrange
    csv_path = tmp_path / "empty.csv"
    csv_path.write_text("", encoding="utf-8")

    # Act & Assert
    with open_db_connection(":memory:") as conn, pytest.raises(CareerDataError, match="empty"):
        ingest_salaries_csv(conn, csv_path)


def test_ingest_invalid_experience_level_violates_fk_or_check(tmp_path: Path) -> None:
    """Verify invalid experience_level code fails SQLite FK/CHECK enforcement."""
    # Arrange
    csv_path = _write_csv(
        tmp_path / "bad_level.csv",
        "work_year,experience_level,employment_type,job_title,salary,salary_currency,"
        "salary_in_usd,employee_residence,remote_ratio,company_location,company_size",
        ["2022,XX,FT,Data Analyst,60000,USD,60000,US,100,US,M"],
    )

    # Act & Assert
    with open_db_connection(":memory:") as conn, pytest.raises(CareerDataError, match="constraint violation"):
        ingest_salaries_csv(conn, csv_path)


def test_ingest_null_salary_raises_validation_error(tmp_path: Path) -> None:
    """Verify CSV row with missing numeric field raises CareerDataError."""
    # Arrange
    csv_path = _write_csv(
        tmp_path / "null_val.csv",
        "work_year,experience_level,employment_type,job_title,salary,salary_currency,"
        "salary_in_usd,employee_residence,remote_ratio,company_location,company_size",
        ["2022,MI,FT,Data Analyst,60000,USD,,US,100,US,M"],
    )

    # Act & Assert
    with open_db_connection(":memory:") as conn, pytest.raises(CareerDataError, match="NULL"):
        ingest_salaries_csv(conn, csv_path)


def test_open_db_connection_rejects_invalid_timeout() -> None:
    """Verify non-positive SQLite timeout is rejected immediately."""
    # Arrange & Act & Assert
    with pytest.raises(CareerDataError, match="timeout"), open_db_connection(":memory:", timeout=0):
        pass


def test_open_db_connection_closes_on_error(tmp_path: Path) -> None:
    """Verify context manager closes SQLite connection even when an exception occurs."""
    # Arrange
    db_file = tmp_path / "test.db"
    captured_conn: sqlite3.Connection | None = None

    # Act
    with pytest.raises(RuntimeError, match="boom"), open_db_connection(db_file) as conn:
        captured_conn = conn
        raise RuntimeError("boom")

    # Assert
    assert captured_conn is not None
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        captured_conn.execute("SELECT 1;")
