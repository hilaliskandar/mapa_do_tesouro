import pytest

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_sp645_candidate_preview_is_manual_and_isolated():
    workflow = (ROOT / ".github" / "workflows" / "pages-sp645-candidate.yml").read_text(
        encoding="utf-8"
    )
    assert "workflow_dispatch:" in workflow
    assert "pull_request:" not in workflow
    assert "release:" not in workflow
    assert "push:" not in workflow
    assert 'default: "sp645-candidate"' in workflow
    assert 'Validate isolated Pages alias' in workflow
    assert '[[ ! "$DEPLOY_ALIAS" =~ ^sp645-' in workflow
    assert "--branch=\"$DEPLOY_ALIAS\"" in workflow
    assert "pages-production.yml" not in workflow


def test_candidate_browser_qa_uses_selected_alias():
    workflow = (ROOT / ".github" / "workflows" / "pages-sp645-candidate.yml").read_text(
        encoding="utf-8"
    )
    assert "RMRP_PREVIEW_URL: https://${{ inputs.alias }}.${{ vars.CLOUDFLARE_PAGES_PROJECT }}.pages.dev" in workflow

    standalone = (ROOT / ".github" / "workflows" / "rmrp-cadastro-browser-qa.yml").read_text(
        encoding="utf-8"
    )
    assert 'alias:' in standalone
    assert "RMRP_PREVIEW_URL: https://${{ inputs.alias }}.finbra-tic-tim-referencia.pages.dev" in standalone


def test_sp645_pages_qa_keeps_statewide_contract():
    qa = (ROOT / "deployment" / "qa_sp645_pages.py").read_text(encoding="utf-8")
    assert "EXPECTED_MUNICIPALITIES = 645" in qa
    assert "EXPECTED_YEARS = [2021, 2022, 2023, 2024, 2025]" in qa
    assert "EXPECTED_CAPAG_OBSERVED = 645" in qa
    assert "exportCurrentSliceCsv" in qa


def test_tcesp_preview_reuses_current_release_and_persisted_r2_sources():
    workflow = (ROOT / ".github" / "workflows" / "sp645-tcesp-integrated-preview.yml").read_text(
        encoding="utf-8"
    )
    assert "45591975254" in workflow
    assert "sp645-v060-integrated-candidate" in workflow
    assert "40317752109" not in workflow
    assert "deployment/download_r2_source.py" in workflow
    assert "data/catalogs/tcesp_investimentos_r2_2023_2025.json" in workflow
    assert "--replace-existing-preview" in workflow
    assert "PREVIEW_ALIAS: sp645-tcesp-qa-20261130" in workflow

    browser_qa = (ROOT / ".github" / "workflows" / "validate-existing-tcesp-preview.yml").read_text(
        encoding="utf-8"
    )
    assert "${{ inputs.alias || 'sp645-tcesp-qa-20261130' }}" in browser_qa
    for kind in ("regiao_administrativa", "regiao_governo", "regiao_metropolitana", "aglomeracao_urbana"):
        assert kind in browser_qa


def test_integrated_preview_push_is_limited_to_review_branch_and_tcesp_inputs():
    workflow = (ROOT / ".github" / "workflows" / "sp645-tcesp-integrated-preview.yml").read_text(
        encoding="utf-8"
    )
    assert "branches: [integration/mapa-tesouro-unificado-20261127]" in workflow
    assert "PREVIEW_ALIAS: sp645-tcesp-qa-20261130" in workflow
    assert "pages-sp645-production.yml" not in workflow
    assert "branches: [main]" not in workflow


def test_integrated_preview_rebuilds_approved_transferegov_payload_before_qa():
    workflow = (ROOT / ".github" / "workflows" / "sp645-tcesp-integrated-preview.yml").read_text(
        encoding="utf-8"
    )
    download = workflow.index("deployment/download_r2_source.py")
    export = workflow.index("pipeline.build.export_sp645_transferegov_financial")
    validate = workflow.index("python3 deployment/qa_sp645_pages.py --site build/site-archive")
    assert download < export < validate
    assert "run_46006854691/d7c0d8758fca9434e5c348e8f2be8905d443b1737ecc31b6aaffa33ddeaf77cc.tar.gz" in workflow
    assert "data/transferegov/financial_sp645.json" in workflow
    browser_qa = workflow.index("Validate TCESP name and territory selection in desktop and mobile Chromium")
    deploy = workflow.index("Deploy integrated isolated preview")
    assert browser_qa < deploy
    assert "deployment/qa_tcesp_browser.py --site build/site-archive" in workflow
    assert "User-Agent':'sp645-tcesp-qa/1" in workflow
    assert "time.sleep(3*(attempt+1))" in workflow


def test_sp645_qa_contract_covers_statewide_ra_rg_catalog():
    from deployment.qa_sp645_pages import EXPECTED_UNIVERSES, _validate_universe_catalog

    assert len(EXPECTED_UNIVERSES) == 72
    catalog = [
        {"universo_id": key, "municipality_count": count, "default": key == "SP_645"}
        for key, count in EXPECTED_UNIVERSES.items()
    ]
    _validate_universe_catalog(catalog)
    with pytest.raises(SystemExit, match="universes="):
        _validate_universe_catalog(catalog[:-1])
