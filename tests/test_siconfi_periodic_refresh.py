from __future__ import annotations

import pytest

import pipeline.acquire.siconfi_periodic_refresh as module


def test_load_selected_codes_validates_nonempty_unique_ibge7(tmp_path):
    codes = tmp_path / "codes.txt"
    codes.write_text("3500204\n3500105\n", encoding="utf-8")
    assert module.load_selected_codes(codes) == ["3500204", "3500105"]

    codes.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="no selected"):
        module.load_selected_codes(codes)

    codes.write_text("3500105\n3500105\n", encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        module.load_selected_codes(codes)

    codes.write_text("invalid\n", encoding="utf-8")
    with pytest.raises(ValueError, match="invalid IBGE7"):
        module.load_selected_codes(codes)


@pytest.mark.parametrize(
    ("dataset", "periodicity", "period", "collector_name"),
    [("rreo", "B", 6, "acquire_rreo"), ("rgf", "Q", 3, "acquire_rgf")],
)
def test_acquire_selected_period_uses_targeted_existing_collector(
    tmp_path, monkeypatch, dataset, periodicity, period, collector_name
):
    codes = tmp_path / "codes.txt"
    codes.write_text("3500105\n3500204\n", encoding="utf-8")
    geojson = tmp_path / "sp.geojson"
    geojson.write_text("{}", encoding="utf-8")
    calls = []

    def fake_collector(*args, **kwargs):
        calls.append((args, kwargs))
        return {
            "municipalities_requested": 2,
            "failed": [],
            "normalization": {"rows": 2, "issues": 0},
        }

    monkeypatch.setattr(module, collector_name, fake_collector)
    result = module.acquire_selected_period(
        dataset=dataset,
        year=2026,
        periodicity=periodicity,
        period=period,
        geojson=geojson,
        codes_file=codes,
        output=tmp_path / "raw",
        normalized_csv=tmp_path / "normalized.csv",
    )

    assert result["municipalities_requested"] == 2
    assert len(calls) == 1
    assert calls[0][1]["only_codes"] == {"3500105", "3500204"}
    assert calls[0][1]["expected_municipalities"] == 645
    assert calls[0][0][2].name == f"{periodicity}{period}"


def test_acquire_selected_period_rejects_unavailable_product_period(tmp_path):
    codes = tmp_path / "codes.txt"
    codes.write_text("3500105\n", encoding="utf-8")

    with pytest.raises(ValueError, match="currently supports only B6"):
        module.acquire_selected_period(
            dataset="rreo",
            year=2026,
            periodicity="B",
            period=5,
            geojson=tmp_path / "sp.geojson",
            codes_file=codes,
            output=tmp_path / "raw",
            normalized_csv=tmp_path / "normalized.csv",
        )
