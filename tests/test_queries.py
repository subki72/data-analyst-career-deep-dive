"""Unit tests for parameterized SQL analytics and CTE growth ordering."""

from __future__ import annotations

import sqlite3

import pytest

from src.analyst_career.config import get_settings
from src.analyst_career.database import ingest_salaries_csv, open_db_connection
from src.analyst_career.queries import (
    career_growth_cte_trend,
    check_null_rows,
    estimate_monthly_idr_by_level,
    list_data_analyst_titles,
    run_deep_dive_analysis,
    top_countries_early_career,
)


def test_check_null_rows_on_clean_and_dirty_tables() -> None:
    """Verify check_null_rows returns 0 on valid data and detects NULL rows when present."""
    # Arrange
    csv_path = get_settings().default_csv_path
    with open_db_connection(":memory:") as clean_conn:
        ingest_salaries_csv(clean_conn, csv_path)
        clean_nulls = check_null_rows(clean_conn)

    dirty_conn = sqlite3.connect(":memory:")
    dirty_conn.execute(
        "CREATE TABLE ds_salaries (work_year INT, experience_level TEXT, employment_type TEXT, "
        "job_title TEXT, salary INT, salary_currency TEXT, salary_in_usd INT, "
        "employee_residence TEXT, remote_ratio INT, company_location TEXT, company_size TEXT);"
    )
    dirty_conn.execute(
        "INSERT INTO ds_salaries VALUES (2022, 'MI', 'FT', 'Data Analyst', 60000, 'USD', NULL, 'US', 100, 'US', 'M');"
    )

    # Act
    try:
        dirty_nulls = check_null_rows(dirty_conn)
    finally:
        dirty_conn.close()

    # Assert
    assert clean_nulls == []
    assert len(dirty_nulls) == 1
    assert dirty_nulls[0]["salary_in_usd"] is None


def test_list_data_analyst_titles_and_validation() -> None:
    """Verify distinct Data Analyst title discovery and empty-keyword guard."""
    # Arrange
    csv_path = get_settings().default_csv_path

    # Act
    with open_db_connection(":memory:") as conn:
        ingest_salaries_csv(conn, csv_path)
        titles = list_data_analyst_titles(conn)
        with pytest.raises(ValueError, match="empty"):
            list_data_analyst_titles(conn, keyword="   ")

    # Assert
    assert len(titles) == 9
    assert "Data Analyst" in titles
    assert "BI Data Analyst" in titles
    assert titles == sorted(titles)


def test_estimate_monthly_idr_by_level_parameterized_fx() -> None:
    """Verify FX multiplier dynamically scales monthly IDR averages and rejects <=0."""
    # Arrange
    csv_path = get_settings().default_csv_path

    # Act
    with open_db_connection(":memory:") as conn:
        ingest_salaries_csv(conn, csv_path)
        at_15k = estimate_monthly_idr_by_level(conn, fx_rate_idr=15000.0)
        at_30k = estimate_monthly_idr_by_level(conn, fx_rate_idr=30000.0)
        with pytest.raises(ValueError, match="positive"):
            estimate_monthly_idr_by_level(conn, fx_rate_idr=0.0)

    # Assert
    map_15k = {row["experience_level"]: row["avg_sal_rp_monthly"] for row in at_15k}
    map_30k = {row["experience_level"]: row["avg_sal_rp_monthly"] for row in at_30k}
    assert set(map_15k) == {"EN", "MI", "SE", "EX"}
    for level, val_15k in map_15k.items():
        assert map_30k[level] == pytest.approx(val_15k * 2.0, rel=1e-3)


def test_top_countries_early_career_threshold_filtering() -> None:
    """Verify min_salary_usd HAVING clause filters early-career full-time hotspots."""
    # Arrange
    csv_path = get_settings().default_csv_path

    # Act
    with open_db_connection(":memory:") as conn:
        ingest_salaries_csv(conn, csv_path)
        default_countries = top_countries_early_career(conn, min_salary_usd=20000.0)
        strict_countries = top_countries_early_career(conn, min_salary_usd=100000.0)
        with pytest.raises(ValueError, match="non-negative"):
            top_countries_early_career(conn, min_salary_usd=-1.0)

    # Assert
    assert len(default_countries) > len(strict_countries) >= 1
    assert all(row["avg_sal_in_usd"] >= 20000.0 for row in default_countries)
    assert all(row["avg_sal_in_usd"] >= 100000.0 for row in strict_countries)
    assert default_countries[0]["company_location"] == "US"


def test_career_growth_cte_trend_is_chronologically_ordered() -> None:
    """Verify CTE query returns ascending work_year order and handles missing EX years."""
    # Arrange
    csv_path = get_settings().default_csv_path

    # Act
    with open_db_connection(":memory:") as conn:
        ingest_salaries_csv(conn, csv_path)
        trend = career_growth_cte_trend(conn)

    # Assert
    years = [row["work_year"] for row in trend]
    assert years == [2020, 2021, 2022]
    assert years == sorted(years)
    assert trend[0]["sal_in_usd_ex"] is None
    assert trend[0]["differences"] is None
    assert trend[1]["sal_in_usd_ex"] is not None
    assert trend[1]["sal_in_usd_mi"] is not None
    assert trend[1]["differences"] == pytest.approx(
        trend[1]["sal_in_usd_ex"] - trend[1]["sal_in_usd_mi"],
        abs=0.05,
    )


def test_run_deep_dive_analysis_returns_complete_payload() -> None:
    """Verify orchestrated deep-dive analysis computes consistent KPI summary."""
    # Arrange
    csv_path = get_settings().default_csv_path

    # Act
    with open_db_connection(":memory:") as conn:
        ingest_salaries_csv(conn, csv_path)
        result = run_deep_dive_analysis(conn, fx_rate_idr=15500.0, min_salary_usd=20000.0)

    # Assert
    assert result["null_row_count"] == 0
    assert result["summary"]["total_records"] == 607
    assert result["summary"]["analyst_records"] > 0
    assert result["summary"]["fx_rate_idr"] == 15500.0
    assert len(result["monthly_idr_by_level"]) == 4
    assert len(result["career_growth_trend"]) == 3
