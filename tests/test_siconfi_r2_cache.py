import io
import tarfile

import pytest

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
