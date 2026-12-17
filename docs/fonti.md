# Fonti del catalogo: licenze e condizioni d'uso

Consultazione: 14 e 15 dicembre 2026. La licenza è quella letta sulla pagina ufficiale, non dedotta.
Una fonte con licenza non verificata non si usa finché il gruppo non decide. Elenco delle fonti da guardare: lista del
gruppo del 15/12/2026 (11 voci); tutte e undici guardate il 15/12, più la pagina JRC dei dati OBFCM. I dati presi sono scritti in `data/catalog_proposte.yaml` da `scripts/arricchisci_catalogo.py`.

## Riepilogo: le quattro cose da registrare per ogni fonte

| Fonte | Campi di consumo presenti | Misurato o stimato | Alla presa o alla batteria | Licenza e data |
|---|---|---|---|---|
| EEA, CO₂ delle auto nuove (Reg. UE 2019/631) | Secondo la descrizione ufficiale: CO₂ NEDC e WLTP, «electricity consumption». Il consumo di carburante e le unità non sono confermati: la tabella delle colonne non si scarica | Valori di omologazione, dichiarati dal costruttore e misurati al banco | Non scritto sulla pagina. Per la procedura WLTP il consumo elettrico è dalla rete (alla presa): **da confermare** sul testo della norma | CC BY 4.0, titolare DG CLIMA, letta nei metadati della pagina, 15/12/2026 |
| EEA OBFCM, versione JRC (dati per veicolo 2021–2023) | Consumo reale da centralina per veicolo (colonne da leggere nel file di descrizione, non ancora scaricato) | Misurato a bordo (OBFCM) | Termiche e ibride; per le plug-in anche energia elettrica (da confermare sulle colonne) | CC BY 4.0, letta sulla pagina JRC, 15/12/2026 |
| RDW Open Data (Paesi Bassi) | Solo combinato: `brandstof_verbruik_gecombineerd_wltp` (l/100 km), `elektrisch_verbruik_enkel_elektrisch_wltp` (Wh/km), autonomia WLTP, NEDC combinato. **Nessun consumo urbano o extraurbano**, nessuna fase WLTP | Valori di omologazione al banco («gemeten … op een rollenbank»), riportati per targa | Non scritto nella descrizione del campo: **da confermare** | Pubblico dominio (`PUBLIC_DOMAIN` nei metadati), 15/12/2026 |
| UK VCA, Car Fuel Data | Termiche: WLTP **Low, Medium, High, Extra High** e combinato (l/100 km). Elettriche: Wh/km combinato, autonomia combinata e **autonomia in città** (km). Ibride mild e full distinte | Valori di omologazione (WLTP), dichiarati | Non scritto nel file: **da confermare** | «© Crown copyright» con rimando alla pagina dei National Archives sul riuso; la Open Government Licence non è scritta nella pagina dei download: **da confermare**, 15/12/2026 |
| OpenEV Data | Nessun consumo per strada: solo autonomia per ciclo (WLTP, EPA), batteria lorda e netta, chimica, potenza, massa | Dichiarato dal costruttore (ogni file cita la pagina ufficiale) | Non applicabile (la batteria netta è un dato tecnico) | CDLA-Permissive-2.0, letta nel file `LICENCE` della repository, 15/12/2026 |
| NRCan, Fuel consumption ratings (Canada) | Città, autostrada e combinato in l/100 km; per le elettriche kWh/100 km città, autostrada, combinato e autonomia | Misurato al banco con il ciclo canadese a 5 prove (non WLTP) | Elettriche alla presa (kWh/100 km «from the outlet») | Open Government Licence – Canada, letta sulla pagina del dataset, 15/12/2026 |
| FuelEconomy.gov (EPA) | — | — | — | Non letta: il sito risponde «Site Down for Maintenance» (503) il 15/12/2026 |
| Spritmonitor.de | — | — | — | Non letta: richiesta rifiutata (403, protezione Cloudflare) il 15/12/2026; non riprovata |
| opendata.swiss, etichetta energetica | — | — | — | Non letta: richiesta rifiutata (403) il 15/12/2026; non riprovata |
| MASE/MIMIT, Guida al risparmio di carburante | Atteso solo il combinato (CO₂ e consumo) | Omologazione | — | La pagina MIMIT si apre ma è un elenco di notizie senza file scaricabile; nessun dato preso, 15/12/2026 |
| IEEE DataPort, BMW i3 | — | — | — | Non consultata: richiede un account IEEE |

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
| URL ufficiale | https://github.com/open-ev-data/open-ev-data-dataset (sito: open-ev-data.github.io) |
| Licenza | **CDLA-Permissive-2.0**: «Community Data License Agreement - Permissive - Version 2.0», testo nel file `LICENCE` della repository. Permette uso e ridistribuzione; chiede di conservare il testo della licenza se si ridistribuiscono i dati |
| Data | 15/12/2026, commit 8edb266 (30/12/2025) |
| Formato | Un JSON per variante: `src/<marca>/<modello>/base.json`, `<anno>/<modello>.json`, `<anno>/<variante>.json`, da unire in quest'ordine |
| Campi usati | `battery.pack_capacity_kwh_net` (batteria netta) e `battery.chemistry`, scegliendo la variante con la stessa potenza RDW e l'autonomia WLTP più vicina (scarto massimo 10 %) |
| Fonte dei dati | Ogni file cita la pagina del costruttore (`sources`, tipo `oem`): sono valori dichiarati |
| Limiti | Nessun consumo per strada né a freddo; pochi prezzi (solo Tesla); varianti non sempre allineate alle versioni europee (ID.3 da 125 kW e ID.7 da 607 km mancano) |
| Stato | Usata in `scripts/arricchisci_catalogo.py` per `battery_usable_kwh` di 6 elettriche su 8 |

### Verifica B1 (16/12/2026, file del 16/12, Blocco B)

Controllo fatto sui file della repository già scaricati il 15/12 (`data/raw/openev/src.tar.gz`, commit 8edb266
del 30/12/2025, sorgenti JSON; non una release compilata). Nessun nuovo download.

- **Licenza e obblighi**: dati sotto CDLA-Permissive-2.0 (file `LICENCE`). Si possono usare, modificare e
  ridistribuire; chi ridistribuisce i dati deve allegare il testo della licenza. Il risultato di un'analisi
  (per esempio un numero nel report) non ha obblighi. La documentazione del sito del progetto è indicata come
  CC BY 4.0 (attribuzione), non letta sul testo.
- **Campi presenti** (conteggio delle occorrenze nei file):
  - autonomia omologata `range.rated[].range_km` con il ciclo `cycle`: WLTP 662, EPA 352, CLTC 309, NEDC 68,
    altro 27, JC08 3. **Solo combinata**: nessuna autonomia per città o autostrada, nessuna autonomia reale;
  - batteria `battery.pack_capacity_kwh_net` (975) e `pack_capacity_kwh_gross` (971);
  - ricarica `charging.dc.max_power_kw` (793) e `charging.ac.max_power_kw` (746), con prese e protocolli;
  - fonte del singolo file in `sources`: 1095 citazioni del costruttore (`oem`) e 94 di stampa (`press`).
- **Consumo**: **nessun campo di consumo** (né Wh/km né kWh/100 km), per nessun ciclo e né alla presa né alla
  batteria. Cercati anche nomi come `efficiency`, `consumption`, `city`, `highway`: nessuno.
- **Esito**: i valori di città e autostrada **non esistono** in OpenEV Data. Il dataset può dare solo la
  batteria netta (già usata) e l'autonomia WLTP combinata. La scelta del metodo per i consumi resta al gruppo:
  oggi il catalogo usa la stima dichiarata `stimato` con i fattori NRCan (`docs/stima_consumi_ev.md`).
- **Stop**: B2 e B3 non iniziati, in attesa dell'OK del gruppo.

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
| Licenza | **Non verificata**: il 15/12/2026 l'host è consentito ma il sito risponde 503 «Site Down for Maintenance». Non riprovato |
| Campi utili attesi | Consumo città/autostrada/combinato; per le elettriche kWh/100 miglia |
| Limiti | Solo modelli venduti negli USA; ciclo EPA, non WLTP; consumi delle elettriche alla presa. Solo riferimento, mai valore del catalogo |

## Natural Resources Canada: Fuel consumption ratings

| Voce | Valore |
|---|---|
| URL ufficiale | https://open.canada.ca/data/en/dataset/98f1a129-f628-4ce4-b24d-6f16bf24dd64 (file CSV su `natural-resources.canada.ca` e `opencanada.blob.core.windows.net`) |
| Licenza | **Open Government Licence – Canada**, indicata sulla pagina del dataset. Chiede di citare la fonte |
| Data | 15/12/2026; file salvati fuori dalla repository in `data/raw/nrcan/` (`bev.csv`, `fc2026.csv`, `fc2025.csv`) con sha256 nell'intestazione di `data/catalog_proposte.yaml` |
| Campi di consumo | Termiche e ibride: `City`, `Highway`, `Combined (L/100 km)`. Elettriche: `City`, `Highway`, `Combined (kWh/100 km)`, `Range (km)` |
| Misurato o stimato | Misurato al banco con il ciclo canadese a 5 prove (include freddo, aria condizionata e velocità alta), diverso dal WLTP |
| Alla presa o alla batteria | Elettriche alla presa |
| Abbinamenti trovati | Fiat 500e, Tesla Model 3 (Premium RWD 208 kW), Toyota Corolla Hybrid, Camry, RAV4 Hybrid, Kia Niro. Mancano ID.3, ID.7, MG4, Renault 5, Spring, e-208 |
| Uso nel progetto | Solo **riferimento nelle note** delle proposte: il ciclo non è WLTP, quindi non entra nei campi di consumo né in `real_world_wh_km` |

## Fonti non raggiungibili il 15/12/2026

| Fonte | Esito | Cosa avrebbe dato |
|---|---|---|
| Spritmonitor.de | 403 (protezione Cloudflare). Non riprovata | Consumi reali dichiarati dagli utenti; anche se raggiungibile, i termini d'uso vanno letti prima: è un database di terzi |
| opendata.swiss, etichetta energetica | 403 dal server. Non riprovata | Consumi di omologazione per il mercato svizzero |
| MASE/MIMIT, Guida al risparmio di carburante | Pagina raggiungibile, nessun file scaricabile trovato | Solo combinato e CO₂ delle auto in vendita in Italia |
| IEEE DataPort, BMW i3 | Non consultata: serve un account | Consumi misurati di una sola auto (BMW i3), utile solo come verifica |
| EEA, file CO₂ e tabella delle colonne | 503 su `sdi` e `discodata` | Combinato e consumo elettrico di tutte le auto immatricolate nell'UE |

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
| Licenza | La pagina riporta «© Crown copyright» e rimanda alla pagina dei National Archives sul riuso dell'informazione pubblica, che scrive che la licenza predefinita per la maggior parte delle informazioni in Crown copyright è la **Open Government Licence** (uso libero citando la fonte). La pagina dei termini della VCA risponde con un errore (403) il 15/12/2026. **Da confermare dal gruppo**: i dati VCA sono usati solo nelle proposte, con la fonte scritta |
| Avvertenza | «Whilst every effort is made to ensure that the information … is accurate, the Vehicle Certification Agency cannot accept liability for its accuracy» |
| Data | 15/12/2026; file salvato fuori dalla repository in `data/raw/vca/Euro_6_latest.csv` (sha256 nell'intestazione di `data/catalog_proposte.yaml`). Lo scaricamento richiede i cookie della pagina: prima `/`, poi `/downloads/download.aspx?rg=latest`, poi `/downloads/create_latest_data_csv.asp?id=6` (ZIP) |
| Contenuto | 5.773 versioni: 1.821 termiche, 1.416 elettriche, 1.117 mild hybrid, 649 full hybrid, 716 plug-in. Date di modifica soprattutto 2025 e 2026 |
| Campi di consumo | Termiche: `WLTP Metric Low/Medium/High/Extra High/Combined` in l/100 km, presenti in 1.425 termiche su 1.771 (alcune, per esempio Golf 1.5 TSI, hanno solo il combinato). Elettriche: `wh/km` combinato (1.416 su 1.416), `Maximum range (Km)` e `Electric Range City Km` (1.317 su 1.416) |
| Cosa aggiunge al catalogo | Le fasi WLTP delle termiche, che il modello usa già (`road_class_consumption`), e per le elettriche il rapporto tra autonomia in città e combinata, da cui stimare il consumo urbano. Distingue ibride mild e full, che RDW non distingue |
| Limiti | Versioni del mercato britannico (guida a destra, allestimenti diversi); niente prezzi; alla presa o alla batteria non è scritto |
| Uso nel progetto | `scripts/arricchisci_catalogo.py` copia le fasi Low, Medium, High ed Extra High (mediana delle versioni abbinate a mano) in 12 termiche su 16, solo se il combinato UK dista al più 0,6 l/100 km da quello RDW. Il combinato resta quello RDW. Mancano Golf (solo combinato nel file), 308 benzina, Superb benzina, Passat diesel, Camry e RAV4 ibride (non nel file) |

## Prezzi di listino: listini ufficiali delle case (Italia)

| Voce | Valore |
|---|---|
| Fonte | PDF dei listini pubblicati dalle case sui loro siti italiani (Volkswagen, Toyota, Kia, Hyundai, Renault, Dacia, Škoda). Nessun sito di terzi: le riviste e i siti di annunci trovati nella ricerca non sono usati |
| Licenza | Documenti pubblici delle case, consultati per leggere un prezzo; non ridistribuiti (file in `data/raw/listini/`, fuori dalla repository, con sha256 nell'intestazione di `data/catalog_proposte.yaml`) |
| Data | 15/12/2026; la data di validità di ogni listino è in `price.date` |
| Convenzione | Prezzo **chiavi in mano**: IVA 22 % e messa su strada incluse, IPT esclusa, senza promozioni né incentivi. Versione in vendita più vicina a quella RDW, allestimento di base; differenze scritte in `price.caveat` |
| Strumento | `scripts/prezzi_listino.py` (tabella `PREZZI` scritta a mano, una riga per auto con URL del PDF) |
| Trovati | 16 auto su 24. Dai listini Volkswagen anche la batteria netta di ID.3 (52 kWh) e ID.7 (77 kWh) |
| Mancanti | Fiat 500e (listino non trovato), Fiat Grande Panda (listino su `media.stellantis.com`, host non consentito), Peugeot e-208 e 308 (`peugeot.it` rifiuta lo scaricamento automatico, 403), MG4 e Tesla Model 3 (solo configuratore, nessun PDF), Dacia Sandero (PDF rimosso, 410), Toyota Camry (non in vendita in Italia) |
| Avvertenze | Alcuni listini sono del 2025 (i10, Niro, VW ID.3, ID.7, Passat): sono i più recenti pubblicati. Spring, Clio e RAV4 a listino sono di un modello più nuovo della versione RDW; Corolla solo Touring Sports; Superb benzina solo mild hybrid da 118 kW |

## Fonti dei due bias (file del 16/12)

Citate nella pagina «Come è stato calcolato», nel passo «Capita a molti», e usate per il parametro
`bias.usable_share`. Il testo del sito dice solo ciò che la sintesi del gruppo attribuisce alla fonte, senza numeri
non verificati.

**Livello di lettura.** Il 17/12 l'agente ha provato a leggere gli abstract (pagina dell'editore e Crossref): la rete
della sessione non raggiunge `www.nature.com` né `api.crossref.org`, quindi **nessuna delle tre è stata letta
dall'agente**. Il livello sotto è quello vero; titolo, rivista e DOI vanno controllati da una persona del gruppo.

| Bias | Fonte | Cosa si cita nel sito | Livello di lettura | Data |
|---|---|---|---|---|
| Autonomia | Herberz, Hahnel, Brosch 2022, *Nature Energy* (titolo e DOI da verificare) | Chi non ha guidato un'elettrica tende a sottostimare quanti dei propri viaggi l'autonomia copre | Non letta: sintesi del file del gruppo del 16/12. Il «circa 30%» del file **non** compare nel sito finché non è verificato | 17/12/2026 (tentativo non riuscito) |
| Autonomia | Franke e Krems 2013 (rivista da verificare: *Transport Policy* o *Transportation Research Part A*) | Chi guida un'elettrica usa circa l'80% dell'autonomia prima di ricaricare; base di `bias.usable_share` | Abstract secondo la nota del gruppo in `data/parameters.yaml` (16/12); l'agente non l'ha riletto | 16/12/2026 |
| Costi | Turrentine e Kurani 2007, «Car buyers and fuel economy?», *Energy Policy* 35 | Poche famiglie tengono il conto della spesa di carburante e quasi nessuna la confronta tra auto | Non letta: sintesi del file del gruppo del 16/12 | 17/12/2026 (tentativo non riuscito) |
| Seconda stima | Hutchings 2024, tesi di studente | Effetti piccoli della correzione sulle preferenze: motivo per non dare per scontato che la stima cambi | Non letta: citata nel file del 16/12; non compare nel sito | 17/12/2026 |

Da fare prima della consegna (persona del gruppo): leggere almeno abstract e risultati delle tre fonti, correggere
titolo, rivista e DOI qui sopra e nella pagina, e aggiornare il livello di lettura (abstract / testo completo).
