"""Integration tests for FastAPI analytical service endpoints and security boundaries."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.analyst_career.api import create_app
from src.analyst_career.config import Settings, get_settings


def test_health_endpoint_reports_ok_with_607_rows() -> None:
    """Verify GET /health validates bundled CSV ingestion and returns row count."""
    # Arrange
    client = TestClient(create_app())

    # Act
    response = client.get("/health")
    body = response.json()

    # Assert
    assert response.status_code == 200
    assert body["status"] == "ok"
    assert body["dataset_available"] is True
    assert body["dataset_rows"] == 607


def test_health_endpoint_degraded_when_default_csv_missing(tmp_path: Path) -> None:
    """Verify GET /health returns degraded status when default CSV is absent."""
    # Arrange
    base = get_settings()
    custom_settings = Settings(
        project_root=tmp_path,
        default_csv_path=tmp_path / "missing.csv",
        migration_path=base.migration_path,
        db_path=":memory:",
        fx_rate_idr=15000.0,
        min_salary_usd=20000.0,
        db_timeout_seconds=10.0,
        log_level="INFO",
        cors_origins=("http://localhost:3000",),
        api_host="0.0.0.0",
        api_port=8000,
    )
    client = TestClient(create_app(settings=custom_settings))

    # Act
    response = client.get("/health")
    body = response.json()

    # Assert
    assert response.status_code == 200
    assert body["status"] == "degraded"
    assert body["dataset_available"] is False
    assert body["dataset_rows"] == 0


def test_analyze_get_endpoint_returns_expected_analytics() -> None:
    """Verify GET /analyze returns complete structured analytics payload."""
    # Arrange
    client = TestClient(create_app())

    # Act
    response = client.get("/analyze", params={"fx_rate_idr": 16000.0, "min_salary_usd": 30000.0})
    body = response.json()

    # Assert
    assert response.status_code == 200
    assert body["null_row_count"] == 0
    assert body["summary"]["total_records"] == 607
    assert body["summary"]["fx_rate_idr"] == 16000.0
    years = [pt["work_year"] for pt in body["career_growth_trend"]]
    assert years == [2020, 2021, 2022]


def test_analyze_post_accepts_workspace_csv_and_blocks_traversal() -> None:
    """Verify POST /analyze works for workspace CSV and blocks path traversal with HTTP 400."""
    # Arrange
    client = TestClient(create_app())

    # Act
    ok_resp = client.post(
        "/analyze",
        json={"csv_path": "ds_salaries.csv", "fx_rate_idr": 15000.0, "min_salary_usd": 20000.0},
    )
    bad_resp = client.post(
        "/analyze",
        json={"csv_path": "../../etc/passwd.csv", "fx_rate_idr": 15000.0},
    )

    # Assert
    assert ok_resp.status_code == 200
    assert ok_resp.json()["summary"]["total_records"] == 607
    assert bad_resp.status_code == 400
    assert "escapes" in bad_resp.json()["detail"]


def test_analyze_post_rejects_invalid_pydantic_payload() -> None:
    """Verify POST /analyze rejects non-positive FX rate via Pydantic validation."""
    # Arrange
    client = TestClient(create_app())

    # Act
    response = client.post("/analyze", json={"fx_rate_idr": -500})

    # Assert
    assert response.status_code == 422


def test_career_growth_and_top_countries_endpoints() -> None:
    """Verify GET /career-growth and GET /countries/top endpoints return sorted results."""
    # Arrange
    client = TestClient(create_app())

    # Act
    growth_resp = client.get("/career-growth")
    countries_resp = client.get("/countries/top", params={"min_salary_usd": 50000.0})

    # Assert
    assert growth_resp.status_code == 200
    growth_items = growth_resp.json()["items"]
    assert [item["work_year"] for item in growth_items] == [2020, 2021, 2022]

    assert countries_resp.status_code == 200
    countries = countries_resp.json()["items"]
    assert len(countries) >= 3
    assert all(item["avg_sal_in_usd"] >= 50000.0 for item in countries)


def test_global_exception_handler_hides_internal_details(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify unhandled exceptions return generic HTTP 500 without leaking internals."""

    # Arrange
    def _broken_analysis(*_args: object, **_kwargs: object) -> dict[str, object]:
        raise RuntimeError("sensitive internal stack detail")

    monkeypatch.setattr("src.analyst_career.api.run_deep_dive_analysis", _broken_analysis)
    client = TestClient(create_app(), raise_server_exceptions=False)

    # Act
    response = client.get("/analyze")

    # Assert
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert "sensitive" not in response.text
