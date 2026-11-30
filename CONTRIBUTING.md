# Contributing Guide

Thank you for contributing to **Data Analyst Career Deep Dive**. Please follow the workflow below to keep code quality, test coverage, and security gates green.

## Local Development Setup

```bash
git clone https://github.com/subki72/data-analyst-career-deep-dive.git
cd data-analyst-career-deep-dive
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env
```

## Quality Checks (Must Pass Before PR)

Run the same checks enforced in `.github/workflows/ci.yml`:

```bash
make lint
make typecheck
make test
```

Or invoke directly:

```bash
python -m ruff check src tests main.py
python -m ruff format --check src tests main.py
python -m flake8 --max-line-length=120 src tests main.py
python -m mypy --explicit-package-bases src main.py --ignore-missing-imports
python -m pytest tests/ -v --cov=src --cov-report=term-missing --cov-fail-under=75
```

## Coding Standards

- All public functions and classes require type annotations and Google-style docstrings.
- Never place raw SQL inside `src/analyst_career/api.py`; keep SQL isolated in `migrations/` and `src/analyst_career/queries.py` using parameterized `?` bindings.
- Never commit `.env` files, credentials, or generated runtime `.sqlite`/`.db` files.
- Use descriptive conventional commit messages (`feat(...)`, `fix(...)`, `test(...)`, `docs(...)`).
