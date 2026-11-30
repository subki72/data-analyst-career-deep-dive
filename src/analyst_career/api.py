"""FastAPI web service exposing Data Analyst career deep-dive analytics."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from src.analyst_career import __version__
from src.analyst_career.config import Settings, get_settings, resolve_workspace_csv_path
from src.analyst_career.database import (
    CareerDataError,
    ingest_salaries_csv,
    open_db_connection,
)
from src.analyst_career.queries import (
    career_growth_cte_trend,
    run_deep_dive_analysis,
    top_countries_early_career,
)

logger = logging.getLogger(__name__)


class AnalyzeRequest(BaseModel):
    """Request schema for POST /analyze."""

    csv_path: str | None = Field(default=None, description="Optional workspace-relative CSV dataset path.")
    fx_rate_idr: float = Field(default=15000.0, gt=0, le=1_000_000, description="USD to IDR conversion rate.")
    min_salary_usd: float = Field(default=20000.0, ge=0, le=10_000_000, description="Minimum average USD salary.")
    keyword: str = Field(default="data analyst", min_length=1, max_length=100, description="Role filter keyword.")


class HealthResponse(BaseModel):
    """Liveness and dataset readiness response schema."""

    status: str
    version: str
    dataset_available: bool
    dataset_rows: int


class SalaryLevelMetric(BaseModel):
    """Monthly IDR salary estimation grouped by experience level."""

    experience_level: str
    avg_salary_usd: float
    avg_sal_rp_monthly: float
    role_count: int


class SalaryEmploymentMetric(BaseModel):
    """Monthly IDR salary estimation grouped by experience level and employment type."""

    experience_level: str
    employment_type: str
    avg_salary_usd: float
    avg_sal_rp_monthly: float
    role_count: int


class CountrySalaryMetric(BaseModel):
    """Early-career full-time salary metric by company country."""

    company_location: str
    avg_sal_in_usd: float
    role_count: int


class CareerGrowthPoint(BaseModel):
    """Yearly Executive vs. Mid-level salary comparison record."""

    work_year: int
    sal_in_usd_ex: float | None
    sal_in_usd_mi: float | None
    differences: float | None


class AnalysisSummary(BaseModel):
    """High-level KPI summary for the analyzed salary cohort."""

    total_records: int
    analyst_records: int
    avg_salary_usd: float
    avg_sal_rp_monthly: float
    fx_rate_idr: float
    keyword: str


class AnalysisResponse(BaseModel):
    """Full analytical payload returned by /analyze endpoints."""

    null_row_count: int
    summary: AnalysisSummary
    analyst_titles: list[str]
    monthly_idr_by_level: list[SalaryLevelMetric]
    monthly_idr_by_employment: list[SalaryEmploymentMetric]
    top_countries_early_career: list[CountrySalaryMetric]
    career_growth_trend: list[CareerGrowthPoint]


class CareerGrowthResponse(BaseModel):
    """Response wrapper for GET /career-growth."""

    keyword: str
    items: list[CareerGrowthPoint]


class TopCountriesResponse(BaseModel):
    """Response wrapper for GET /countries/top."""

    keyword: str
    min_salary_usd: float
    items: list[CountrySalaryMetric]


def _get_app_settings(request: Request) -> Settings:
    """Retrieve Settings attached to FastAPI state with default fallback."""
    settings: Settings | None = getattr(request.app.state, "settings", None)
    return settings or get_settings()


def _load_ingested_analysis(
    csv_path: Path,
    settings: Settings,
    fx_rate_idr: float,
    min_salary_usd: float,
    keyword: str,
) -> dict[str, Any]:
    """Ingest workspace CSV into an isolated in-memory SQLite DB and run analytics."""
    with open_db_connection(":memory:", timeout=settings.db_timeout_seconds) as conn:
        ingest_salaries_csv(conn, csv_path, migration_path=settings.migration_path)
        return run_deep_dive_analysis(
            conn,
            fx_rate_idr=fx_rate_idr,
            min_salary_usd=min_salary_usd,
            keyword=keyword,
        )


async def _handle_career_data_error(_request: Request, exc: Exception) -> JSONResponse:
    """Handle expected domain/CSV errors without exposing internal traces."""
    logger.warning("Data validation error handled by API boundary: %s", exc)
    return JSONResponse(status_code=400, content={"detail": str(exc)})


async def _handle_value_error(_request: Request, exc: Exception) -> JSONResponse:
    """Handle path or parameter validation errors safely."""
    logger.warning("Input validation error handled by API boundary: %s", exc)
    return JSONResponse(status_code=400, content={"detail": str(exc)})


async def _handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
    """Catch-all exception boundary returning a generic 500 JSON payload."""
    logger.exception("Unhandled API error: %s", exc)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


async def health_endpoint(request: Request) -> HealthResponse:
    """Verify service readiness and bundled dataset schema integrity."""
    settings = _get_app_settings(request)
    if not settings.default_csv_path.is_file():
        return HealthResponse(status="degraded", version=__version__, dataset_available=False, dataset_rows=0)

    with open_db_connection(":memory:", timeout=settings.db_timeout_seconds) as conn:
        row_count = ingest_salaries_csv(conn, settings.default_csv_path, migration_path=settings.migration_path)
    return HealthResponse(status="ok", version=__version__, dataset_available=True, dataset_rows=row_count)


async def analyze_get_endpoint(
    request: Request,
    fx_rate_idr: float = Query(default=15000.0, gt=0, le=1_000_000),
    min_salary_usd: float = Query(default=20000.0, ge=0, le=10_000_000),
    keyword: str = Query(default="data analyst", min_length=1, max_length=100),
) -> AnalysisResponse:
    """Run deep-dive salary analytics on the default bundled dataset."""
    settings = _get_app_settings(request)
    csv_path = resolve_workspace_csv_path(None, settings=settings)
    payload = _load_ingested_analysis(csv_path, settings, fx_rate_idr, min_salary_usd, keyword)
    return AnalysisResponse.model_validate(payload)


async def analyze_post_endpoint(request: Request, body: AnalyzeRequest) -> AnalysisResponse:
    """Run deep-dive salary analytics with workspace-safe CSV override and filters."""
    settings = _get_app_settings(request)
    csv_path = resolve_workspace_csv_path(body.csv_path, settings=settings)
    payload = _load_ingested_analysis(
        csv_path,
        settings,
        body.fx_rate_idr,
        body.min_salary_usd,
        body.keyword,
    )
    return AnalysisResponse.model_validate(payload)


async def career_growth_endpoint(
    request: Request,
    keyword: str = Query(default="data analyst", min_length=1, max_length=100),
) -> CareerGrowthResponse:
    """Return chronological Executive vs. Mid-level compensation trend."""
    settings = _get_app_settings(request)
    csv_path = resolve_workspace_csv_path(None, settings=settings)
    with open_db_connection(":memory:", timeout=settings.db_timeout_seconds) as conn:
        ingest_salaries_csv(conn, csv_path, migration_path=settings.migration_path)
        items = career_growth_cte_trend(conn, keyword=keyword)
    return CareerGrowthResponse(keyword=keyword.strip(), items=[CareerGrowthPoint.model_validate(r) for r in items])


async def top_countries_endpoint(
    request: Request,
    min_salary_usd: float = Query(default=20000.0, ge=0, le=10_000_000),
    keyword: str = Query(default="data analyst", min_length=1, max_length=100),
) -> TopCountriesResponse:
    """Return top countries paying competitive early-career Data Analyst compensation."""
    settings = _get_app_settings(request)
    csv_path = resolve_workspace_csv_path(None, settings=settings)
    with open_db_connection(":memory:", timeout=settings.db_timeout_seconds) as conn:
        ingest_salaries_csv(conn, csv_path, migration_path=settings.migration_path)
        items = top_countries_early_career(conn, min_salary_usd=min_salary_usd, keyword=keyword)
    return TopCountriesResponse(
        keyword=keyword.strip(),
        min_salary_usd=min_salary_usd,
        items=[CountrySalaryMetric.model_validate(r) for r in items],
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construct and configure the FastAPI application instance."""
    active_settings = settings or get_settings()
    app = FastAPI(
        title="Data Analyst Career Deep Dive API",
        version=__version__,
        description="SQLite-backed analytical API for Data Analyst compensation and career growth.",
    )
    app.state.settings = active_settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(active_settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "Authorization"],
    )
    app.add_exception_handler(CareerDataError, _handle_career_data_error)
    app.add_exception_handler(ValueError, _handle_value_error)
    app.add_exception_handler(Exception, _handle_unexpected_error)

    app.add_api_route("/health", health_endpoint, methods=["GET"], response_model=HealthResponse)
    app.add_api_route("/analyze", analyze_get_endpoint, methods=["GET"], response_model=AnalysisResponse)
    app.add_api_route("/analyze", analyze_post_endpoint, methods=["POST"], response_model=AnalysisResponse)
    app.add_api_route(
        "/career-growth",
        career_growth_endpoint,
        methods=["GET"],
        response_model=CareerGrowthResponse,
    )
    app.add_api_route(
        "/countries/top",
        top_countries_endpoint,
        methods=["GET"],
        response_model=TopCountriesResponse,
    )
    return app


app = create_app()
