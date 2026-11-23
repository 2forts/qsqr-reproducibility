.PHONY: install test plan quick full tables
install:
	uv sync --frozen --extra test
test:
	uv run --frozen pytest -q
plan:
	uv run --frozen qsqr plan --profile full
quick:
	uv run --frozen qsqr run --profile quick
full:
	uv run --frozen qsqr run --profile full
tables:
	uv run --frozen python scripts/make_tables.py results/full
