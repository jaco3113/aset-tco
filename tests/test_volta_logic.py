"""B2 e B4: logica dei fumetti di Volta (web/static/volta_logic.js), eseguita con node."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

LOGIC = Path(__file__).resolve().parents[1] / "web" / "static" / "volta_logic.js"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node non installato")


def run(expr: str):
    code = f"const L = require({json.dumps(str(LOGIC))}); console.log(JSON.stringify({expr}));"
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


TH = '{show: 0.90, hide: 0.88}'


def test_ready_appears_at_threshold():
    assert run(f"L.readyUpdate(null, 0.89, {TH}).visible") is False
    assert run(f"L.readyUpdate(null, 0.90, {TH}).visible") is True


def test_ready_hysteresis():
    # resta visibile tra 0,88 e 0,90, sparisce sotto 0,88
    seq = run(f"""(() => {{ let s = null; const out = [];
        for (const c of [0.91, 0.89, 0.885, 0.879]) {{ s = L.readyUpdate(s, c, {TH}); out.push(s.visible); }}
        return out; }})()""")
    assert seq == [True, True, True, False]


def test_ready_only_once_per_session():
    seq = run(f"""(() => {{ let s = null; const out = [];
        for (const c of [0.95, 0.80, 0.95, 0.99]) {{ s = L.readyUpdate(s, c, {TH}); out.push(s.visible); }}
        return out; }})()""")
    assert seq == [True, False, False, False]
    # chiuso con «Continua per affinare»: non torna
    assert run(f"L.readyUpdate(L.readyDismiss(L.readyUpdate(null, 0.95, {TH})), 0.97, {TH}).visible") is False


def test_ready_without_confidence():
    assert run(f"L.readyUpdate(null, null, {TH}).visible") is False


def test_remaining_questions():
    assert run('L.remainingQuestions("km", {maxAdaptive: 3, adaptiveAsked: 0})') == 4 + 3
    assert run('L.remainingQuestions("km", {maxAdaptive: 3, adaptiveAsked: 0, skipRoads: true})') == 3 + 3
    assert run('L.remainingQuestions("years", {maxAdaptive: 3, adaptiveAsked: 1})') == 2
    assert run('L.remainingQuestions("details", {maxAdaptive: 3, adaptiveAsked: 2})') == 0
    assert run('L.progressSentence(1)') == "Ci sono quasi: ancora una domanda."
    assert run('L.progressSentence(5)') == "Ancora circa 5 domande."
