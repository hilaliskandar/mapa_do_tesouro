from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tarfile
from pathlib import Path, PurePosixPath
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

DATASETS = {"rreo": ("RREO", 6), "rgf": ("RGF", 3)}
BUCKET_API = "https://api.cloudflare.com/client/v4/accounts/{account}/r2/buckets/{bucket}/objects/{key}"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def object_url(account: str, bucket: str, key: str) -> str:
    return BUCKET_API.format(
        account=quote(account, safe=""),
        bucket=quote(bucket, safe=""),
        key=quote(key, safe="/"),
    )


def get_object(*, account: str, token: str, bucket: str, key: str, output: Path | None = None) -> bytes | None:
    request = Request(
        object_url(account, bucket, key),
        headers={
            "Authorization": f"Bearer {token}",
            "User-Agent": "financas-municipais-sp-ci/1",
        },
    )
    try:
        with urlopen(request, timeout=120) as response:
            if response.status != 200:
                raise RuntimeError(f"Unexpected R2 status for {key}: HTTP {response.status}")
            if output is None:
                payload = response.read(1_000_001)
                if len(payload) > 1_000_000:
                    raise ValueError("R2 pointer exceeds 1 MB")
                return payload
            output.parent.mkdir(parents=True, exist_ok=True)
            total = 0
            with output.open("wb") as target:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > 250 * 1024 * 1024:
                        raise ValueError("SICONFI candidate archive exceeds 250 MB")
                    target.write(chunk)
            return None
    except HTTPError as exc:
        if exc.code == 404:
            return None
        raise


def validate_pointer(pointer: dict, *, dataset: str, year: int) -> None:
    if dataset not in DATASETS:
        raise ValueError(f"Unsupported SICONFI dataset: {dataset}")
    dataset_name, period = DATASETS[dataset]
    if pointer.get("schema_version") != 1:
        raise ValueError("Unsupported SICONFI cache pointer schema")
    if pointer.get("dataset") != dataset_name or pointer.get("year") != year:
        raise ValueError("SICONFI cache pointer dataset/year mismatch")
    if pointer.get("period") != period:
        raise ValueError("SICONFI cache pointer period mismatch")
    if pointer.get("publication_authorized") is not False:
        raise ValueError("SICONFI staging cache must not authorize publication")

    run_id = str(pointer.get("source_run_id", ""))
    if not re.fullmatch(r"[0-9]{1,20}", run_id):
        raise ValueError("Invalid source_run_id in SICONFI cache pointer")
    prefix = f"sp_645/municipal/siconfi/{dataset}/{year}/candidates/source_run_{run_id}/"
    archive_key = pointer.get("archive_key")
    report_key = pointer.get("report_key")
    if not isinstance(archive_key, str) or not re.fullmatch(
        re.escape(prefix) + r"[0-9a-f]{64}\\.tar\\.gz", archive_key
    ):
        raise ValueError("Invalid archive_key in SICONFI cache pointer")
    if not isinstance(report_key, str) or not re.fullmatch(
        re.escape(prefix) + r"qa_[0-9a-f]{64}\\.json", report_key
    ):
        raise ValueError("Invalid report_key in SICONFI cache pointer")
    for hash_name in ("archive_sha256", "report_sha256"):
        if not re.fullmatch(r"[0-9a-f]{64}", str(pointer.get(hash_name, ""))):
            raise ValueError(f"Invalid {hash_name} in SICONFI cache pointer")


def _safe_extract(archive: Path, destination: Path) -> None:
    destination_resolved = destination.resolve()
    with tarfile.open(archive, "r:gz") as tar:
        members = tar.getmembers()
        names: set[str] = set()
        for member in members:
            name = member.name
            path = PurePosixPath(name)
            if path.is_absolute() or not path.parts or ".." in path.parts:
                raise ValueError(f"Unsafe path in SICONFI archive: {name}")
            if name in names:
                raise ValueError(f"Duplicate path in SICONFI archive: {name}")
            names.add(name)
            if not (member.isfile() or member.isdir()):
                raise ValueError(f"Unsupported member type in SICONFI archive: {name}")
            target = (destination / Path(*path.parts)).resolve()
            if target != destination_resolved and destination_resolved not in target.parents:
                raise ValueError(f"Archive path escapes destination: {name}")
        tar.extractall(destination, members=members, filter="data")


def validate_archive(root: Path, *, dataset: str, year: int) -> Path:
    dataset_name, period = DATASETS[dataset]
    if dataset == "rreo":
        manifest_path = root / "raw" / "rreo" / str(year) / "manifests" / f"rreo-rcl-{year}.json"
        normalized_path = root / "normalized" / f"rreo_rcl_{year}.csv"
        expected_annex = "RREO-Anexo 03"
        expected_raw_files = 645
    else:
        manifest_path = root / "raw" / "rgf" / str(year) / "manifests" / f"rgf-01-05-{year}.json"
        normalized_path = root / "normalized" / f"rgf_01_05_{year}.csv"
        expected_annex = ["RGF-Anexo 01", "RGF-Anexo 05"]
        expected_raw_files = 1290
    if not manifest_path.is_file() or not normalized_path.is_file():
        raise ValueError("SICONFI cache archive is missing its manifest or normalized CSV")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("dataset") != dataset_name or manifest.get("year") != year:
        raise ValueError("SICONFI source manifest dataset/year mismatch")
    if manifest.get("period") != period:
        raise ValueError("SICONFI source manifest period mismatch")
    if manifest.get("municipalities_requested") != 645 or manifest.get("failed"):
        raise ValueError("SICONFI source manifest is not a clean SP645 acquisition")
    if manifest.get("normalization", {}).get("rows") != 645:
        raise ValueError("SICONFI source manifest does not contain 645 normalized rows")
    if manifest.get("normalization", {}).get("issues") != 0:
        raise ValueError("SICONFI source manifest contains normalization issues")
    if dataset == "rreo" and manifest.get("annex") != expected_annex:
        raise ValueError("SICONFI RREO source manifest annex mismatch")
    if dataset == "rgf" and manifest.get("annexes") != expected_annex:
        raise ValueError("SICONFI RGF source manifest annex mismatch")
    raw_root = root / "raw" / dataset / str(year)
    raw_files = list(raw_root.glob("**/*.json.gz"))
    if len(raw_files) != expected_raw_files:
        raise ValueError(f"SICONFI cache has {len(raw_files)} raw files; expected {expected_raw_files}")
    return manifest_path


def restore_candidate(*, dataset: str, year: int, destination: Path) -> dict:
    dataset_name, period = DATASETS[dataset]
    account = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    token = os.environ.get("CLOUDFLARE_API_TOKEN")
    bucket = os.environ.get("CLOUDFLARE_R2_BUCKET")
    if not account or not token or not bucket:
        raise SystemExit("Missing Cloudflare R2 configuration")

    prefix = f"sp_645/municipal/siconfi/{dataset}/{year}"
    latest_key = f"{prefix}/latest.json"
    latest_bytes = get_object(account=account, token=token, bucket=bucket, key=latest_key)
    if latest_bytes is None:
        return {"status": "cache_miss", "dataset": dataset_name, "year": year, "period": period}

    try:
        pointer = json.loads(latest_bytes.decode("utf-8"))
    except Exception as exc:
        raise ValueError(f"Invalid SICONFI cache pointer JSON: {exc}") from exc
    validate_pointer(pointer, dataset=dataset, year=year)

    report_bytes = get_object(
        account=account,
        token=token,
        bucket=bucket,
        key=pointer["report_key"],
    )
    if report_bytes is None or hashlib.sha256(report_bytes).hexdigest() != pointer["report_sha256"]:
        raise ValueError("SICONFI cache QA report is missing or its SHA-256 does not match")
    report = json.loads(report_bytes.decode("utf-8"))
    if (
        report.get("dataset") != DATASETS[dataset][0]
        or report.get("year") != year
        or report.get("candidate_archive_sha256") != pointer["archive_sha256"]
        or report.get("candidate_r2_key") != pointer["archive_key"]
        or report.get("publication_authorized") is not False
    ):
        raise ValueError("SICONFI cache QA report does not match its pointer")

    archive_path = destination / "siconfi-cache-candidate.tar.gz"
    get_object(
        account=account,
        token=token,
        bucket=bucket,
        key=pointer["archive_key"],
        output=archive_path,
    )
    actual = sha256(archive_path)
    if actual != pointer["archive_sha256"]:
        archive_path.unlink(missing_ok=True)
        raise ValueError(f"SICONFI cache archive SHA-256 mismatch: {actual}")
    _safe_extract(archive_path, destination)
    manifest_path = validate_archive(destination, dataset=dataset, year=year)
    archive_path.unlink(missing_ok=True)
    return {
        "status": "restored",
        "dataset": dataset_name,
        "year": year,
        "period": period,
        "source_run_id": pointer["source_run_id"],
        "archive_key": pointer["archive_key"],
        "archive_sha256": actual,
        "manifest_path": str(manifest_path),
        "publication_authorized": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Restore the last validated SICONFI SP645 candidate from R2.")
    parser.add_argument("--dataset", choices=sorted(DATASETS), required=True)
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    result = restore_candidate(dataset=args.dataset, year=args.year, destination=args.destination)
    report = args.destination / "siconfi-cache-restore.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
