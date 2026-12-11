# Contributing

Thanks for considering a contribution.

## Development setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m unittest discover -s tests -v
```

## Guidelines

- Keep the core dependency-free; Excel support must remain optional.
- Add or update tests for parsing, metrics, and error handling changes.
- Use fictional data only in examples and tests. Never commit customer names,
  phone numbers, addresses, API keys, or production exports.
- Keep header/status aliases explicit and documented.
- Run the demo before opening a pull request:

```bash
python -m order_analyzer examples/orders_messy.csv --output-dir examples/output
```

## Pull requests

Explain the business problem, the change, and how you verified it. Small,
focused pull requests are easier to review.
