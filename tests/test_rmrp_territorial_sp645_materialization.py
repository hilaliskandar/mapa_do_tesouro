import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_rmrp_catalog_materialization_inserts_real_newline(tmp_path):
    (tmp_path / "index.html").write_text(
        "<!doctype html><html><body><header></header></body></html>",
        encoding="utf-8",
    )
    metadata = tmp_path / "data" / "metadata.json"
    metadata.parent.mkdir(parents=True)
    metadata.write_text("{}", encoding="utf-8")

    subprocess.run(
        [
            sys.executable,
            str(ROOT / "deployment" / "materialize_rmrp_territorial_sp645.py"),
            "--site",
            str(tmp_path),
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )

    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    link = '<p class="muted"><a href="./territorio-rmrp-validado.html">Municípios e sub-regiões da RMRP — cadastro territorial</a></p>'
    assert link + "\n</header>" in html
    assert link + "\\n</header>" not in html
