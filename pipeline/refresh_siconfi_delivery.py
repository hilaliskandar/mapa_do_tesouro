"""Plan a period-specific SICONFI refresh from two official delivery snapshots.

This module is intentionally a pure selector: it performs no network requests,
does not dispatch acquisition workflows, and never promotes data to production.
The caller must explicitly select the dataset, fiscal year, periodicity, and
period whose delivery metadata is being compared.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any, Mapping


TARGETS = {
    "rreo": {
        "deliverable": "Relatório Resumido de Execução Orçamentária",
        "periodicities": {"B"},
        "period_max": {"B": 6},
        "products": ["RREO-Anexo 03"],
        "institution_prefix": None,
    },
    "rgf": {
        "deliverable": "Relatório de Gestão Fiscal",
        "periodicities": {"Q", "S"},
        "period_max": {"Q": 3, "S": 2},
        "products": ["RGF-Anexo 01", "RGF-Anexo 05"],
        "institution_prefix": "prefeitura municipal",
    },
}

DELIVERY_STATUS_CODES = {"HO", "RE"}
PERIODICITY_ALIASES = {
    "B": "B",
    "BIMESTRAL": "B",
    "BIMESTRE": "B",
    "Q": "Q",
    "QUADRIMESTRAL": "Q",
    "QUADRIMESTRE": "Q",
    "S": "S",
    "SEMESTRAL": "S",
    "SEMESTRE": "S",
}
INVENTORY_STATES = {"responded", "empty_not_zero", "unavailable"}
CODE_RE = re.compile(r"^[0-9]{7}$")


def _fold(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    return "".join(char for char in text if not unicodedata.combining(char)).strip().casefold()


def _periodicity(value: Any) -> str | None:
    normalized = _fold(value).upper()
    return PERIODICITY_ALIASES.get(normalized)


def _integer(value: Any, field: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{field} must be an integer")
    if isinstance(value, int):
        return value
    match = re.match(r"^\s*([0-9]+)", str(value or ""))
    if not match:
        raise ValueError(f"{field} must contain an integer: {value!r}")
    return int(match.group(1))


def _load_inventory(path: Path) -> dict[str, dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("complete") is not True:
        raise ValueError("inventory must explicitly confirm complete pagination and coverage")
    if payload.get("pagination_complete") is not True:
        raise ValueError("inventory must explicitly confirm complete API pagination")
    municipalities = payload.get("municipalities")
    if not isinstance(municipalities, list):
        raise ValueError("inventory must contain a municipalities list")
    result: dict[str, dict[str, Any]] = {}
    for municipality in municipalities:
        code = str(municipality.get("codigo_ibge", "")).strip()
        if not CODE_RE.fullmatch(code):
            raise ValueError(f"invalid or missing municipality code: {code!r}")
        if code in result:
            raise ValueError(f"duplicate municipality code: {code}")
        state = municipality.get("status")
        if state not in INVENTORY_STATES:
            raise ValueError(f"invalid inventory state for {code}: {state!r}")
        deliveries = municipality.get("deliveries", [])
        if not isinstance(deliveries, list):
            raise ValueError(f"deliveries for {code} must be a list")
        if state == "unavailable" and deliveries:
            raise ValueError(f"unavailable municipality {code} cannot carry deliveries")
        result[code] = {"status": state, "deliveries": deliveries}
    return result


def _load_sp645_codes(path: Path) -> set[str]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        codes = {
            str(row["codigo_ibge"]).strip()
            for row in csv.DictReader(handle, delimiter=";")
        }
    if len(codes) != 645 or any(not CODE_RE.fullmatch(code) for code in codes):
        raise ValueError("SP645 roster must contain exactly 645 valid municipality codes")
    return codes


def _target_rows(
    code: str,
    municipality: Mapping[str, Any],
    *,
    dataset: str,
    year: int,
    periodicity: str,
    period: int,
) -> tuple[dict[tuple[str, ...], tuple[str, ...]], list[str]]:
    target = TARGETS[dataset]
    rows: dict[tuple[str, ...], tuple[str, ...]] = {}
    issues: list[str] = []
    for row in municipality["deliveries"]:
        if not isinstance(row, Mapping):
            issues.append("delivery_not_object")
            continue
        if _fold(row.get("entregavel")) != _fold(target["deliverable"]):
            continue
        try:
            row_year = _integer(row.get("exercicio"), "exercicio")
            row_period = _integer(row.get("periodo"), "periodo")
        except ValueError:
            issues.append("unparseable_target_period")
            continue
        if row_year != year or row_period != period:
            continue
        row_periodicity = _periodicity(row.get("periodicidade"))
        if row_periodicity is None:
            issues.append("unrecognized_target_periodicity")
            continue
        if row_periodicity != periodicity:
            continue
        row_code = str(row.get("cod_ibge", "")).strip()
        if row_code != code:
            issues.append("delivery_municipality_mismatch")
            continue

        institution = str(row.get("instituicao") or "").strip()
        prefix = target["institution_prefix"]
        if prefix:
            folded_institution = _fold(institution)
            if not folded_institution:
                issues.append("missing_institution")
                continue
            if not folded_institution.startswith(prefix):
                # RGF records from other powers or bodies are outside the
                # Executive-only product currently supported by this collector.
                continue

        status = str(row.get("status_relatorio") or "").strip().upper()
        if status not in DELIVERY_STATUS_CODES:
            issues.append("unrecognized_delivery_status")
            continue
        if not institution:
            issues.append("missing_institution")
            continue
        data_status = str(row.get("data_status") or "").strip()
        if not data_status:
            issues.append("missing_data_status")
            continue

        identity = (
            code,
            str(row_year),
            dataset,
            periodicity,
            str(period),
            institution,
            str(row.get("tipo_relatorio") or "").strip(),
        )
        signature = (
            status,
            data_status,
            str(row.get("forma_envio") or "").strip(),
        )
        rows[identity] = signature
    return rows, sorted(set(issues))


def plan_delivery_refresh(
    current: Mapping[str, Mapping[str, Any]],
    baseline: Mapping[str, Mapping[str, Any]],
    *,
    dataset: str,
    year: int,
    periodicity: str,
    period: int,
    expected_codes: set[str] | None = None,
) -> dict[str, Any]:
    """Compare inventories and select only codes with target-period metadata changes."""
    if dataset not in TARGETS:
        raise ValueError(f"unsupported dataset: {dataset}")
    periodicity = _periodicity(periodicity) or ""
    target = TARGETS[dataset]
    if periodicity not in target["periodicities"]:
        raise ValueError(f"unsupported {dataset} periodicity: {periodicity!r}")
    if not 1 <= period <= target["period_max"][periodicity]:
        raise ValueError(f"invalid {periodicity} period: {period}")
    if year < 2000 or year > 2100:
        raise ValueError(f"invalid fiscal year: {year}")

    current_codes = set(current)
    baseline_codes = set(baseline)
    if expected_codes is not None:
        if current_codes != expected_codes:
            raise ValueError("current inventory does not match the required municipality universe")
        if baseline_codes != expected_codes:
            raise ValueError("baseline inventory does not match the required municipality universe")
    elif current_codes != baseline_codes:
        raise ValueError("current and baseline municipality universes differ")

    refresh: set[str] = set()
    unchanged: set[str] = set()
    indeterminate: set[str] = set()
    disappeared: set[str] = set()
    baseline_missing: set[str] = set()
    unrecognized: set[str] = set()
    reasons: Counter[str] = Counter()

    for code in sorted(current_codes):
        now = current[code]
        before = baseline[code]
        if now["status"] == "unavailable":
            indeterminate.add(code)
            reasons["current_inventory_unavailable"] += 1
            continue
        if before["status"] == "unavailable":
            baseline_missing.add(code)
            reasons["baseline_inventory_unavailable"] += 1
            continue

        now_rows, now_issues = _target_rows(
            code, now, dataset=dataset, year=year, periodicity=periodicity, period=period
        )
        old_rows, old_issues = _target_rows(
            code, before, dataset=dataset, year=year, periodicity=periodicity, period=period
        )
        issues = now_issues + old_issues
        if issues:
            indeterminate.add(code)
            if "unrecognized_delivery_status" in issues:
                unrecognized.add(code)
            reasons.update(issues)
            continue

        if not old_rows and now_rows:
            refresh.add(code)
            reasons["new_target_period_delivery"] += 1
        elif old_rows and not now_rows:
            disappeared.add(code)
            reasons["target_period_delivery_disappeared"] += 1
        elif old_rows != now_rows:
            refresh.add(code)
            reasons["target_period_metadata_changed"] += 1
        else:
            unchanged.add(code)
            reasons["target_period_unchanged"] += 1

    return {
        "mode": "period_specific_metadata_delta_plan",
        "dataset": dataset,
        "year": year,
        "periodicity": periodicity,
        "period": period,
        "deliverable": target["deliverable"],
        "products": target["products"],
        "refresh_codes": sorted(refresh),
        "unchanged_codes": sorted(unchanged),
        "indeterminate_codes": sorted(indeterminate),
        "disappeared_codes": sorted(disappeared),
        "baseline_missing_codes": sorted(baseline_missing),
        "unrecognized_status_codes": sorted(unrecognized),
        "reasons": dict(sorted(reasons.items())),
        "dispatch_count": 0,
        "publication_count": 0,
        "automatically_selected_period": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--current", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--dataset", choices=sorted(TARGETS), required=True)
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--periodicity", required=True, help="Explicit: B for RREO; Q or S for RGF")
    parser.add_argument("--period", type=int, required=True, help="Explicit SICONFI period number")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--require-sp645", action="store_true")
    args = parser.parse_args()

    current = _load_inventory(args.current)
    baseline = _load_inventory(args.baseline)
    expected = None
    if args.require_sp645:
        roster = (
            Path(__file__).resolve().parents[1]
            / "governance/DIM_SP645_IBGE_RA_RG_RM_AU_CONSOLIDADA_2026_11_14.csv"
        )
        expected = _load_sp645_codes(roster)
    result = plan_delivery_refresh(
        current,
        baseline,
        dataset=args.dataset,
        year=args.year,
        periodicity=args.periodicity,
        period=args.period,
        expected_codes=expected,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("SICONFI_DELIVERY_REFRESH_PLAN", json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
