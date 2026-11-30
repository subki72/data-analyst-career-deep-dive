"""Externalized runtime configuration and workspace path guards."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

logger = logging.getLogger(__name__)

DEFAULT_FX_RATE_IDR = 15000.0
DEFAULT_MIN_SALARY_USD = 20000.0
DEFAULT_DB_TIMEOUT_SECONDS = 10.0
DEFAULT_MAX_CSV_BYTES = 20 * 1024 * 1024
DEFAULT_CORS_ORIGINS: tuple[str, ...] = (
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
)


@dataclass(frozen=True)
class Settings:
    """Immutable application settings loaded from environment variables."""

    project_root: Path
    default_csv_path: Path
    migration_path: Path
    db_path: str
    fx_rate_idr: float
    min_salary_usd: float
    db_timeout_seconds: float
    log_level: str
    cors_origins: tuple[str, ...]
    api_host: str
    api_port: int


def _parse_positive_float(env_name: str, default: float) -> float:
    """Parse a strictly positive float from an environment variable."""
    raw_value = os.getenv(env_name)
    if raw_value is None or not raw_value.strip():
        return default
    try:
        parsed = float(raw_value)
    except ValueError as exc:
        raise ValueError(f"Invalid float value for {env_name}: {raw_value!r}") from exc
    if parsed <= 0:
        raise ValueError(f"{env_name} must be greater than zero, got {parsed}")
    return parsed


def _parse_non_negative_float(env_name: str, default: float) -> float:
    """Parse a non-negative float from an environment variable."""
    raw_value = os.getenv(env_name)
    if raw_value is None or not raw_value.strip():
        return default
    try:
        parsed = float(raw_value)
    except ValueError as exc:
        raise ValueError(f"Invalid float value for {env_name}: {raw_value!r}") from exc
    if parsed < 0:
        raise ValueError(f"{env_name} must be non-negative, got {parsed}")
    return parsed


def _parse_port(env_name: str, default: int) -> int:
    """Parse a valid TCP port from an environment variable."""
    raw_value = os.getenv(env_name)
    if raw_value is None or not raw_value.strip():
        return default
    try:
        port = int(raw_value)
    except ValueError as exc:
        raise ValueError(f"Invalid port for {env_name}: {raw_value!r}") from exc
    if not (1 <= port <= 65535):
        raise ValueError(f"{env_name} must be between 1 and 65535, got {port}")
    return port


def _parse_cors_origins(raw_value: str | None) -> tuple[str, ...]:
    """Parse comma-separated CORS origins with safe localhost fallback."""
    if raw_value is None or not raw_value.strip():
        return DEFAULT_CORS_ORIGINS
    origins = tuple(item.strip() for item in raw_value.split(",") if item.strip())
    return origins or DEFAULT_CORS_ORIGINS


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load and cache runtime application settings."""
    load_dotenv(override=False)
    project_root = Path(__file__).resolve().parents[2]
    return Settings(
        project_root=project_root,
        default_csv_path=project_root / "ds_salaries.csv",
        migration_path=project_root / "migrations" / "001_init_salaries.sql",
        db_path=os.getenv("ANALYST_DB_PATH", ":memory:").strip() or ":memory:",
        fx_rate_idr=_parse_positive_float("ANALYST_FX_RATE_IDR", DEFAULT_FX_RATE_IDR),
        min_salary_usd=_parse_non_negative_float("ANALYST_MIN_SALARY_USD", DEFAULT_MIN_SALARY_USD),
        db_timeout_seconds=_parse_positive_float("ANALYST_DB_TIMEOUT_SECONDS", DEFAULT_DB_TIMEOUT_SECONDS),
        log_level=os.getenv("ANALYST_LOG_LEVEL", "INFO").strip().upper() or "INFO",
        cors_origins=_parse_cors_origins(os.getenv("ANALYST_CORS_ORIGINS")),
        api_host=os.getenv("ANALYST_API_HOST", "0.0.0.0").strip() or "0.0.0.0",
        api_port=_parse_port("ANALYST_API_PORT", 8000),
    )


def resolve_workspace_csv_path(raw_path: str | None, settings: Settings | None = None) -> Path:
    """Resolve a CSV path strictly inside the repository workspace to prevent path traversal.

    Args:
        raw_path: Optional user-supplied relative path within the workspace.
        settings: Optional Settings instance; loads default cached settings when omitted.

    Returns:
        Resolved CSV Path contained inside `settings.project_root`.

    Raises:
        ValueError: If the path escapes the workspace, lacks `.csv` suffix, or does not exist.
    """
    active_settings = settings or get_settings()
    if raw_path is None or not raw_path.strip():
        return active_settings.default_csv_path

    candidate_input = Path(raw_path.strip())
    if candidate_input.is_absolute():
        raise ValueError("Absolute paths are not permitted for workspace CSV resolution.")

    workspace_root = active_settings.project_root.resolve()
    resolved = (workspace_root / candidate_input).resolve()
    if not resolved.is_relative_to(workspace_root):
        raise ValueError("Requested CSV path escapes the allowed workspace directory.")
    if resolved.suffix.lower() != ".csv":
        raise ValueError("Only .csv dataset files are supported.")
    if not resolved.is_file():
        raise ValueError(f"Dataset file not found inside workspace: {candidate_input.as_posix()}")

    logger.info("Resolved workspace dataset path: %s", resolved.name)
    return resolved


def configure_logging(level: str = "INFO") -> None:
    """Configure structured leveled logging for CLI and API execution."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
