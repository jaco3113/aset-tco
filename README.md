# P5 – Termico o elettrico

Sito «Volta» (termica o elettrica: il costo vero) per il corso di Automazione dei sistemi elettrici di trasporto. Confronta il costo
totale di possesso (TCO) di un'auto termica e di una elettrica in base a come la si usa. Dà quattro risultati:
il costo annuo di ciascuna auto, il verdetto, una confidenza e il punto di pareggio D* in km/anno.

Il sito è un'applicazione **FastAPI**. Tutti i calcoli sono nel pacchetto Python `p5/`; il browser mostra solo
i numeri che riceve dal server. La specifica di riferimento è [`docs/specifica_v4.md`](docs/specifica_v4.md).

> **Stato dei dati.** Il metodo è completo e verificato. I numeri invece sono provvisori:
> - il catalogo delle auto vere (`data/catalog.yaml`) è ancora vuoto, quindi il sito usa auto di prova inventate
>   e lo dice con un avviso;
> - 11 parametri non hanno ancora una fonte e usano un valore provvisorio, segnato nel sito.
>
> L'elenco di cosa manca è in [`docs/dati_da_verificare.md`](docs/dati_da_verificare.md).

## Avvio

Serve Python 3.10 o più recente.

```bash
python -m pip install -r requirements.txt          # sito, test e strumenti
python -m uvicorn web.app:app --reload --port 8000
```

Poi apri http://localhost:8000.

| Pagina | Contenuto |
|---|---|
| `/` | Landing: Volta e il pulsante «Inizia» verso l'intervista. |
| `/intervista` | Il percorso principale: Volta fa le domande e aggiorna costi, verdetto e confidenza a ogni risposta. |
| `/come-e-calcolato` | Lo stesso confronto passo per passo, con le formule (KaTeX) e i grafici di sensibilità. |
| `/metodologia` | Formule, ipotesi, limiti dichiarati e tabella di tutti i parametri con fonte, data e intervallo. |
| `/esperto` | Calcolatore con tutti i dati modificabili a mano. |

## Come funziona il calcolo

Per ogni auto il costo annuo è una retta nei km percorsi:

```
TCO(km) = F + c · km
```

- **F** [€/anno] è la parte fissa: svalutazione al netto dell'incentivo, assicurazione, bollo e manutenzione fissa.
  Il prezzo d'acquisto e il valore residuo sono ripartiti sugli anni con il fattore di annualità
  `a = r / (1 − (1+r)^−T)`; il bollo è attualizzato allo stesso modo.
- **c** [€/km] è il costo per km: energia più la parte della manutenzione che cresce con i km. L'energia somma
  le tre classi di strada (città, extraurbano, autostrada) con le loro quote α. Per l'elettrica il prezzo
  dell'energia è una media tra ricarica a casa e pubblica, divisa per i rendimenti di ricarica.

Il verdetto viene dal segno di Δ = TCO_E − TCO_T ai km dell'utente. Il pareggio è D* = (F_E − F_T) / (c_T − c_E),
con cinque casi possibili (`classify_breakeven`).

La **confidenza** è la quota di 1.000 scenari in cui vince la stessa auto del caso base. Gli scenari cambiano solo
i dati a cui l'utente non ha risposto: ogni dato è estratto da una distribuzione triangolare (minimo, base,
massimo). Il seme è fisso, quindi a parità di risposte il numero è sempre lo stesso. Non è una probabilità
statistica: dice quanto il verdetto resiste ai dati ancora incerti. Sopra il 90% il verdetto è considerato robusto.

Le formule complete, con simboli e unità, sono nella pagina `/metodologia`, in `p5/formulas.py` e nella specifica.

## Ipotesi del modello

- Prezzi dell'energia e tariffe costanti per tutti gli anni di possesso.
- Assicurazione e manutenzione fissa indipendenti dai km.
- Valore residuo come quota del listino: dipende dagli anni di possesso ma non dai km percorsi.
- Consumo extraurbano dell'elettrica interpolato tra città e 110 km/h.
- Fattore di temperatura lineare tra i punti di riferimento, solo per l'elettrica. Per ora non è attivo, perché
  mancano le temperature mensili dei comuni.
- Il fotovoltaico azzera il costo dell'energia autoconsumata.

I limiti dichiarati nel sito sono elencati nella pagina `/metodologia`.

## Dati

Nessun numero è scritto nel codice. Un valore che non conosciamo resta `null` e il programma lo segnala.

| File | Contenuto |
|---|---|
| `data/parameters.yaml` | Parametri di mercato e di modello. Ognuno ha min, base, max, unità, fonte, data, tipo (misurato, dichiarato, stimato) e territorio. |
| `data/demo/parameters_demo.yaml` | Valori provvisori, usati solo dove `parameters.yaml` è vuoto. |
| `data/catalog.yaml` | Catalogo delle auto vere (da compilare). Si importa da CSV con `scripts/importa_catalogo.py`. |
| `data/demo/catalog_demo.yaml` | Catalogo di prova con auto inventate, usato finché quello vero è vuoto. |
| `data/profiles.yaml` | Valori tipici e intervalli delle risposte «non so». |
| `data/week_templates.yaml` | Modelli della settimana tipo (modalità guidata). |
| `data/territory.yaml`, `data/incentives.yaml`, `data/climate_monthly_temp.csv` | Comuni, bollo, incentivi e temperature, per gli sviluppi sul territorio. |
| `data/validazione.yaml` | Risultati della settimana di prova con le tracce GPS. |

Le fonti sono raccolte in [`docs/bibliografia.md`](docs/bibliografia.md), i crediti delle immagini e delle
librerie in [`CREDITS.md`](CREDITS.md).

## Struttura

```
├── p5/                         # modello (Python, senza interfaccia)
│   ├── model.py                # formule: annualità, F, c, TCO, pareggio D* e i suoi 5 casi
│   ├── interview.py            # dalle risposte dell'intervista allo stato del calcolo
│   ├── experience.py           # confidenza, scenari, tornado, domanda successiva, racconto passo per passo
│   ├── formulas.py             # formule in LaTeX con simboli e unità (testate contro il codice)
│   ├── catalog.py              # catalogo e consumi per classe di strada
│   ├── catalog_import.py       # importazione del catalogo da CSV
│   ├── parameters.py           # lettura dei parametri
│   ├── weekly.py               # dalla settimana tipo ai km annui e alle quote di strada
│   ├── tracks.py               # tracce GPS per la validazione
│   ├── site_model.py           # calcolatore dettagliato di /esperto
│   ├── cashflow.py, analysis.py, configurator.py
├── web/                        # sito FastAPI
│   ├── app.py                  # pagine e API del calcolatore
│   ├── interview_api.py        # API dell'intervista (/api/interview)
│   └── static/                 # HTML, CSS, JavaScript; Chart.js, KaTeX e il carattere Inter (licenza OFL) inclusi nel progetto, nessun CDN
├── data/                       # tutti i dati (vedi sopra)
├── scripts/                    # verifica, file generati, importazione, tracce GPS
├── tests/                      # pytest e test dell'interfaccia con Playwright
├── docs/                       # specifiche, verifica, validazione, bibliografia, esiti
└── app/streamlit_app.py        # primo configuratore Streamlit, superato dal sito
```

## Verifica

```bash
python -m pytest                                # tutti i test
python -m pytest tests/test_ui.py               # solo l'interfaccia (serve node con Playwright, altrimenti è saltato)
python scripts/verifica_modello.py --check      # rifà i casi calcolati a mano e controlla la regressione
python scripts/dati_da_verificare.py --check    # l'elenco dei dati mancanti è aggiornato
python scripts/bibliografia.py --check          # la bibliografia è aggiornata
```

Cosa controllano i test:

- ogni formula mostrata nel sito dà lo stesso numero del codice;
- i cinque casi del pareggio;
- la confidenza è riproducibile;
- il calcolatore di `/esperto` e l'intervista danno lo stesso D* a parità di dati (`tests/test_equivalenza.py`);
- catalogo, importatore e tracce GPS;
- le pagine pubbliche non contengono testo interno.

[`docs/verifica/verifica_modello.md`](docs/verifica/verifica_modello.md) riporta i casi di prova con l'aritmetica
scritta per esteso. Dopo una modifica voluta del modello si rilancia `python scripts/verifica_modello.py` senza
`--check` e si fa il commit dei file rigenerati insieme alla modifica.

Altri strumenti:

```bash
python scripts/km_da_traccia.py traccia.gpx     # km e quote di strada da una traccia GPX o CSV
python scripts/importa_catalogo.py --modello    # scrive data/catalogo_modello.csv, il modello delle colonne
python scripts/importa_catalogo.py auto.csv     # controlla il CSV e scrive data/catalog.yaml
python scripts/rdw_versioni.py FIAT PANDA        # versioni di un modello dai dati aperti RDW (pubblico dominio):
                                                 # consumo WLTP, potenza e massa; il gruppo sceglie le righe e
                                                 # aggiunge prezzo, segmento e carrozzeria
python scripts/tempo_montecarlo.py              # tempi del Monte Carlo e dell'intervista
```

## Validazione con le tracce GPS

Il gruppo ha raccolto 4 tracce GPS (281 km, 5 e 6 dicembre 2026), confrontate con il cruscotto:

- il GPS è preciso, con uno scarto tra −0,5% e +1,6%;
- i km mancanti dipendono dalle registrazioni non avviate;
- la quota di autostrada dipende molto dalla soglia di velocità: 54% con soglia 90 km/h, 34% con 110 km/h.

Risultati e protocollo sono in [`docs/validazione/confronto_km.md`](docs/validazione/confronto_km.md).

## Pubblicazione online

`render.yaml` descrive il servizio per [Render](https://render.com): da Render, *New → Blueprint*, si sceglie
questa repository. Render installa `requirements-web.txt`, avvia uvicorn e aggiorna il sito a ogni modifica del
ramo `main`. Nel piano gratuito il sito si addormenta dopo 15 minuti senza visite: la prima apertura dopo una pausa
richiede circa un minuto.

## Raccolta dati con consenso

Dopo il verdetto l'utente può inviare le sue risposte in forma anonima, solo spuntando il consenso
(`data/privacy.yaml`: testo, conservazione di un anno, gruppi minimi di 5 persone). Non si salvano IP, posizioni né
il comune (solo la regione); il pulsante «Cancella i miei dati» elimina tutto. L'archivio è un database Postgres
indicato dalla variabile d'ambiente `DATABASE_URL` su Render (per esempio un progetto gratuito Neon); senza la
variabile la raccolta è spenta. In locale si può usare un file: `CONTRIB_SQLITE=contributi.db`. Analisi degli
esperimenti: `python scripts/analisi_esperimenti.py`.

## Documenti

| Documento | Contenuto |
|---|---|
| [`docs/specifica_v4.md`](docs/specifica_v4.md) | Specifica in vigore. Le versioni v2 e v3 sono conservate per la storia del progetto. |
| [`docs/verifica/`](docs/verifica/) | Verifica del modello, esito del piano di lavoro del 2 dicembre, tempi di calcolo. |
| [`docs/esito_completamento.md`](docs/esito_completamento.md) | Cosa è stato fatto per ogni richiesta del gruppo (4 e 8 dicembre) e cosa resta da confermare. |
| [`docs/dati_da_verificare.md`](docs/dati_da_verificare.md) | Dati mancanti o provvisori, ordinati per effetto sul pareggio. |
| [`docs/bibliografia.md`](docs/bibliografia.md) | Fonti dei dati. |

## Uso dell'agente di programmazione

Il codice è stato scritto con Claude Code, a partire dalle specifiche e dalle richieste del gruppo. Le regole
seguite sono state queste:

- nessun dato inventato presentato come reale: un dato mancante resta `null`, oppure usa un valore provvisorio
  segnato come tale;
- ogni scelta dichiarata con la sua fonte;
- test e verifica del modello superati prima di ogni aggiornamento del ramo `main`.

Le decisioni prese durante il lavoro e i punti da confermare sono registrati in `docs/esito_completamento.md` e in
`docs/verifica/esito_piano_di_lavoro.md`.
