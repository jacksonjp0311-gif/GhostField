.PHONY: install test lint demo doctor smoke build
install:
	python -m pip install -e ".[dev]"

test:
	pytest

lint:
	ruff check .

demo:
	ghostfield demo

doctor:
	ghostfield doctor

smoke:
	python scripts/smoke_test.py

build:
	python -m build
