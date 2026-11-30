"""Parameterized SQL analytical queries for Data Analyst career insights."""

from __future__ import annotations

import logging
import sqlite3
from typing import Any

logger = logging.getLogger(__name__)

_MONTHS_PER_YEAR = 12.0


def _normalize_like_pattern(keyword: str) -> str:
    """Validate keyword and convert it into a lowercase SQL LIKE pattern."""
    cleaned = keyword.strip().lower()
    if not cleaned:
        raise ValueError("Job title keyword filter cannot be empty.")
    escaped = cleaned.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _validate_fx_rate(fx_rate_idr: float) -> float:
    """Ensure the USD-to-IDR exchange rate is strictly positive."""
    if fx_rate_idr <= 0:
        raise ValueError(f"fx_rate_idr must be positive, got {fx_rate_idr}")
    return float(fx_rate_idr)


def _validate_min_salary(min_salary_usd: float) -> float:
    """Ensure minimum USD salary filter is non-negative."""
    if min_salary_usd < 0:
        raise ValueError(f"min_salary_usd must be non-negative, got {min_salary_usd}")
    return float(min_salary_usd)


def _fetch_dicts(cursor: sqlite3.Cursor) -> list[dict[str, Any]]:
    """Convert cursor rows into plain dicts regardless of connection row_factory."""
    columns = [col[0] for col in (cursor.description or ())]
    return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def check_null_rows(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Inspect `ds_salaries` for rows containing NULL in any required analytical column.

    Args:
        conn: Open SQLite connection containing `ds_salaries`.

    Returns:
        List of row dictionaries that contain at least one NULL value.
    """
    sql = """
    SELECT
        work_year,
        experience_level,
        employment_type,
        job_title,
        salary,
        salary_currency,
        salary_in_usd,
        employee_residence,
        remote_ratio,
        company_location,
        company_size
    FROM ds_salaries
    WHERE work_year IS NULL
       OR experience_level IS NULL
       OR employment_type IS NULL
       OR job_title IS NULL
       OR salary IS NULL
       OR salary_currency IS NULL
       OR salary_in_usd IS NULL
       OR employee_residence IS NULL
       OR remote_ratio IS NULL
       OR company_location IS NULL
       OR company_size IS NULL;
    """
    rows = _fetch_dicts(conn.execute(sql))
    logger.info("NULL quality audit completed: %d incomplete rows detected", len(rows))
    return rows


def list_data_analyst_titles(conn: sqlite3.Connection, keyword: str = "data analyst") -> list[str]:
    """Return sorted distinct job titles matching the configured role keyword.

    Args:
        conn: Open SQLite connection.
        keyword: Case-insensitive substring to match inside `job_title`.

    Returns:
        Alphabetically sorted list of distinct matching job titles.
    """
    like_pattern = _normalize_like_pattern(keyword)
    sql = """
    SELECT DISTINCT job_title
    FROM ds_salaries
    WHERE LOWER(job_title) LIKE ? ESCAPE '\\'
    ORDER BY job_title ASC;
    """
    rows = conn.execute(sql, (like_pattern,)).fetchall()
    titles = [str(row[0]) for row in rows]
    logger.info("Found %d distinct titles matching keyword %r", len(titles), keyword)
    return titles


def estimate_monthly_idr_by_level(
    conn: sqlite3.Connection,
    fx_rate_idr: float = 15000.0,
    keyword: str = "data analyst",
) -> list[dict[str, Any]]:
    """Estimate average monthly salary in IDR grouped by experience level.

    Args:
        conn: Open SQLite connection.
        fx_rate_idr: USD to IDR conversion rate (must be > 0).
        keyword: Case-insensitive role filter substring.

    Returns:
        List of records with `experience_level`, `avg_salary_usd`,
        `avg_sal_rp_monthly`, and `role_count` ordered by descending monthly IDR.
    """
    rate = _validate_fx_rate(fx_rate_idr)
    like_pattern = _normalize_like_pattern(keyword)
    sql = """
    SELECT
        experience_level,
        ROUND(AVG(salary_in_usd), 2) AS avg_salary_usd,
        ROUND((AVG(salary_in_usd) * ?) / ?, 2) AS avg_sal_rp_monthly,
        COUNT(*) AS role_count
    FROM ds_salaries
    WHERE LOWER(job_title) LIKE ? ESCAPE '\\'
    GROUP BY experience_level
    ORDER BY avg_sal_rp_monthly DESC, experience_level ASC;
    """
    return _fetch_dicts(conn.execute(sql, (rate, _MONTHS_PER_YEAR, like_pattern)))


def estimate_monthly_idr_by_level_and_employment(
    conn: sqlite3.Connection,
    fx_rate_idr: float = 15000.0,
    keyword: str = "data analyst",
) -> list[dict[str, Any]]:
    """Estimate monthly IDR compensation grouped by experience level and employment type."""
    rate = _validate_fx_rate(fx_rate_idr)
    like_pattern = _normalize_like_pattern(keyword)
    sql = """
    SELECT
        experience_level,
        employment_type,
        ROUND(AVG(salary_in_usd), 2) AS avg_salary_usd,
        ROUND((AVG(salary_in_usd) * ?) / ?, 2) AS avg_sal_rp_monthly,
        COUNT(*) AS role_count
    FROM ds_salaries
    WHERE LOWER(job_title) LIKE ? ESCAPE '\\'
    GROUP BY experience_level, employment_type
    ORDER BY experience_level ASC, employment_type ASC;
    """
    return _fetch_dicts(conn.execute(sql, (rate, _MONTHS_PER_YEAR, like_pattern)))


def top_countries_early_career(
    conn: sqlite3.Connection,
    min_salary_usd: float = 20000.0,
    keyword: str = "data analyst",
) -> list[dict[str, Any]]:
    """Identify countries offering competitive full-time Entry/Mid-level Data Analyst pay.

    Args:
        conn: Open SQLite connection.
        min_salary_usd: Minimum average annual USD threshold.
        keyword: Case-insensitive role filter substring.

    Returns:
        List of dicts with `company_location`, `avg_sal_in_usd`, and `role_count`
        ordered by descending average annual USD salary.
    """
    min_sal = _validate_min_salary(min_salary_usd)
    like_pattern = _normalize_like_pattern(keyword)
    sql = """
    SELECT
        company_location,
        ROUND(AVG(salary_in_usd), 2) AS avg_sal_in_usd,
        COUNT(*) AS role_count
    FROM ds_salaries
    WHERE LOWER(job_title) LIKE ? ESCAPE '\\'
      AND employment_type = 'FT'
      AND experience_level IN ('MI', 'EN')
    GROUP BY company_location
    HAVING AVG(salary_in_usd) >= ?
    ORDER BY avg_sal_in_usd DESC, company_location ASC;
    """
    return _fetch_dicts(conn.execute(sql, (like_pattern, min_sal)))


def career_growth_cte_trend(
    conn: sqlite3.Connection,
    keyword: str = "data analyst",
) -> list[dict[str, Any]]:
    """Compute annual Executive vs. Mid-level full-time salary gap ordered by year ASC.

    Args:
        conn: Open SQLite connection.
        keyword: Case-insensitive role filter substring.

    Returns:
        Chronologically ordered yearly records with `work_year`, `sal_in_usd_ex`,
        `sal_in_usd_mi`, and `differences` (`None` when a cohort has no records).
    """
    like_pattern = _normalize_like_pattern(keyword)
    sql = """
    WITH ds_ex AS (
        SELECT
            work_year,
            ROUND(AVG(salary_in_usd), 2) AS sal_in_usd_ex
        FROM ds_salaries
        WHERE employment_type = 'FT'
          AND experience_level = 'EX'
          AND LOWER(job_title) LIKE ? ESCAPE '\\'
        GROUP BY work_year
    ),
    ds_mi AS (
        SELECT
            work_year,
            ROUND(AVG(salary_in_usd), 2) AS sal_in_usd_mi
        FROM ds_salaries
        WHERE employment_type = 'FT'
          AND experience_level = 'MI'
          AND LOWER(job_title) LIKE ? ESCAPE '\\'
        GROUP BY work_year
    ),
    t_year AS (
        SELECT DISTINCT work_year
        FROM ds_salaries
    )
    SELECT
        t_year.work_year AS work_year,
        ds_ex.sal_in_usd_ex AS sal_in_usd_ex,
        ds_mi.sal_in_usd_mi AS sal_in_usd_mi,
        ROUND(ds_ex.sal_in_usd_ex - ds_mi.sal_in_usd_mi, 2) AS differences
    FROM t_year
    LEFT JOIN ds_ex ON ds_ex.work_year = t_year.work_year
    LEFT JOIN ds_mi ON ds_mi.work_year = t_year.work_year
    ORDER BY t_year.work_year ASC;
    """
    rows = _fetch_dicts(conn.execute(sql, (like_pattern, like_pattern)))
    for row in rows:
        row["work_year"] = int(row["work_year"])
    return rows


def compute_overall_analyst_summary(
    conn: sqlite3.Connection,
    fx_rate_idr: float = 15000.0,
    keyword: str = "data analyst",
) -> dict[str, Any]:
    """Compute overall dataset count, filtered analyst count, and mean USD/IDR pay."""
    rate = _validate_fx_rate(fx_rate_idr)
    like_pattern = _normalize_like_pattern(keyword)

    total_row = conn.execute("SELECT COUNT(*) FROM ds_salaries;").fetchone()
    total_records = int(total_row[0]) if total_row else 0

    sql = """
    SELECT
        COUNT(*) AS analyst_records,
        ROUND(AVG(salary_in_usd), 2) AS avg_salary_usd,
        ROUND((AVG(salary_in_usd) * ?) / ?, 2) AS avg_sal_rp_monthly
    FROM ds_salaries
    WHERE LOWER(job_title) LIKE ? ESCAPE '\\';
    """
    summary_row = conn.execute(sql, (rate, _MONTHS_PER_YEAR, like_pattern)).fetchone()
    analyst_records = int(summary_row[0]) if summary_row else 0
    avg_usd = float(summary_row[1]) if summary_row and summary_row[1] is not None else 0.0
    avg_idr = float(summary_row[2]) if summary_row and summary_row[2] is not None else 0.0

    return {
        "total_records": total_records,
        "analyst_records": analyst_records,
        "avg_salary_usd": avg_usd,
        "avg_sal_rp_monthly": avg_idr,
        "fx_rate_idr": rate,
        "keyword": keyword.strip(),
    }


def run_deep_dive_analysis(
    conn: sqlite3.Connection,
    fx_rate_idr: float = 15000.0,
    min_salary_usd: float = 20000.0,
    keyword: str = "data analyst",
) -> dict[str, Any]:
    """Execute the full suite of Data Analyst career SQL analytics cleanly.

    Args:
        conn: Open SQLite connection with populated `ds_salaries` table.
        fx_rate_idr: USD-to-IDR conversion multiplier.
        min_salary_usd: Threshold for top early-career country filtering.
        keyword: Substring filter for analyst roles.

    Returns:
        Structured dictionary containing quality audit, summary KPIs, matching job
        titles, monthly IDR breakdown, early-career hotspots, and yearly growth trend.
    """
    null_rows = check_null_rows(conn)
    summary = compute_overall_analyst_summary(conn, fx_rate_idr=fx_rate_idr, keyword=keyword)
    titles = list_data_analyst_titles(conn, keyword=keyword)
    monthly_idr_by_level = estimate_monthly_idr_by_level(conn, fx_rate_idr=fx_rate_idr, keyword=keyword)
    monthly_idr_by_employment = estimate_monthly_idr_by_level_and_employment(
        conn, fx_rate_idr=fx_rate_idr, keyword=keyword
    )
    top_countries = top_countries_early_career(conn, min_salary_usd=min_salary_usd, keyword=keyword)
    career_growth_trend = career_growth_cte_trend(conn, keyword=keyword)

    logger.info(
        "Deep-dive analysis complete: %d total rows, %d analyst rows, %d top countries",
        summary["total_records"],
        summary["analyst_records"],
        len(top_countries),
    )
    return {
        "null_row_count": len(null_rows),
        "summary": summary,
        "analyst_titles": titles,
        "monthly_idr_by_level": monthly_idr_by_level,
        "monthly_idr_by_employment": monthly_idr_by_employment,
        "top_countries_early_career": top_countries,
        "career_growth_trend": career_growth_trend,
    }
