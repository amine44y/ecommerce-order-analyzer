# E-commerce Order Analyzer

A Python command-line tool that turns messy e-commerce and cash-on-delivery
(COD) order exports into a clean dataset and a decision-ready business report.

It is designed for small stores and distributors whose orders arrive from
spreadsheets, social-media sales, delivery partners, or simple shop systems —
often with inconsistent headers, statuses, dates, and prices.

## Business value

A store owner usually does not need another spreadsheet. They need answers:

- How many orders were confirmed, delivered, cancelled, or returned?
- What are the confirmation and delivery rates?
- How much revenue was actually collected from delivered orders?
- What is the average delivered order value?
- Which products and cities generate the most orders?
- Why are customers cancelling or refusing delivery?
- How much order value was lost to cancellations and returns?
- Which rows are too incomplete to trust?

This tool answers those questions from one CSV file and keeps an audit trail
of data-quality problems instead of silently hiding them.

## Features

- Reads comma, semicolon, tab, or pipe-delimited CSV files
- Recognizes common headers in **English, French, and Arabic**
- Normalizes statuses such as `delivered`, `livré`, and `تم التسليم`
- Normalizes common refusal reasons across the three languages
- Parses localized prices such as `2 850,50 DZD` and `1,234.56`
- Parses ISO and day-first dates
- Flags duplicate order IDs, missing fields, invalid prices/quantities,
  invalid dates, and unknown statuses
- Calculates:
  - total, delivered, cancelled, returned, pending, and confirmed orders
  - confirmation rate
  - delivery rate of confirmed orders
  - delivery success of dispatched orders
  - delivered product revenue and collected revenue including delivery fees
  - average delivered order value
  - value lost to cancellations and returns
  - top products and cities
  - refusal/cancellation reasons
  - daily orders, outcomes, and revenue trend
- Writes CSV, JSON, and Markdown outputs with no required dependencies
- Optionally writes a formatted Excel workbook when `openpyxl` is installed

## Demo result

The included fictional dataset contains 38 orders, including one duplicate
order ID and one intentionally incomplete row.

| Metric | Result |
|---|---:|
| Total orders | 38 |
| Delivered | 24 |
| Cancelled | 6 |
| Returned/refused | 4 |
| Confirmation rate | 78.95% |
| Delivery rate of confirmed orders | 80.00% |
| Delivery success of dispatched orders | 85.71% |
| Collected revenue from delivered orders | 68,900.00 |
| Average delivered order value | 2,316.67 |
| Value lost to cancellations/returns | 31,150.00 |
| Data-quality issues | 5 |

Amounts use the currency units present in the input file; the tool does not
perform currency conversion.

## Quick start

Python 3.10 or newer is required.

Run the demo from a source checkout:

```bash
python3 -m order_analyzer examples/orders_messy.csv \
  --output-dir examples/output
```

Or use the convenience script:

```bash
python3 analyze_orders.py examples/orders_messy.csv \
  --output-dir examples/output
```

Install the package and optional Excel support:

```bash
python3 -m pip install -e ".[excel]"
ecommerce-order-analyzer examples/orders_messy.csv \
  --output-dir examples/output
```

View CLI help:

```bash
python3 -m order_analyzer --help
```

## Input format

Only an order identifier, date, product, price, and status are needed for a
useful first report. Additional recognized columns improve the analysis.

Example English headers:

```csv
Order ID,Date,Customer,Phone,City,Product,Quantity,Unit Price,Delivery Fee,Status,Refusal Reason,Payment Method,Source
```

French and Arabic equivalents are supported, for example:

```csv
Numéro de commande,Date de commande,Ville,Produit,Quantité,Prix,Frais de livraison,Statut
رقم الطلب,تاريخ الطلب,المدينة,المنتج,الكمية,السعر,رسوم التوصيل,حالة الطلب
```

Recognized statuses are normalized to:

```text
pending, confirmed, shipped, delivered, cancelled, returned
```

Unknown statuses are preserved in the cleaned file and reported in
`issues.csv`.

## Outputs

```text
output/
├── summary.json          # Machine-readable metrics
├── report.md             # Human-readable business report
├── cleaned_orders.csv    # Normalized orders
├── issues.csv            # Row-level data-quality problems
└── order_analysis.xlsx   # Optional Excel workbook
```

The Excel workbook contains Summary, Cleaned Orders, Issues, Daily Trend,
Top Products, Top Cities, and Refusal Reasons sheets.

## Metric definitions

- **Confirmed orders:** orders currently confirmed, shipped, delivered, or
  returned. Returned orders are included because they reached dispatch.
- **Confirmation rate:** confirmed orders ÷ total orders.
- **Delivery rate of confirmed orders:** delivered ÷ confirmed orders.
- **Delivery success of dispatched orders:** delivered ÷ shipped, delivered,
  and returned orders.
- **Collected revenue:** delivered product value plus delivery fees.
- **Average order value:** delivered product revenue ÷ delivered orders;
  delivery fees are excluded.
- **Lost order value:** total value of cancelled and returned orders,
  including their delivery fees. This is gross order value, not profit loss.

## Architecture

```text
order_analyzer/
├── __init__.py   # Public package API and version
├── __main__.py   # `python -m order_analyzer` entry point
├── cli.py        # Argument parsing and user-facing error handling
└── core.py       # Parsing, normalization, metrics, and report writers

analyze_orders.py # Source-checkout convenience entry point
examples/         # Fictional input data and generated outputs
tests/            # Standard-library unit tests
```

The core module has no required third-party dependencies. Excel generation is
isolated behind an optional `openpyxl` import.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The test suite covers localized parsing, multilingual headers/statuses,
metric calculations, generated outputs, and invalid-input handling. The
included GitHub Actions workflow runs compilation, tests, and the demo on
Python 3.10, 3.11, and 3.12.

## Security and privacy

- The tool runs locally and does not upload order data.
- It does not require API keys or network access.
- Order files may contain customer names, phone numbers, and addresses.
  Treat input and cleaned output files as sensitive business data.
- Do not commit production exports to Git. The included examples are fictional.
- Review `issues.csv` before sharing reports or making business decisions.

## Limitations

- Input must be CSV; export Excel or shop-system data to CSV first.
- Currency conversion, taxes, product costs, advertising spend, and profit are
  not calculated.
- Duplicate order IDs are flagged but not removed automatically, because the
  correct record may require human review.
- Product and city names are only lightly normalized; spelling variants may
  still appear as separate values.
- Confirmation history is inferred from the current status. If a shop system
  overwrites earlier states, historical confirmation attempts cannot be
  reconstructed from a single export.

## Roadmap

- Optional XLSX input
- Product/city alias dictionaries per store
- Breakdowns by source, payment method, product, and city
- Period-over-period comparison
- Cost and gross-margin inputs
- Shopify, WooCommerce, and delivery-provider import profiles
- Simple web upload interface for non-technical store owners

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Release history is in
[CHANGELOG.md](CHANGELOG.md).

## License

MIT. See [LICENSE](LICENSE).
