#!/usr/bin/env python3
"""Export TCESP investment views to a segregated, preview-only static API."""
from __future__ import annotations

import argparse
import json
import pathlib
import sqlite3


BASE = "data/api/v2/tcesp"
TERRITORIAL_TYPES = {
    "regiao_administrativa", "regiao_governo",
    "regiao_metropolitana", "aglomeracao_urbana",
}


def write_json(path: pathlib.Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def export(database: pathlib.Path, output: pathlib.Path, site_root: pathlib.Path | None = None) -> dict:
    con = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        years = [dict(x) for x in con.execute(
            "SELECT exercicio,lote_id,source_sha256,qa_status FROM tcesp_lote ORDER BY exercicio"
        )]
        if [x["exercicio"] for x in years] != [2023, 2024, 2025]:
            raise ValueError("Expected audited TCESP exercises 2023–2025")
        write_json(output / BASE / "manifest.json", {
            "source": "TCESP", "dataset": "investimentos_grupo44",
            "status": "preview_not_published", "exercises": years,
            "measurement": "centavos",
            "caution": "Program/action codes are municipal classifications and are not harmonized across municipalities.",
        })
        city_records = 0
        for year in (2023, 2024, 2025):
            summary = [dict(x) for x in con.execute("""
                SELECT p.codigo_ibge,p.estagio,SUM(p.valor_centavos) valor_centavos
                FROM tcesp_investimento_programa p JOIN tcesp_lote l ON l.lote_id=p.lote_id
                WHERE l.exercicio=? GROUP BY p.codigo_ibge,p.estagio ORDER BY p.codigo_ibge,p.estagio
            """, (year,))]
            write_json(output / BASE / str(year) / "municipios.json", {"year": year, "source": "TCESP", "rows": summary})
            cities = sorted({r["codigo_ibge"] for r in summary})
            if len(cities) != 644:
                raise ValueError(f"Expected 644 TCESP municipalities in {year}, got {len(cities)}")
            city_data = {}
            for city in cities:
                programas = [dict(x) for x in con.execute("""
                    SELECT p.mes,p.estagio,p.orgao,p.cd_programa,p.ds_programa,p.valor_centavos
                    FROM tcesp_investimento_programa p JOIN tcesp_lote l USING(lote_id)
                    WHERE l.exercicio=? AND p.codigo_ibge=?
                    ORDER BY p.mes,p.estagio,p.orgao,p.cd_programa,p.ds_programa
                """, (year, city))]
                acoes = [dict(x) for x in con.execute("""
                    SELECT a.mes,a.estagio,a.orgao,a.cd_programa,a.ds_programa,a.cd_acao,a.ds_acao,a.valor_centavos
                    FROM tcesp_investimento_acao a JOIN tcesp_lote l USING(lote_id)
                    WHERE l.exercicio=? AND a.codigo_ibge=?
                    ORDER BY a.mes,a.estagio,a.orgao,a.cd_programa,a.cd_acao
                """, (year, city))]
                if sum(x["valor_centavos"] for x in programas) != sum(x["valor_centavos"] for x in acoes):
                    raise ValueError(f"Program/action totals do not reconcile: {year}/{city}")
                city_data[city] = {"codigo_ibge": city, "ano": year, "source": "TCESP", "programas": programas, "acoes": acoes}
                write_json(output / BASE / str(year) / "municipios" / f"{city}.json", city_data[city])
                city_records += 1

            if site_root:
                _export_universes(output, site_root, year, city_data)
        return {"status": "pass", "years": [x["exercicio"] for x in years],
                "municipal_year_detail_files": city_records, "territorial": bool(site_root), "namespace": BASE}
    finally:
        con.close()


def _export_universes(output: pathlib.Path, site_root: pathlib.Path, year: int, city_data: dict) -> None:
    api_root = site_root / "data/api/v2"
    universes = json.loads((api_root / "catalog/universes.json").read_text(encoding="utf-8"))
    tcesp_codes = set(city_data)
    coverage_index = []
    for universe in universes:
        uid = universe["universo_id"]
        if universe.get("tipo") not in TERRITORIAL_TYPES and not uid.startswith(("RA_", "RG_", "RM_", "AU_")):
            continue
        members_path = api_root / "universes" / uid / "members.json"
        members = json.loads(members_path.read_text(encoding="utf-8"))
        in_scope = [m for m in members if m["codigo_ibge"] in tcesp_codes]
        excluded = [m for m in members if m["codigo_ibge"] not in tcesp_codes]
        if not in_scope:
            continue
        prog_groups, action_groups = {}, {}
        for member in in_scope:
            city = member["codigo_ibge"]
            detail = city_data[city]
            for source, groups, fields in ((detail["programas"], prog_groups,
                    ("estagio", "orgao", "cd_programa", "ds_programa")),
                    (detail["acoes"], action_groups,
                    ("estagio", "orgao", "cd_programa", "ds_programa", "cd_acao", "ds_acao"))):
                for row in source:
                    key = (city, *(row.get(field) for field in fields))
                    if key not in groups:
                        groups[key] = {"codigo_ibge": city, "municipio": member["nome"],
                                       **{field: row.get(field) for field in fields}, "valor_centavos": 0}
                    groups[key]["valor_centavos"] += row["valor_centavos"]
        prog_rows, action_rows = list(prog_groups.values()), list(action_groups.values())
        payload = {
            "year": year, "source": "TCESP", "universe": universe,
            "expected_member_count": len(members), "tcesp_member_count": len(in_scope),
            "members_observed": len(in_scope),
            "excluded_members": excluded,
            "coverage_note": "TCESP dataset contains 644 municipalities and excludes the capital; expected universe membership is reported separately.",
            "caution": "Program/action codes remain municipality-specific; regional rows retain municipality name and IBGE code.",
            "programas": prog_rows, "acoes": action_rows,
        }
        write_json(output / BASE / str(year) / "universes" / f"{uid}.json", payload)
        coverage_index.append({"universo_id": uid, "nome": universe["nome"], "tipo": universe.get("tipo"),
                               "expected_member_count": len(members), "tcesp_member_count": len(in_scope)})
    write_json(output / BASE / str(year) / "universes.json", {"year": year, "universes": coverage_index})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", type=pathlib.Path, required=True)
    parser.add_argument("--output", type=pathlib.Path, required=True)
    parser.add_argument("--site-root", type=pathlib.Path, help="Existing site tree with the validated v2 territorial catalog")
    args = parser.parse_args()
    print(json.dumps(export(args.database, args.output, args.site_root), ensure_ascii=False))


if __name__ == "__main__":
    main()
