"""Prezzi di listino italiani delle proposte di catalogo, dai listini ufficiali delle case (richiesta del 15/12/2026).

Ogni prezzo è letto a mano nel PDF ufficiale della casa (scaricato in data/raw/listini/, fuori dalla repository;
sha256 nell'intestazione di data/catalog_proposte.yaml) e scritto nella tabella PREZZI con: versione del listino,
data di validità, indirizzo del PDF e avvertenza. Convenzione per tutte le auto:

    prezzo «chiavi in mano» = IVA 22 % e messa su strada incluse, IPT esclusa, senza promozioni né incentivi.

Si sceglie la versione in vendita più vicina a quella RDW (stessa alimentazione e potenza simile), allestimento
di base. Se la versione italiana è diversa da quella RDW, l'avvertenza lo dice. Le auto senza listino ufficiale
raggiungibile restano con prezzo null (elenco in MANCANTI). Non tocca data/catalog.yaml né data/parameters.yaml.

Uso (dopo scripts/arricchisci_catalogo.py e scripts/stima_consumi_ev.py):
    python scripts/prezzi_listino.py
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PROPOSTE = ROOT / "data" / "catalog_proposte.yaml"
RAW = ROOT / "data" / "raw" / "listini"
DATE = "2026-12-15"
CONV = "chiavi in mano (IVA e messa su strada incluse, IPT esclusa), senza promozioni né incentivi"

VW = "https://www.volkswagen.it/idhub/content/dam/onehub_pkw/importers/it/download/listini/Listino-prezzi-Gamma-Volkswagen_MY26.pdf"
TOYOTA = "https://www.toyota.it/content/dam/toyota/nmsc/italy/gamma/pdf/listino-e-specifiche/"
KIA = "https://www.kia.com/content/dam/kwcms/kme/it/it/assets/contents/utility/price-list/"

# id: (prezzo €, validità del listino, file in data/raw/listini, URL ufficiale, versione italiana, avvertenza o None,
#      batteria netta kWh dal listino o None)
PREZZI = {
    "dacia_spring_bev": (17900, "2026-11-18", "dacia_spring.pdf", "https://cdn.group.renault.com/dac/it/listini/nuova-spring.pdf",
                         "Expression electric 80 (60 kW)", "la versione RDW (48 kW) non è più a listino: prezzo della nuova Spring", None),
    "renault_5_e_tech_electric_bev": (33190, "2026-11-05", "renault_5.pdf",
                                      "https://cdn.group.renault.com/ren/it/listini/renault-5.pdf.asset.pdf/9578280b76.pdf",
                                      "techno 150 cv comfort range 52 kWh (110 kW)", None, None),
    "renault_clio_ice_hybrid_full": (24900, "2026-12-14", "renault_clio.pdf", "https://cdn.group.renault.com/ren/it/listini/nuova-clio.pdf",
                                     "evolution full hybrid E-Tech 160 MY26",
                                     "la versione RDW (E-Tech 145, 69 kW) è del modello precedente", None),
    "hyundai_i10_ice_petrol": (18500, "2025-11-01", "hyundai_i10.pdf",
                               "https://dmassets.hyundai.com/is/content/hyundaiautoever/20251101_Listino_al_pubblico_Nuova_i10",
                               "1.0 MPI MT Connectline (46 kW)", "listino più recente trovato (01/11/2025)", None),
    "toyota_aygo_x_ice_hybrid_full": (20850, "2025-10-08", "toyota_aygo_x.pdf", TOYOTA + "Aygo-X-Hybrid-Listino-e-Specifiche.pdf",
                                      "Aygo X Hybrid 115, allestimento Aygo X", None, None),
    "volkswagen_polo_ice_petrol": (24600, "2025-11-07", "vw_gamma_MY26.pdf", VW, "1.0 TSI Life (70 kW)",
                                   "il listino dice «disponibile solo da stock»", None),
    "toyota_yaris_ice_hybrid_full": (24750, "2026-01-15", "toyota_yaris.pdf", TOYOTA + "Yaris-Listino-e-Specifiche.pdf",
                                     "Yaris Hybrid 115, allestimento Yaris", None, None),
    "kia_picanto_ice_petrol": (17800, "2026-01-02", "kia_picanto.pdf", KIA + "2026/listino-kia-picanto-pubblico-02_01_2026.pdf",
                               "1.0 GDi Urban (50 kW)", "RDW indica 46 kW per la stessa motorizzazione", None),
    "volkswagen_id_3_bev": (36490, "2025-08-01", "vw_gamma_MY26.pdf", VW, "ID.3 Pure 52 kWh netti (125 kW)", None, 52),
    "volkswagen_golf_ice_petrol": (31350, "2025-12-11", "vw_gamma_MY26.pdf", VW, "1.5 TSI ACT Life (85 kW)", None, None),
    "toyota_corolla_ice_hybrid_full": (35700, "2026-10-01", "toyota_corolla_ts.pdf", TOYOTA + "Corolla-TS-Listino-e-Specifiche.pdf",
                                       "Corolla Touring Sports 1.8 Hybrid 140 Icon",
                                       "in Italia la Corolla è a listino solo station wagon (Touring Sports)", None),
    "kia_niro_ice_hybrid_full": (32750, "2025-01-02", "kia_niro.pdf", KIA + "2025/06/listino-kia-niro-pubblico_02_01_2025.pdf",
                                 "Hybrid 1.6 GDi HEV DCT6 Business", "listino più recente trovato sul sito Kia (02/01/2025)", None),
    "volkswagen_id_7_bev": (60800, "2025-07-10", "vw_gamma_MY26.pdf", VW, "ID.7 Pro 77 kWh netti (210 kW)", None, 77),
    "skoda_superb_ice_petrol": (45850, "2026-11-03", "skoda_superb.pdf", "https://www.skoda-auto.it/_doc/2e63d5c0-4001-4cc9-b54a-a1d3a793f451",
                                "Superb Wagon 1.5 TSI Hybrid Selection DSG (118 kW, mild hybrid)",
                                "nessuna Superb benzina da 110 kW a listino: versione benzina più economica", None),
    "volkswagen_passat_ice_diesel": (50800, "2025-07-01", "vw_gamma_MY26.pdf", VW, "Nuova Passat 2.0 TDI SCR Business DSG (110 kW)",
                                     None, None),
    "toyota_rav4_ice_hybrid_full": (45700, "2026-10-01", "toyota_rav4.pdf", TOYOTA + "Nuovo-RAV4-Listino-e-Specifiche.pdf",
                                    "Nuovo RAV4 Hybrid FWD, allestimento RAV4",
                                    "nuova generazione; la versione RDW (131 kW) è della generazione precedente", None),
}

# Auto senza listino ufficiale raggiungibile il 15/12/2026, e perché.
MANCANTI = {
    "fiat_500_bev": "listino ufficiale non trovato su fiat.it né su media.stellantis.com",
    "fiat_panda_ice_hybrid_mild": "listino ufficiale su media.stellantis.com, host non consentito dalla rete della sessione",
    "peugeot_208_bev": "il sito peugeot.it rifiuta lo scaricamento automatico (403)",
    "peugeot_308_ice_petrol": "il sito peugeot.it rifiuta lo scaricamento automatico (403)",
    "mg_mg4_bev": "MG Italia non pubblica un listino PDF: prezzi solo nel configuratore",
    "tesla_model_3_bev": "Tesla non pubblica un listino PDF: prezzi solo nel configuratore",
    "dacia_sandero_ice_petrol": "il PDF del listino Sandero risponde 410 (rimosso)",
    "toyota_camry_ice_hybrid_full": "la Camry non è nel listino di Toyota Italia (non in vendita in Italia)",
}


def price_block(row: tuple) -> dict:
    """Blocco `price` del catalogo da una riga di PREZZI (funzione pura)."""
    eur, date, _file, url, version, caveat, _batt = row
    text = f"versione italiana: {version}; {CONV}"
    if caveat:
        text += f"; {caveat}"
    return {"list_eur": eur, "date": date, "source": f"listino ufficiale della casa, {url} (consultato {DATE})",
            "caveat": text}


def apply(entry: dict, prezzi: dict, mancanti: dict) -> str:
    """Scrive prezzo (e batteria, se il listino la dà) nella proposta; restituisce la riga del resoconto."""
    row = prezzi.get(entry["id"])
    if row is None:
        why = mancanti.get(entry["id"], "nessun listino")
        entry["price"] = {"list_eur": None, "date": None, "source": None, "caveat": f"prezzo mancante: {why}"}
        entry["kinds"]["price"] = None
        return f"{entry['id']}: prezzo null ({why})"
    entry["price"] = price_block(row)
    entry["kinds"]["price"] = "dichiarato"
    batt = row[6]
    if batt is not None:
        entry["battery_usable_kwh"] = batt
        src = f"batteria: listino ufficiale della casa, {row[3]} ({DATE})"
        if src not in entry["sources"]:
            entry["sources"].append(src)
        notes = [n for n in (entry.get("notes") or "").split(" || ") if not n.startswith("batteria non trovata")]
        notes.append(f"batteria netta {batt} kWh dal listino ufficiale ({row[4]})")
        entry["notes"] = " || ".join(dict.fromkeys(notes))
    return f"{entry['id']}: {row[0]} € ({row[4]})"


def main() -> int:
    files = sorted({r[2] for r in PREZZI.values()})
    for f in files:
        if not (RAW / f).exists():
            print(f"manca data/raw/listini/{f}: scaricarlo dall'URL in PREZZI")
            return 1
    text = PROPOSTE.read_text(encoding="utf-8")
    head = [line for line in text.splitlines() if line.startswith("#") and "[listini]" not in line
            and "prezzi_listino" not in line]
    data = yaml.safe_load(text)
    for e in data["vehicles"]:
        print(apply(e, PREZZI, MANCANTI))
    head.append("# Prezzi: listini ufficiali delle case, letti a mano da scripts/prezzi_listino.py (versione e avvertenza in price.caveat):")
    head += [f"#   [listini] {f}  {hashlib.sha256((RAW / f).read_bytes()).hexdigest()}" for f in files]
    body = yaml.safe_dump({"vehicles": data["vehicles"]}, allow_unicode=True, sort_keys=False, width=120)
    PROPOSTE.write_text("\n".join(head) + "\n" + body, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
