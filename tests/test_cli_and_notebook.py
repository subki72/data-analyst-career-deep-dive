"""Integration tests for CLI entrypoint, Jupyter notebook fixes, and SQL script."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from main import main
from src.analyst_career.config import get_settings


def test_cli_health_succeeds(capsys: pytest.CaptureFixture[str]) -> None:
    """Verify CLI --health reports ok JSON status and exits with code 0."""
    # Arrange & Act
    exit_code = main(["--health"])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    # Assert
    assert exit_code == 0
    assert payload["status"] == "ok"
    assert payload["dataset_rows"] == 607
    assert payload["null_rows"] == 0


def test_cli_health_missing_csv_returns_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Verify CLI --health exits 1 when given a nonexistent CSV file."""
    # Arrange
    missing = tmp_path / "does_not_exist.csv"

    # Act
    exit_code = main(["--health", "--csv", str(missing)])
    captured = capsys.readouterr()

    # Assert
    assert exit_code == 1
    assert "unhealthy" in captured.err


def test_cli_demo_json_and_artifact_export(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Verify CLI --demo writes JSON output and exports charts/reports cleanly offline."""
    # Arrange
    out_dir = tmp_path / "artifacts"

    # Act
    exit_code = main(["--demo", "--json", "--fx-rate", "16000", "--output-dir", str(out_dir)])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    # Assert
    assert exit_code == 0
    assert payload["summary"]["total_records"] == 607
    assert payload["summary"]["fx_rate_idr"] == 16000.0
    assert (out_dir / "analysis_summary.json").is_file()
    assert (out_dir / "analysis_report.md").is_file()
    assert (out_dir / "monthly_idr_by_level.png").is_file()


def test_cli_demo_invalid_fx_rate_returns_error() -> None:
    """Verify CLI --demo rejects non-positive FX rate cleanly with exit code 1."""
    # Arrange & Act
    exit_code = main(["--demo", "--fx-rate", "0"])

    # Assert
    assert exit_code == 1


def test_notebook_patches_strip_unnamed_and_order_growth_cte() -> None:
    """Verify patched notebook strips Unnamed: 0, orders CTE by year ASC, and closes DB."""
    # Arrange
    root = get_settings().project_root
    nb_path = root / "Portfolio_V2_DeepDive_Analyst.ipynb"
    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    cell2_src = "".join(nb["cells"][2]["source"])
    cell12_src = "".join(nb["cells"][12]["source"])
    closing_src = "".join(nb["cells"][-1]["source"])

    # Act: verify ingestion logic and Query 6 SQL directly against ds_salaries.csv
    df = pd.read_csv(root / "ds_salaries.csv")
    df = df.loc[:, ~df.columns.str.startswith("Unnamed")]
    query_6_start = cell12_src.index('query_6 = """') + len('query_6 = """')
    query_6_end = cell12_src.index('"""', query_6_start)
    query_6_sql = cell12_src[query_6_start:query_6_end]

    conn = sqlite3.connect(":memory:")
    try:
        df.to_sql("ds_salaries", conn, index=False, if_exists="replace")
        cols = [row[1] for row in conn.execute("PRAGMA table_info(ds_salaries);").fetchall()]
        df_growth = pd.read_sql(query_6_sql, conn)
    finally:
        conn.close()

    # Assert
    assert 'df.columns.str.startswith("Unnamed")' in cell2_src
    assert "ORDER BY t_year.work_year ASC" in cell12_src
    assert "conn.close()" in closing_src
    assert "Unnamed: 0" not in cols
    assert df_growth["work_year"].tolist() == [2020, 2021, 2022]


def test_script_modul_11_sql_fixes() -> None:
    """Verify Script Modul 11.sql corrects Query 6 comment and enforces ascending year order."""
    # Arrange
    sql_path = get_settings().project_root / "Script Modul 11.sql"

    # Act
    sql_text = sql_path.read_text(encoding="utf-8")

    # Assert
    assert "mid ('MI') ke executive ('EX')" in sql_text
    assert "mid ke senior" not in sql_text.lower()
    assert "ORDER BY\n\tt_year.work_year ASC;" in sql_text
