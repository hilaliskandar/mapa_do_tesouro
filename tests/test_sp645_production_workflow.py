from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_sp645_production_workflow_is_manual_and_release_bound():
    workflow = (ROOT / ".github" / "workflows" / "pages-sp645-production.yml").read_text(
        encoding="utf-8"
    )
    assert "workflow_dispatch:" in workflow
    assert "release_tag:" in workflow
    assert "release_universe: SP_645" in workflow
    assert "environment: production" in workflow
    assert "--branch=main" in workflow
    assert "qa_sp645_pages.py --site build/site-sp645" in workflow
    assert "qa_sp645_pages.py" in workflow
    assert "pull_request:" not in workflow
    assert "push:" not in workflow
    assert "release:" not in workflow


def test_legacy_production_workflow_remains_separate():
    legacy = (ROOT / ".github" / "workflows" / "pages-production.yml").read_text(
        encoding="utf-8"
    )
    statewide = (ROOT / ".github" / "workflows" / "pages-sp645-production.yml").read_text(
        encoding="utf-8"
    )
    assert "materialize_preview.py" in legacy
    assert "build_sp645_private_site" in statewide


def test_v070_release_contract_has_gate_marker_and_statewide_manifest():
    notes = (ROOT / "governance" / "RELEASE_NOTES_V0_7_0.md").read_text(encoding="utf-8")
    manifest = (ROOT / "data" / "catalogs" / "release_v0_7_0.yml").read_text(encoding="utf-8")
    assert "release_universe: SP_645" in notes
    assert "release_universe: SP_645" in manifest
    assert "production_promoted: true" in manifest
    assert "production_workflow_run: 46894954935" in manifest
    assert "source_snapshot_sha256: d7c0d8758fca9434e5c348e8f2be8905d443b1737ecc31b6aaffa33ddeaf77cc" in manifest


def test_production_workflow_rebuilds_and_validates_tcesp_before_deploy():
    workflow = (ROOT / ".github" / "workflows" / "pages-sp645-production.yml").read_text(
        encoding="utf-8"
    )
    rebuild = workflow.index("deployment/rebuild_tcesp_r2.py --core-db build/sp645_production.sqlite")
    export = workflow.index("pipeline/build/export_tcesp_investimentos_api_v2.py")
    stage = workflow.index("deployment/stage_tcesp_api_v2.py")
    browser_qa = workflow.index("deployment/qa_tcesp_browser.py")
    approve = workflow.index("Authorize only the QA-approved TCESP release metadata")
    deploy = workflow.index("Deploy SP645 production")
    remote_qa = workflow.index("Validate published TCESP APIs remotely")
    assert rebuild < export < stage < browser_qa < approve < deploy < remote_qa
    assert "include_rmrp_territory:\n" in workflow
    assert "default: false" in workflow
    assert 'href="./tcesp-investimentos.html"' in workflow


def test_integration_candidate_manifest_cannot_create_automatic_release():
    workflow = (ROOT / ".github" / "workflows" / "release-from-version.yml").read_text(
        encoding="utf-8"
    )
    assert "fetch-depth: 0" in workflow
    assert 'git diff --name-only "$BEFORE_SHA" "$GITHUB_SHA"' in workflow
    assert 'grep -Fxq "VERSION"' in workflow
    assert "STATUS=\"$(sed -n 's/^status:[[:space:]]*//p' \"$MANIFEST\")\"" in workflow
    assert "approved|approved_for_release" in workflow
    assert "steps.version.outputs.skip != 'true'" in workflow


def test_production_workflow_loads_pinned_support_catalog_from_dispatch_commit():
    workflow = (ROOT / ".github" / "workflows" / "pages-sp645-production.yml").read_text(
        encoding="utf-8"
    )
    support = workflow.index("Install and validate pinned TCESP support catalog")
    rebuild = workflow.index("deployment/rebuild_tcesp_r2.py --core-db build/sp645_production.sqlite")
    assert "ref: ${{ github.sha }}" in workflow
    assert "path: build/production-support" in workflow
    assert "data/catalogs/tcesp_investimentos_r2_2023_2025.json" in workflow
    assert "data/catalogs/administrative_universes_sp_2026.yml" in workflow
    assert "pipeline/build/build_sp645_private_site.py" in workflow
    assert "pipeline/build/export_sp645_transferegov_financial.py" in workflow
    assert "governance/DIM_SP645_IBGE_RA_RG_RM_AU_CONSOLIDADA_2026_11_14.csv" in workflow
    assert "deployment/qa_api_v2.py" in workflow
    assert (ROOT / "pipeline" / "build" / "export_sp645_transferegov_financial.py").is_file()
    assert "persist-credentials: false" in workflow
    assert "assert len(objects) == 15" in workflow
    assert support < rebuild
    build = (ROOT / "pipeline" / "build" / "build_sp645_private_site.py").read_text(encoding="utf-8")
    assert '"administrative_universes_sp_2026.yml"' in build


def test_api_v2_qa_expects_public_ra_and_rg_catalog():
    from deployment.qa_api_v2 import expected_universe_members

    expected = expected_universe_members()
    assert len(expected) == 72
    assert sum(key.startswith("RA_SEADE_") for key in expected) == 16
    assert sum(key.startswith("RG_SEADE_") for key in expected) == 43
