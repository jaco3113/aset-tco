"""F1: lettura delle tracce GPS e divisione dei km per tipo di strada. Tracce sintetiche, valori a mano."""
import math

import pytest

from p5.tracks import Point, haversine_km, read_track, road_class, summarize, underestimation

R = 6371.0088
ONE_DEG_KM = R * math.pi / 180          # 111,195 km lungo un meridiano


def test_haversine_one_degree_of_latitude():
    assert haversine_km(Point(0, 45, 9), Point(0, 46, 9)) == pytest.approx(ONE_DEG_KM, rel=1e-9)
    assert ONE_DEG_KM == pytest.approx(111.195, abs=1e-3)


def test_road_class_thresholds():
    assert road_class(50, 50, 110) == "urban"
    assert road_class(50.1, 50, 110) == "extra"
    assert road_class(110, 50, 110) == "extra"
    assert road_class(111, 50, 110) == "highway"


def _line(t0, n, dt, dlat):
    """n tratti lungo un meridiano, ognuno di dlat gradi in dt secondi."""
    return [Point(t0 + i * dt, 45 + i * dlat, 9) for i in range(n + 1)]


def test_summarize_by_hand():
    # 10 tratti da 0,001° (111,195 m) in 10 s → 40,03 km/h: città, 1,11195 km
    city = _line(0, 10, 10, 0.001)
    # dopo una sosta di 1 ora, 10 tratti da 0,01° (1,11195 km) in 30 s → 133,4 km/h: autostrada, 11,1195 km
    hw = _line(city[-1].t + 3600, 10, 30, 0.01)
    hw = [Point(p.t, p.lat + city[-1].lat - 45, p.lon) for p in hw]
    s = summarize(city + hw, urban_max=50, highway_min=110, max_gap_s=300, days=7)
    assert s["km_by_road"]["urban"] == pytest.approx(10 * 0.001 * ONE_DEG_KM, rel=1e-6)
    assert s["km_by_road"]["highway"] == pytest.approx(10 * 0.01 * ONE_DEG_KM, rel=1e-6)
    assert s["km_by_road"]["extra"] == 0
    assert s["skipped_segments"] == 1                     # la sosta di un'ora
    assert s["shares"]["urban"] == pytest.approx(1 / 11, rel=1e-6)
    assert s["km"] == pytest.approx(0.11 * ONE_DEG_KM, rel=1e-6)                 # 12,23 km
    assert s["km_per_year"] == pytest.approx(0.11 * ONE_DEG_KM / 7 * 365, rel=1e-6)


def test_underestimation():
    assert underestimation(9000, 10000) == pytest.approx(0.10)
    assert underestimation(11000, 10000) == pytest.approx(-0.10)
    with pytest.raises(ValueError):
        underestimation(1000, 0)


def test_read_gpx_and_csv(tmp_path):
    gpx = tmp_path / "t.gpx"
    gpx.write_text("""<?xml version="1.0"?><gpx xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>
      <trkpt lat="45.0" lon="9.0"><time>2026-12-01T08:00:00Z</time></trkpt>
      <trkpt lat="45.001" lon="9.0"><time>2026-12-01T08:00:10Z</time></trkpt></trkseg></trk></gpx>""", encoding="utf-8")
    pts = read_track(gpx)
    assert len(pts) == 2 and pts[1].t - pts[0].t == 10
    csv = tmp_path / "t.csv"
    csv.write_text("time,lat,lon\n0,45,9\n10,45.001,9\n", encoding="utf-8")
    assert read_track(csv) == [Point(0, 45, 9), Point(10, 45.001, 9)]
    with pytest.raises(ValueError):
        read_track(tmp_path / "t.kml")


def test_km_underestimation_stays_hypothesis_f3():
    """F3: finché la tabella di validazione è vuota, la sottostima dei km resta un'ipotesi con base 0."""
    from pathlib import Path
    from p5.parameters import load_parameters, needs_check
    root = Path(__file__).resolve().parents[1]
    spec = load_parameters(root / "data" / "parameters.yaml").spec("experience.km_underestimation")
    table = (root / "docs" / "validazione" / "confronto_km.md").read_text(encoding="utf-8")
    rows = [l for l in table.splitlines() if l.startswith("|") and not l.startswith(("| Persona", "|---"))]
    filled = [l for l in rows if l.replace("|", "").strip()]
    if not filled:
        assert spec.base == 0 and needs_check(spec.source)


def test_window_smooths_timestamp_spikes():
    """8/12 punto 8: tempi irregolari (1 s e 9 s) con 75 m per tratto danno 270 km/h e 30 km/h punto per punto;
    sulla finestra di 15 s la media è 150 m in 10 s ≈ 54 km/h, cioè extraurbano, per tutti i km."""
    step = 0.075 / ONE_DEG_KM                                    # 75 m in gradi di latitudine
    t, pts = 0, [Point(0, 45, 9)]
    for i in range(30):
        t += 1 if i % 2 == 0 else 9
        pts.append(Point(t, 45 + (i + 1) * step, 9))
    assert 0.075 / (1 / 3600) == pytest.approx(270)               # il picco del singolo punto
    raw = summarize(pts, urban_max=50, highway_min=110, max_gap_s=300, days=1)
    assert raw["km_by_road"]["highway"] > 0 and raw["km_by_road"]["urban"] > 0
    win = summarize(pts, urban_max=50, highway_min=110, max_gap_s=300, days=1, window_s=15)
    assert win["km_by_road"]["extra"] == pytest.approx(30 * 0.075, rel=1e-6)
    assert win["km_by_road"]["highway"] == 0 and win["km_by_road"]["urban"] == 0
    assert win["km"] == pytest.approx(raw["km"], rel=1e-12)           # i km totali non cambiano


def test_window_parameter_declared():
    from pathlib import Path
    from p5.parameters import load_parameters, needs_check
    p = load_parameters(Path(__file__).resolve().parents[1] / "data" / "parameters.yaml")
    spec = p.spec("validation.speed_window_s")
    assert spec.base == 15 and needs_check(spec.source)
    assert p.value("validation.speed_urban_max") == 50 and p.value("validation.speed_highway_min") == 110


def test_validation_week_recorded_without_inventing_f8():
    """8/12 punto 8: esito della settimana salvato com'è; nessuno scarto simulato–GPS finché mancano i dati."""
    from pathlib import Path
    import yaml
    root = Path(__file__).resolve().parents[1]
    v = yaml.safe_load((root / "data" / "validazione.yaml").read_text(encoding="utf-8"))
    assert v["simulated_vs_gps"] is None
    for x in v["gps_vs_dashboard"]:
        assert x["error"] == pytest.approx((x["gps_km"] - x["dashboard_km"]) / x["dashboard_km"], abs=0.0006)
    assert v["coverage"][0]["tracked_km"] / v["coverage"][0]["dashboard_partial_km"] == pytest.approx(0.72, abs=0.005)
    assert any("odometro" in p for p in v["protocol"]) and any("partenza" in p for p in v["protocol"])
