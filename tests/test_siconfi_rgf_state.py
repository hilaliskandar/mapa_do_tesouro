import json

import pipeline.acquire.siconfi_rgf_state as module
from pipeline.sources.siconfi import FetchResult


class FakeClient:
    def __init__(self, min_interval):
        self.min_interval = min_interval

    def fetch_rgf(self, **kwargs):
        annex = kwargs["annex"]
        if annex == "RGF-Anexo 01":
            items = [
                {
                    "cod_conta": "DespesaComPessoalTotal",
                    "conta": "DESPESA TOTAL COM PESSOAL - DTP (VI) = (IIIa + IIIb)",
                    "coluna": "Valor",
                    "valor": 10,
                },
                {
                    "cod_conta": "ReceitaCorrenteLiquidaAjustada",
                    "conta": "= RECEITA CORRENTE LÍQUIDA AJUSTADA PARA CÁLCULO DOS LIMITES DA DESPESA COM PESSOAL (V)",
                    "coluna": "Valor",
                    "valor": 20,
                },
                {
                    "cod_conta": "DespesaComPessoalTotal",
                    "conta": "DESPESA TOTAL COM PESSOAL - DTP (VI) = (IIIa + IIIb)",
                    "coluna": "% sobre a RCL Ajustada",
                    "valor": 50,
                },
            ]
        else:
            items = [
                {
                    "cod_conta": "DisponibilidadeDeCaixaBruta",
                    "conta": "TOTAL DOS RECURSOS NÃO VINCULADOS (I)",
                    "coluna": "DISPONIBILIDADE DE CAIXA BRUTA (a)",
                    "valor": 30,
                }
            ]
        return FetchResult(items=items, pages=1, request_count=1)


def test_rgf_state_acquisition(tmp_path, monkeypatch):
    geo = tmp_path / "sp.json"
    geo.write_text(
        json.dumps(
            {
                "features": [
                    {"properties": {"id": "3500105", "name": "A"}},
                    {"properties": {"id": "3500204", "name": "B"}},
                ]
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(module, "SiconfiClient", FakeClient)

    result = module.acquire_state_year(
        geo,
        2025,
        tmp_path / "raw",
        tmp_path / "normalized.csv",
        min_interval=0,
        expected_municipalities=2,
    )

    assert result["municipalities_requested"] == 2
    assert result["expected_raw_files"] == 4
    assert result["completed_now"] == 4
    assert result["failed"] == []
    assert result["normalization"]["rows"] == 2
    assert result["normalization"]["issues"] == 0
    assert result["normalization"]["coverage"]["rgf_despesa_total_pessoal"] == 2



def test_rgf_state_supports_indexed_shard(tmp_path, monkeypatch):
    geo = tmp_path / "sp.json"
    geo.write_text(
        json.dumps(
            {
                "features": [
                    {"properties": {"id": "3500105", "name": "A"}},
                    {"properties": {"id": "3500204", "name": "B"}},
                    {"properties": {"id": "3500303", "name": "C"}},
                ]
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(module, "SiconfiClient", FakeClient)

    result = module.acquire_state_year(
        geo,
        2025,
        tmp_path / "raw",
        tmp_path / "normalized.csv",
        min_interval=0,
        start_index=1,
        limit_codes=1,
        expected_municipalities=3,
    )

    assert result["start_index"] == 1
    assert result["municipalities_requested"] == 1
    assert result["expected_raw_files"] == 2


def test_rgf_state_can_target_explicit_codes(tmp_path, monkeypatch):
    geo = tmp_path / "sp.json"
    geo.write_text(
        json.dumps(
            {
                "features": [
                    {"properties": {"id": "3500105", "name": "A"}},
                    {"properties": {"id": "3500204", "name": "B"}},
                    {"properties": {"id": "3500303", "name": "C"}},
                ]
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(module, "SiconfiClient", FakeClient)

    result = module.acquire_state_year(
        geo,
        2025,
        tmp_path / "raw",
        tmp_path / "normalized.csv",
        min_interval=0,
        only_codes={"3500204"},
        expected_municipalities=3,
    )

    assert result["municipalities_requested"] == 1
    assert result["expected_raw_files"] == 2
    assert result["normalization"]["rows"] == 1
    assert result["normalization"]["issues"] == 0


def test_rgf_targeted_codes_reject_unknown_codes(tmp_path, monkeypatch):
    geo = tmp_path / "sp.json"
    geo.write_text(
        json.dumps({"features": [{"properties": {"id": "3500105", "name": "A"}}]}),
        encoding="utf-8",
    )
    monkeypatch.setattr(module, "SiconfiClient", FakeClient)

    try:
        module.acquire_state_year(
            geo,
            2025,
            tmp_path / "raw",
            tmp_path / "normalized.csv",
            min_interval=0,
            only_codes={"3599999"},
            expected_municipalities=1,
        )
    except ValueError as exc:
        assert "Unknown municipality codes" in str(exc)
    else:
        raise AssertionError("unknown municipality code should be rejected")


def test_rgf_reuses_valid_raw_cache_without_api_calls(tmp_path, monkeypatch):
    geo = tmp_path / "sp.json"
    geo.write_text(
        json.dumps(
            {
                "features": [
                    {"properties": {"id": "3500105", "name": "A"}},
                    {"properties": {"id": "3500204", "name": "B"}},
                ]
            }
        ),
        encoding="utf-8",
    )
    output = tmp_path / "raw"
    for code in ("3500105", "3500204"):
        for annex in (module.ANNEX_01, module.ANNEX_05):
            module.write_raw(
                output / module.slug(annex) / "2025" / f"{code}.json.gz",
                endpoint="rgf",
                year=2025,
                entity_id=code,
                params={
                    "in_periodicidade": "Q",
                    "nr_periodo": 3,
                    "co_tipo_demonstrativo": "RGF",
                    "no_anexo": annex,
                    "co_esfera": "M",
                    "co_poder": "E",
                },
                result=FetchResult(items=[], pages=1, request_count=1),
            )

    class NoNetworkClient:
        def __init__(self, min_interval):
            pass

        def fetch_rgf(self, **kwargs):
            raise AssertionError("valid cache should avoid the SICONFI API call")

    monkeypatch.setattr(module, "SiconfiClient", NoNetworkClient)
    result = module.acquire_state_year(
        geo,
        2025,
        output,
        tmp_path / "normalized.csv",
        min_interval=0,
        expected_municipalities=2,
    )

    assert result["completed_now"] == 0
    assert result["reused"] == 4
    assert result["request_count"] == 0
    assert result["normalization"]["rows"] == 2
