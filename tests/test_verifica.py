"""A3 e G6: i numeri del sito contro il riferimento indipendente salvato in docs/verifica/.

Il riferimento contiene solo valori indipendenti dal codice del sito (atteso della specifica e ricalcolo
scritto per esteso), non fotografie dell'output.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import verifica_modello as vm  # noqa: E402


def test_reference_has_no_site_values():
    rows = json.loads(vm.REFERENCE.read_text(encoding="utf-8"))["rows"]
    assert rows and all(set(r) == {"case", "what", "expected", "hand"} for r in rows)


def test_regression_against_independent_values():
    assert vm.check(vm.rows()) == []


def test_all_cases_within_tolerance():
    assert [r["what"] for r in vm.rows() if not r["ok"]] == []
