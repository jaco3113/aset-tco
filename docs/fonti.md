# Fonti del catalogo: licenze e condizioni d'uso

Consultazione: 14 dicembre 2026. Una riga per fonte. La licenza è quella letta sulla pagina ufficiale, non dedotta.
Una fonte con licenza non verificata non si usa finché il gruppo non decide.

## Riepilogo

| Fonte | Licenza | Stato | Si può usare? |
|---|---|---|---|
| EEA, CO₂ delle auto nuove (Reg. UE 2019/631) | CC BY 4.0, titolare DG CLIMA | Licenza verificata; file non scaricabili (servizi EEA fuori uso) | Sì, quando i file tornano disponibili |
| OpenEV Data (GitHub) | Attesa CDLA-Permissive-2.0, **non verificata** | Richiesta rifiutata dalla rete della sessione | Da decidere |
| EEA, consumi reali (OBFCM) | **Non verificata** | Pagina ufficiale non raggiungibile (servizi EEA fuori uso) | Da decidere |
| FuelEconomy.gov (EPA) | **Non verificata** | Host rifiutato dalla rete della sessione | Da decidere (solo riferimento, `kind: epa`) |
| RDW Open Data (fuori elenco, proposta) | Pubblico dominio | Licenza verificata, dati scaricabili | Solo con l'ok del gruppo |

## EEA, CO₂ delle auto nuove (WLTP, Reg. UE 2019/631)

| Voce | Valore |
|---|---|
| URL ufficiale | https://www.eea.europa.eu/en/datahub/datahubitem-view/fa8b1229-3db6-495d-b18e-9c9b3267c02b (il vecchio indirizzo `data-and-maps/data/co2-cars-emission-12` rimanda qui) |
| Licenza | «License CC-BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Copyright holder: Directorate-General for Climate Action (DG-CLIMA).» Testo nel campo dei vincoli d'uso dei metadati della pagina. La nota legale EEA (https://www.eea.europa.eu/en/legal-notice) chiede di citare sempre la fonte e di non distorcerne il significato |
| Data | 14/12/2026 |
| Formato | CSV/TXT/SQL scaricabili da `sdi.eea.europa.eu`; interrogazione SQL da `discodata.eea.europa.eu` |
| Campi utili | marca, denominazione commerciale, versione omologata, alimentazione, potenza, massa, CO₂ WLTP, consumo carburante combinato, consumo elettrico in Wh/km |
| Limiti | Solo valore combinato, niente fasi WLTP; nessun prezzo; file molto grande, da elaborare fuori dalla repository. Il 13 e il 14/12/2026 sia `discodata` sia `sdi` rispondono 503 «Temporary disruption to European Environment Agency online services» |
| Citazione richiesta | «Fonte: EEA, CO₂ emissions from new passenger cars, CC BY 4.0, © DG CLIMA» |

## OpenEV Data (GitHub)

| Voce | Valore |
|---|---|
| URL ufficiale | https://github.com/open-ev-data (indicato nel documento del 13/12: open-ev-data.github.io, file `vehicles.json`/`.csv`/`.db` nelle Releases) |
| Licenza | Attesa CDLA-Permissive-2.0 secondo il documento del 13/12. **Non confermata**: la richiesta alla pagina GitHub dell'organizzazione è stata rifiutata («sessions are bound to their configured repositories») |
| Data | 14/12/2026, tentativo non riuscito |
| Formato | JSON, CSV, SQLite (da confermare) |
| Campi utili attesi | Solo elettriche: batteria utile, massa, consumi per ciclo (WLTP, EPA), prezzo come obiettivo |
| Limiti attesi | Cd e superficie frontale assenti; numero di veicoli e prezzi da verificare sullo schema reale. Il vecchio dataset chargeprice (MIT) non è più aggiornato: non va usato |

## EEA, consumi reali (OBFCM)

| Voce | Valore |
|---|---|
| URL ufficiale | Scheda del catalogo EEA: https://sdi.eea.europa.eu/catalogue/srv/api/records/7472e340-2766-4461-b83f-d63e2d81edc7 (trovata con una ricerca, non aperta: il server risponde 503) |
| Licenza | **Non verificata**: la pagina ufficiale non è raggiungibile |
| Data | 14/12/2026, tentativo non riuscito |
| Formato | CSV (dati grezzi per veicolo e aggregati per costruttore e alimentazione), da confermare |
| Campi utili attesi | Scarto medio tra consumo reale e WLTP per costruttore e alimentazione |
| Limiti attesi | Aggregato, non per modello; non copre le elettriche. Serve solo per il parametro «reale contro WLTP» delle termiche, con `min`/`base`/`max` |
| Alternativa da valutare | Il JRC pubblica i dati OBFCM 2021–2023 per veicolo (DOI 10.2905/JRC.HYDCCWG, https://data.jrc.ec.europa.eu/dataset/9528c82b-37fa-4da3-9b6b-b54eaf0ba4ac); licenza da leggere sulla pagina, host non consentito ora |

## FuelEconomy.gov (EPA)

| Voce | Valore |
|---|---|
| URL ufficiale | https://www.fueleconomy.gov/feg/download.shtml |
| Licenza | **Non verificata**: l'host è rifiutato dalla rete della sessione. Il documento del 13/12 indica la licenza EPA secondo data.gov |
| Data | 14/12/2026, tentativo non riuscito |
| Formato | CSV, XML |
| Campi utili | Consumo città/autostrada/combinato; per le elettriche kWh/100 miglia |
| Limiti | Solo modelli venduti negli USA; ciclo EPA, non WLTP; i consumi delle elettriche includono le perdite di ricarica (alla presa), il modello usa kWh alla batteria. Solo riferimento in colonna separata `kind: epa`, mai valore del catalogo |

## RDW Open Data (fuori dall'elenco, proposta)

| Voce | Valore |
|---|---|
| URL ufficiale | https://opendata.rdw.nl/resource/m9d7-ebf2 (veicoli immatricolati) e https://opendata.rdw.nl/resource/8ys7-d773 (carburante ed emissioni) |
| Licenza | Pubblico dominio (`licenseId: PUBLIC_DOMAIN` nei metadati ufficiali dei due dataset) |
| Data | 14/12/2026 |
| Formato | API JSON (Socrata) |
| Campi utili | marca, modello, versione omologata, massa, potenza, consumo WLTP combinato, consumo elettrico WLTP in Wh/km, autonomia WLTP |
| Limiti | Registro olandese per targa: si ricavano le versioni come mediana delle auto immatricolate; niente fasi WLTP, niente batteria, niente prezzi italiani; non distingue ibride mild e full |
| Stato | Strumento già scritto (`scripts/rdw_versioni.py`). Non è tra le fonti scelte dal gruppo: si usa solo con il suo ok |
