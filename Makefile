.PHONY: install lint format typecheck test health demo run docker-build clean

install:
	python -m pip install --upgrade pip
	python -m pip install -r requirements.txt

lint:
	python -m ruff check src tests main.py
	python -m ruff format --check src tests main.py
	python -m flake8 --max-line-length=120 src tests main.py

format:
	python -m ruff check --fix src tests main.py
	python -m ruff format src tests main.py

typecheck:
	python -m mypy --explicit-package-bases src main.py --ignore-missing-imports

test:
	python -m pytest tests/ -v --cov=src --cov-report=term-missing --cov-fail-under=75

health:
	python main.py --health

demo:
	python main.py --demo

run:
	python main.py --serve

docker-build:
	docker build -t data-analyst-career-deep-dive:latest .

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	rm -rf .pytest_cache .ruff_cache .mypy_cache htmlcov .coverage coverage.xml artifacts
