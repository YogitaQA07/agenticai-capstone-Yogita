# Intelligent Invoice and Expense Reconciliation Agent

A Python-based agentic AI starter project for automating invoice and expense reconciliation tasks.

## Features

- Extract invoice and expense data from structured and semi-structured input
- Match expenses against invoices and payment records
- Generate reconciliation proposals and reports
- Support human-in-the-loop validation via simple CLI examples

## Structure

- `src/invoice_agent/` – main Python package
- `tests/` – unit tests
- `pyproject.toml` – project metadata and dependencies

## Getting Started

1. Create a Python virtual environment:

```bash
python -m venv .venv
.\.venv\Scripts\activate
```

2. Install dependencies:

```bash
pip install -e .
```

3. Run the example:

```bash
python -m invoice_agent.main
```

## License

MIT
