"""Versioni dai dati RDW. Numeri e targhe inventati per il test, dichiarati tali."""
from p5.catalog_import import read_csv_text, COLUMNS
from p5.rdw import group_versions, model_name, powertrain, to_catalog_rows

import csv
import io

V = [  # quattro auto della stessa versione (una con omologazione aggiornata) a benzina, una elettrica, una plug-in (esclusa)
    {"kenteken": "AA01", "merk": "PROVA", "handelsbenaming": "CITY", "typegoedkeuringsnummer": "e1*1", "variant": "V1",
     "uitvoering": "U1", "massa_rijklaar": "1100", "datum_eerste_toelating": "20250110"},
    {"kenteken": "AA02", "merk": "PROVA", "handelsbenaming": "CITY", "typegoedkeuringsnummer": "e1*1", "variant": "V1",
     "uitvoering": "U1", "massa_rijklaar": "1120", "datum_eerste_toelating": "20250301"},
    {"kenteken": "AA03", "merk": "PROVA", "handelsbenaming": "CITY", "typegoedkeuringsnummer": "e1*1", "variant": "V1",
     "uitvoering": "U1", "massa_rijklaar": "1110", "datum_eerste_toelating": "20250205"},
    {"kenteken": "AA04", "merk": "PROVA", "handelsbenaming": "CITY", "typegoedkeuringsnummer": "e1*1/2", "variant": "V1",
     "uitvoering": "U1", "massa_rijklaar": "1110", "datum_eerste_toelating": "20250120"},
    {"kenteken": "EE01", "merk": "PROVA", "handelsbenaming": "CITY E", "typegoedkeuringsnummer": "e1*2", "variant": "VE",
     "uitvoering": "UE", "massa_rijklaar": "1400", "datum_eerste_toelating": "20250401"},
    {"kenteken": "PP01", "merk": "PROVA", "handelsbenaming": "CITY P", "typegoedkeuringsnummer": "e1*3", "variant": "VP",
     "uitvoering": "UP", "massa_rijklaar": "1500", "datum_eerste_toelating": "20250401"},
]
F = [
    {"kenteken": "AA01", "brandstof_omschrijving": "Benzine", "brandstof_verbruik_gecombineerd_wltp": "5.0", "nettomaximumvermogen": "74.00"},
    {"kenteken": "AA02", "brandstof_omschrijving": "Benzine", "brandstof_verbruik_gecombineerd_wltp": "5.4", "nettomaximumvermogen": "74.00"},
    {"kenteken": "AA03", "brandstof_omschrijving": "Benzine", "brandstof_verbruik_gecombineerd_wltp": "5.2", "nettomaximumvermogen": "74.00"},
    {"kenteken": "AA04", "brandstof_omschrijving": "Benzine", "brandstof_verbruik_gecombineerd_wltp": "5.2", "nettomaximumvermogen": "74.00"},
    {"kenteken": "EE01", "brandstof_omschrijving": "Elektriciteit", "elektrisch_verbruik_enkel_elektrisch_wltp": "150",
     "actie_radius_enkel_elektrisch_wltp": "320", "netto_max_vermogen_elektrisch": "85.00"},
    {"kenteken": "PP01", "brandstof_omschrijving": "Benzine", "klasse_hybride_elektrisch_voertuig": "OVC-HEV"},
    {"kenteken": "PP01", "brandstof_omschrijving": "Elektriciteit", "klasse_hybride_elektrisch_voertuig": "OVC-HEV"},
]


def test_powertrain():
    assert powertrain([{"brandstof_omschrijving": "Elektriciteit"}]) == "bev"
    assert powertrain([{"brandstof_omschrijving": "Diesel"}]) == "ice_diesel"
    assert powertrain([{"brandstof_omschrijving": "Benzine", "klasse_hybride_elektrisch_voertuig": "NOVC-HEV"}]) == "ice_hybrid_full"
    assert powertrain(F[4:]) is None                          # plug-in: fuori dal modello


def test_group_versions_hand_case():
    vs = group_versions(V, F)
    assert len(vs) == 2                                       # la plug-in è esclusa
    petrol, bev = vs                                          # dalla più diffusa
    assert petrol["plates"] == 4 and petrol["approval"] == "e1*1, e1*1/2" and petrol["powertrain"] == "ice_petrol"
    assert petrol["wltp_l_100km"] == (5.2, 5.0, 5.4)          # mediana, minimo, massimo
    assert petrol["mass_kg"] == 1110 and petrol["power_kw"] == 74
    assert petrol["first_registration"] == ("20250110", "20250301")
    assert bev["wltp_wh_km"][0] == 150 and bev["wltp_range_km"][0] == 320 and bev["power_kw"] == 85


def test_rows_are_valid_catalog_csv():
    rows = to_catalog_rows(group_versions(V, F), "2026-12-14")
    assert rows[0]["wltp_l_100km.combined"] == "5.2" and "5–5.4 l/100 km" in rows[0]["notes"]
    assert rows[1]["wltp.combined_wh_km"] == "150" and rows[1]["wltp_l_100km.combined"] == ""
    for r in rows:                                            # il gruppo completa segmento e carrozzeria
        r.update({"segment": "B", "body_type": "berlina"})
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS)
    w.writeheader()
    w.writerows(rows)
    entries = read_csv_text(buf.getvalue())                   # stesse regole di importa_catalogo.py
    assert [e["id"] for e in entries] == ["prova_city_v1_u1", "prova_city_e_ve_ue"]
    assert entries[0]["kinds"]["consumption"] == "dichiarato"


def test_model_name_without_brand():
    assert model_name("FIAT", "FIAT 500") == "500" and model_name("FIAT", "PANDA") == "PANDA"
    assert model_name("KIA", "KIARA") == "KIARA"                # solo la marca come parola intera


def test_pick_version():
    from p5.rdw import pick_version
    vs = group_versions(V, F)
    assert pick_version(vs, ["CITY"], "ice_petrol")["plates"] == 4        # la più immatricolata
    assert pick_version(vs, ["city e"], "bev")["variant"] == "VE"         # nomi senza distinzione di maiuscole
    assert pick_version(vs, ["CITY"], "bev") is None                      # alimentazione assente: niente ripieghi
    hy = [dict(vs[0], powertrain="ice_hybrid_full")]                      # RDW: ibrida senza distinzione mild/full
    assert pick_version(hy, ["CITY"], "ice_hybrid_mild") is not None
