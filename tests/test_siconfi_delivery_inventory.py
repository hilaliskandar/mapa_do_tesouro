import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from pipeline.acquire.siconfi_delivery_inventory import (
    DeliveryInventoryClient,
    capture_inventory,
    load_roster,
)


class FakeResponse:
    status = 200

    def __init__(self, payload):
        self.raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, size=-1):
        return self.raw if size < 0 else self.raw[:size]


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.sleeps = []

    def clock(self):
        return self.now

    def sleep(self, duration):
        self.sleeps.append(duration)
        self.now += duration


class DeliveryInventoryTests(unittest.TestCase):
    def test_fetches_all_pages_and_hashes_exact_response_bytes(self):
        payloads = [
            {"offset": 0, "limit": 2, "hasMore": True, "items": [{"periodo": 1}]},
            {"offset": 2, "limit": 2, "hasMore": False, "items": [{"periodo": 2}]},
        ]
        seen = []
        raw_seen = []

        def opener(request, timeout):
            seen.append((request, timeout))
            response = FakeResponse(payloads.pop(0))
            raw_seen.append(response.raw)
            return response

        clock = FakeClock()
        client = DeliveryInventoryClient(
            min_interval=1.0, opener=opener, sleep=clock.sleep, clock=clock.clock
        )
        record = client.fetch_municipality("3543402", 2026, page_limit=2)

        self.assertEqual(record["status"], "responded")
        self.assertTrue(record["pagination_complete"])
        self.assertEqual(record["pages"], 2)
        self.assertEqual([row["periodo"] for row in record["deliveries"]], [1, 2])
        self.assertEqual(client.request_count, 2)
        self.assertEqual(parse_qs(urlparse(seen[0][0].full_url).query)["id_ente"], ["3543402"])
        self.assertEqual(parse_qs(urlparse(seen[0][0].full_url).query)["an_referencia"], ["2026"])
        self.assertEqual(parse_qs(urlparse(seen[1][0].full_url).query)["offset"], ["2"])
        expected = hashlib.sha256(b"".join(raw_seen)).hexdigest()
        self.assertEqual(record["response_sha256"], expected)
        self.assertEqual(len(record["page_sha256"]), 2)
        self.assertEqual(clock.sleeps, [1.0])

    def test_empty_success_is_not_zero(self):
        client = DeliveryInventoryClient(
            min_interval=1,
            opener=lambda *_args, **_kwargs: FakeResponse(
                {"offset": 0, "limit": 5000, "hasMore": False, "items": []}
            ),
            sleep=lambda _duration: None,
            clock=lambda: 1.0,
        )
        record = client.fetch_municipality("3500105", 2025)
        self.assertEqual(record["status"], "empty_not_zero")
        self.assertEqual(record["deliveries"], [])

    def test_complete_requires_full_sp645_roster_and_all_successes(self):
        roster = [
            {"codigo_ibge": f"35{i:05d}", "municipio": f"Cidade {i}"}
            for i in range(645)
        ]

        class Client:
            base_url = "https://api.example/tt"
            min_interval = 1.05
            request_count = 645

            def fetch_municipality(self, code, _year):
                if code == roster[0]["codigo_ibge"]:
                    return {"status": "empty_not_zero", "pagination_complete": True,
                            "pages": 1, "response_sha256": "a", "page_sha256": ["a"],
                            "deliveries": []}
                return {"status": "responded", "pagination_complete": True,
                        "pages": 1, "response_sha256": "b", "page_sha256": ["b"],
                        "deliveries": []}

        inventory = capture_inventory(roster, 2026, client=Client())
        self.assertTrue(inventory["complete"])
        self.assertEqual(inventory["requested_municipalities"], 645)
        self.assertEqual(inventory["successful_municipalities"], 645)
        self.assertEqual(inventory["municipalities"][0]["status"], "empty_not_zero")

        sample = capture_inventory(roster, 2026, client=Client(), limit_codes=3)
        self.assertFalse(sample["complete"])
        self.assertFalse(sample["pagination_complete"])
        self.assertEqual(sample["requested_municipalities"], 3)

    def test_failed_municipality_keeps_failure_ledger_and_marks_incomplete(self):
        roster = [{"codigo_ibge": f"35{i:05d}", "municipio": f"Cidade {i}"}
                  for i in range(645)]

        class Client:
            base_url = "https://api.example/tt"
            min_interval = 1.05
            request_count = 644

            def fetch_municipality(self, code, _year):
                if code == roster[0]["codigo_ibge"]:
                    raise TimeoutError("timeout")
                return {"status": "responded", "pagination_complete": True,
                        "pages": 1, "response_sha256": "b", "page_sha256": ["b"],
                        "deliveries": []}

        inventory = capture_inventory(roster, 2026, client=Client())
        self.assertFalse(inventory["complete"])
        self.assertEqual(inventory["unavailable_municipalities"], 1)
        self.assertEqual(inventory["municipalities"][0]["status"], "unavailable")
        self.assertIn("TimeoutError", inventory["municipalities"][0]["error"])

    def test_roster_loader_rejects_missing_or_duplicate_codes(self):
        rows = ["codigo_ibge;municipio"] + [f"35{i:05d};Cidade {i}" for i in range(645)]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "roster.csv"
            path.write_text("\n".join(rows), encoding="utf-8")
            self.assertEqual(len(load_roster(path)), 645)
            path.write_text("codigo_ibge;municipio\n3500001;A\n3500001;B\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_roster(path)


if __name__ == "__main__":
    unittest.main()
