"""Headless Seaborn/Matplotlib chart generation and Markdown/JSON report formatting."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from matplotlib import ticker

logger = logging.getLogger(__name__)


def _configure_headless_theme() -> None:
    """Ensure headless Agg backend and clean Seaborn styling for chart rendering."""
    matplotlib.use("Agg", force=False)
    plt.switch_backend("Agg")
    sns.set_theme(style="whitegrid")


def plot_monthly_idr_by_level(records: list[dict[str, Any]], output_path: Path) -> Path:
    """Render bar chart of estimated monthly Data Analyst salaries (IDR) by experience level.

    Args:
        records: Non-empty sequence of salary dicts from `estimate_monthly_idr_by_level`.
        output_path: Destination PNG file path.

    Returns:
        Path to the saved PNG chart.

    Raises:
        ValueError: If `records` is empty.
    """
    if not records:
        raise ValueError("Cannot plot monthly IDR chart from empty records.")

    _configure_headless_theme()
    df = pd.DataFrame(records)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(10, 6))
    try:
        sns.barplot(
            data=df,
            x="experience_level",
            y="avg_sal_rp_monthly",
            hue="experience_level",
            legend=False,
            palette="Greens_d",
            ax=ax,
        )
        ax.set_title("Estimated Monthly Data Analyst Salary (IDR)", fontsize=14, fontweight="bold")
        ax.set_xlabel("Experience Level (EN=Entry, MI=Mid, SE=Senior, EX=Executive)")
        ax.set_ylabel("Monthly Salary (IDR)")
        ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _pos: f"{x:,.0f}"))
        fig.tight_layout()
        fig.savefig(output_path, dpi=150)
    finally:
        plt.close(fig)

    logger.info("Saved monthly IDR chart to %s", output_path)
    return output_path


def plot_top_countries(records: list[dict[str, Any]], output_path: Path) -> Path:
    """Render horizontal bar chart of top countries for early-career full-time analysts.

    Args:
        records: Non-empty sequence of country dicts from `top_countries_early_career`.
        output_path: Destination PNG file path.

    Returns:
        Path to the saved PNG chart.

    Raises:
        ValueError: If `records` is empty.
    """
    if not records:
        raise ValueError("Cannot plot top countries chart from empty records.")

    _configure_headless_theme()
    df = pd.DataFrame(records)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(11, 6))
    try:
        sns.barplot(
            data=df,
            x="avg_sal_in_usd",
            y="company_location",
            hue="company_location",
            legend=False,
            palette="coolwarm",
            ax=ax,
        )
        ax.set_title("Top Countries for Early-Career Data Analysts (EN & MI, FT)", fontsize=14, fontweight="bold")
        ax.set_xlabel("Average Annual Salary (USD)")
        ax.set_ylabel("Company Location")
        ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _pos: f"${x:,.0f}"))
        fig.tight_layout()
        fig.savefig(output_path, dpi=150)
    finally:
        plt.close(fig)

    logger.info("Saved top countries chart to %s", output_path)
    return output_path


def plot_career_growth_trend(records: list[dict[str, Any]], output_path: Path) -> Path:
    """Render yearly line chart comparing Executive vs. Mid-level analyst compensation.

    Args:
        records: Non-empty sequence of chronological yearly dicts from `career_growth_cte_trend`.
        output_path: Destination PNG file path.

    Returns:
        Path to the saved PNG chart.

    Raises:
        ValueError: If `records` is empty.
    """
    if not records:
        raise ValueError("Cannot plot career growth trend from empty records.")

    _configure_headless_theme()
    df = pd.DataFrame(records).sort_values("work_year", ascending=True)
    melted = df.melt(
        id_vars=["work_year"],
        value_vars=["sal_in_usd_ex", "sal_in_usd_mi"],
        var_name="Level",
        value_name="Salary",
    )
    melted["Level"] = melted["Level"].map(
        {
            "sal_in_usd_ex": "Executive (EX)",
            "sal_in_usd_mi": "Mid Level (MI)",
        }
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(10, 6))
    try:
        sns.lineplot(data=melted, x="work_year", y="Salary", hue="Level", marker="o", linewidth=2.5, ax=ax)
        ax.set_title("Salary Gap Trend: Mid-Level vs. Executive Data Analyst", fontsize=14, fontweight="bold")
        ax.set_xlabel("Work Year")
        ax.set_ylabel("Average Annual Salary (USD)")
        ax.set_xticks(sorted(df["work_year"].dropna().astype(int).unique().tolist()))
        ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _pos: f"${x:,.0f}"))
        ax.legend(title="Level")
        fig.tight_layout()
        fig.savefig(output_path, dpi=150)
    finally:
        plt.close(fig)

    logger.info("Saved career growth chart to %s", output_path)
    return output_path


def export_charts(analysis: dict[str, Any], output_dir: Path) -> dict[str, Path]:
    """Export all available analytical charts into `output_dir`.

    Empty result sections are skipped gracefully with a warning log.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    exported: dict[str, Path] = {}

    chart_specs: tuple[tuple[str, str, Any], ...] = (
        ("monthly_idr_by_level", "monthly_idr_by_level.png", plot_monthly_idr_by_level),
        ("top_countries_early_career", "top_countries_early_career.png", plot_top_countries),
        ("career_growth_trend", "career_growth_trend.png", plot_career_growth_trend),
    )
    for key, filename, plotter in chart_specs:
        records = analysis.get(key, [])
        if not records:
            logger.warning("Skipping chart %s because analytical slice %r is empty", filename, key)
            continue
        exported[key] = plotter(records, output_dir / filename)

    return exported


def format_markdown_report(analysis: dict[str, Any]) -> str:
    """Format deep-dive analysis results into a human-readable Markdown report."""
    summary = analysis.get("summary", {})
    keyword = summary.get("keyword", "data analyst")
    analyst_rows = summary.get("analyst_records", 0)
    fx_rate = summary.get("fx_rate_idr", 15000.0)
    avg_usd = summary.get("avg_salary_usd", 0.0)
    avg_idr = summary.get("avg_sal_rp_monthly", 0.0)
    lines: list[str] = [
        "# Data Analyst Career Deep-Dive Report",
        "",
        "## Executive Summary",
        f"- **Dataset Rows**: {summary.get('total_records', 0)}",
        f"- **Filtered Analyst Rows (`{keyword}`)**: {analyst_rows}",
        f"- **NULL Quality Violations**: {analysis.get('null_row_count', 0)}",
        f"- **Mean Annual Salary (USD)**: ${avg_usd:,.2f}",
        f"- **Mean Monthly Salary (IDR @ {fx_rate:,.0f})**: IDR {avg_idr:,.2f}",
        "",
        "## Monthly Salary Estimation by Experience Level (IDR)",
        "| Experience Level | Roles | Avg Annual (USD) | Avg Monthly (IDR) |",
        "|---|---:|---:|---:|",
    ]
    for row in analysis.get("monthly_idr_by_level", []):
        lines.append(
            f"| {row['experience_level']} | {row['role_count']} | "
            f"${row['avg_salary_usd']:,.2f} | IDR {row['avg_sal_rp_monthly']:,.2f} |"
        )

    lines.extend(
        [
            "",
            "## Top Countries for Early-Career Analysts (EN & MI, Full-Time)",
            "| Country | Roles | Avg Annual (USD) |",
            "|---|---:|---:|",
        ]
    )
    for row in analysis.get("top_countries_early_career", []):
        lines.append(f"| {row['company_location']} | {row['role_count']} | ${row['avg_sal_in_usd']:,.2f} |")

    lines.extend(
        [
            "",
            "## Yearly Career Growth Gap: Executive (EX) vs. Mid-Level (MI)",
            "| Work Year | Executive (USD) | Mid-Level (USD) | Gap (USD) |",
            "|---:|---:|---:|---:|",
        ]
    )
    for row in analysis.get("career_growth_trend", []):
        ex_val = f"${row['sal_in_usd_ex']:,.2f}" if row["sal_in_usd_ex"] is not None else "N/A"
        mi_val = f"${row['sal_in_usd_mi']:,.2f}" if row["sal_in_usd_mi"] is not None else "N/A"
        diff_val = f"${row['differences']:,.2f}" if row["differences"] is not None else "N/A"
        lines.append(f"| {row['work_year']} | {ex_val} | {mi_val} | {diff_val} |")

    return "\n".join(lines) + "\n"


def write_analysis_artifacts(analysis: dict[str, Any], output_dir: Path) -> dict[str, Path]:
    """Write JSON summary, Markdown report, and PNG charts to `output_dir`."""
    output_dir.mkdir(parents=True, exist_ok=True)
    written: dict[str, Path] = {}

    json_path = output_dir / "analysis_summary.json"
    json_path.write_text(json.dumps(analysis, indent=2), encoding="utf-8", newline="\n")
    written["summary_json"] = json_path

    md_path = output_dir / "analysis_report.md"
    md_path.write_text(format_markdown_report(analysis), encoding="utf-8", newline="\n")
    written["report_markdown"] = md_path

    written.update(export_charts(analysis, output_dir))
    logger.info("Wrote %d analysis artifacts into %s", len(written), output_dir)
    return written
