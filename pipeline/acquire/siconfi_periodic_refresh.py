"""Acquire only the municipalities selected by a SICONFI period plan.

This adapter is deliberately limited to the platform's current periodic
products: RREO Annex 03, bimonthly period 6, and RGF Annexes 01/05,
quarterly period 3. It writes a run-scoped candidate and never publishes.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from pipeline.acquire.siconfi_rgf_state import acquire_state_year as acquire_rgf
from pipeline.acquire.siconfi_rreo_state import acquire_state_year as acquire_rreo


TARGETS = {
    "rreo": ("B", 6),
    "rgf": ("Q", 3),
}
CODE_RE = re.compile(r"^[0-9]{7}$")


def load_selected_codes(path: Path) -> list[str]:
    values = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()]
    codes = [value for value in values if value]
    if not codes:
        raise ValueError("refresh plan has no selected municipality codes")
    if any(not CODE_RE.fullmatch(code) for code in codes):
        raise ValueError("refresh plan contains an invalid IBGE7 code")
    if len(set(codes)) != len(codes):
        raise ValueError("refresh plan contains duplicate municipality codes")
    return codes


def acquire_selected_period(
    *,
    dataset: str,
    year: int,
    periodicity: str,
    period: int,
    geojson: Path,
    codes_file: Path,
    output: Path,
    normalized_csv: Path,
    min_interval: float = 1.05,
) -> dict:
    if dataset not in TARGETS:
        raise ValueError(f"unsupported SICONFI dataset: {dataset}")
    expected_periodicity, expected_period = TARGETS[dataset]
    if (periodicity, period) != (expected_periodicity, expected_period):
        raise ValueError(
            f"{dataset} refresh currently supports only "
            f"{expected_periodicity}{expected_period}"
        )
    if not 2000 <= year <= 2100:
        raise ValueError(f"invalid fiscal year: {year}")

    codes = load_selected_codes(codes_file)
    if len(codes) > 645:
        raise ValueError("refresh plan exceeds the SP645 municipality universe")
    period_root = output / dataset / f"{periodicity}{period}"

    if dataset == "rreo":
        result = acquire_rreo(
            geojson,
            year,
            period_root,
            normalized_csv,
            min_interval=min_interval,
            only_codes=set(codes),
            expected_municipalities=645,
        )
    else:
        result = acquire_rgf(
            geojson,
            year,
            period_root,
            normalized_csv,
            min_interval=min_interval,
            only_codes=set(codes),
            expected_municipalities=645,
        )

    if result["municipalities_requested"] != len(codes):
        raise RuntimeError("collector did not process every selected municipality")
    if result["failed"]:
        raise RuntimeError(f"SICONFI acquisition failed: {result['failed'][:20]}")
    if result["normalization"]["rows"] != len(codes):
        raise RuntimeError("normalized output does not cover every selected municipality")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=sorted(TARGETS), required=True)
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--periodicity", required=True)
    parser.add_argument("--period", type=int, required=True)
    parser.add_argument("--geojson", type=Path, required=True)
    parser.add_argument("--codes-file", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--normalized-csv", type=Path, required=True)
    parser.add_argument("--min-interval", type=float, default=1.05)
    args = parser.parse_args()

    result = acquire_selected_period(
        dataset=args.dataset,
        year=args.year,
        periodicity=args.periodicity.upper(),
        period=args.period,
        geojson=args.geojson,
        codes_file=args.codes_file,
        output=args.output,
        normalized_csv=args.normalized_csv,
        min_interval=args.min_interval,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
