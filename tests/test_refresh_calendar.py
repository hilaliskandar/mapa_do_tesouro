import datetime as dt
import json
import unittest
from pathlib import Path

from pipeline.refresh_calendar import plan, summarize, validate


class CalendarTests(unittest.TestCase):
    def setUp(self):
        self.catalog = json.loads(
            Path("data/catalogs/source_refresh_calendar.json").read_text(encoding="utf-8")
        )
        self.tasks = plan(self.catalog, dt.date(2027, 1, 1), dt.date(2027, 12, 31))
        self.summary = summarize(self.tasks)

    def test_unique_disabled_and_no_dispatch(self):
        self.assertEqual(len(self.tasks), len({task["key"] for task in self.tasks}))
        self.assertTrue(all(not task["dispatch"] and not task["enabled"] for task in self.tasks))
        self.assertEqual(len(self.summary["by_source"]), 8)
        self.assertEqual(self.summary["dispatch_count"], 0)

    def test_federal_schedule_matches_dedicated_workflows(self):
        actions = self.summary["by_source_action"]
        self.assertEqual(actions["transferegov:metadata_probe"], 365)
        self.assertEqual(actions["transferegov:aggregate_refresh"], 52)
        self.assertEqual(actions["obrasgov:metadata_probe"], 365)
        federal = {source["id"]: source for source in self.catalog["sources"]
                   if source["id"] in {"transferegov", "obrasgov"}}
        self.assertEqual(set(federal), {"transferegov", "obrasgov"})
        self.assertTrue(all(source["managed_by"] == "dedicated_workflows"
                            for source in federal.values()))
        self.assertFalse(federal["transferegov"]["enabled"])
        self.assertFalse(federal["obrasgov"]["enabled"])
        self.assertTrue(self.catalog["policies"]["process_level_queries"] is False)

    def test_state_and_territorial_cadences(self):
        actions = self.summary["by_source_action"]
        self.assertEqual(actions["tcesp_programas_acoes:metadata_probe"], 12)
        self.assertEqual(actions["tcesp_programas_acoes:prior_year_probe"], 4)
        self.assertEqual(actions["territorial_dimensions:metadata_probe"], 4)
        self.assertEqual(actions["capag_municipal:release_probe"], 4)

    def test_municipal_fiscal_cadences(self):
        actions = self.summary["by_source_action"]
        self.assertEqual(actions["finbra_dca:historical_probe"], 4)
        self.assertEqual(actions["siconfi_rreo:delivery_probe"], 52)
        self.assertEqual(actions["siconfi_rgf:delivery_probe"], 52)

    def test_leap_year(self):
        tasks = plan(self.catalog, dt.date(2028, 2, 28), dt.date(2028, 3, 1))
        self.assertEqual(sum(task["source"] == "obrasgov" for task in tasks), 3)

    def test_invalid_weekday(self):
        self.catalog["sources"][0]["schedule"][0]["weekday"] = 8
        with self.assertRaises(ValueError):
            validate(self.catalog)

    def test_reverse_range(self):
        with self.assertRaises(ValueError):
            plan(self.catalog, dt.date(2027, 2, 1), dt.date(2027, 1, 1))


if __name__ == "__main__":
    unittest.main()
