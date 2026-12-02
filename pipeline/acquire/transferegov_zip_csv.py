"""Bounded acquisition and schema-checked streaming reader for official ZIP/CSV."""
from __future__ import annotations

import csv
import hashlib
import io
import os
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Iterator


URL = "https://api-publica.transferegov.gestao.gov.br/downloads/dadosgov/"
RETRIABLE = {429, 500, 502, 503, 504}
ALLOWED_DATASETS = {
    "siconv_proposta", "siconv_convenio", "siconv_desembolso", "siconv_pagamento"
}


def acquire(folder: Path, name: str, timeout: int) -> tuple[Path, dict]:
    """Download one official national dataset to a temporary workflow directory."""
    if name not in ALLOWED_DATASETS:
        raise ValueError("dataset name outside the allow-list")
    dest = folder / f"{name}.zip"
    for attempt in range(4):
        tmp = folder / f"{name}.zip.partial"
        try:
            digest = hashlib.sha256()
            request = urllib.request.Request(
                URL + name + ".zip",
                headers={"User-Agent": "financas-municipais-sp-aggregate/1"},
            )
            with urllib.request.urlopen(request, timeout=timeout) as response, tmp.open("wb") as target:
                for block in iter(lambda: response.read(1024 * 1024), b""):
                    digest.update(block)
                    target.write(block)
            os.replace(tmp, dest)
            return dest, {
                "sha256_zip": digest.hexdigest(),
                "zip_bytes": dest.stat().st_size,
                "source_url": URL + name + ".zip",
            }
        except urllib.error.HTTPError as error:
            if error.code not in RETRIABLE:
                raise
        except (TimeoutError, urllib.error.URLError):
            pass
        finally:
            tmp.unlink(missing_ok=True)
        if attempt < 3:
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"{name}: source fetch failed after bounded retries")


def read(path: Path, required: set[str]) -> Iterator[dict[str, str]]:
    """Stream rows after validating the sole CSV member, header and ZIP CRC."""
    with zipfile.ZipFile(path) as archive:
        members = [item for item in archive.infolist()
                   if not item.is_dir() and item.filename.lower().endswith(".csv")]
        if len(members) != 1:
            raise ValueError("expected exactly one CSV member")
        with archive.open(members[0]) as binary:
            head = binary.readline(2_000_000)
            encoding = None
            for candidate in ("utf-8-sig", "latin-1"):
                try:
                    header = head.decode(candidate, errors="strict")
                    encoding = candidate
                    break
                except UnicodeDecodeError:
                    continue
            if encoding is None:
                raise ValueError("CSV header charset invalid")
            delimiter = ";" if header.count(";") >= header.count(",") else ","
            columns = next(csv.reader([header], delimiter=delimiter))
            if len(columns) != len(set(columns)) or not required.issubset(columns):
                raise ValueError("source CSV header changed")
            stream = io.TextIOWrapper(binary, encoding=encoding, errors="strict", newline="")
            reader = csv.DictReader(stream, fieldnames=columns, delimiter=delimiter)
            for row in reader:
                if None in row:
                    raise ValueError("CSV column width drift")
                yield row
            stream.detach()
        if archive.testzip() is not None:
            raise RuntimeError("ZIP CRC failure")
