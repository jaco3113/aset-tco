"""Interfaccia nel browser (lista del 4/12: B5, B8, G2, G3). Saltato se mancano node o Playwright."""
import json
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _playwright_ok() -> bool:
    if shutil.which("node") is None:
        return False
    return subprocess.run(["node", "-e", "require('playwright')"], capture_output=True).returncode == 0


pytestmark = pytest.mark.skipif(not _playwright_ok(), reason="node o Playwright non disponibili")


@pytest.fixture(scope="module")
def ui():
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
        run = subprocess.run(["node", str(ROOT / "tests" / "ui_check.js"), f"http://127.0.0.1:{port}"],
                             capture_output=True, text=True, timeout=180)
        yield json.loads(run.stdout.strip().splitlines()[-1])
    finally:
        server.terminate()
        server.wait(timeout=10)


def test_no_fatal_or_js_errors(ui):
    assert "fatal" not in ui, ui.get("fatal")
    assert ui["errors"] == []


def test_reduced_motion_stops_animations(ui):
    """B5 e G3: con prefers-reduced-motion nessuna animazione parte; senza, Volta si muove."""
    assert ui["reduced_running"] == 0
    assert ui["normal_running"] > 0


def test_no_internal_text_on_screens(ui):
    """G2: nessuna schermata visualizzata contiene testo interno."""
    assert {"scommessa", "auto", "settimana", "anni", "verdetto", "finale", "/", "/metodologia", "/come-e-calcolato"} <= set(ui["screens"])
    assert ui["internal"] == []


def test_keyboard_and_confidence(ui):
    """G3 e B1: la scommessa si compila con la tastiera; la confidenza è vicino a Volta."""
    assert ui["keyboard_choice"] == "true"
    assert ui["after_keyboard"] == "Che auto consideri?"
    assert ui["volta_conf_visible"] is True
    assert "esempio" in ui["suggested_bubble"]


def test_week_and_progress(ui):
    """B8 e B4: settimana tipo con griglia dei giorni, intervallo dei km, strade saltate, fumetto di avanzamento."""
    assert ui["progress_bubble"].startswith(("Ancora", "Ci sono quasi"))
    assert ui["week_rows"] >= 1 and ui["week_days"] == 7 * ui["week_rows"]
    assert "da " in ui["week_extra"] and " a " in ui["week_extra"]
    assert ui["after_week"] == "Dove parcheggi la notte?"
    assert "verdetto" in ui["verdict_h2"].lower() or "Ribalta" in ui["verdict_h2"]


def test_accessibility_names_and_alt(ui):
    """G3: su ogni schermata le immagini hanno il testo alternativo, campi e pulsanti un nome, la pagina è in italiano."""
    assert ui["a11y"] == []


def test_mode_switch_keeps_week(ui):
    """C5: passare da Guidata a Veloce e tornare non perde la settimana descritta."""
    assert ui["long_trips_kept"] is True


def test_ready_bubble_hidden_when_confidence_low(ui):
    """B2: con la coppia d'esempio la confidenza è bassa e il fumetto «Ho già la risposta» non compare."""
    value = float(ui["km_conf"].rstrip("%").replace(",", "."))
    assert value < 88
    assert ui["ready_hidden_at_km"] is True
