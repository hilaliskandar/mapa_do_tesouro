import csv
import decimal
import tempfile
import unittest
from pathlib import Path

from pipeline.acquire.sp645_transferegov_financial import aggregate_stage_rows, write_aggregates


class TransferegovAggregateOnlyTests(unittest.TestCase):
    def test_groups_rows_by_municipality_year_and_stage_without_identifiers(self):
        rows = [
            {"NR_CONVENIO": "C1", "NR_MOV_FIN": "E1", "DATA_PAG": "02/01/2025", "VL_PAGO": "1.234,50"},
            {"NR_CONVENIO": "C1", "NR_MOV_FIN": "E2", "DATA_PAG": "2025-03-10", "VL_PAGO": "-34,50"},
            {"NR_CONVENIO": "C2", "NR_MOV_FIN": "E3", "DATA_PAG": "2024-12-01", "VL_PAGO": "20,00"},
            {"NR_CONVENIO": "OUT", "NR_MOV_FIN": "E4", "DATA_PAG": "2025-05-01", "VL_PAGO": "99,00"},
        ]
        grouped, counts = aggregate_stage_rows(
            rows,
            {"C1": "3500105", "C2": "3500204"},
            "pagamento",
            "NR_MOV_FIN",
            ("DATA_PAG",),
            ("VL_PAGO",),
        )
        self.assertEqual(counts, {"national_rows": 4, "matched_rows": 3, "unmatched_rows": 1})
        self.assertEqual(grouped[("3500105", 2025, "pagamento", "events")], 2)
        self.assertEqual(grouped[("3500105", 2025, "pagamento", "cents")], 120000)
        self.assertEqual(grouped[("3500204", 2024, "pagamento", "cents")], 2000)

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "municipio_ano.csv"
            self.assertEqual(write_aggregates(output, grouped), 2)
            with output.open(encoding="utf-8", newline="") as stream:
                rows_out = list(csv.DictReader(stream, delimiter=";"))
            self.assertEqual(set(rows_out[0]), {"codigo_ibge", "ano", "etapa", "eventos", "centavos"})
            rendered = output.read_text(encoding="utf-8")
            for identifier in ("C1", "C2", "E1", "E2", "E3", "NR_CONVENIO", "NR_MOV_FIN"):
                self.assertNotIn(identifier, rendered)

    def test_rejects_invalid_amount_and_date(self):
        base = {"NR_CONVENIO": "C1", "NR_MOV_FIN": "E1", "DATA_PAG": "2025-01-01", "VL_PAGO": "not-money"}
        with self.assertRaises(decimal.InvalidOperation):
            aggregate_stage_rows([base], {"C1": "3500105"}, "pagamento", "NR_MOV_FIN", ("DATA_PAG",), ("VL_PAGO",))
        base["VL_PAGO"] = "1,00"
        base["DATA_PAG"] = "not-a-date"
        with self.assertRaises(ValueError):
            aggregate_stage_rows([base], {"C1": "3500105"}, "pagamento", "NR_MOV_FIN", ("DATA_PAG",), ("VL_PAGO",))


if __name__ == "__main__":
    unittest.main()
