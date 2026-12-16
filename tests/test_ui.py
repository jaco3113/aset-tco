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
    assert {"scommessa", "auto", "settimana", "anni", "verdetto", "finale", "/", "/metodologia", "/come-e-calcolato", "/motore"} <= set(ui["screens"])
    assert ui["internal"] == []


def test_keyboard_and_confidence(ui):
    """G3 e B1: la scommessa si compila con la tastiera; la confidenza è vicino a Volta."""
    assert ui["keyboard_choice"] == "true"
    assert ui["after_keyboard"] == "Che auto consideri?"
    assert ui["volta_conf_visible"] is True
    assert "di prova" in ui["suggested_bubble"]


def test_week_and_progress(ui):
    """B8 e B4: settimana tipo con griglia dei giorni, intervallo dei km, strade saltate, fumetto di avanzamento."""
    assert ui["progress_bubble"].startswith(("Ancora", "Ci sono quasi"))
    assert ui["week_rows"] >= 1 and ui["week_days"] == 7 * ui["week_rows"]
    assert "da " in ui["week_extra"] and " a " in ui["week_extra"]
    assert ui["after_week"] == "Dove parcheggi la notte?"
    assert "verdetto" in ui["verdict_h2"].lower() or "Ribalta" in ui["verdict_h2"]


def test_km_slider_value_enters_calculation(ui):
    """8/12 punto 2: il valore del selettore è quello del calcolo, è mostrato grande con unità, cursore ben visibile."""
    k = ui["km_slider"]
    assert k["used"] == k["sent"] == 23500
    assert k["shown"].replace(" ", " ") == "23.500 km/anno"
    assert k["thumb_px"] >= 40 and k["marks"] >= 1


def test_km_slider_on_phone(ui):
    p = ui["phone"]
    assert p["overflow"] is False and p["labels_overlap"] is False
    assert p["value_px"] >= 28


def test_confidence_explained(ui):
    """8/12 punto 7: frase sotto la barra e riquadro «Come si calcola» con N, dati fissi, triangolare, soglia."""
    assert "degli scenari" in ui["conf_sentence"]
    how = ui["conf_how"]
    for word in ("1000", "fissi", "triangolare", "stesso verdetto", "90%", "probabilità statistica"):
        assert word in how.replace(".", ""), word


def test_only_volta_on_home(ui):
    """8/12 punto 4: la home porta all'intervista; il calcolatore completo è in modalità esperto, raggiungibile."""
    assert ui["calc_visible/"] is False
    assert ui["calc_visible/esperto"] is True
    assert ui["expert_link"] == "/esperto"
    assert {"/esperto"} <= set(ui["screens"])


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


def test_story_formulas_rendered_locally(ui):
    """8/12 punto 1: le formule della pagina a scroll sono disegnate da KaTeX locale, senza CDN, con i simboli spiegati."""
    assert ui["katex"] >= 13 and ui["katex_errors"] == 0
    assert ui["symbol_rows"] >= 50
    assert ui["external"] == []


def test_landing_only_volta_and_start(ui):
    """16/12, fase 1: landing con Volta e un solo pulsante «Inizia», senza testo, elenchi o menu."""
    assert ui["landing"]["buttons"] == [["Inizia", "/intervista"]]
    assert ui["landing"]["nav"] == 0 and ui["landing"]["paragraphs"] == 0
    assert ui["landing"]["volta"] is True


def test_no_level_question_and_tyre_first(ui):
    """16/12, fase 1: niente domanda sul livello; la prima domanda è la gomma, con le tre risposte."""
    titles = ui["bet_titles"]
    assert titles[0] == "Sai cambiare una gomma?"
    assert not any("ne sai" in t.lower() for t in titles)
    assert ui["tyre_options"] == ["Da solo in 10 minuti", "Con YouTube e un po' di fortuna", "Chiamo qualcuno"]


def test_tyre_answer_never_sent(ui):
    """16/12, fase 1: la risposta sulla gomma resta nella sessione, nessuna richiesta al server la contiene."""
    assert ui["tyre_in_requests"] == 0
