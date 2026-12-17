"""File del 16/12, fase 4: i moduli sulle stime nel browser, con tre casi d'esempio e il movimento ridotto.

Numeri inventati, dichiarati tali in `tests/bias_cases.js`. Saltato se mancano node o Playwright.
"""
import json
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

from tests.test_ui import _playwright_ok

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not _playwright_ok(), reason="node o Playwright non disponibili")


@pytest.fixture(scope="module")
def cases():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "web.app:app", "--port", str(port)], cwd=ROOT,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.1)
        run = subprocess.run(["node", str(ROOT / "tests" / "bias_cases.js"), f"http://127.0.0.1:{port}"],
                             capture_output=True, text=True, timeout=300)
        yield json.loads(run.stdout.strip().splitlines()[-1])
    finally:
        server.terminate()
        server.wait(timeout=10)


def test_no_errors(cases):
    assert "fatal" not in cases, cases.get("fatal")
    assert all(c["errors"] == [] for c in cases.values())


def test_low_estimate(cases):
    c = cases["low"]
    assert c["say"].startswith("Avevi detto 2 su 10") and "sono 7 su 10" in c["say"]
    assert c["covered"] == 7
    assert c["steps"] == ["hook", "play", "why", "act"]
    assert "Herberz" in c["why"] and "Franke e Krems" in c["why"]
    assert "succede 60 volte l'anno e lì serve una sosta" in c["longest"]   # N dalla risposta della persona


def test_right_estimate_one_line_no_insisting(cases):
    c = cases["right"]
    assert "la tua stima è vicina al calcolo" in c["say"]
    assert c["steps"] == ["hook", "play"] and c["why"] is None


def test_high_estimate_same_tone(cases):
    c = cases["high"]
    assert c["say"].startswith("Avevi detto 10 su 10") and "chiedono una sosta" in c["say"]
    assert c["steps"] == ["hook", "play", "why", "act"] and "più alta del calcolo" in c["why"]


def test_animations_run_and_reduced_motion_stops_them(cases):
    assert cases["low"]["running"] > 0                 # Volta si muove dopo il cambio di faccia
    assert cases["reduced"]["running"] == 0            # movimento ridotto: nessuna animazione
    assert cases["reduced"]["hidden_steps"] == 0       # e tutti i passi visibili, negli stati finali
