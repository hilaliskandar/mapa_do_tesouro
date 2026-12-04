import hashlib
import io
import json
import tarfile

import pytest

import pipeline.acquire.siconfi_r2_cache as cache
from pipeline.acquire.siconfi_r2_cache import _safe_extract, validate_pointer


def valid_pointer(dataset="rreo", year=2025):
    report_dataset = dataset.upper()
    period = 6 if dataset == "rreo" else 3
    base = f"sp_645/municipal/siconfi/{dataset}/{year}/candidates/source_run_47125820695"
    return {
        "schema_version": 1,
        "dataset": report_dataset,
        "year": year,
        "period": period,
        "source_run_id": "47125820695",
        "archive_key": f"{base}/" + "a" * 64 + ".tar.gz",
        "archive_sha256": "a" * 64,
        "report_key": f"{base}/qa_" + "b" * 64 + ".json",
        "report_sha256": "b" * 64,
        "publication_authorized": False,
    }


def test_validate_pointer_accepts_expected_dataset_year_and_period():
    validate_pointer(valid_pointer(), dataset="rreo", year=2025)
    validate_pointer(valid_pointer("rgf"), dataset="rgf", year=2025)


def test_validate_pointer_rejects_wrong_dataset_year_or_object_prefix():
    pointer = valid_pointer()
    pointer["archive_key"] = "sp_645/municipal/siconfi/rgf/2025/candidates/source_run_47125820695/" + "a" * 64 + ".tar.gz"
    with pytest.raises(ValueError, match="archive_key"):
        validate_pointer(pointer, dataset="rreo", year=2025)

    pointer = valid_pointer()
    pointer["period"] = 5
    with pytest.raises(ValueError, match="period"):
        validate_pointer(pointer, dataset="rreo", year=2025)


def test_safe_extract_rejects_parent_path(tmp_path):
    archive = tmp_path / "unsafe.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        info = tarfile.TarInfo("../escape.txt")
        payload = b"no"
        info.size = len(payload)
        tar.addfile(info, io.BytesIO(payload))

    destination = tmp_path / "out"
    with pytest.raises(ValueError, match="Unsafe path"):
        _safe_extract(archive, destination)
    assert not (tmp_path / "escape.txt").exists()

def test_restore_candidate_validates_and_extracts_cached_sp645(tmp_path, monkeypatch):
    source = tmp_path / "source"
    raw_root = source / "raw" / "rreo" / "2025"
    annex_root = raw_root / "RREO-Anexo-03" / "2025"
    manifest_path = raw_root / "manifests" / "rreo-rcl-2025.json"
    normalized_path = source / "normalized" / "rreo_rcl_2025.csv"
    annex_root.mkdir(parents=True)
    manifest_path.parent.mkdir(parents=True)
    normalized_path.parent.mkdir(parents=True)
    for index in range(645):
        (annex_root / f"{index:07}.json.gz").write_bytes(b"raw")
    manifest_path.write_text(
        json.dumps({
            "dataset": "RREO",
            "year": 2025,
            "period": 6,
            "annex": "RREO-Anexo 03",
            "municipalities_requested": 645,
            "failed": [],
            "normalization": {"rows": 645, "issues": 0},
        }),
        encoding="utf-8",
    )
    normalized_path.write_text("cod_ibge,ano\\n", encoding="utf-8")

    archive = tmp_path / "candidate.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        for path in sorted(source.rglob("*")):
            if path.is_file():
                tar.add(path, arcname=path.relative_to(source).as_posix())
    archive_bytes = archive.read_bytes()
    archive_sha = hashlib.sha256(archive_bytes).hexdigest()
    prefix = "sp_645/municipal/siconfi/rreo/2025/candidates/source_run_47125820695/"
    archive_key = f"{prefix}{archive_sha}.tar.gz"
    report = {
        "dataset": "RREO",
        "year": 2025,
        "candidate_archive_sha256": archive_sha,
        "candidate_r2_key": archive_key,
        "publication_authorized": False,
    }
    report_bytes = json.dumps(report).encode("utf-8")
    report_sha = hashlib.sha256(report_bytes).hexdigest()
    report_key = f"{prefix}qa_{report_sha}.json"
    pointer = {
        **valid_pointer(),
        "archive_key": archive_key,
        "archive_sha256": archive_sha,
        "report_key": report_key,
        "report_sha256": report_sha,
    }
    objects = {
        "sp_645/municipal/siconfi/rreo/2025/latest.json": json.dumps(pointer).encode("utf-8"),
        archive_key: archive_bytes,
        report_key: report_bytes,
    }

    def fake_get_object(*, account, token, bucket, key, output=None):
        payload = objects[key]
        if output is not None:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(payload)
            return None
        return payload

    monkeypatch.setattr(cache, "get_object", fake_get_object)
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "test")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "test")
    monkeypatch.setenv("CLOUDFLARE_R2_BUCKET", "test")

    destination = tmp_path / "restored"
    result = cache.restore_candidate(dataset="rreo", year=2025, destination=destination)

    assert result["status"] == "restored"
    assert result["archive_sha256"] == archive_sha
    assert result["publication_authorized"] is False
    assert len(list((destination / "raw" / "rreo" / "2025").glob("**/*.json.gz"))) == 645
