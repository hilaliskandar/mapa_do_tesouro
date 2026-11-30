#!/usr/bin/env python3
"""Stage the TCESP namespace into a candidate site; this script never deploys."""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile


def merge_tcesp_preview(*, preview: pathlib.Path, site: pathlib.Path, enabled: bool = False,
                        allow_v1_site: bool = False, replace_existing_preview: bool = False) -> dict:
    if not enabled:
        raise ValueError("TCESP overlay disabled; supply --enable-tcesp")
    with tempfile.TemporaryDirectory() as temp:
        script = pathlib.Path(__file__).with_name("qa_tcesp_api_v2_preview.py")
        subprocess.run([
            sys.executable, str(script), "--site", str(preview),
            "--report", str(pathlib.Path(temp) / "qa.json"), "--max-detail-bytes", "2000000",
        ], check=True)

    source = preview / "data/api/v2/tcesp"
    dest = site / "data/api/v2/tcesp"
    canonical = site / "data/api/v2/manifest.json"
    if not canonical.is_file():
        if not allow_v1_site or not (site / "data/manifest.json").is_file():
            raise ValueError("Main API v2 manifest missing, refusing accidental new site")
        canonical = site / "data/manifest.json"
    main_hash = hashlib.sha256(canonical.read_bytes()).hexdigest()

    assets = pathlib.Path(__file__).resolve().parents[1] / "app" / "static"
    filenames = ("tcesp-investimentos.html", "tcesp-investimentos.js")
    existing_assets = [site / filename for filename in filenames]
    any_existing = dest.exists() or any(path.exists() for path in existing_assets)
    if any_existing and not replace_existing_preview:
        raise FileExistsError("TCESP namespace/UI already exists; replacement must be explicit")
    if replace_existing_preview:
        if not dest.is_dir() or not all(path.is_file() for path in existing_assets):
            raise FileExistsError("Refusing partial replacement: prior TCESP namespace and both UI files are required")
        prior_manifest = dest / "manifest.json"
        if not prior_manifest.is_file():
            raise ValueError("Prior TCESP manifest missing; refusing replacement")
        prior_status = json.loads(prior_manifest.read_text(encoding="utf-8")).get("status")
        if prior_status not in {"approved_for_release", "preview_not_published"}:
            raise ValueError(f"Prior TCESP namespace is not an approved preview/release: {prior_status}")

    index = site / "index.html"
    old_index = index.read_text(encoding="utf-8") if index.is_file() else None
    old_index_hash = hashlib.sha256(old_index.encode("utf-8")).hexdigest() if old_index is not None else None
    with tempfile.TemporaryDirectory(prefix="tcesp-overlay-", dir=site.parent) as temporary:
        temp = pathlib.Path(temporary)
        staged = temp / "namespace"
        shutil.copytree(source, staged)
        old_namespace = temp / "old-namespace"
        old_files = temp / "old-files"
        if dest.is_dir():
            shutil.copytree(dest, old_namespace)
        if any(path.exists() for path in existing_assets):
            old_files.mkdir()
            for path in existing_assets:
                if path.exists():
                    shutil.copy2(path, old_files / path.name)
        try:
            if dest.exists():
                shutil.rmtree(dest)
            shutil.move(str(staged), str(dest))
            for filename in filenames:
                shutil.copy2(assets / filename, site / filename)
            if old_index is not None:
                document = old_index
                link_label = "Investimentos por programa e ação — TCESP (prévia)"
                link_pattern = r'(<a href="\./tcesp-investimentos\.html">).*?(</a>)'
                if re.search(link_pattern, document):
                    document = re.sub(link_pattern, rf"\g<1>{link_label}\g<2>", document, count=1)
                else:
                    anchor = '    <nav class="tabs" aria-label="Seções">'
                    if anchor in document:
                        link = '<p class="tcesp-preview-link"><a href="./tcesp-investimentos.html">' + link_label + "</a></p>\n"
                        document = document.replace(anchor, link + anchor, 1)
                index.write_text(document, encoding="utf-8")
            if hashlib.sha256(canonical.read_bytes()).hexdigest() != main_hash:
                raise ValueError("Canonical API manifest changed during TCESP staging")
        except Exception:
            if dest.exists():
                shutil.rmtree(dest)
            if old_namespace.exists():
                shutil.copytree(old_namespace, dest)
            for path in existing_assets:
                backup = old_files / path.name
                if path.exists():
                    path.unlink()
                if backup.exists():
                    shutil.copy2(backup, path)
            if old_index is not None:
                index.write_text(old_index, encoding="utf-8")
            raise

    result = {
        "status": "staged_not_published",
        "namespace": "data/api/v2/tcesp",
        "files": len(list(dest.rglob("*.json"))),
        "main_manifest_sha256": main_hash,
        "replaced_existing_preview": bool(replace_existing_preview),
        "index_changed": bool(old_index_hash and hashlib.sha256(index.read_bytes()).hexdigest() != old_index_hash),
    }
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", type=pathlib.Path, required=True)
    parser.add_argument("--site", type=pathlib.Path, required=True)
    parser.add_argument("--enable-tcesp", action="store_true")
    parser.add_argument("--allow-v1-site", action="store_true")
    parser.add_argument("--replace-existing-preview", action="store_true")
    args = parser.parse_args()
    result = merge_tcesp_preview(
        preview=args.preview, site=args.site, enabled=args.enable_tcesp,
        allow_v1_site=args.allow_v1_site,
        replace_existing_preview=args.replace_existing_preview,
    )
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
