"""Unit tests for headless Seaborn chart exporters and Markdown/JSON reporting."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.analyst_career.config import get_settings
from src.analyst_career.database import ingest_salaries_csv, open_db_connection
from src.analyst_career.queries import run_deep_dive_analysis
from src.analyst_career.reporting import (
    export_charts,
    format_markdown_report,
    plot_career_growth_trend,
    plot_monthly_idr_by_level,
    plot_top_countries,
    write_analysis_artifacts,
)


def _sample_analysis() -> dict[str, object]:
    """Load real offline deep-dive payload from bundled ds_salaries.csv."""
    csv_path = get_settings().default_csv_path
    with open_db_connection(":memory:") as conn:
        ingest_salaries_csv(conn, csv_path)
        return run_deep_dive_analysis(conn)


def test_plot_helpers_generate_valid_png_files(tmp_path: Path) -> None:
    """Verify all three analytical chart plotters write valid PNG images headlessly."""
    # Arrange
    analysis = _sample_analysis()

    # Act
    monthly_records = analysis["monthly_idr_by_level"]
    country_records = analysis["top_countries_early_career"]
    growth_records = analysis["career_growth_trend"]
    idr_png = plot_monthly_idr_by_level(monthly_records, tmp_path / "idr.png")  # type: ignore[arg-type]
    country_png = plot_top_countries(country_records, tmp_path / "countries.png")  # type: ignore[arg-type]
    growth_png = plot_career_growth_trend(growth_records, tmp_path / "growth.png")  # type: ignore[arg-type]

    # Assert
    for chart in (idr_png, country_png, growth_png):
        assert chart.is_file()
        assert chart.read_bytes()[:4] == b"\x89PNG"


def test_plot_helpers_reject_empty_records(tmp_path: Path) -> None:
    """Verify plotting helpers raise explicit ValueError when given empty slices."""
    # Arrange & Act & Assert
    with pytest.raises(ValueError, match="empty"):
        plot_monthly_idr_by_level([], tmp_path / "a.png")
    with pytest.raises(ValueError, match="empty"):
        plot_top_countries([], tmp_path / "b.png")
    with pytest.raises(ValueError, match="empty"):
        plot_career_growth_trend([], tmp_path / "c.png")


def test_export_charts_skips_empty_sections(tmp_path: Path) -> None:
    """Verify export_charts gracefully skips empty data sections without raising."""
    # Arrange
    partial_payload = {
        "monthly_idr_by_level": [
            {"experience_level": "MI", "avg_salary_usd": 75000.0, "avg_sal_rp_monthly": 93750000.0, "role_count": 3}
        ],
        "top_countries_early_career": [],
        "career_growth_trend": [],
    }

    # Act
    exported = export_charts(partial_payload, tmp_path / "charts")

    # Assert
    assert list(exported.keys()) == ["monthly_idr_by_level"]
    assert exported["monthly_idr_by_level"].is_file()


def test_write_analysis_artifacts_creates_json_markdown_and_charts(tmp_path: Path) -> None:
    """Verify full artifact bundle contains valid JSON, Markdown report, and 3 charts."""
    # Arrange
    analysis = _sample_analysis()

    # Act
    artifacts = write_analysis_artifacts(analysis, tmp_path / "out")
    md_text = format_markdown_report(analysis)
    parsed_json = json.loads(artifacts["summary_json"].read_text(encoding="utf-8"))

    # Assert
    assert {
        "summary_json",
        "report_markdown",
        "monthly_idr_by_level",
        "top_countries_early_career",
        "career_growth_trend",
    }.issubset(artifacts.keys())
    assert parsed_json["summary"]["total_records"] == 607
    assert "| 2020 | N/A |" in md_text
    assert "## Yearly Career Growth Gap" in md_text
