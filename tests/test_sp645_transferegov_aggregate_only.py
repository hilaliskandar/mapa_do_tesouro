import csv
import decimal
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from pipeline.acquire.sp645_transferegov_financial import aggregate_stage_rows, write_aggregates
from pipeline.acquire.transferegov_zip_csv import read


class TransferegovAggregateOnlyTests(unittest.TestCase):
    def test_groups_rows_by_municipality_year_and_stage_without_identifiers(self):
        source_rows = [
            {"NR_CONVENIO": "C1", "NR_MOV_FIN": "E1", "DATA_PAG": "02/01/2025", "VL_PAGO": "1.234,50"},
            {"NR_CONVENIO": "C1", "NR_MOV_FIN": "E2", "DATA_PAG": "2025-03-10", "VL_PAGO": "-34,50"},
            {"NR_CONVENIO": "C2", "NR_MOV_FIN": "E3", "DATA_PAG": "2024-12-01", "VL_PAGO": "20,00"},
            {"NR_CONVENIO": "OUT", "NR_MOV_FIN": "E4", "DATA_PAG": "2025-05-01", "VL_PAGO": "99,00"},
        ]
        grouped, counts = aggregate_stage_rows(
            source_rows,
            {"C1": "3500105", "C2": "3500204"},
            "pagamento", "NR_MOV_FIN", ("DATA_PAG",), ("VL_PAGO",),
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
        row = {"NR_CONVENIO": "C1", "NR_MOV_FIN": "E1", "DATA_PAG": "2025-01-01", "VL_PAGO": "not-money"}
        with self.assertRaises(decimal.InvalidOperation):
            aggregate_stage_rows([row], {"C1": "3500105"}, "pagamento", "NR_MOV_FIN", ("DATA_PAG",), ("VL_PAGO",))
        row["VL_PAGO"] = "1,00"
        row["DATA_PAG"] = "not-a-date"
        with self.assertRaises(ValueError):
            aggregate_stage_rows([row], {"C1": "3500105"}, "pagamento", "NR_MOV_FIN", ("DATA_PAG",), ("VL_PAGO",))

    def test_reads_one_schema_checked_zip_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "sample.zip"
            with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as output:
                output.writestr("data.csv", "COD_MUNIC_IBGE;ID_PROPOSTA;UF_PROPONENTE\n3500105;P1;SP\n")
            rows = list(read(archive, {"COD_MUNIC_IBGE", "ID_PROPOSTA", "UF_PROPONENTE"}))
            self.assertEqual(rows, [{"COD_MUNIC_IBGE": "3500105", "ID_PROPOSTA": "P1", "UF_PROPONENTE": "SP"}])

    def test_refresh_calendar_keeps_probe_and_aggregate_staging_separate(self):
        calendar_path = Path("data/catalogs/transferegov_refresh_calendar.json")
        calendar = json.loads(calendar_path.read_text(encoding="utf-8"))
        sources = {item["id"]: item for item in calendar["sources"]}
        self.assertEqual(sources["transferegov_obrasgov_api_metadata"]["cadence"], "daily")
        aggregate = sources["transferegov_financial_aggregates_sp645"]
        self.assertEqual(aggregate["cadence"], "weekly")
        self.assertEqual(aggregate["aggregate_grain"], ["codigo_ibge", "ano", "etapa"])
        self.assertFalse(aggregate["process_level_queries"])
        self.assertFalse(aggregate["individual_records_persisted"])
        self.assertFalse(aggregate["canonical_catalog_update"])
        self.assertFalse(aggregate["automatic_publication"])


if __name__ == "__main__":
    unittest.main()
