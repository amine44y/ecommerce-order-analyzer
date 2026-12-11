"""Core parsing, normalization, analysis, and reporting logic.

The module is intentionally independent from command-line concerns so it can be
tested directly and reused from scripts or a future API.
"""

from __future__ import annotations

import csv
import json
import re
import unicodedata
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path


CLEAN_FIELDS = [
    "order_id", "order_date", "customer_name", "phone", "city", "product",
    "quantity", "unit_price", "delivery_fee", "order_total", "status",
    "refusal_reason", "payment_method", "source",
]

HEADER_ALIASES = {
    "order_id": {"order id", "order_id", "id", "reference", "référence", "numero commande", "numéro de commande", "رقم الطلب", "المرجع"},
    "order_date": {"date", "order date", "created at", "date commande", "date de commande", "تاريخ الطلب", "التاريخ"},
    "customer_name": {"customer", "customer name", "client", "nom client", "nom du client", "اسم العميل", "العميل"},
    "phone": {"phone", "telephone", "téléphone", "mobile", "رقم الهاتف", "الهاتف"},
    "city": {"city", "wilaya", "ville", "commune", "المدينة", "الولاية"},
    "product": {"product", "product name", "produit", "article", "اسم المنتج", "المنتج"},
    "quantity": {"quantity", "qty", "quantite", "quantité", "الكمية"},
    "unit_price": {"price", "unit price", "prix", "prix unitaire", "السعر", "سعر الوحدة"},
    "delivery_fee": {"delivery fee", "shipping", "shipping fee", "frais livraison", "frais de livraison", "رسوم التوصيل", "التوصيل"},
    "status": {"status", "order status", "etat", "état", "statut", "الحالة", "حالة الطلب"},
    "refusal_reason": {"refusal reason", "reason", "motif refus", "motif de refus", "raison", "سبب الرفض", "السبب"},
    "payment_method": {"payment", "payment method", "paiement", "mode paiement", "طريقة الدفع", "الدفع"},
    "source": {"source", "channel", "canal", "المصدر", "القناة"},
}

STATUS_ALIASES = {
    "pending": {"pending", "new", "en attente", "nouveau", "قيد الانتظار", "جديد"},
    "confirmed": {"confirmed", "confirmé", "confirme", "مؤكد", "تم التأكيد"},
    "shipped": {"shipped", "dispatched", "expédié", "expedie", "en livraison", "تم الشحن", "قيد التوصيل"},
    "delivered": {"delivered", "completed", "livré", "livre", "تم التسليم", "مستلم", "مسلم"},
    "cancelled": {"cancelled", "canceled", "annulé", "annule", "ملغي", "تم الإلغاء"},
    "returned": {"returned", "refused", "retour", "retourné", "refusé", "refuse", "مرتجع", "مرفوض", "رفض"},
}

REFUSAL_ALIASES = {
    "No answer": {"no answer", "unreachable", "injoignable", "pas de réponse", "لا يرد", "عدم الرد"},
    "Price too high": {"price", "too expensive", "prix élevé", "trop cher", "السعر مرتفع", "غالي"},
    "Changed mind": {"changed mind", "changement d'avis", "غير رأيه", "تغيير الرأي"},
    "Wrong size/fit": {"wrong size", "size", "mauvaise taille", "taille", "المقاس", "مقاس غير مناسب"},
    "Delivery delay": {"late", "delay", "retard", "تأخر التوصيل", "تأخير"},
    "Duplicate order": {"duplicate", "doublon", "طلب مكرر", "مكرر"},
    "Address issue": {"address", "adresse incorrecte", "العنوان", "عنوان غير صحيح"},
}


@dataclass
class Issue:
    source_row: int
    order_id: str
    field: str
    issue: str
    value: str


def strip_accents(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", value) if not unicodedata.combining(c))


def normalize_key(value: object) -> str:
    text = strip_accents(str(value or "")).lower().strip()
    return re.sub(r"[^a-z0-9\u0600-\u06ff]+", " ", text).strip()


def clean_text(value: object) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def canonical_header(header: str) -> str | None:
    normalized = normalize_key(header)
    for field, aliases in HEADER_ALIASES.items():
        if normalized in {normalize_key(a) for a in aliases}:
            return field
    return None


def canonical_status(value: object) -> str:
    normalized = normalize_key(value)
    for status, aliases in STATUS_ALIASES.items():
        if normalized in {normalize_key(a) for a in aliases}:
            return status
    return normalized.replace(" ", "_")


def canonical_refusal(value: object) -> str:
    raw = clean_text(value)
    if not raw:
        return ""
    normalized = normalize_key(raw)
    for label, aliases in REFUSAL_ALIASES.items():
        if normalized in {normalize_key(a) for a in aliases} or any(normalize_key(a) in normalized for a in aliases if len(a) > 3):
            return label
    return raw[:1].upper() + raw[1:]


def parse_decimal(value: object) -> Decimal | None:
    raw = clean_text(value)
    if not raw:
        return None
    numeric = re.sub(r"[^0-9,.\-]", "", raw)
    if not numeric or numeric in {"-", ".", ","}:
        return None
    if "," in numeric and "." in numeric:
        if numeric.rfind(",") > numeric.rfind("."):
            numeric = numeric.replace(".", "").replace(",", ".")
        else:
            numeric = numeric.replace(",", "")
    elif "," in numeric:
        parts = numeric.split(",")
        numeric = numeric.replace(",", "") if len(parts[-1]) == 3 and len(parts) > 1 else numeric.replace(",", ".")
    try:
        return Decimal(numeric)
    except InvalidOperation:
        return None


def parse_date(value: object) -> str:
    raw = clean_text(value)
    if not raw:
        return ""
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M"):
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue
    match = re.search(r"(\d{4})-(\d{2})-(\d{2})", raw)
    return match.group(0) if match else ""


def money(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.01")))


def pct(numerator: int, denominator: int) -> float:
    return round((numerator / denominator * 100) if denominator else 0.0, 2)


def read_orders(path: Path) -> list[dict[str, object]]:
    """Read a delimited order file, detecting comma/semicolon/tab/pipe formats."""
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {path}")
    if not path.is_file():
        raise ValueError(f"Input path is not a file: {path}")
    if path.suffix.lower() != ".csv":
        raise ValueError("Input must be a .csv file. Export Excel sheets to CSV first.")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        sample = handle.read(4096)
        handle.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(handle, dialect=dialect)
        if not reader.fieldnames or not any(canonical_header(str(h)) for h in reader.fieldnames):
            raise ValueError(
                "No recognized order columns found. Expected headers such as "
                "'Order ID', 'Date', 'Product', 'Price', and 'Status' "
                "(French and Arabic aliases are also supported)."
            )
        rows = [dict(row) for row in reader if any(clean_text(v) for v in row.values())]
        if not rows:
            raise ValueError("Input CSV contains headers but no order rows.")
        return rows


def normalize_orders(rows: list[dict[str, object]]) -> tuple[list[dict[str, object]], list[Issue]]:
    cleaned: list[dict[str, object]] = []
    issues: list[Issue] = []
    seen_ids: Counter[str] = Counter()

    for index, raw in enumerate(rows, start=2):
        mapped: dict[str, str] = {}
        for header, value in raw.items():
            field = canonical_header(str(header))
            if field and clean_text(value):
                mapped[field] = clean_text(value)

        order_id = clean_text(mapped.get("order_id", "")).upper()
        seen_ids[order_id] += 1 if order_id else 0
        quantity_dec = parse_decimal(mapped.get("quantity", "1"))
        quantity = int(quantity_dec) if quantity_dec is not None and quantity_dec > 0 else 0
        unit_price = parse_decimal(mapped.get("unit_price", ""))
        delivery_fee = parse_decimal(mapped.get("delivery_fee", "0")) or Decimal("0")
        order_date = parse_date(mapped.get("order_date", ""))
        status = canonical_status(mapped.get("status", ""))
        product = clean_text(mapped.get("product", ""))
        city = clean_text(mapped.get("city", ""))
        total = (unit_price or Decimal("0")) * quantity + delivery_fee

        row = {
            "order_id": order_id,
            "order_date": order_date,
            "customer_name": clean_text(mapped.get("customer_name", "")),
            "phone": re.sub(r"[^0-9+]", "", mapped.get("phone", "")),
            "city": city.title() if city.isupper() else city,
            "product": product.title() if product.isupper() else product,
            "quantity": quantity,
            "unit_price": money(unit_price) if unit_price is not None else "",
            "delivery_fee": money(delivery_fee),
            "order_total": money(total),
            "status": status,
            "refusal_reason": canonical_refusal(mapped.get("refusal_reason", "")),
            "payment_method": clean_text(mapped.get("payment_method", "")),
            "source": clean_text(mapped.get("source", "")),
        }
        cleaned.append(row)

        checks = [
            ("order_id", order_id, mapped.get("order_id", "")),
            ("order_date", order_date, mapped.get("order_date", "")),
            ("city", city, mapped.get("city", "")),
            ("product", product, mapped.get("product", "")),
            ("status", status, mapped.get("status", "")),
        ]
        for field, value, original in checks:
            if not value:
                issues.append(Issue(index, order_id, field, "missing_or_invalid", original))
        if quantity <= 0:
            issues.append(Issue(index, order_id, "quantity", "missing_or_invalid", mapped.get("quantity", "")))
        if unit_price is None or unit_price < 0:
            issues.append(Issue(index, order_id, "unit_price", "missing_or_invalid", mapped.get("unit_price", "")))
        if status and status not in STATUS_ALIASES:
            issues.append(Issue(index, order_id, "status", "unknown_status", mapped.get("status", "")))
        if order_id and seen_ids[order_id] > 1:
            issues.append(Issue(index, order_id, "order_id", "duplicate_order_id", order_id))

    return cleaned, issues


def analyze(cleaned: list[dict[str, object]], issues: list[Issue]) -> dict[str, object]:
    total = len(cleaned)
    status_counts = Counter(str(row["status"]) for row in cleaned)
    delivered_rows = [r for r in cleaned if r["status"] == "delivered"]
    confirmed_orders = sum(status_counts[s] for s in ("confirmed", "shipped", "delivered", "returned"))
    dispatched = sum(status_counts[s] for s in ("shipped", "delivered", "returned"))

    product_revenue = sum(
        (Decimal(str(r["unit_price"] or 0)) * int(r["quantity"])) for r in delivered_rows
    )
    collected_revenue = sum(Decimal(str(r["order_total"] or 0)) for r in delivered_rows)
    lost_value = sum(
        Decimal(str(r["order_total"] or 0)) for r in cleaned if r["status"] in {"cancelled", "returned"}
    )

    products = Counter(str(r["product"]) for r in cleaned if r["product"])
    delivered_products = Counter(str(r["product"]) for r in delivered_rows if r["product"])
    cities = Counter(str(r["city"]) for r in cleaned if r["city"])
    refusals = Counter(
        str(r["refusal_reason"]) for r in cleaned
        if r["status"] in {"cancelled", "returned"} and r["refusal_reason"]
    )

    daily: dict[str, dict[str, object]] = {}
    for row in cleaned:
        day = str(row["order_date"])
        if not day:
            continue
        bucket = daily.setdefault(day, {"date": day, "orders": 0, "delivered": 0, "cancelled": 0, "returned": 0, "revenue": Decimal("0")})
        bucket["orders"] += 1
        if row["status"] in {"delivered", "cancelled", "returned"}:
            bucket[str(row["status"])] += 1
        if row["status"] == "delivered":
            bucket["revenue"] += Decimal(str(row["order_total"] or 0))
    daily_trend = [
        {**bucket, "revenue": money(bucket["revenue"])}  # type: ignore[arg-type]
        for _, bucket in sorted(daily.items())
    ]

    return {
        "total_orders": total,
        "status_counts": dict(sorted(status_counts.items())),
        "delivered": status_counts["delivered"],
        "cancelled": status_counts["cancelled"],
        "returned": status_counts["returned"],
        "pending": status_counts["pending"],
        "confirmed_orders": confirmed_orders,
        "confirmation_rate_percent": pct(confirmed_orders, total),
        "delivery_rate_of_confirmed_percent": pct(status_counts["delivered"], confirmed_orders),
        "delivery_success_of_dispatched_percent": pct(status_counts["delivered"], dispatched),
        "cancellation_rate_percent": pct(status_counts["cancelled"], total),
        "return_rate_percent": pct(status_counts["returned"], total),
        "product_revenue_delivered": money(product_revenue),
        "collected_revenue_delivered": money(collected_revenue),
        "average_order_value_delivered": money(product_revenue / len(delivered_rows)) if delivered_rows else 0.0,
        "lost_order_value_cancelled_returned": money(lost_value),
        "top_products": [{"product": k, "orders": v, "delivered": delivered_products[k]} for k, v in products.most_common(10)],
        "top_cities": [{"city": k, "orders": v} for k, v in cities.most_common(10)],
        "refusal_reasons": [{"reason": k, "orders": v} for k, v in refusals.most_common()],
        "daily_trend": daily_trend,
        "issues_found": len(issues),
    }


def write_csv(path: Path, rows: list[dict[str, object]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows({field: row.get(field, "") for field in fields} for row in rows)


def build_report(summary: dict[str, object]) -> str:
    lines = [
        "# E-commerce Order Analysis Report", "",
        f"- Total orders: **{summary['total_orders']}**",
        f"- Delivered: **{summary['delivered']}**",
        f"- Cancelled: **{summary['cancelled']}**",
        f"- Returned/refused: **{summary['returned']}**",
        f"- Confirmation rate: **{summary['confirmation_rate_percent']}%**",
        f"- Delivery rate of confirmed orders: **{summary['delivery_rate_of_confirmed_percent']}%**",
        f"- Delivery success of dispatched orders: **{summary['delivery_success_of_dispatched_percent']}%**",
        f"- Collected revenue from delivered orders: **{summary['collected_revenue_delivered']:,.2f}**",
        f"- Average delivered order value (products only): **{summary['average_order_value_delivered']:,.2f}**",
        f"- Value lost to cancellations/returns: **{summary['lost_order_value_cancelled_returned']:,.2f}**",
        f"- Data-quality issues: **{summary['issues_found']}**", "",
        "## Top products", "",
    ]
    lines.extend(f"- {item['product']}: {item['orders']} orders, {item['delivered']} delivered" for item in summary["top_products"])  # type: ignore[index]
    lines.extend(["", "## Top cities", ""])
    lines.extend(f"- {item['city']}: {item['orders']} orders" for item in summary["top_cities"])  # type: ignore[index]
    lines.extend(["", "## Refusal / cancellation reasons", ""])
    if summary["refusal_reasons"]:
        lines.extend(f"- {item['reason']}: {item['orders']}" for item in summary["refusal_reasons"])  # type: ignore[index]
    else:
        lines.append("- No reasons recorded.")
    lines.extend(["", "## Daily trend", "", "| Date | Orders | Delivered | Cancelled | Returned | Revenue |", "|---|---:|---:|---:|---:|---:|"])
    lines.extend(
        f"| {d['date']} | {d['orders']} | {d['delivered']} | {d['cancelled']} | {d['returned']} | {d['revenue']:,.2f} |"
        for d in summary["daily_trend"]  # type: ignore[index]
    )
    lines.extend([
        "", "## How to use this report", "",
        "Start with the largest refusal reason, then compare confirmation and delivery rates by product, city, and source in the cleaned file. Fix flagged rows before making pricing or advertising decisions.", "",
    ])
    return "\n".join(lines)


def write_excel(path: Path, cleaned: list[dict[str, object]], issues: list[Issue], summary: dict[str, object]) -> bool:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError:
        return False

    scalar_summary = [
        {"metric": key, "value": value}
        for key, value in summary.items()
        if not isinstance(value, (list, dict))
    ]
    sheets: dict[str, list[dict[str, object]]] = {
        "Summary": scalar_summary,
        "Cleaned Orders": cleaned,
        "Issues": [asdict(issue) for issue in issues],
        "Daily Trend": summary["daily_trend"],  # type: ignore[dict-item]
        "Top Products": summary["top_products"],  # type: ignore[dict-item]
        "Top Cities": summary["top_cities"],  # type: ignore[dict-item]
        "Refusal Reasons": summary["refusal_reasons"],  # type: ignore[dict-item]
    }
    workbook = Workbook()
    first = True
    for title, rows in sheets.items():
        sheet = workbook.active if first else workbook.create_sheet()
        first = False
        sheet.title = title
        fields = list(rows[0].keys()) if rows else ["message"]
        sheet.append(fields)
        for row in rows:
            sheet.append([row.get(field, "") for field in fields])
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1F4E79")
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for index, field in enumerate(fields, start=1):
            sheet.column_dimensions[get_column_letter(index)].width = min(max(len(field) + 2, 14), 36)
    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)
    return True


def analyze_file(input_path: Path, output_dir: Path) -> dict[str, object]:
    rows = read_orders(input_path)
    cleaned, issues = normalize_orders(rows)
    summary = analyze(cleaned, issues)
    output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(output_dir / "cleaned_orders.csv", cleaned, CLEAN_FIELDS)
    write_csv(output_dir / "issues.csv", [asdict(issue) for issue in issues], ["source_row", "order_id", "field", "issue", "value"])
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    (output_dir / "report.md").write_text(build_report(summary), encoding="utf-8")
    summary["excel_written"] = write_excel(output_dir / "order_analysis.xlsx", cleaned, issues, summary)
    return summary
