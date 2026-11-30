"""SQLite schema migration and context-managed salary dataset ingestion."""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pandas as pd

from src.analyst_career.config import (
    DEFAULT_DB_TIMEOUT_SECONDS,
    DEFAULT_MAX_CSV_BYTES,
    get_settings,
)

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS: tuple[str, ...] = (
    "work_year",
    "experience_level",
    "employment_type",
    "job_title",
    "salary",
    "salary_currency",
    "salary_in_usd",
    "employee_residence",
    "remote_ratio",
    "company_location",
    "company_size",
)

INTEGER_COLUMNS: tuple[str, ...] = (
    "work_year",
    "salary",
    "salary_in_usd",
    "remote_ratio",
)

STRING_COLUMNS: tuple[str, ...] = (
    "experience_level",
    "employment_type",
    "job_title",
    "salary_currency",
    "employee_residence",
    "company_location",
    "company_size",
)


class CareerDataError(Exception):
    """Domain exception raised on schema, CSV validation, or SQLite ingestion errors."""


@contextmanager
def open_db_connection(
    db_path: str | Path = ":memory:",
    timeout: float = DEFAULT_DB_TIMEOUT_SECONDS,
) -> Iterator[sqlite3.Connection]:
    """Yield a configured SQLite connection with foreign keys enabled and guaranteed cleanup.

    Args:
        db_path: SQLite database path or `:memory:`.
        timeout: Lock timeout in seconds for SQLite connection acquisition.

    Yields:
        Active `sqlite3.Connection` configured with `sqlite3.Row` and `PRAGMA foreign_keys = ON`.
    """
    if timeout <= 0:
        raise CareerDataError("Database timeout must be greater than zero.")

    conn = sqlite3.connect(str(db_path), timeout=timeout)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def apply_migrations(conn: sqlite3.Connection, migration_path: Path | None = None) -> None:
    """Apply SQLite DDL migrations from disk onto the active connection.

    Args:
        conn: Open SQLite connection.
        migration_path: Optional path to the SQL migration file.

    Raises:
        CareerDataError: If the migration file is missing or SQL execution fails.
    """
    target_path = migration_path or get_settings().migration_path
    if not target_path.is_file():
        raise CareerDataError(f"Migration file not found: {target_path}")

    try:
        ddl_sql = target_path.read_text(encoding="utf-8")
        conn.executescript(ddl_sql)
        conn.execute("PRAGMA foreign_keys = ON;")
    except (OSError, sqlite3.Error) as exc:
        logger.error("Failed to apply SQL migration %s: %s", target_path.name, exc)
        raise CareerDataError(f"Failed to apply database schema migration: {exc}") from exc


def _validate_and_normalize_df(df: pd.DataFrame) -> pd.DataFrame:
    """Strip CSV index artifacts, verify required schema columns, and normalize types."""
    cleaned = df.loc[:, ~df.columns.astype(str).str.startswith("Unnamed")].copy()
    if cleaned.empty:
        raise CareerDataError("Dataset CSV contains zero rows.")

    missing = [col for col in REQUIRED_COLUMNS if col not in cleaned.columns]
    if missing:
        raise CareerDataError(f"Dataset CSV missing required columns: {', '.join(missing)}")

    cleaned = cleaned.loc[:, list(REQUIRED_COLUMNS)].copy()

    if cleaned.isna().any().any():
        null_cols = [col for col in REQUIRED_COLUMNS if cleaned[col].isna().any()]
        raise CareerDataError(f"Dataset CSV contains NULL values in columns: {', '.join(null_cols)}")

    for col in INTEGER_COLUMNS:
        try:
            numeric_series = pd.to_numeric(cleaned[col], errors="raise")
            if (numeric_series % 1 != 0).any():
                raise CareerDataError(f"Column {col!r} must contain integer values.")
            cleaned[col] = numeric_series.astype("int64")
        except (ValueError, TypeError) as exc:
            raise CareerDataError(f"Column {col!r} contains invalid integer values.") from exc

    for col in STRING_COLUMNS:
        cleaned[col] = cleaned[col].astype(str).str.strip()
        if (cleaned[col] == "").any():
            raise CareerDataError(f"Column {col!r} contains empty string values.")

    return cleaned


def load_and_clean_salaries_df(csv_path: Path, max_bytes: int = DEFAULT_MAX_CSV_BYTES) -> pd.DataFrame:
    """Load, validate, and clean salary records from a CSV file.

    Args:
        csv_path: Path to the salaries CSV file.
        max_bytes: Maximum permitted file size in bytes.

    Returns:
        Normalized DataFrame ready for SQLite insertion without `Unnamed` index columns.

    Raises:
        CareerDataError: If the file is missing, oversized, malformed, or fails validation.
    """
    if not csv_path.exists() or not csv_path.is_file():
        raise CareerDataError(f"CSV file not found: {csv_path}")

    file_size = csv_path.stat().st_size
    if file_size == 0:
        raise CareerDataError(f"CSV file is empty: {csv_path.name}")
    if file_size > max_bytes:
        raise CareerDataError(f"CSV file exceeds maximum allowed size ({max_bytes} bytes).")

    try:
        raw_df = pd.read_csv(csv_path)
    except (OSError, pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError) as exc:
        logger.error("Failed parsing CSV file %s: %s", csv_path.name, exc)
        raise CareerDataError(f"Unable to parse CSV file {csv_path.name}: {exc}") from exc

    return _validate_and_normalize_df(raw_df)


def ingest_salaries_csv(
    conn: sqlite3.Connection,
    csv_path: Path,
    migration_path: Path | None = None,
    replace_existing: bool = True,
) -> int:
    """Initialize schema migrations and ingest a validated salaries CSV into SQLite.

    Args:
        conn: Open SQLite connection.
        csv_path: Path to the source CSV dataset.
        migration_path: Optional override path to DDL migration script.
        replace_existing: Whether to clear existing `ds_salaries` rows prior to insertion.

    Returns:
        Number of inserted salary records.

    Raises:
        CareerDataError: On CSV validation, schema, or database constraint failure.
    """
    apply_migrations(conn, migration_path=migration_path)
    cleaned_df = load_and_clean_salaries_df(csv_path)

    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        if replace_existing:
            conn.execute("DELETE FROM ds_salaries;")
        cleaned_df.to_sql("ds_salaries", conn, if_exists="append", index=False)
    except (sqlite3.Error, pd.errors.DatabaseError, ValueError) as exc:
        logger.error("SQLite ingestion failed for %s: %s", csv_path.name, exc)
        raise CareerDataError(f"Database ingestion constraint violation: {exc}") from exc

    row_count = len(cleaned_df)
    logger.info("Ingested %d validated salary records from %s", row_count, csv_path.name)
    return row_count
