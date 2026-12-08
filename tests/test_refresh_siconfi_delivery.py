import json
import tempfile
import unittest
from pathlib import Path

from pipeline.refresh_siconfi_delivery import _load_inventory, plan_delivery_refresh


CODE_A = "3543402"
CODE_B = "3549805"


def delivery(
    *, code=CODE_A, period=5, status="HO", date="2026-11-20T12:00:00Z", dataset="rreo"
):
    if dataset == "rreo":
        return {
            "cod_ibge": int(code),
            "exercicio": 2026,
            "periodo": period,
            "periodicidade": "B",
            "entregavel": "Relatório Resumido de Execução Orçamentária",
            "instituicao": "Prefeitura Municipal de Ribeirão Preto",
            "tipo_relatorio": "RREO",
            "status_relatorio": status,
            "data_status": date,
            "forma_envio": "WebService",
        }
    return {
        "cod_ibge": int(code),
        "exercicio": 2026,
        "periodo": period,
        "periodicidade": "Q",
        "entregavel": "Relatório de Gestão Fiscal",
        "instituicao": "Prefeitura Municipal de Ribeirão Preto",
        "tipo_relatorio": "RGF",
        "status_relatorio": status,
        "data_status": date,
        "forma_envio": "WebService",
    }


def inventory(code, deliveries=None, status="responded"):
    return {code: {"status": status, "deliveries": deliveries or []}}


class SiconfiDeliveryRefreshTests(unittest.TestCase):
    def compare(self, current, baseline, **kwargs):
        defaults = {"dataset": "rreo", "year": 2026, "periodicity": "B", "period": 5}
        defaults.update(kwargs)
        return plan_delivery_refresh(current, baseline, **defaults)

    def test_unchanged_snapshot_does_not_select_refresh(self):
        snap = inventory(CODE_A, [delivery()])
        result = self.compare(snap, snap)
        self.assertEqual(result["refresh_codes"], [])
        self.assertEqual(result["unchanged_codes"], [CODE_A])
        self.assertEqual(result["dispatch_count"], 0)
        self.assertEqual(result["publication_count"], 0)

    def test_changed_target_metadata_selects_only_affected_municipality(self):
        before = {
            **inventory(CODE_A, [delivery()]),
            **inventory(CODE_B, [delivery(code=CODE_B)]),
        }
        after = {
            **inventory(CODE_A, [delivery(date="2026-11-28T12:00:00Z")]),
            **inventory(CODE_B, [delivery(code=CODE_B)]),
        }
        result = self.compare(after, before)
        self.assertEqual(result["refresh_codes"], [CODE_A])
        self.assertEqual(result["unchanged_codes"], [CODE_B])

    def test_new_delivery_after_successful_empty_snapshot_is_selected(self):
        result = self.compare(
            inventory(CODE_A, [delivery()]), inventory(CODE_A, status="empty_not_zero")
        )
        self.assertEqual(result["refresh_codes"], [CODE_A])
        self.assertIn("new_target_period_delivery", result["reasons"])

    def test_disappeared_delivery_is_quarantined_without_refresh(self):
        result = self.compare(inventory(CODE_A), inventory(CODE_A, [delivery()]))
        self.assertEqual(result["refresh_codes"], [])
        self.assertEqual(result["disappeared_codes"], [CODE_A])

    def test_unavailable_current_snapshot_is_indeterminate(self):
        result = self.compare(
            inventory(CODE_A, status="unavailable"), inventory(CODE_A, [delivery()])
        )
        self.assertEqual(result["indeterminate_codes"], [CODE_A])
        self.assertEqual(result["refresh_codes"], [])

    def test_metadata_for_another_period_does_not_trigger_selected_period(self):
        old = inventory(CODE_A, [delivery(period=4)])
        new = inventory(CODE_A, [delivery(period=4, date="2026-11-28T12:00:00Z")])
        result = self.compare(new, old)
        self.assertEqual(result["refresh_codes"], [])
        self.assertEqual(result["unchanged_codes"], [CODE_A])

    def test_unrecognized_status_is_indeterminate(self):
        result = self.compare(
            inventory(CODE_A, [delivery(status="XX")]), inventory(CODE_A, [delivery()])
        )
        self.assertEqual(result["indeterminate_codes"], [CODE_A])
        self.assertEqual(result["unrecognized_status_codes"], [CODE_A])

    def test_rgf_periodicity_must_be_explicit_and_supported(self):
        result = self.compare(
            inventory(CODE_A, [delivery(period=2, dataset="rgf")]),
            inventory(CODE_A, [delivery(period=2, dataset="rgf")]),
            dataset="rgf",
            periodicity="Q",
            period=2,
        )
        self.assertEqual(result["unchanged_codes"], [CODE_A])
        with self.assertRaises(ValueError):
            self.compare(inventory(CODE_A), inventory(CODE_A), dataset="rgf", periodicity="B")

    def test_unrecognized_periodicity_for_target_period_is_indeterminate(self):
        row = delivery()
        row["periodicidade"] = "?"
        result = self.compare(inventory(CODE_A, [row]), inventory(CODE_A))
        self.assertEqual(result["indeterminate_codes"], [CODE_A])

    def test_missing_row_municipality_code_is_indeterminate(self):
        row = delivery()
        row.pop("cod_ibge")
        result = self.compare(inventory(CODE_A, [row]), inventory(CODE_A))
        self.assertEqual(result["indeterminate_codes"], [CODE_A])

    def test_inventory_must_declare_complete_coverage(self):
        payload = {
            "complete": False,
            "pagination_complete": False,
            "municipalities": [{"codigo_ibge": CODE_A, "status": "responded"}],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "inventory.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "complete pagination and coverage"):
                _load_inventory(path)
            payload["complete"] = True
            payload["pagination_complete"] = True
            path.write_text(json.dumps(payload), encoding="utf-8")
            self.assertEqual(set(_load_inventory(path)), {CODE_A})

    def test_municipality_universe_must_match_when_required(self):
        with self.assertRaises(ValueError):
            self.compare(
                inventory(CODE_A), inventory(CODE_A), expected_codes={CODE_A, CODE_B}
            )


if __name__ == "__main__":
    unittest.main()
