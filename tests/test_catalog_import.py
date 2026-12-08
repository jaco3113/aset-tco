"""8/12 punto 5: import del catalogo da CSV, con le stesse regole del sito. Righe di prova inventate."""
import pytest
import yaml

from p5.catalog import load_catalog
from p5.catalog_import import COLUMNS, missing_report, read_csv_text, template_csv, to_yaml


def csv_of(rows):
    import csv
    import io
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS)
    w.writeheader()
    for r in rows:
        w.writerow({c: r.get(c, "") for c in COLUMNS})
    return buf.getvalue()


ICE = {"id": "prova_t", "brand": "Prova", "model": "T", "version": "base", "powertrain": "ice_petrol", "segment": "B",
       "body_type": "berlina", "price.list_eur": "20000", "price.date": "2026-12-01", "price.source": "listino di prova",
       "price.kind": "dichiarato", "wltp_l_100km.low": "7,4", "wltp_l_100km.medium": "5.9", "wltp_l_100km.high": "5.1",
       "wltp_l_100km.extra_high": "6.4", "wltp_l_100km.combined": "6.1", "consumption.source": "omologazione di prova",
       "consumption.kind": "dichiarato"}
BEV = {"id": "prova_e", "brand": "Prova", "model": "E", "version": "base", "powertrain": "bev", "segment": "B",
       "body_type": "berlina", "price.list_eur": "30000", "real_world_wh_km.city_mild": "110",
       "real_world_wh_km.highway_mild": "170", "consumption.kind": "misurato"}


def test_template_has_all_columns():
    assert template_csv().strip().split(",") == list(COLUMNS)
    assert "price.kind" in COLUMNS and "consumption.source" in COLUMNS and "tech.kind" in COLUMNS


def test_import_types_sources_and_kinds():
    entries = read_csv_text(csv_of([ICE, BEV]))
    t, e = entries
    assert t["price"]["list_eur"] == 20000 and t["wltp_l_100km"]["low"] == 7.4       # virgola decimale accettata
    assert t["kinds"] == {"price": "dichiarato", "tech": None, "consumption": "dichiarato"}
    assert t["sources"] == ["prezzo: listino di prova (2026-12-01)", "consumi: omologazione di prova"]
    assert "wltp_l_100km" not in e and e["real_world_wh_km"]["city_cold"] is None
    assert "real_world_wh_km" not in t


def test_empty_cells_are_to_check():
    miss = missing_report(read_csv_text(csv_of([ICE, BEV])))
    assert "real_world_wh_km.city_cold" in miss["prova_e"] and "price.source" in miss["prova_e"]
    assert "power_kw" in miss["prova_t"]


def test_yaml_loads_with_site_loader(tmp_path):
    path = tmp_path / "catalog.yaml"
    path.write_text(to_yaml(read_csv_text(csv_of([ICE, BEV]))), encoding="utf-8")
    cat = load_catalog(path)
    assert len(cat) == 2 and cat.by_id("prova_t").data["kinds"]["price"] == "dichiarato"
    assert yaml.safe_load(path.read_text(encoding="utf-8"))["vehicles"][0]["id"] == "prova_t"


@pytest.mark.parametrize("bad, msg", [
    ({**ICE, "price.list_eur": "ventimila"}, "atteso un numero"),
    ({**ICE, "price.kind": "inventato"}, "non valido"),
    ({**ICE, "powertrain": "usato"}, "alimentazione"),
    ({**BEV, "wltp_l_100km.low": "5"}, "l/100 km"),
])
def test_invalid_rows_are_rejected(bad, msg):
    with pytest.raises(ValueError, match=msg):
        read_csv_text(csv_of([bad]))


def test_duplicate_ids():
    with pytest.raises(ValueError, match="ripetuto"):
        read_csv_text(csv_of([ICE, ICE]))
