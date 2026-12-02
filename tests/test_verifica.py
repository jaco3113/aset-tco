"""D13: i numeri della verifica non cambiano rispetto al riferimento salvato in docs/verifica/."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import verifica_modello as vm  # noqa: E402


def test_regression_reference():
    ref = json.loads(vm.REFERENCE.read_text(encoding="utf-8"))["rows"]
    table = vm.rows()
    assert [r["what"] for r in table] == [r["what"] for r in ref]
    for now, old in zip(table, ref):
        assert now["site"] == pytest.approx(old["site"], rel=1e-9, abs=1e-12), now["what"]


def test_cases_within_tolerance():
    """Tutti i casi del piano di lavoro entro l'1%, tranne il D* del calcolatore dettagliato (manutenzione in €/anno)."""
    bad = [r["what"] for r in vm.rows() if not r["ok"]]
    assert bad == ["D* nel calcolatore dettagliato"]
