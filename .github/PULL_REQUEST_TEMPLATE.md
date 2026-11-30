## Summary

Describe the motivation, scope, and behavior changed in this pull request.

## Checklist

- [ ] Code follows module boundaries (no raw SQL in `src/analyst_career/api.py`).
- [ ] Type hints and docstrings added for all public symbols.
- [ ] `python -m ruff check src tests main.py` and `ruff format --check` pass.
- [ ] `python -m flake8 --max-line-length=120 src tests main.py` passes.
- [ ] `python -m mypy --explicit-package-bases src main.py --ignore-missing-imports` passes.
- [ ] `python -m pytest tests/ -v --cov=src --cov-fail-under=75` passes offline.
- [ ] No `.env`, credentials, or generated `.sqlite`/`.db` files staged.
