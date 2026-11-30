"""CLI entrypoint for Data Analyst Career Deep Dive."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

import uvicorn

from src.analyst_career.config import configure_logging, get_settings
from src.analyst_career.database import (
    CareerDataError,
    ingest_salaries_csv,
    open_db_connection,
)
from src.analyst_career.queries import check_null_rows, run_deep_dive_analysis
from src.analyst_career.reporting import (
    format_markdown_report,
    write_analysis_artifacts,
)

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    """Create the argument parser for CLI operations."""
    settings = get_settings()
    parser = argparse.ArgumentParser(
        prog="analyst-career",
        description="Data Analyst Career Deep Dive CLI and FastAPI server runner.",
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument("--health", action="store_true", help="Validate schema and bundled dataset integrity.")
    mode_group.add_argument("--demo", action="store_true", help="Execute offline SQL deep-dive demo analysis.")
    mode_group.add_argument("--serve", action="store_true", help="Launch the FastAPI HTTP server.")

    parser.add_argument("--csv", type=Path, default=None, help="Optional CSV path (defaults to bundled dataset).")
    parser.add_argument("--fx-rate", type=float, default=settings.fx_rate_idr, help="USD to IDR FX multiplier.")
    parser.add_argument(
        "--min-salary-usd",
        type=float,
        default=settings.min_salary_usd,
        help="Minimum average USD salary for early-career country ranking.",
    )
    parser.add_argument("--keyword", type=str, default="data analyst", help="Case-insensitive job title filter.")
    parser.add_argument("--output-dir", type=Path, default=None, help="Optional directory to write report and charts.")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Render CLI output as JSON.")
    parser.add_argument("--host", type=str, default=settings.api_host, help="API server bind host.")
    parser.add_argument("--port", type=int, default=settings.api_port, help="API server bind port.")
    return parser


def run_health_check(csv_path: Path | None = None) -> int:
    """Verify SQLite migration and CSV dataset ingestion integrity."""
    settings = get_settings()
    target_csv = csv_path or settings.default_csv_path
    try:
        with open_db_connection(":memory:", timeout=settings.db_timeout_seconds) as conn:
            row_count = ingest_salaries_csv(conn, target_csv, migration_path=settings.migration_path)
            null_rows = check_null_rows(conn)
    except CareerDataError as exc:
        logger.error("Health check failed: %s", exc)
        sys.stderr.write(json.dumps({"status": "unhealthy", "error": str(exc)}) + "\n")
        return 1

    payload = {
        "status": "ok",
        "dataset": target_csv.name,
        "dataset_rows": row_count,
        "null_rows": len(null_rows),
    }
    logger.info("Health check passed (%d rows verified)", row_count)
    sys.stdout.write(json.dumps(payload, indent=2) + "\n")
    return 0


def run_demo(
    csv_path: Path | None,
    fx_rate_idr: float,
    min_salary_usd: float,
    keyword: str,
    output_dir: Path | None,
    as_json: bool,
) -> int:
    """Execute the complete offline deep-dive SQL pipeline against in-memory SQLite."""
    settings = get_settings()
    target_csv = csv_path or settings.default_csv_path
    try:
        with open_db_connection(":memory:", timeout=settings.db_timeout_seconds) as conn:
            ingest_salaries_csv(conn, target_csv, migration_path=settings.migration_path)
            analysis = run_deep_dive_analysis(
                conn,
                fx_rate_idr=fx_rate_idr,
                min_salary_usd=min_salary_usd,
                keyword=keyword,
            )
    except (CareerDataError, ValueError) as exc:
        logger.error("Demo analysis failed: %s", exc)
        sys.stderr.write(f"Error: {exc}\n")
        return 1

    if output_dir is not None:
        artifacts = write_analysis_artifacts(analysis, output_dir)
        logger.info("Generated %d artifacts in %s", len(artifacts), output_dir)

    rendered = json.dumps(analysis, indent=2) if as_json else format_markdown_report(analysis)
    sys.stdout.write(rendered if rendered.endswith("\n") else rendered + "\n")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Parse CLI arguments and dispatch the requested execution mode."""
    settings = get_settings()
    configure_logging(settings.log_level)
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.health:
        return run_health_check(csv_path=args.csv)
    if args.serve:
        logger.info("Starting API server on %s:%d", args.host, args.port)
        uvicorn.run("src.analyst_career.api:app", host=args.host, port=args.port)
        return 0
    return run_demo(
        csv_path=args.csv,
        fx_rate_idr=args.fx_rate,
        min_salary_usd=args.min_salary_usd,
        keyword=args.keyword,
        output_dir=args.output_dir,
        as_json=args.as_json,
    )


if __name__ == "__main__":
    sys.exit(main())
