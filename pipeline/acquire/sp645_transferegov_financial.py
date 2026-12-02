"""Aggregate public Transferegov financial events by municipality/year/stage.

The routine may read source rows to form the approved aggregate, but it writes
no proposal, agreement, event, or payment-level records to staging or R2.
"""
from __future__ import annotations

import argparse
import collections
import csv
import datetime
import decimal
import json
from pathlib import Path
from typing import Iterable, Mapping

from pipeline.acquire.inv_sp645_transferegov_new_source_layout import acquire
from pipeline.acquire.inv_sp645_proponent_obrasgov_regional_coverage import read


STAGES = (
    ("desembolso", "siconv_desembolso", "ID_DESEMBOLSO", ("DATA_DESEMBOLSO",), ("VL_DESEMBOLSADO",)),
    ("pagamento", "siconv_pagamento", "NR_MOV_FIN", ("DATA_PAG",), ("VL_PAGO",)),
)


def cents(value: str) -> int:
    value = value.strip()
    if "," in value:
        value = value.replace(".", "").replace(",", ".")
    amount = decimal.Decimal(value)
    if not amount.is_finite() or amount * 100 != (amount * 100).to_integral_value():
        raise ValueError("invalid currency value")
    return int(amount * 100)


def parse_date(value: str) -> datetime.date:
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d/%m/%Y %H:%M:%S"):
        try:
            return datetime.datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            pass
    raise ValueError("unrecognized date format")


def field(row: Mapping[str, str], names: tuple[str, ...]) -> str:
    found = [name for name in names if name in row]
    if len(found) != 1:
        raise ValueError(f"schema field ambiguous/missing: {names}")
    return row[found[0]]


def proposal_municipalities(rows: Iterable[Mapping[str, str]], geo: set[str]) -> tuple[dict[str, str], int]:
    proposals: dict[str, str] = {}
    national_rows = 0
    for row in rows:
        national_rows += 1
        code = row["COD_MUNIC_IBGE"].strip()
        proposal_id = row["ID_PROPOSTA"].strip()
        if code not in geo or not proposal_id:
            continue
        if row["UF_PROPONENTE"].strip() != "SP":
            raise ValueError("SP municipality mapped to non-SP proponent")
        if proposal_id in proposals and proposals[proposal_id] != code:
            raise ValueError("proposal maps to multiple municipalities")
        proposals[proposal_id] = code
    return proposals, national_rows


def agreement_municipalities(
    rows: Iterable[Mapping[str, str]], proposals: Mapping[str, str]
) -> tuple[dict[str, str], int]:
    agreements: dict[str, str] = {}
    national_rows = 0
    for row in rows:
        national_rows += 1
        municipality = proposals.get(row["ID_PROPOSTA"].strip())
        agreement_id = row["NR_CONVENIO"].strip()
        if municipality is None or not agreement_id:
            continue
        if agreement_id in agreements and agreements[agreement_id] != municipality:
            raise ValueError("agreement maps to multiple municipalities")
        agreements[agreement_id] = municipality
    return agreements, national_rows


def aggregate_stage_rows(
    rows: Iterable[Mapping[str, str]], agreements: Mapping[str, str], stage: str,
    id_column: str, date_columns: tuple[str, ...], value_columns: tuple[str, ...],
) -> tuple[collections.Counter, dict[str, int]]:
    """Return grouped totals and transient row counts; retain no source identifiers."""
    grouped: collections.Counter = collections.Counter()
    counts = collections.Counter()
    for row in rows:
        counts["national_rows"] += 1
        municipality = agreements.get(row["NR_CONVENIO"].strip())
        if municipality is None:
            counts["unmatched_rows"] += 1
            continue
        if not row.get(id_column, "").strip():
            raise ValueError("source event is missing its required identifier")
        year = parse_date(field(row, date_columns)).year
        amount = cents(field(row, value_columns))
        grouped[(municipality, year, stage, "events")] += 1
        grouped[(municipality, year, stage, "cents")] += amount
        counts["matched_rows"] += 1
    return grouped, dict(counts)


def write_aggregates(path: Path, grouped: Mapping[tuple, int]) -> int:
    keys = sorted({key[:3] for key in grouped})
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter=";")
        writer.writerow(["codigo_ibge", "ano", "etapa", "eventos", "centavos"])
        for municipality, year, stage in keys:
            writer.writerow([
                municipality, year, stage,
                grouped[(municipality, year, stage, "events")],
                grouped[(municipality, year, stage, "cents")],
            ])
    return len(keys)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = args.out
    root.mkdir(parents=True, exist_ok=True)

    with open(
        "governance/DIM_SP645_IBGE_RA_RG_RM_AU_CONSOLIDADA_2026_11_14.csv",
        encoding="utf-8-sig",
    ) as stream:
        geo = {row["codigo_ibge"] for row in csv.DictReader(stream, delimiter=";")}
    if len(geo) != 645:
        raise ValueError(f"expected 645 municipalities; received {len(geo)}")

    sources: dict[str, dict] = {}
    def source(name: str, required: set[str]):
        path, sources[name] = acquire(root, name, 650)
        try:
            yield from read(path, required)
        finally:
            path.unlink(missing_ok=True)

    proposals, proposal_rows = proposal_municipalities(
        source("siconv_proposta", {"ID_PROPOSTA", "COD_MUNIC_IBGE", "UF_PROPONENTE"}), geo
    )
    agreements, agreement_rows = agreement_municipalities(
        source("siconv_convenio", {"ID_PROPOSTA", "NR_CONVENIO"}), proposals
    )

    grouped: collections.Counter = collections.Counter()
    stage_counts: dict[str, dict[str, int]] = {}
    for stage, dataset, id_column, date_columns, value_columns in STAGES:
        totals, counts = aggregate_stage_rows(
            source(dataset, {"NR_CONVENIO", id_column}), agreements, stage,
            id_column, date_columns, value_columns,
        )
        grouped.update(totals)
        stage_counts[stage] = counts
        print("FEDERAL_STAGE_AGGREGATE", stage, counts.get("matched_rows", 0), flush=True)

    aggregate_path = root / "municipio_ano.csv"
    aggregate_rows = write_aggregates(aggregate_path, grouped)
    qa = {
        "source_metadata": sources,
        "national_source_rows": {
            "siconv_proposta": proposal_rows,
            "siconv_convenio": agreement_rows,
            **{f"{stage}_source_rows": counts.get("national_rows", 0)
               for stage, counts in stage_counts.items()},
        },
        "matched_aggregate_rows_by_stage": stage_counts,
        "aggregate_rows": aggregate_rows,
        "aggregate_grain": ["codigo_ibge", "ano", "etapa"],
        "output_file": aggregate_path.name,
        "individual_records_written": False,
        "publication_authorized": False,
        "stages_additive": False,
        "spatial_meaning": "municipality_proponent_not_physical_project_location",
    }
    (root / "qa.json").write_text(json.dumps(qa, ensure_ascii=False, indent=2) + "\n")
    print("SP645_TRANSFEREGOV_AGGREGATE_QA", json.dumps(qa, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
