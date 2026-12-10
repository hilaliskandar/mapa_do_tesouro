from __future__ import annotations

import csv
import hashlib
import json
import os
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from deployment import download_r2_source, upload_r2_source
from pipeline.acquire import siconfi_periodic_refresh as periodic_refresh
from pipeline.refresh_siconfi_delivery import _load_sp645_codes, plan_delivery_refresh


ROOT = Path(__file__).resolve().parents[1]
ROSTER = ROOT / "governance/DIM_SP645_IBGE_RA_RG_RM_AU_CONSOLIDADA_2026_11_14.csv"
DELIVERABLE = "Relatório Resumido de Execução Orçamentária"


def delivery(code: str, status: str, date_status: str) -> dict:
    return {
        "cod_ibge": int(code),
        "exercicio": 2026,
        "periodo": 6,
        "periodicidade": "B",
        "entregavel": DELIVERABLE,
        "instituicao": "Prefeitura Municipal",
        "tipo_relatorio": "RREO",
        "status_relatorio": status,
        "data_status": date_status,
        "forma_envio": "WebService",
    }


class FakeResponse:
    def __init__(self, status: int, body: bytes = b"") -> None:
        self.status = status
        self.body = body
        self.read_count = 0

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, _size: int = -1) -> bytes:
        self.read_count += 1
        return self.body if self.read_count == 1 else b""


class SiconfiSelectedRefreshFixtureTest(unittest.TestCase):
    def test_changed_metadata_selects_one_municipality_and_roundtrips_candidate(self):
        codes = sorted(_load_sp645_codes(ROSTER))
        selected = codes[0]
        baseline = {
            code: {
                "status": "responded",
                "deliveries": [delivery(code, "HO", "2026-11-20T12:00:00Z")]
                if code == selected
                else [],
            }
            for code in codes
        }
        current = {
            code: {
                "status": "responded",
                "deliveries": [delivery(code, "RE", "2026-11-28T12:00:00Z")]
                if code == selected
                else [],
            }
            for code in codes
        }

        plan = plan_delivery_refresh(
            current,
            baseline,
            dataset="rreo",
            year=2026,
            periodicity="B",
            period=6,
            expected_codes=set(codes),
        )
        self.assertEqual(plan["refresh_codes"], [selected])
        self.assertEqual(len(plan["unchanged_codes"]), 644)
        self.assertEqual(plan["indeterminate_codes"], [])
        self.assertEqual(plan["disappeared_codes"], [])
        self.assertEqual(plan["dispatch_count"], 0)
        self.assertEqual(plan["publication_count"], 0)

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            geojson = root / "sp.geojson"
            geojson.write_text("{}", encoding="utf-8")
            codes_file = root / "refresh-codes.txt"
            codes_file.write_text(f"{selected}\n", encoding="utf-8")
            candidate = root / "candidate"
            calls = []

            def fake_collector(geo_path, year, output, normalized_csv, **kwargs):
                calls.append((geo_path, year, output, normalized_csv, kwargs))
                output.mkdir(parents=True)
                (output / "response.json").write_text(
                    json.dumps({"codigo_ibge": selected}), encoding="utf-8"
                )
                normalized_csv.parent.mkdir(parents=True, exist_ok=True)
                normalized_csv.write_text(
                    f"codigo_ibge;exercicio;periodo\\n{selected};2026;6\\n",
                    encoding="utf-8",
                )
                return {
                    "municipalities_requested": 1,
                    "failed": [],
                    "normalization": {"rows": 1, "issues": 0},
                }

            with patch.object(periodic_refresh, "acquire_rreo", fake_collector):
                acquisition = periodic_refresh.acquire_selected_period(
                    dataset="rreo",
                    year=2026,
                    periodicity="B",
                    period=6,
                    geojson=geojson,
                    codes_file=codes_file,
                    output=candidate / "raw",
                    normalized_csv=candidate / "normalized.csv",
                )

            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][4]["only_codes"], {selected})
            self.assertEqual(acquisition["municipalities_requested"], 1)

            build = root / "build"
            (build / "candidate").mkdir(parents=True)
            (build / "plan.json").write_text(
                json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            (build / "refresh-codes.txt").write_text(
                f"{selected}\n", encoding="utf-8"
            )
            (build / "metadata-provenance.json").write_text(
                json.dumps(
                    {
                        "fixture": True,
                        "dataset": "rreo",
                        "year": 2026,
                        "period": "B6",
                        "publication_authorized": False,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            (build / "candidate/acquisition-manifest.json").write_text(
                json.dumps(acquisition, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            (build / "candidate/normalized.csv").write_bytes(
                (candidate / "normalized.csv").read_bytes()
            )
            (build / "candidate/response.json").write_bytes(
                (candidate / "raw/rreo/B6/response.json").read_bytes()
            )
            archive = root / "candidate.tar.gz"
            with tarfile.open(archive, "w:gz") as bundle:
                for name in (
                    "plan.json",
                    "refresh-codes.txt",
                    "metadata-provenance.json",
                    "candidate",
                ):
                    bundle.add(build / name, arcname=name)

            expected_sha = hashlib.sha256(archive.read_bytes()).hexdigest()
            object_key = (
                "sp_645/federal/siconfi/periodic_refresh/rreo/2026/B6/"
                "candidates/fixture/candidate.tar.gz"
            )
            object_store = {}

            def fake_upload_urlopen(request, timeout):
                object_store[request.full_url] = request.data
                return FakeResponse(201)

            def fake_download_urlopen(request, timeout):
                return FakeResponse(200, object_store[request.full_url])

            environment = {
                "CLOUDFLARE_ACCOUNT_ID": "fixture-account",
                "CLOUDFLARE_API_TOKEN": "fixture-token",
                "CLOUDFLARE_R2_BUCKET": "fixture-bucket",
            }
            with patch.dict(os.environ, environment):
                with patch.object(upload_r2_source, "urlopen", fake_upload_urlopen):
                    with patch(
                        "sys.argv",
                        [
                            "upload_r2_source.py",
                            "--source",
                            str(archive),
                            "--object-key",
                            object_key,
                            "--content-type",
                            "application/gzip",
                            "--expected-sha256",
                            expected_sha,
                        ],
                    ):
                        upload_r2_source.main()

                readback = root / "readback.tar.gz"
                with patch.object(download_r2_source, "urlopen", fake_download_urlopen):
                    with patch(
                        "sys.argv",
                        [
                            "download_r2_source.py",
                            "--object-key",
                            object_key,
                            "--output",
                            str(readback),
                            "--expected-sha256",
                            expected_sha,
                        ],
                    ):
                        download_r2_source.main()

            self.assertEqual(
                hashlib.sha256(readback.read_bytes()).hexdigest(), expected_sha
            )
            self.assertEqual(tarfile.open(readback, "r:gz").getnames()[0], "plan.json")


if __name__ == "__main__":
    unittest.main()
