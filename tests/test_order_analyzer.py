import json
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from order_analyzer.core import (
    analyze_file,
    canonical_status,
    normalize_orders,
    parse_date,
    parse_decimal,
    read_orders,
)


class ParsingTests(unittest.TestCase):
    def test_parse_localized_decimal_and_dates(self):
        self.assertEqual(parse_decimal("2 850,50 DZD"), Decimal("2850.50"))
        self.assertEqual(parse_decimal("1,234.56"), Decimal("1234.56"))
        self.assertIsNone(parse_decimal("to confirm"))
        self.assertEqual(parse_date("03/12/2026"), "2026-12-03")
        self.assertEqual(parse_date("2026-12-03 10:30"), "2026-12-03")

    def test_status_aliases_in_three_languages(self):
        self.assertEqual(canonical_status("Delivered"), "delivered")
        self.assertEqual(canonical_status("livré"), "delivered")
        self.assertEqual(canonical_status("تم التسليم"), "delivered")
        self.assertEqual(canonical_status("annulé"), "cancelled")
        self.assertEqual(canonical_status("مرفوض"), "returned")

    def test_french_and_arabic_headers(self):
        cleaned, issues = normalize_orders([
            {
                "Numéro de commande": "a-1", "Date de commande": "01/12/2026",
                "Ville": "Alger", "Produit": "Organizer", "Quantité": "2",
                "Prix": "1 000,00", "Frais de livraison": "500", "Statut": "livré",
            },
            {
                "رقم الطلب": "A-2", "تاريخ الطلب": "2026-12-02", "المدينة": "Oran",
                "المنتج": "Storage Box", "الكمية": "1", "السعر": "1500",
                "رسوم التوصيل": "600", "حالة الطلب": "مرفوض", "سبب الرفض": "لا يرد",
            },
        ])
        self.assertEqual(issues, [])
        self.assertEqual(cleaned[0]["order_total"], 2500.0)
        self.assertEqual(cleaned[1]["status"], "returned")
        self.assertEqual(cleaned[1]["refusal_reason"], "No answer")


class AnalysisTests(unittest.TestCase):
    def test_metrics_and_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "orders.csv"
            source.write_text(
                "Order ID,Date,City,Product,Quantity,Unit Price,Delivery Fee,Status,Refusal Reason\n"
                "1,2026-12-01,Alger,Organizer,2,1000,500,delivered,\n"
                "2,2026-12-01,Alger,Organizer,1,1000,500,returned,No answer\n"
                "3,2026-12-02,Oran,Box,1,2000,600,cancelled,Price too high\n"
                "4,2026-12-02,Oran,Box,1,2000,600,pending,\n",
                encoding="utf-8",
            )
            summary = analyze_file(source, root / "out")
            self.assertEqual(summary["total_orders"], 4)
            self.assertEqual(summary["delivered"], 1)
            self.assertEqual(summary["confirmation_rate_percent"], 50.0)
            self.assertEqual(summary["delivery_rate_of_confirmed_percent"], 50.0)
            self.assertEqual(summary["collected_revenue_delivered"], 2500.0)
            self.assertEqual(summary["average_order_value_delivered"], 2000.0)
            self.assertEqual(summary["refusal_reasons"][0]["orders"], 1)
            for name in ("summary.json", "report.md", "cleaned_orders.csv", "issues.csv"):
                self.assertTrue((root / "out" / name).exists(), name)
            saved = json.loads((root / "out" / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["total_orders"], 4)

    def test_rejects_missing_and_unrecognized_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(FileNotFoundError):
                read_orders(root / "missing.csv")
            bad = root / "bad.csv"
            bad.write_text("foo,bar\n1,2\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                read_orders(bad)


if __name__ == "__main__":
    unittest.main()
