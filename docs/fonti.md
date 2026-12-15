# Fonti del catalogo: licenze e condizioni d'uso

Consultazione: 14 e 15 dicembre 2026. La licenza è quella letta sulla pagina ufficiale, non dedotta.
Una fonte con licenza non verificata non si usa finché il gruppo non decide. Elenco delle fonti da guardare: lista del
gruppo del 15/12/2026 (11 voci); qui le prime quattro guardate, più la pagina JRC dei dati OBFCM.

## Riepilogo: le quattro cose da registrare per ogni fonte

| Fonte | Campi di consumo presenti | Misurato o stimato | Alla presa o alla batteria | Licenza e data |
|---|---|---|---|---|
| EEA, CO₂ delle auto nuove (Reg. UE 2019/631) | Secondo la descrizione ufficiale: CO₂ NEDC e WLTP, «electricity consumption». Il consumo di carburante e le unità non sono confermati: la tabella delle colonne non si scarica | Valori di omologazione, dichiarati dal costruttore e misurati al banco | Non scritto sulla pagina. Per la procedura WLTP il consumo elettrico è dalla rete (alla presa): **da confermare** sul testo della norma | CC BY 4.0, titolare DG CLIMA, letta nei metadati della pagina, 15/12/2026 |
| EEA OBFCM, versione JRC (dati per veicolo 2021–2023) | Consumo reale da centralina per veicolo (colonne da leggere nel file di descrizione, non ancora scaricato) | Misurato a bordo (OBFCM) | Termiche e ibride; per le plug-in anche energia elettrica (da confermare sulle colonne) | CC BY 4.0, letta sulla pagina JRC, 15/12/2026 |
| RDW Open Data (Paesi Bassi) | Solo combinato: `brandstof_verbruik_gecombineerd_wltp` (l/100 km), `elektrisch_verbruik_enkel_elektrisch_wltp` (Wh/km), autonomia WLTP, NEDC combinato. **Nessun consumo urbano o extraurbano**, nessuna fase WLTP | Valori di omologazione al banco («gemeten … op een rollenbank»), riportati per targa | Non scritto nella descrizione del campo: **da confermare** | Pubblico dominio (`PUBLIC_DOMAIN` nei metadati), 15/12/2026 |
| UK VCA, Car Fuel Data | Termiche: WLTP **Low, Medium, High, Extra High** e combinato (l/100 km). Elettriche: Wh/km combinato, autonomia combinata e **autonomia in città** (km). Ibride mild e full distinte | Valori di omologazione (WLTP), dichiarati | Non scritto nel file: **da confermare** | «© Crown copyright» con rimando alla pagina dei National Archives sul riuso; la Open Government Licence non è scritta nella pagina dei download: **da confermare**, 15/12/2026 |
| OpenEV Data | — | — | — | Non verificata (vedi sotto) |
| FuelEconomy.gov (EPA) | — | — | — | Non verificata (vedi sotto) |

## EEA, CO₂ delle auto nuove (WLTP, Reg. UE 2019/631)

| Voce | Valore |
|---|---|
| URL ufficiale | https://www.eea.europa.eu/en/datahub/datahubitem-view/fa8b1229-3db6-495d-b18e-9c9b3267c02b (il vecchio indirizzo `data-and-maps/data/co2-cars-emission-12` rimanda qui) |
| Licenza | «License CC-BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Copyright holder: Directorate-General for Climate Action (DG-CLIMA).» Testo nel campo dei vincoli d'uso dei metadati della pagina. La nota legale EEA (https://www.eea.europa.eu/en/legal-notice) chiede di citare sempre la fonte e di non distorcerne il significato |
| Data | 14/12/2026 |
| Formato | CSV/TXT/SQL scaricabili da `sdi.eea.europa.eu`; interrogazione SQL da `discodata.eea.europa.eu` |
| Campi utili | Dalla descrizione ufficiale (15/12/2026): costruttore, numero di omologazione, tipo, variante, versione, marca e nome commerciale, CO₂ NEDC e WLTP, masse, passo, carreggiata, cilindrata e potenza, alimentazione, eco-innovazioni, consumo elettrico. Il consumo di carburante non è nella descrizione: va controllato nella tabella delle colonne |
| Ultima versione | Dati 2025 provvisori, pubblicati il 25/06/2026 (tabella `co2cars_2025Pv31`); pagina modificata il 25/09/2026 |
| Limiti | Solo valore combinato, niente fasi WLTP; nessun prezzo; file molto grande, da elaborare fuori dalla repository. Il 13, 14 e 15/12/2026 `discodata` e `sdi` (dove stanno i file e la tabella delle colonne) rispondono 503 «Temporary disruption to European Environment Agency online services»; la pagina su `www.eea.europa.eu` si legge |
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
| Alternativa: JRC | Pagina letta il 15/12/2026: https://data.jrc.ec.europa.eu/dataset/9528c82b-37fa-4da3-9b6b-b54eaf0ba4ac. «OBFCM real-world data from M1 vehicles», dati 2021–2023, un record per veicolo (l'ultima lettura disponibile). Licenza **CC BY 4.0** («Creative Commons Attribution 4.0 International», accesso senza registrazione). Pubblicato il 15/09/2025, modificato il 24/04/2026. Citazione: Suarez, Tansini, Ktistakis, Laverde Marin, Komnos, Pavlovic, Fontaras (2025), JRC, doi 10.2905/JRC.HYDCCWG |
| File | CSV dei veicoli e XLSX con la descrizione delle colonne, su `code.europa.eu` (host non consentito nella sessione: non scaricati) |
| Uso nel progetto | Solo per giustificare la correzione reale/omologato della termica a livello di flotta, non per il catalogo |

## FuelEconomy.gov (EPA)

| Voce | Valore |
|---|---|
| URL ufficiale | https://www.fueleconomy.gov/feg/download.shtml |
| Licenza | **Non verificata**: l'host è rifiutato dalla rete della sessione. Il documento del 13/12 indica la licenza EPA secondo data.gov |
| Data | 14/12/2026, tentativo non riuscito |
| Formato | CSV, XML |
| Campi utili | Consumo città/autostrada/combinato; per le elettriche kWh/100 miglia |
| Limiti | Solo modelli venduti negli USA; ciclo EPA, non WLTP; i consumi delle elettriche includono le perdite di ricarica (alla presa), il modello usa kWh alla batteria. Solo riferimento in colonna separata `kind: epa`, mai valore del catalogo |

## RDW Open Data (Paesi Bassi)

| Voce | Valore |
|---|---|
| URL ufficiale | https://opendata.rdw.nl/resource/m9d7-ebf2 (veicoli immatricolati) e https://opendata.rdw.nl/resource/8ys7-d773 (carburante ed emissioni) |
| Licenza | Pubblico dominio (`licenseId: PUBLIC_DOMAIN` nei metadati ufficiali dei due dataset) |
| Data | 14/12/2026 |
| Formato | API JSON (Socrata) |
| Campi utili | marca, modello, versione omologata, massa, potenza, consumo WLTP combinato, consumo elettrico WLTP in Wh/km, autonomia WLTP |
| Limiti | Registro olandese per targa: si ricavano le versioni come mediana delle auto immatricolate; niente fasi WLTP, niente batteria, niente prezzi italiani; non distingue ibride mild e full |
| Campi di consumo (letti il 15/12/2026 nei metadati del dataset 8ys7-d773) | `brandstofverbruik_gecombineerd` (NEDC), `brandstof_verbruik_gecombineerd_wltp` (l/100 km), `brandstof_verbruik_gewogen_gecombineerd_wltp` (plug-in), `elektrisch_verbruik_enkel_elektrisch_wltp` (Wh/km, per esempio 290), `actie_radius_enkel_elektrisch_wltp`, `elektrisch_verbruik_extern_opladen_wltp`. Nessun campo urbano, extraurbano o per fase WLTP, né in questo dataset né negli altri 200 dataset del portale RDW |
| Stato | Fonte del catalogo proposto (`data/catalog_proposte.yaml`, 24 auto), nell'elenco del gruppo del 15/12/2026. Strumento: `scripts/rdw_versioni.py` |

## UK, Vehicle Certification Agency: Car Fuel Data

| Voce | Valore |
|---|---|
| URL ufficiale | https://carfueldata.vehicle-certification-agency.gov.uk/downloads/default.aspx («Download latest data», file `Euro_6_latest.csv` dentro uno ZIP; archivi annuali da settembre 2021 a settembre 2026) |
| Licenza | La pagina riporta «© Crown copyright» e rimanda alla pagina dei National Archives sul riuso dell'informazione pubblica. La Open Government Licence non è nominata nella pagina; i termini della VCA sono su `www.vehicle-certification-agency.gov.uk`, host non consentito. **Da confermare** prima dell'uso |
| Avvertenza | «Whilst every effort is made to ensure that the information … is accurate, the Vehicle Certification Agency cannot accept liability for its accuracy» |
| Data | 15/12/2026; file scaricato solo per leggere le colonne, non salvato nella repository |
| Contenuto | 5.773 versioni: 1.821 termiche, 1.416 elettriche, 1.117 mild hybrid, 649 full hybrid, 716 plug-in. Date di modifica soprattutto 2025 e 2026 |
| Campi di consumo | Termiche: `WLTP Metric Low/Medium/High/Extra High/Combined` in l/100 km, presenti in 1.425 termiche su 1.771 (alcune, per esempio Golf 1.5 TSI, hanno solo il combinato). Elettriche: `wh/km` combinato (1.416 su 1.416), `Maximum range (Km)` e `Electric Range City Km` (1.317 su 1.416) |
| Cosa aggiunge al catalogo | Le fasi WLTP delle termiche, che il modello usa già (`road_class_consumption`), e per le elettriche il rapporto tra autonomia in città e combinata, da cui stimare il consumo urbano. Distingue ibride mild e full, che RDW non distingue |
| Limiti | Versioni del mercato britannico (guida a destra, allestimenti diversi); niente prezzi; alla presa o alla batteria non è scritto |
