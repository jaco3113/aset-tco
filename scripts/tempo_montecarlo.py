"""C3 (lista del 4/12): misura il tempo del Monte Carlo (N = 1000, triangolare, seme fisso) e dell'intervista.

Uso: python scripts/tempo_montecarlo.py  → stampa una tabella Markdown con la mediana di 5 ripetizioni.
"""
import statistics
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("P5_CATALOG_DEMO", "1")   # coppia d'esempio sulle auto di prova

from fastapi.testclient import TestClient  # noqa: E402

from p5.experience import confidence  # noqa: E402
from web.app import app  # noqa: E402
from web.interview_api import _data, build_interview_state  # noqa: E402

BODY = {"thermal_id": "test_suv_petrol", "electric_id": "test_bev_a",
        "answers": {"km": 10250, "roads": "mixed", "parking": "private_box", "years": 5}}


def median_time(fn, repeat=5):
    times = []
    for _ in range(repeat):
        t = time.perf_counter()
        fn()
        times.append(time.perf_counter() - t)
    return statistics.median(times)


def main():
    params, borrowed, catalog, _, profiles = _data()
    built = build_interview_state(catalog.by_id(BODY["thermal_id"]), catalog.by_id(BODY["electric_id"]),
                                  BODY["answers"], params, profiles, set(borrowed))
    n, seed = int(params.value("experience.mc_samples")), int(params.value("experience.mc_seed"))
    client = TestClient(app)
    rows = [
        (f"confidenza, N = {n}, seme {seed}", median_time(lambda: confidence(built.state, n, seed))),
        ("risposta dell'intervista (/api/interview)", median_time(lambda: client.post("/api/interview", json=BODY))),
        ("intervista con il racconto (story)", median_time(lambda: client.post("/api/interview", json={**BODY, "story": True}))),
    ]
    print("| Calcolo | Tempo (mediana di 5) |\n|---|---|")
    for name, t in rows:
        print(f"| {name} | {t:.3f} s |")


if __name__ == "__main__":
    main()
