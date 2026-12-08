# P5 – Termico o elettrico

Sito «Termico vs Elettrico» per il corso di Automazione dei sistemi elettrici di trasporto: confronta il costo
totale di possesso (TCO) di un'auto termica e di una elettrica in base a come la usi, con verdetto, confidenza e
punto di pareggio D* in km/anno. Il sito è un'applicazione **FastAPI** (non Streamlit): l'intervista con Volta,
il racconto «Come è stato calcolato», il calcolatore dettagliato e la pagina della metodologia.
La specifica di riferimento è [`docs/specifica_v4.md`](docs/specifica_v4.md).

## Installazione

Serve Python 3.10 o più recente.

```bash
python -m pip install -r requirements.txt        # sito, test e strumenti
# solo per il sito: python -m pip install -r requirements-web.txt
```

## Avvio del sito

```bash
python -m uvicorn web.app:app --reload --port 8000
```

Poi apri http://localhost:8000: la home, `/intervista` (Volta, il percorso principale), `/come-e-calcolato`
(il racconto con le formule, dopo l'intervista), `/metodologia` (formule, ipotesi, limiti e tabella dei parametri)
ed `/esperto` (il calcolatore con tutti i dati, aperto dalla modalità esperto dell'intervista).

## Test

```bash
python -m pytest                     # tutti i test
python -m pytest tests/test_ui.py    # solo il browser (serve node con Playwright; altrimenti è saltato)
```

## Verifica e file generati

```bash
python scripts/verifica_modello.py            # rifà i casi a mano, scrive docs/verifica/ e la regressione
python scripts/verifica_modello.py --check    # controlla senza scrivere: esce con 1 se qualcosa è cambiato
python scripts/dati_da_verificare.py          # docs/dati_da_verificare.md, ordinato per effetto su D*
python scripts/bibliografia.py                # docs/bibliografia.md dalle fonti dei file dei dati
python scripts/tempo_montecarlo.py            # tempi del Monte Carlo (N = 1000) e dell'intervista
python scripts/km_da_traccia.py traccia.gpx   # km e quote di strada da una traccia GPX o CSV (validazione)
python scripts/importa_catalogo.py --modello  # data/catalogo_modello.csv: le colonne del catalogo
python scripts/importa_catalogo.py auto.csv   # controlla il CSV e scrive data/catalog.yaml
```

Per **rigenerare la regressione** dopo una modifica voluta del modello: rilancia `python scripts/verifica_modello.py`
(riscrive `docs/verifica/riferimento_regressione.json`, che contiene solo i valori attesi e quelli calcolati a mano),
controlla la tabella in `docs/verifica/verifica_modello.md` e fai il commit dei due file insieme alla modifica.
Gli script di `dati_da_verificare` e `bibliografia` hanno anche `--check`, usato dai test.

## Dati

Tutti i numeri stanno in `data/parameters.yaml`, con min, base, max, fonte, data, tipo (misurato, dichiarato,
stimato, esempio) e territorio. Dove il dato reale manca il sito usa i valori d'esempio di `data/demo/` e lo dice;
l'elenco di cosa manca è in [`docs/dati_da_verificare.md`](docs/dati_da_verificare.md), le fonti in
[`docs/bibliografia.md`](docs/bibliografia.md), i crediti in [`CREDITS.md`](CREDITS.md).

## Storia del progetto

Le sezioni seguenti raccontano le versioni precedenti, compreso il primo configuratore Streamlit
(`app/streamlit_app.py`), che resta nel progetto ma non è il sito.

## Dati importati

Da `P5_dati_TCO_2026-11-17.xlsx` (17/11/2026), con fonte, data e note così come nel file:

| File | Contenuto | Stato |
|---|---|---|
| `data/parameters.yaml` | prezzi benzina e gasolio, elettricità a casa e pubblica (AC), rendimento di ricarica a casa, RC auto media, quota residua a 5 anni, distanze WLTC verificate | in uso |
| `data/territory.yaml` | tabella ACI del bollo per classe Euro, regole regionali per le elettriche, premi RC auto noti, 107 capoluoghi | per M3 |
| `data/incentives.yaml` | incentivi 2026 (nessun contributo statale disponibile al 22/10/2026) | per M3 |
| `data/climate_monthly_temp.csv` | capoluoghi; per 21 c'è solo la media annua, le medie mensili mancano | per M3 |

Ancora `null` (il configuratore li prende dai dati di prova, segnalandoli): tasso di sconto r,
rendimento della ricarica pubblica, immatricolazione, valore base della wallbox, assicurazione
dell'elettrica, bollo, manutenzione in €/km, quote residue a 3 e 8 anni. Il catalogo veicoli manca.

## Verifica del modello (piano di lavoro del 2 dicembre 2026)

`python scripts/verifica_modello.py` rifà i casi della §14.1 e del piano di lavoro con l'aritmetica scritta per
esteso e li confronta con il modello dell'intervista e con il calcolatore dettagliato. Scrive
`docs/verifica/verifica_modello.md`, con la tabella e il rapporto dei test, e il riferimento di regressione;
`docs/verifica/esito_piano_di_lavoro.md` dice cosa è stato fatto per ogni punto. Modifiche al modello:
bollo attualizzato (`road_tax_equivalent`), stato della wallbox (`wallbox_status`), tipo e territorio di ogni
parametro (`kind`, `territory`), pareggio del calcolatore dettagliato con rette parallele e radice fuori
dall'intervallo.

## Novità della specifica v4

Specifica di riferimento: [`docs/specifica_v4.md`](docs/specifica_v4.md). Resta FastAPI, con il tema blu.

- **Settimana tipo** (§9.12): alla domanda sui km si sceglie tra «Veloce», una fascia di km, e «Guidata», in cui si
  descrive la settimana. Si parte da un modello (`data/week_templates.yaml`: pendolare, smart working, famiglia,
  esco poco), si cambiano i viaggi (km per tratta, strade, giorni, andata e ritorno), si aggiungono i viaggi lunghi
  e si risponde a «Ti sei dimenticato di qualcosa?». `p5/weekly.py` (`weekly_profile_to_params`) ricava km annui,
  quote di strada e viaggio più lungo; con «forse» l'intervallo dei km si allarga (`experience.km_underestimation`).
  Con la settimana la domanda sulle strade si salta. Il grafico mostra i km per giorno e Volta commenta la sosta
  invernale.
- **Tre livelli** (§9.11): 1 il verdetto; 2 «Perché questo numero?», con ogni voce di costo che mostra formula,
  valori, fonte e data; 3 modalità esperto, con la tabella dei parametri modificabili (il calcolo si aggiorna) e i
  link alle pagine di dettaglio. Il livello di partenza dipende dalla scommessa, il pulsante «Più dettagli» sale.
- **Pagina `/metodologia`**: formule, ipotesi, tutti i parametri con min, base, max, fonte e data, gli intervalli
  dei «non so».
- **Confidenza onesta**: se nessuna grandezza è incerta la barra dice «dati insufficienti»; se dipende da valori
  di prova compare l'etichetta «esempio» (`confidence_display`).
- **Animazioni** brevi (sotto 0,5 s): Volta respira, cambia espressione con una dissolvenza, salta quando è
  sorpreso; i numeri contano fino al valore; i grafici si trasformano. Tutto spento con `prefers-reduced-motion`.
- **Niente testo interno** (§9.15): un test controlla che pagine e risposte delle API non contengano
  «milestone», «M1»…«M7», «da fare», «TODO».

Scelte rispetto alla v4:
- La sessione dal vivo per il pubblico (voti in aula) non è stata fatta: c'è solo la funzione
  `audience_aggregate` in `p5/weekly.py`, testata, pronta per una pagina futura.
- I modelli di settimana e la correzione dei km dichiarati sono ipotesi del gruppo, da validare (per esempio con
  tracce GPS).

## Metterlo online

Il file `render.yaml` nella radice della repository descrive il servizio per [Render](https://render.com):
da Render, **New → Blueprint**, si sceglie questa repository e il ramo; Render legge `render.yaml`
(`pip install -r requirements-web.txt`, avvio con uvicorn) e dà un indirizzo
`https://….onrender.com` da condividere. Nel piano gratuito il sito si addormenta dopo 15 minuti senza visite: la
prima apertura dopo una pausa richiede circa un minuto. Le richieste di report salvate in `data/richieste/` si
perdono a ogni riavvio.

## Intervista con Volta (specifica v3)

La specifica di riferimento è ora [`docs/specifica_v3.md`](docs/specifica_v3.md). Il sito ha due pagine nuove:

- **`/intervista`**: il percorso a domande con Volta (§9.3). Scommessa iniziale e livello (base o esperto) →
  scelta delle auto dal catalogo → spina dorsale fissa (km, strade, ricarica, luogo, anni) → fino a 3 domande
  adattive scelte da `next_question` (wallbox, incentivo, ricarica al lavoro, viaggi lunghi, fotovoltaico), che si
  fermano quando la confidenza supera `robust_threshold` → verdetto con intervallo, D* e confronto con la scommessa →
  puzzle «ribalta il verdetto» (`flip_requirement`) → finale con la gara (`cumulative_cost`) e il riepilogo da copiare
  o scaricare. Layout 40/60 con la colonna destra ferma, barra delle tappe con tempo stimato, un grafico per domanda,
  riepilogo con la barra di confidenza, Volta che cambia stato.
- **`/come-e-calcolato`**: la pagina a scroll (§9.6) con gli 11 passi di `export_story_json`, costruiti con i numeri
  dell'utente; nel profilo esperto mostra formule e righe min/base/max dei parametri. Lo scorrimento usa
  IntersectionObserver, senza librerie esterne.

Modello: `p5/experience.py` (confidenza, domanda successiva, ribalta il verdetto, costo cumulato, Volta, avanzamento,
fattore di temperatura, racconto) e `p5/interview.py` (dalle risposte alle variabili del modello). Le risposte non date
o «non so» restano incerte, con l'intervallo di `data/profiles.yaml` (§9.9). La scommessa resta solo nella sessione del
browser (§3.6).

Scelte rispetto alla v3:
- **Interfaccia**: l'intervista è nel sito FastAPI, non in Streamlit, su decisione del gruppo, con il tema scuro blu
  della §9.2 applicato a tutto il sito. Il configuratore Streamlit resta nel progetto.
- **Luogo**: il comune si sceglie tra i capoluoghi, ma clima, bollo e RC per territorio richiedono i dati di M3
  (temperature mensili, tabelle verificate); fino ad allora il grafico del luogo mostra l'autonomia d'inverno dal
  catalogo e lo dice. Il fattore di temperatura (§5.6) è già implementato e testato.
- **Scheda condivisibile**: testo da copiare o scaricare; il QR verso il confronto non c'è ancora.
- **Proposte da validare**: soglia di «sorpresa» (`experience.gap_surprise`) e intervalli di incertezza delle
  risposte (`profiles.yaml`, sezione `uncertainty`).
- Immagini di Volta: `data/images/volta/` con `CREDITS.md` (prompt e data di generazione da compilare).

## Il sito «Termico vs Elettrico»

Il sito pubblico del progetto, con l'aspetto delle schermate in `docs/riferimenti_design/`:
home, calcolatore, confronto, voci di costo, metodo, FAQ e richiesta di report.

```bash
python -m pip install -r requirements.txt
python -m uvicorn web.app:app --reload
```

Poi apri http://127.0.0.1:8000 nel browser.

- **Catalogo**: in cima al calcolatore si scelgono un'auto termica e una elettrica dal catalogo (schede con
  silhouette o foto locale, filtri per segmento, alimentazione e prezzo, «Suggerisci l'equivalente»). Prezzo e
  consumo si compilano da soli; il consumo è quello del catalogo per il percorso scelto (fasi WLTP per le termiche,
  consumi reali per le elettriche, §5.4), quindi si applica solo il correttivo di stagione. Per un diesel si usa il
  prezzo del gasolio. Le voci con dati mancanti restano visibili ma non si possono scegliere. Finché
  `data/catalog.yaml` è vuoto si usa il catalogo di prova, segnalato. «Inserisci a mano» torna ai campi liberi.
- **Calcolatore**: scenario di partenza (5 tipi di auto), percorso (4), stagione, km, anni e quota di ricarica
  pubblica; tariffe e tasso; tutte le voci per auto (sconto, incentivi certi nazionali, regionali e comunali,
  spese iniziali, ricavo di rivendita, consumo, manutenzione, assicurazione, parcheggi, altri costi, intervento
  straordinario); wallbox; prestito opzionale; Regione e calendario del bollo anno per anno.
- **Confronto**: TCO attualizzati, differenza, soglia di pareggio; tabella delle voci in valore attuale o nominale
  con TCO, EAC e costo per km; composizione del costo; curva del pareggio (bisezione tra 1.000 e 100.000 km/anno).
- **Calcoli**: `p5/site_model.py`, testato in `tests/test_site_model.py` sui numeri del mockup.
- **Valori iniziali**: `data/site_presets.yaml`. Prezzi dell'energia, rendimento di ricarica, RC auto, manutenzione
  annua e quote residue vengono dal file dati del 17/11/2026, con la fonte mostrata nella pagina; prezzi e consumi
  per segmento, assicurazione BEV e correttivi di percorso e stagione sono **dimostrativi**, e il sito lo dice.
- **Bollo**: per la Regione scelta il sito mostra la regola delle elettriche raccolta nel file dati (fonti
  secondarie), ma non la applica: gli importi si inseriscono anno per anno, come nel mockup.
- **Report**: la richiesta (nome, email, messaggio, simulazione) viene salvata in `data/richieste/richieste.jsonl`
  (escluso da git). **L'invio per email non è configurato.**
- **Immagine della home**: è un'illustrazione SVG del sito; la foto del mockup non è stata copiata (diritti).

Il configuratore Streamlit con il catalogo (sotto) resta disponibile.

### Pubblicare il sito online (Render)

1. Crea un account su render.com e collega GitHub.
2. *New* → *Web Service* → repository `jaco3113/stealth-`, branch `claude/funny-sagan-1mmlx6`.
3. *Root Directory*: `p5_v2` · *Runtime*: Python · *Build Command*: `pip install -r requirements-web.txt`
   · *Start Command*: `uvicorn web.app:app --host 0.0.0.0 --port $PORT` · piano *Free*.
4. Dopo la build Render dà un indirizzo `https://….onrender.com` da condividere.

Sul piano gratuito il sito si addormenta dopo un po' di inattività (la prima apertura impiega circa un minuto)
e i file scritti sul server non sono permanenti: le richieste di report salvate in `data/richieste/` si perdono
a ogni riavvio. `Procfile` e `requirements-web.txt` servono anche per Railway o servizi simili.

## Struttura

```
p5_v2/
├── docs/specifica_v2.md          # specifica di riferimento
├── data/
│   ├── catalog.yaml              # catalogo veicoli (da compilare)
│   ├── parameters.yaml           # parametri con min/base/max/source (contesto e categoria)
│   ├── profiles.yaml             # profili tipo del form («non so»): proposte da validare
│   ├── demo/                     # catalogo e parametri DI PROVA, inventati
│   └── images/                   # foto locali + CREDITS.md (da M2)
├── p5/                           # pacchetto Python
│   ├── model.py                  # formule §5.3: F, c, TCO, D*
│   ├── catalog.py                # caricamento catalogo §7 e consumi per classe di strada §5.4
│   ├── parameters.py             # parametri da YAML
│   ├── cashflow.py               # flussi anno per anno, TCO nominale e attualizzato
│   ├── analysis.py               # sensibilità, scenari, Monte Carlo, inverno, ricarica a casa (M4)
│   └── configurator.py           # dalle risposte del form ai parametri del modello (M2)
├── app/streamlit_app.py          # configuratore Streamlit (M2)
└── tests/                        # pytest, casi della §14
```

## Il configuratore (M2)

Sei passi nell'area principale, con il riepilogo sempre visibile nella barra laterale (§9):

1. **Auto**: schede con silhouette (o foto locale, se presente), nome, prezzo e alimentazione;
   filtri per segmento, alimentazione e fascia di prezzo.
2. **Versione**: scelta tra le versioni del modello, con i dati del catalogo e gli avvisi
   («consumo non distinto per tipo di strada», «dato mancante»).
3. **Il tuo uso**: km annui (fascia, numero esatto o «non so»), tipo di strade, parcheggio,
   ricarica al lavoro, viaggi lunghi.
4. **Opzioni**: wallbox, incentivo certo, anni di possesso (3/5/8), fotovoltaico, con l'effetto
   di ciascuna sul costo annuo dell'elettrica.
5. **Alternativa**: un'auto di alimentazione opposta, oppure «suggerisci l'equivalente»
   (stesso segmento, carrozzeria, prezzo più vicino).
6. **Risultato**: differenza di TCO attualizzato, pareggio D* con il suo stato e verdetto, poi tre schede:
   - *Sintesi*: TCO attualizzato e nominale, costo annuo equivalente, costo per km, F e c; costo
     cumulato anno per anno, rette F + c·km con D*, TCO per voce e per fase, tabella delle voci,
     curva D*(quota in città);
   - *Incertezza e sensibilità*: scenari favorevole, base e sfavorevole all'elettrica con il verdetto
     robusto (§10.4), tornado su ΔTCO o D* (§10.5), spider, tabella di sensibilità;
   - *Monte Carlo*: triangolari (min, base, max), probabilità che l'elettrica costi meno, istogramma;
   - *Viaggi e ricarica*: autonomia d'inverno sulla tratta più lunga (§10.6) e valore della ricarica
     a casa rispetto alla sola ricarica pubblica (§10.7);
   - *Flussi di cassa*: tabella anno per anno per ciascuna auto, con attualizzazione;
   - *Ipotesi e dati*: ogni valore usato con la sua fonte, avvisi sul catalogo, ipotesi.
   In fondo, il riepilogo da scaricare.

Scelte di M2:
- Le risposte del form diventano parametri in `p5/configurator.py`, testato a parte: l'interfaccia
  non contiene formule.
- I valori «non so» vengono da `data/profiles.yaml`. **Sono proposte dell'agente, da validare.**
- I km dei viaggi lunghi vanno in autostrada (con un tetto); il resto si divide tra città ed
  extraurbano secondo il tipo di strade.
- Valore residuo = listino × quota residua per alimentazione e anni (valori di categoria).
- Flussi di cassa (`p5/cashflow.py`): le stesse voci del modello annualizzato, anno per anno.
  Con bollo costante l'EAC coincide con F + c·km; con bollo variabile la specifica usa la media
  semplice, i flussi lo attualizzano anno per anno (differenza piccola, nulla con r = 0).
- Sensibilità, scenari, spider e Monte Carlo (`p5/analysis.py`) usano solo i parametri con un
  intervallo `min`/`max` nei file YAML; gli altri restano fissi. Per lo scenario favorevole ogni
  parametro va all'estremo che riduce ΔTCO, per lo sfavorevole a quello opposto.
- Autonomia d'inverno: consumo a −10 °C in autostrada dal catalogo, riserva `model.winter_reserve`
  (0,8 come nella specifica). La tratta più lunga è, di default, metà del viaggio lungo del passo 3.
- Valore della ricarica a casa: costo annuo dell'elettrica con la ricarica indicata rispetto a
  parcheggio in strada, senza ricarica al lavoro e senza wallbox.
- Tema in toni di blu chiaro (`.streamlit/config.toml`): blu per l'elettrica, grigio ardesia per la termica.
- Ancora assente: il comune (clima, bollo, RC auto) e la modalità Guidata, che sono M3.

## Uso della libreria

```python
from p5 import (CommonParams, VehicleParams, breakeven, breakdown, sweep_alpha,
                load_catalog, load_parameters, road_class_consumption)

params = load_parameters("data/parameters.yaml")
catalog = load_catalog("data/catalog.yaml")

cons = road_class_consumption(catalog.by_id("..."), params)   # consumi per urbano/extra/autostrada
cons.mild, cons.cold, cons.notes                               # notes: es. «consumo non distinto per tipo di strada»

common = CommonParams(r=..., T=..., adt_km=..., alpha_urban=..., alpha_extra=..., alpha_highway=...,
                      beta=..., fuel_price=..., price_home=..., price_public=...,
                      eta_home=..., eta_public=..., pv_share=0)
thermal = VehicleParams(kind="thermal", list_price=..., registration_cost=..., residual_value=...,
                        insurance=..., road_tax_schedule=..., maintenance_per_km=..., fe=cons.mild)
...
breakeven(thermal, electric, common)      # BreakevenResult(status, d_star, delta_f, delta_c)
breakdown(electric, common)               # voci in €/anno, totale, €/km
sweep_alpha(thermal, electric, common)    # curva D*(alpha_urban)
```

Gli input non validi lanciano `ValueError` con un messaggio in italiano. Un dato mancante
(`null` nel catalogo o nei parametri) lancia `MissingDataError`: il codice non lo sostituisce mai.

## Scelte di implementazione (M1)

- **Tre classi di strada.** `alpha_urban + alpha_extra + alpha_highway = 1`, altrimenti errore.
  La curva D*(α) varia la quota urbana tenendo fissa quella autostradale.
- **Bollo per anno.** `road_tax_schedule` accetta un valore costante o un valore per ciascuno dei
  T anni; F usa la media (§5.5). Le regole regionali arrivano con `territory.yaml` a M3.
- **Temperatura.** `energy_per_km` accetta già i fattori g_k per classe (default 1); il loro
  calcolo dalle temperature del comune arriva a M3. La termica non ha fattore di temperatura.
- **Fotovoltaico.** `pv_share` azzera il costo dell'energia domestica autoconsumata.
- **Catalogo.** Il caricatore valida lo schema, elenca i campi `null` di ogni voce (senza contare
  quelli che non si applicano, come il serbatoio di un'elettrica) e raggruppa le versioni per modello.
- **Consumi WLTP.** Le distanze delle fasi Low e Medium e il parametro di interpolazione
  `extra_interp` stanno in `data/parameters.yaml`, non nel codice.
- **Unici numeri nel codice:** conversioni di unità (per 100 km, Wh/km → kWh/100 km, 12 mesi),
  una tolleranza numerica e il numero predefinito di punti della curva.

## Ipotesi (da riportare nel paper)

Vedi §13 della specifica: prezzi e tariffe costanti; costi operativi costanti tranne il bollo;
assicurazione e manutenzione indipendenti da α e dai km; valore residuo indipendente dai km;
fattore di temperatura lineare tra i punti di ancoraggio e assente per la termica; consumo
extraurbano dell'elettrica interpolato tra città e 110 km/h; il fotovoltaico azzera il costo
dell'energia autoconsumata.

## Come è stato usato l'agente

*(Da completare dal gruppo con la propria esperienza; sotto, il registro dell'agente.)*

**Strumento:** Claude Code, in una sessione su questa repository.

**Prompt dati.** Specifica `P5_specifica_v2_per_claude_code.md` caricata in chat, con la richiesta
di decidere in autonomia l'impostazione ("fai tu").

**Decisioni prese dall'agente**
1. Lavorare un milestone alla volta, come chiede la specifica: per ora solo M1.
2. Nuova cartella `p5_v2/` con la struttura della §4, invece di modificare la versione precedente
   (`p5_tco/`, basata sulla prima specifica e sul report), che resta come riferimento.
3. Il catalogo v0.2 citato dalla specifica non era disponibile. Invece di ricostruirlo, l'agente ha
   scritto il caricatore secondo lo schema della §7 e un catalogo di prova con numeri inventati che
   riproduce i casi della §14.3 (7 voci, 3 elettriche, Sandero senza WLTP, Yaris con il solo combinato).
4. I dati del file del 17/11/2026 sono stati importati senza completarli: dove il file dice
   «da compilare» il valore resta `null`. Il prezzo del carburante è ora distinto tra benzina e gasolio
   (le ibride usano la benzina); per la ricarica pubblica si usa la tariffa AC.
5. M4 è stato fatto prima di M3 su richiesta del gruppo («aggiungi tutto»), per avere subito
   tutti i grafici della versione precedente.
6. M2 è partito prima di avere il catalogo v0.2, su richiesta del gruppo, usando dati di prova
   dichiarati come tali nell'interfaccia.
7. I valori di contesto (prezzi dell'energia, tasso di sconto, rendimenti) sono `null` in
   `data/parameters.yaml`: vanno compilati dal gruppo con la fonte.
8. Nomi dei campi del catalogo non specificati nel dettaglio dalla §7 (fasi WLTP
   `low/medium/high/extra_high/combined`, consumi reali `city_mild/highway_mild/...`): scelti dall'agente
   seguendo la §5.4. **Da confrontare con il file v0.2**: se i nomi differiscono, va adattato il caricatore.

**Cosa verificare o correggere a mano**
- Le distanze delle fasi WLTC (3,095 e 4,756 km) sono riportate dalla specifica con «da verificare».
- Lo schema del catalogo rispetto al file v0.2 (punto 7).
- I profili tipo in `data/profiles.yaml` (km per fascia, quote di strada, quote di ricarica).
