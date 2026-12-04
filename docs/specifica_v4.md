# P5 – Termico o elettrico: specifica per l'agente di coding (v4)

Documento di specifica del progetto P5 (corso: Automazione dei sistemi elettrici di trasporto).
Il testo è in italiano, gli identificatori nel codice in inglese (snake_case).
**Sostituisce** la v3, la v2 e la specifica `P5_specifica_modello_costo.md`. Novità della v4: **simulatore della settimana tipo** al posto del caricamento GPS per gli utenti (9.12), **tre livelli di profondità** (9.11), animazioni (9.13), **scommessa del pubblico** in tempo reale (9.14), regole di testo e di confidenza nell'interfaccia (9.15), GPS riservato alla validazione del gruppo (sezione 11), nuovi test (14.6). La v3 aveva introdotto l'intervista con Volta (sezione 9) e le funzioni `confidence`, `next_question`, `flip_requirement`, `cumulative_cost`.

**Aggiornamento del 4 dicembre 2026.** Valgono la lista di completamento del 4/12 e le modifiche segnate qui: β lato batteria, manutenzione con quota q, bollo attualizzato, stato della wallbox, tipo e territorio di ogni parametro. Il README segue il sito FastAPI, non Streamlit.

**Stack.** Nell'implementazione il gruppo ha scelto un sito **FastAPI** con frontend web, non Streamlit. I riferimenti a Streamlit in questo documento valgono come indicazioni di comportamento (layout, sticky, componenti), non come vincolo tecnico.

---

## 1. Obiettivo e prodotto

Una **web app a configuratore** che confronta il costo totale di possesso (TCO) di due auto scelte da un **catalogo**, in base all'uso dell'utente (km, tipo di strade, ricarica a casa, clima e territorio), e restituisce un **verdetto con intervallo di incertezza** e il **punto di pareggio** in km/anno.

Taglio di prodotto: strumento **indipendente e multimarca** per il banco del concessionario. L'utente sceglie le auto cliccando una scheda con foto, risponde a un form veloce, e vede il confronto.

**Cosa lo distingue da altri calcolatori**, e quindi cosa non va semplificato:
- TCO completo, **incluso il valore residuo** e il tasso di sconto;
- consumi **per tipo di strada** (urbano, extraurbano, autostrada) e per **temperatura** (stagione, città);
- **intervallo** e sensibilità, non un valore unico;
- bollo e assicurazione che dipendono dal **territorio**;
- modalità "precisa" con le **tracce GPS** reali dell'utente (fase 2).

## 2. Ambito per fasi

| Fase | Contenuto | Stato |
|---|---|---|
| M1 | Libreria del modello di costo, caricamento del catalogo, test | da fare |
| M2 | Configuratore a intervista (Streamlit): layout 40/60, spina dorsale fissa, un grafico per domanda, riepilogo, barre di avanzamento e confidenza, Volta, modalità **Veloce** | da fare |
| M3 | Clima γ(T), territorio (bollo, RC auto), modalità **Guidata** come **simulatore della settimana tipo** (9.12) | da fare |
| M4 | Sensibilità, verdetto robusto, fattibilità invernale, valore della ricarica a casa, `next_question`, `flip_requirement`, pagina a scroll, gara finale | da fare |
| M5 | **Validazione** con tracce GPS del gruppo: import GPX/CSV, modello fisico dei consumi (Livello 2), calibrazione WLTP; modalità **Precisa** per esperti solo se avanza tempo | da fare |
| M6 | Estensione opzionale V2G e degradazione batteria | da fare |
| M7 | Pagina Metodologia e fonti, animazioni, **scommessa del pubblico** in tempo reale (9.13, 9.14) | da fare |

**Lavorare un milestone alla volta.** Ogni milestone ha criteri di accettazione (sezione 14). Non anticipare le fasi successive, ma lasciare i punti di aggancio.

## 3. Principi non negoziabili

1. **Nessun numero reale scritto nel codice.** Ogni parametro sta in un file YAML con `min`, `base`, `max` e `source`.
2. **Nessun dato inventato.** Se un campo del catalogo è `null`, il modello non lo sostituisce con un valore di default silenzioso: mostra "dato mancante" e, dove serve, blocca il calcolo con un messaggio chiaro.
3. **Ipotesi visibili.** L'interfaccia mostra le ipotesi usate e l'intervallo di incertezza, non solo il numero.
4. **Funzioni pure e testate.** Il modello non dipende dall'interfaccia.
5. **Nessuna immagine incorporata da siti esterni** (niente hotlink) e nessuno scraping di database di terzi (sezione 8).
6. **Privacy:** non memorizzare posizione né file GPS; l'elaborazione avviene in sessione.

---

## 4. Dati e file

```
repo/
├── README.md                    # uso + come è stato usato l'agente (richiesto dalla consegna)
├── docs/
│   └── specifica_v3.md          # questo documento
├── data/
│   ├── catalog.yaml             # catalogo veicoli (schema in sezione 7)
│   ├── parameters.yaml          # parametri comuni con min/base/max/source
│   ├── territory.yaml           # regole del bollo, RC auto per provincia, comuni
│   ├── climate_monthly_temp.csv # temperatura media mensile per comune (da compilare)
│   ├── incentives.yaml          # incentivi (da verificare su fonte ufficiale)
│   └── images/                  # foto e silhouette locali + file di crediti
│       └── volta/               # 5 PNG della mascotte + CREDITS.md
├── p5/                          # pacchetto Python (modello, caricamento dati)
├── app/                         # interfaccia Streamlit
└── tests/                       # pytest
```

Il file `data/catalog.yaml` parte da `P5_catalogo_veicoli_v0.2.yaml` (7 voci, segmento B, parziale). Il gruppo lo estende a 20-24 veicoli.

---

## 5. Il modello di costo

### 5.1 Idea

Per ogni auto il costo annuo è una retta nei km percorsi:

```
TCO_annuo(km) = F + c · km
```

- **F** [€/anno]: costi che non dipendono dai km.
- **c** [€/km]: costi che crescono con i km. Dipende dal tipo di strade, dalla temperatura e dalla ricarica.
- L'elettrica ha F più alto e c più basso. Il punto di pareggio **D\*** è dove le rette si incrociano.

### 5.2 Input

**Per ciascuna auto** (T = termica/ibrida, E = elettrica; dal catalogo):

| Nome nel codice | Unità | Note |
|---|---|---|
| `list_price` | € | listino Italia, senza promozioni |
| `discount` | € | default 0 |
| `registration_cost` | € | immatricolazione e messa su strada |
| `wallbox_cost` | € | solo E |
| `incentive` | € | solo E; dalla fascia ISEE, default 0 |
| `residual_value` | € | valore a fine orizzonte |
| `insurance` | €/anno | da provincia e profilo |
| `road_tax_schedule` | €/anno per anno | vedi 5.5 |
| `maintenance_annual_ref` | €/anno | manutenzione annua della fonte, riferita a `maintenance_km_ref` km/anno |
| `maintenance_km_share` (q) | 0–1 | quota della manutenzione che cresce con i km; **ipotesi** 0,5, decisione del gruppo |
| `fe_urban`, `fe_extra`, `fe_highway` | l/100 km (T), kWh/100 km alla batteria (E) | da catalogo, mappatura in 5.4 |

**Comuni:**

| Nome nel codice | Unità | Note |
|---|---|---|
| `r` | – | tasso di sconto |
| `T` | anni | orizzonte di possesso |
| `adt_km` | km/anno | |
| `alpha_urban`, `alpha_extra`, `alpha_highway` | – | quote di km, somma = 1 |
| `beta` | 0–1 | quota dell'**energia lato batteria** ricaricata a casa (non dei km) |
| `pv_share` | 0–1 | quota dell'energia domestica da fotovoltaico, default 0 |
| `fuel_price` | €/l | |
| `price_home`, `price_public` | €/kWh | |
| `eta_home`, `eta_public` | 0–1 | rendimento di ricarica (energia in batteria / energia pagata) |
| `monthly_temps` | °C (12 valori) | dal comune |
| `month_weights` | 12 valori, somma 1 | quota di km per mese, default 1/12 |
| `weeks_per_year` | settimane | settimane utili per estendere la settimana tipo all'anno: `min` 44, `base` 48, `max` 52 (ipotesi, da validare) |
| `km_underestimation` | – | correzione dei km dichiarati nel simulatore (9.12): da definire con la validazione; finché non è validata `base` = 0 e `max` > 0 allarga solo l'intervallo |

Validare: `alpha_*`, `beta`, `pv_share`, `eta_*` in [0, 1]; somma delle `alpha_*` = 1; `T > 0`; `adt_km > 0`. Altrimenti `ValueError` con messaggio leggibile.

### 5.3 Formule

**Annualità:**

```
a = r / (1 − (1+r)^(−T))        (se r = 0: a = 1/T)
```

**Costo capitale annuo (per ogni auto):**

```
P = list_price − discount + registration_cost + (wallbox_cost se E, beta > 0 e wallbox da comprare)

depreciation_annual = (P − residual_value / (1+r)^T) · a
incentive_annual    = incentive · a
capital_annual      = depreciation_annual − incentive_annual
```

**Costi fissi:**

```
F = capital_annual + insurance + road_tax_eq + M_fissa
```

**Manutenzione** (aggiornamento del 4/12/2026): una parte cresce con i km, il resto è fisso.

```
M_fissa = (1 − q) · maintenance_annual_ref                       [€/anno, entra in F]
m_km    = q · maintenance_annual_ref / maintenance_km_ref        [€/km, entra in c]
```

Con q = 1 la manutenzione è tutta per km, con q = 0 tutta fissa. D\* resta in forma chiusa.

**Energia per km** (somme sulle classi di strada k ∈ {urban, extra, highway}):

```
termica:    energy_T = Σ_k alpha_k · fe_T,k / 100 · fuel_price

elettrica:  price_home_eff = (1 − pv_share) · price_home
            price_eff = beta · price_home_eff / eta_home + (1 − beta) · price_public / eta_public
            energy_E  = Σ_k alpha_k · fe_E,k · g_k / 100 · price_eff
```

dove `g_k` è il fattore di temperatura della classe k (5.6).

**Costi per km e totale:**

```
c = energy + m_km
TCO_annuo(km) = F + c · km          TCO_per_km = TCO_annuo / km
```

**Punto di pareggio:**

```
ΔF = F_E − F_T        Δc = c_T − c_E
D* = ΔF / Δc          [km/anno]
```

| Condizione | Stato | D\* |
|---|---|---|
| ΔF > 0 e Δc > 0 | `ev_cheaper_above` | ΔF/Δc |
| ΔF < 0 e Δc < 0 | `ev_cheaper_below` | ΔF/Δc |
| ΔF ≤ 0 e Δc ≥ 0 (non entrambi 0) | `ev_always_cheaper` | 0 |
| ΔF ≥ 0 e Δc ≤ 0 (non entrambi 0) | `ev_never_cheaper` | None |
| ΔF = 0 e Δc = 0 | `equal` | None |

### 5.4 Dal catalogo ai consumi per classe di strada

**Elettrica** (valori EV Database alla batteria, in Wh/km; dividere per 10 per kWh/100 km). Il valore "mite" è a 23 °C senza climatizzatore, il "freddo" a −10 °C con riscaldamento, l'autostrada a 110 km/h costanti.

```
fe_urban_mild   = real_world_wh_km.city_mild
fe_highway_mild = real_world_wh_km.highway_mild
fe_extra_mild   = fe_urban_mild + e · (fe_highway_mild − fe_urban_mild)

fe_urban_cold   = real_world_wh_km.city_cold
fe_highway_cold = real_world_wh_km.highway_cold
fe_extra_cold   = fe_urban_cold + e · (fe_highway_cold − fe_urban_cold)
```

`e` (`extra_interp`) è un parametro con `min` 0.3, `base` 0.5, `max` 0.7. Il valore a 110 km/h è un limite superiore per le strade extraurbane: l'interpolazione è un'ipotesi da dichiarare e da usare nella sensibilità.

**Termica o ibrida** (consumi WLTP per fase):

```
fe_urban   = (3.095 · low + 4.756 · medium) / 7.851      # distanze delle fasi WLTC classe 3 (da verificare)
fe_extra   = high
fe_highway = extra_high
```

Se il catalogo ha solo il consumo combinato, usarlo per tutte le classi e segnalarlo nell'interfaccia ("consumo non distinto per tipo di strada").

### 5.5 Bollo (varia con il territorio e nel tempo)

Il bollo non è costante nell'orizzonte: per le elettriche esiste un'esenzione che dipende dalla regione.

```
road_tax_eq = a(r, T) · Σ_{y=1..T} road_tax_y / (1+r)^y
```

Ogni pagamento è attualizzato all'anno in cui si paga e ripartito con il fattore di annualità, come il capitale
(aggiornamento del 4/12/2026). Con un bollo costante vale il bollo stesso; con r = 0 coincide con la media semplice
(1/T) · Σ road_tax_y, che resta solo come confronto.

Regola per le elettriche, da `territory.yaml` (fonti di stampa, **da verificare su fonte ufficiale**):

```
regione con esenzione permanente (es. Lombardia, Piemonte):  road_tax_y = 0  per ogni y
altre regioni:  road_tax_y = 0  per y ≤ exemption_years (di norma 5)
                road_tax_y = 0.25 · tax_equivalent  per y > exemption_years
```

`tax_equivalent` è il bollo di un'auto a benzina equivalente (stessa potenza in kW), da tabella dell'ACI. Per le termiche il bollo dipende da kW e classe Euro: `road_tax_y` costante.

### 5.6 Temperatura: fattore g_k

Il valore "mite" del catalogo è la base. Il fattore per classe `k` e temperatura `T_m` del mese `m`:

```
R_k = fe_k_cold / fe_k_mild                     (rapporto freddo/mite dal catalogo)

T_m ≤ 23 °C:  g_k(T_m) = 1 + (R_k − 1) · min(1, (23 − T_m) / 33)
T_m > 23 °C:  g_k(T_m) = 1 + (H − 1)  · min(1, (T_m − 23) / 12)

g_k = Σ_m month_weights[m] · g_k(T_m)
```

- `H` (`hot_factor`): fattore a 35 °C, `min` 1.0, `base` 1.12, `max` 1.20. Fonte: studio AAA 2026 (efficienza −10,4% a 35 °C, circa ×1,12), da verificare.
- L'interpolazione lineare tra 23 °C e −10 °C è un'ipotesi. Il punto a −10 °C è un caso peggiore, quindi per le città italiane il fattore reale sarà più vicino a 1.
- La termica non ha fattore di temperatura nella prima versione (dichiarato).

---

## 6. Valori di categoria e territorio

`data/territory.yaml` contiene, per provincia o comune:
- regione e regola del bollo (5.5);
- RC auto medio (premio di riferimento), con `source`. Dato noto: media nazionale 422 € (secondo trimestre 2026), e a Napoli 255 € in più che ad Aosta;
- elenco dei comuni selezionabili con la provincia.

Valori di categoria (svalutazione per età, manutenzione per km, coefficiente assicurazione) in `parameters.yaml`, per segmento, con `source`. Vanno compilati dal gruppo.

---

## 7. Schema del catalogo

`data/catalog.yaml` (vedi il file di partenza). Per ogni veicolo:

- identità: `id`, `brand`, `model`, `version`, `powertrain` (`ice_petrol`, `ice_diesel`, `ice_hybrid_mild`, `ice_hybrid_full`, `bev`), `segment`, `body_type`;
- `price`: `list_eur`, `date`, `source`, `caveat`;
- tecnici: `power_kw`, `fuel_tank_l` o `battery_usable_kwh`, `battery_chemistry`, `mass_kg`, `cd`, `frontal_area_m2`;
- consumi: `wltp_l_100km` (per fase) per le termiche; `wltp` e `real_world_wh_km` per le elettriche;
- qualità: `data_quality`, `sources`, `verified_by`;
- immagini: `image_file`, `image_credit`, `image_license` (sezione 8).

Il caricatore valida lo schema, segnala i campi `null` e distingue **modello** (foto, nome) da **versione** (prezzo, consumi): lo stesso modello può avere più versioni.

---

## 8. Foto e immagini

- Le immagini stanno **nel repository** (`data/images/`), mai collegate da siti esterni.
- Ogni immagine ha `image_credit` e `image_license` nel catalogo e una riga nel file `data/images/CREDITS.md`.
- Se manca la foto, mostrare una **silhouette** per `body_type` (citycar, berlina, SUV, ecc.).
- **Non scaricare né copiare** immagini da EV Database o da altri aggregatori. Le fonti accettabili: materiali stampa dei costruttori (verificare i termini), Wikimedia Commons con licenza libera e citazione, illustrazioni create dal gruppo.

---

## 9. Esperienza utente: intervista guidata, grafici e racconto

### 9.1 Idea in breve

Il configuratore non è un modulo da compilare ma un **percorso a domande, una per volta**, condotto da un personaggio (**Volta**, scricciolo azzurro, mascotte originale del gruppo). A ogni risposta compare nel lato destro un **grafico dedicato** a quella domanda, e un riepilogo fisso mostra il costo annuo delle due auto e la **confidenza** nel verdetto. Alla fine, una pagina a scroll ("Come è stato calcolato") racconta il modello e mette alla prova il risultato con le analisi di sensibilità.

Le tre modalità (Veloce, Guidata, Precisa) restano, ma l'intervista è il loro **front-end comune**: la modalità Veloce usa i consumi del catalogo, la Guidata è il **simulatore della settimana tipo** (9.12). La modalità Precisa con file GPS non è per gli utenti: serve al gruppo per validare (sezione 11) e può restare come funzione per esperti.

### 9.2 Layout

- **Due colonne, circa 40/60.** A sinistra: Volta con un fumetto, la domanda, i controlli (bottoni o slider), pulsanti Indietro/Avanti. A destra: il grafico della domanda corrente e, in basso a destra, il **riquadro di riepilogo** (costo annuo delle due auto, barra di confidenza).
- La colonna destra resta **ferma (sticky)** quando la sinistra si allunga (CSS `position: sticky`).
- **Barra di avanzamento a tappe** in alto, a tutta larghezza (9.5).
- Sotto una larghezza minima (tablet verticale, telefono) le colonne si **impilano**: Volta e domanda sopra, grafico sotto.
- **Tema blu** (non rosso), con questi colori (in Streamlit sarebbe `.streamlit/config.toml`; nel sito FastAPI diventano variabili CSS): `base="dark"`, `primaryColor="#3B82F6"`, `backgroundColor="#0B1220"`, `secondaryBackgroundColor="#111B2E"`, `textColor="#E6EDF7"`.

### 9.3 Flusso

0. **Scommessa.** Prima di qualsiasi dato, l'utente risponde: "Secondo te, l'elettrica conviene?" (sì / no / non so) e stima da quanti km all'anno conviene (slider). Seguono 2-3 domande per capire il livello (base o esperto): decidono se l'interfaccia mostra solo il verdetto o anche formule e fonti. La scommessa vive **solo in sessione** (principio 6).
1. **Scelta delle auto** dal catalogo (griglia con foto, filtri per segmento, alimentazione e prezzo; chip per versione). Grafico: prezzo e valore dopo N anni (barre di svalutazione).
2. **Spina dorsale fissa**, sempre nello stesso ordine: km all'anno → tipo di strade → ricarica a casa (dove parcheggia) → dove vive (comune) → anni di possesso.
3. **Domande adattive**, scelte da `next_question` (9.7): wallbox o box, incentivo (fascia ISEE), ricarica al lavoro, viaggi lunghi, fotovoltaico. Si fermano quando il verdetto è robusto (9.5).
4. **Verdetto** con intervallo, pareggio D\*, e **confronto con la scommessa** ("avevi detto 20.000 km, il pareggio è a 14.800").
5. **Puzzle "ribalta il verdetto"**: l'utente prova a far cambiare il verdetto muovendo parametri; l'app mostra la variazione minima necessaria (`flip_requirement`, 9.7).
6. **Finale**: gara animata tra le due auto (9.4) e scheda condivisibile (testo o PDF, con QR verso il confronto).
7. **Pagina "Come è stato calcolato"** (9.6).

### 9.4 Un grafico per ogni domanda

| Passo | Grafico (lato destro) | Dati dal modello |
|---|---|---|
| Auto | Prezzo di acquisto e valore dopo N anni, affiancati | `capital_cost` |
| Km all'anno | Costo per km al crescere dei km, con marcatore "tu sei qui" | `annual_tco` |
| Strade | Barra città / extraurbano / autostrada, consumo di ciascuna auto per classe | `energy_per_km` per classe |
| Ricarica a casa | Costo dell'energia, casa contro colonnina, differenza in €/mese; costo del box | `home_charging_value` |
| Luogo e stagione | Curva mensile di consumo e autonomia dell'elettrica (mappa dell'Italia facoltativa) | `temperature_factor`, `winter_feasibility` |
| Anni | Costo cumulato nel tempo con le due linee | `cumulative_cost` |
| Verdetto | Le due rette con D\*, la fascia di incertezza, il marcatore dell'utente | `breakdown`, `scenario_verdict` |
| Finale | **Gara**: le due auto avanzano in base al costo cumulato mese per mese | `cumulative_cost` |

Ogni grafico legge una funzione del modello che restituisce **solo i dati** (serie, etichette), mai il disegno. Un grafico, una funzione, un test. Se un grafico usa parametri non verificati, mostra l'etichetta **"esempio"**.

`cumulative_cost(m)`: esborso iniziale (prezzo − sconto + immatricolazione + wallbox − incentivo) più i costi di esercizio fino al mese `m` (assicurazione, bollo, energia, manutenzione), **senza sconto finanziario né valore residuo**. Restituisce anche `net_at_horizon`, che include il valore residuo a fine orizzonte. Il sorpasso "di cassa" non coincide con D\* (che usa l'annualità): va spiegato nell'interfaccia.

### 9.5 Due barre, due significati

**Avanzamento** (in alto): quanto manca al verdetto. Tappe con nome: *Auto → Km → Strade → Ricarica → Luogo → Anni → Dettagli → Verdetto*.
- Le tappe della spina dorsale sono fisse, quindi la barra è affidabile; `Dettagli` contiene da 0 a 3 domande adattive.
- Non arretra quando l'utente cambia una risposta; si può tornare a una tappa cliccandola.
- Se la confidenza supera la soglia prima della fine, la barra **salta al Verdetto** con il messaggio "Ho già abbastanza per risponderti".
- Sotto la barra, tempo stimato ("circa 20 secondi") dalle tappe rimaste.

**Confidenza** (nel riepilogo): quanto siamo sicuri del verdetto adesso.
```
confidence = frazione di N campioni in cui conviene la stessa auto del caso base
```
- Si estraggono `N = 1000` campioni (`mc_samples`, con `seed` fisso per la riproducibilità).
- Ogni parametro **già risposto** è fissato al valore dell'utente. Ogni parametro **non ancora risposto** o incerto viene estratto da una distribuzione **triangolare** con `min`, `base`, `max` da `parameters.yaml` (ipotesi da dichiarare).
- Soglia `robust_threshold` (parametro, base 0.90): sopra, il verdetto è "robusto" e l'intervista può chiudersi.
- La confidenza **non è una probabilità statistica** ma la quota di scenari plausibili in cui il verdetto non cambia: il testo dell'interfaccia deve dirlo ("conviene nel 73% degli scenari che considero plausibili").

**Volta e la coda.** La coda indica la confidenza; le immagini sono in `data/images/volta/` (`volta_incerto.png`, `volta_pensa.png`, `volta_sicuro.png`, `volta_sorpreso.png`, `volta_festa.png`, PNG con sfondo trasparente, allineati sulla base delle zampe):
```
confidence < 0.35        → incerto  (coda bassa)
0.35 ≤ confidence < 0.60 → pensa
confidence ≥ 0.60        → sicuro   (coda alta)
scommessa lontana dal risultato (soglia gap_surprise) → sorpreso
schermata finale         → festa
```
Le soglie sono parametri. Se in futuro arrivano più immagini con altezze intermedie della coda, vanno aggiunte come livelli ulteriori senza cambiare la logica.

### 9.6 Pagina a scroll "Come è stato calcolato"

Pagina di racconto: a **sinistra scorrono i passaggi** (testo breve), a **destra il grafico si costruisce** passo dopo passo. Usa i numeri **dell'utente**. Include le analisi di sensibilità.

Realizzazione: una pagina HTML con JavaScript (libreria tipo Scrollama inclusa nel repository, **senza CDN a runtime**), che legge un file JSON prodotto dal modello (`export_story_json`) e viene incorporata in Streamlit con `st.components.v1.html` (o aperta a parte). Ogni passo del JSON ha `id`, `text`, `chart` (tipo e serie) e il campo `data_quality` che attiva l'etichetta "esempio" dove serve.

Passi, in ordine:
1. Compare la retta della termica: costi fissi di partenza e pendenza per km.
2. Compare la retta dell'elettrica: parte più in alto, sale meno.
3. Le due rette si incrociano: si evidenzia **D\*** e cosa significa.
4. Il marcatore **"tu sei qui"** (km dell'utente) e il verdetto.
5. Entra l'**incentivo**: la retta dell'elettrica scende e D\* si sposta.
6. Entra la **stagione** (`g_k`): consumo mese per mese e cambio del pareggio d'inverno.
7. **Tre scenari**: la fascia di incertezza attorno alle rette (`scenario_verdict`).
8. **Sensibilità (tornado)**: ogni barra spiegata, a partire dai 5 parametri che spostano di più D\* (`sensitivity`).
9. **D\*(α)**: come cambia il pareggio con la quota di città (`sweep_alpha`).
10. **Nuvola di scenari** (Monte Carlo): i campioni e la confidenza, con la frase in 9.5.
11. **Ipotesi e fonti**: l'elenco della sezione 13 e le fonti dei parametri usati.

Nel profilo "esperto" ogni passo mostra anche la formula e la riga di `parameters.yaml` (min/base/max/fonte).

### 9.7 Funzioni nuove per l'esperienza

Pure e testate (sezione 14.5), senza dipendere dall'interfaccia:
- `confidence(state, n, seed)`: come in 9.5.
- `next_question(state)`: tra le domande non ancora risposte della parte adattiva, restituisce quella con **escursione maggiore del verdetto**: per ciascuna, differenza di `TCO_E − TCO_T` (a `adt_km`) calcolata con il parametro al suo `min` e al suo `max`, gli altri al valore corrente. Scegli il massimo; a parità, l'ordine dichiarato in `parameters.yaml`.
- `flip_requirement(state, param)`: valore del parametro a cui il verdetto cambia (soluzione chiusa, dato che il TCO è lineare in `fuel_price`, `discount`, `incentive`, `adt_km`), o `None` se non esiste.
- `cumulative_cost(state, months)`: serie per la gara e il grafico dei costi cumulati (9.4).
- `export_story_json(state)`: file per la pagina a scroll (9.6).

### 9.8 Priorità di realizzazione

- **Obbligatorio:** scommessa semplice; intervista con spina dorsale fissa, riepilogo e barre; grafici di almeno tre domande (km, ricarica a casa, anni) più quello finale; verdetto con confronto con la scommessa; pagina a scroll con tornado e scenari.
- **Obbligatorio (aggiunta v4):** simulatore della settimana tipo (9.12), regole di testo e di confidenza (9.15) e tre livelli di profondità (9.11, almeno livelli 1 e 2).
- **Importante:** `next_question` adattiva; puzzle `flip_requirement`; Volta in tutti gli stati; gara animata; scheda condivisibile.
- **Importante (v4):** animazioni (9.13); pagina Metodologia e fonti.
- **Facoltativo, solo se avanza tempo:** scommessa del pubblico in tempo reale (9.14); mappa dell'Italia per regione, nuvola Monte Carlo animata, testo libero che compila i parametri (con modello linguistico: il verdetto resta calcolato dalle formule, mai dal modello linguistico).

### 9.9 Domande del form e parametri

Le otto domande restano valide e sono distribuite tra spina dorsale e domande adattive:

| Domanda | Parametri |
|---|---|
| Dove vivi? (comune) | `monthly_temps`, bollo, RC auto |
| Quanto guidi? (fasce o slider) | `adt_km` |
| Che tipo di strade? (città / mista / extraurbano) | `alpha_*` |
| Dove parcheggi la notte? (box privato / posto condominiale / in strada) | `home_access`, `beta`, `wallbox_cost` |
| Puoi ricaricare al lavoro? | quota di `beta` |
| Viaggi lunghi? (quante volte l'anno, quanti km) | `alpha_highway`, controllo di fattibilità |
| Che auto consideri? | catalogo |
| Quanto la tieni? (3/5/8 anni) | `T` |

"Non so" applica un profilo tipo e **allarga** l'intervallo del parametro (riduce la confidenza), non lo fissa.

### 9.10 Immagini del personaggio

Le immagini di Volta sono state **generate con uno strumento di AI** (Gemini) e ritagliate dal gruppo. Il repository deve riportare **lo strumento, il prompt e la data** in `data/images/volta/CREDITS.md`, come per l'uso dell'agente di coding. Il personaggio è originale e non va confuso con personaggi o loghi esistenti.

### 9.11 Tre livelli di profondità

Un solo prodotto con tre livelli, non due versioni. L'utente parte dal primo e scende se vuole.

1. **Livello 1, predefinito:** intervista con Volta, un verdetto, pochi grafici. Nessun parametro in vista.
2. **Livello 2, "Perché questo numero?":** cliccando una voce di costo (per esempio "energia" o "svalutazione") si apre il dettaglio con formula, valori usati, **fonte e data**.
3. **Livello 3, modalità esperto:** pannello con tutti i parametri modificabili (`min`, `base`, `max`, `source`), le ipotesi (sezione 13), la sensibilità e la pagina **Metodologia e fonti** (formule, ipotesi, elenco dei parametri con fonte). Corrisponde alla vecchia schermata piena di dati, ma ordinata e aperta solo su richiesta.

La scelta del livello può partire dalla scommessa iniziale (9.3, passo 0). In ogni schermata un'azione unica ("Più dettagli") passa al livello successivo; non si perde lo stato.

### 9.12 Simulatore della settimana tipo (modalità Guidata)

Sostituisce il caricamento di una traccia GPS per gli utenti. L'utente descrive una settimana tipo; il modello ne ricava km annui, quote per tipo di strada e viaggio più lungo.

**Interfaccia.** Griglia da lunedì a domenica; tessere da aggiungere (casa-lavoro, spesa, sport, weekend fuori, viaggio lungo). Per ogni viaggio: chilometri **per tratta**, tipo di strada (quote `urban` / `extra` / `highway`), quante volte, andata e ritorno sì/no. I **viaggi lunghi** (non settimanali) si descrivono a parte: quante volte l'anno e quanti km per tratta. Si parte da **modelli già compilati** (pendolare, smart working, famiglia, esco poco), in `data/week_templates.yaml`, che l'utente modifica. I modelli sono **ipotesi del gruppo, non statistiche**, finché non hanno una fonte (per esempio indagini sulla mobilità): va scritto nella `source`.

Mentre l'utente aggiunge viaggi, il grafico a destra mostra km per giorno, quota per tipo di strada e viaggio più lungo; Volta commenta ("hai un viaggio lungo da 300 km: d'inverno serve una sosta"). Una domanda finale, **"ti sei dimenticato di qualcosa?"** (weekend, vacanze, visite), aggiunge viaggi o allarga l'intervallo dei km annui, perché le persone tendono a sottostimare i viaggi occasionali.

**Funzione.** `weekly_profile_to_params(trips, long_trips, weeks_per_year)` restituisce `adt_km`, `alpha_urban`, `alpha_extra`, `alpha_highway` e `longest_trip_km`:
```
km_week_k   = Σ_viaggi km_per_tratta · (2 se andata e ritorno) · volte_a_settimana · quota_k
km_long_k   = Σ_viaggi_lunghi km_per_tratta · (2 se andata e ritorno) · volte_l_anno · quota_k
adt_km      = weeks_per_year · Σ_k km_week_k + Σ_k km_long_k
alpha_k     = (weeks_per_year · km_week_k + km_long_k) / adt_km
longest_trip_km = il viaggio più lungo, per tratta, tra settimana tipo e viaggi lunghi
```
Con `km_underestimation` > 0 l'intervallo di `adt_km` si allarga (`min` = valore calcolato, `max` = valore · (1 + `km_underestimation`)), senza cambiare le quote.

**Validazione (il risultato da riportare nel paper).** Il gruppo traccia con il telefono una settimana vera, descrive la stessa settimana nel simulatore e **confronta** km e quote per tipo di strada. Lo scarto misura quanto sbaglia una persona nel descrivere la propria settimana e fissa `km_underestimation`.

### 9.13 Animazioni

Ogni animazione deve **spiegare qualcosa**:
- le rette si **disegnano** quando compaiono e D\* si illumina all'incrocio;
- il grafico si **trasforma** (non sparisce e ricompare) quando cambia una risposta, così si vede cosa si è spostato;
- la coda di Volta cambia altezza con una transizione morbida; piccolo movimento di attesa; salto quando sorprende;
- i numeri del riepilogo **scorrono** verso il nuovo valore;
- le barre di avanzamento si riempiono con un piccolo scatto;
- la gara finale (9.4).

Regole: transizioni sotto 0,5 secondi; nessuna animazione che ritardi la risposta; rispetto dell'impostazione di sistema **`prefers-reduced-motion`** (con riduzione del movimento: nessuna animazione, solo il risultato finale). Criterio di accettazione: con `prefers-reduced-motion` attivo nessuna animazione parte.

### 9.14 Scommessa del pubblico in tempo reale (M7, facoltativa)

Serve alla presentazione dei 30 minuti e a una mini-osservazione per il paper: il pubblico fa la scommessa (9.3, passo 0) dal telefono, e il gruppo mostra la distribuzione delle risposte accanto al verdetto.

- Il gruppo crea una **sessione** con un codice breve e un **QR**; ogni telefono apre la pagina e invia **solo due valori**: l'opinione (sì / no / non so) e la stima in km all'anno.
- Canale in tempo reale (WebSocket). Le sessioni sono **solo in memoria**, scadono dopo un tempo fisso (`session_ttl`) e non salvano alcun dato personale, né indirizzo IP, né identificativi.
- `audience_aggregate(guesses, d_star)` restituisce: conteggio per opinione, mediana delle stime, e la stima più vicina a D\*.
- **Piano B** senza rete: risposte simulate scelte dal gruppo, con l'etichetta "simulate".
- Va provata con una trentina di telefoni insieme.

### 9.15 Regole di testo e di confidenza nell'interfaccia

- **Nessun testo interno** (nomi di milestone, "da fare", frasi del tipo "arrivano con il milestone M3") visibile all'utente. Dove un dato non c'è, il messaggio dice cosa non cambia: "Per ora il comune non cambia il risultato".
- **Nessuna confidenza che sembri certa senza basi.** `confidence_display(state)` restituisce `None` (e l'interfaccia mostra "dati insufficienti") se per tutti i parametri del verdetto `min = base = max`. Quando qualunque parametro usato ha `data_quality = "esempio"`, accanto alla confidenza compare l'etichetta **"esempio"**.
- Le frasi sotto i grafici sono complete e senza parentesi di servizio (non: "(Tratta di esempio: indica i viaggi lunghi per la tua.)", ma: "Tratta di esempio. Indica i tuoi viaggi lunghi per un calcolo su misura.").
- Gli intervalli dei profili "non so" (`profiles.yaml`) sono **ipotesi dichiarate**: vanno motivati o fondati su una fonte, e riportati tra le ipotesi del paper.

---

## 10. Output e analisi

1. **Scomposizione per voce** (€/anno a `adt_km`): svalutazione, incentivo (negativo), assicurazione, bollo, energia, manutenzione, totale e €/km. Barre affiancate per le due auto.
2. **D\*** con il suo stato (5.3).
3. **Curva D\*(α)** al variare della quota urbana.
4. **Intervallo e verdetto robusto:** calcolare i due TCO in tre scenari (favorevole all'elettrica, base, sfavorevole) con i parametri impostati ai loro `min`/`max`. Verdetto: "l'elettrica conviene in tutti gli scenari", "dipende" oppure "la termica conviene in tutti gli scenari".
5. **Sensibilità a un parametro per volta:** per ogni parametro con `min`/`max`, spostamento di D\* rispetto al base, ordinato per impatto (grafico a tornado).
6. **Controllo di fattibilità invernale:**
   ```
   range_winter_km = battery_usable_kwh · 1000 / consumo_freddo_pesato [Wh/km]
   ricarica in viaggio necessaria se longest_trip_km > reserve · range_winter_km
   ```
   `reserve` = 0.8 (parametro). Il consumo freddo pesato usa le classi di strada del viaggio lungo.
7. **Valore della ricarica a casa:** differenza di TCO tra `beta` inserito e `beta = 0` (con costo wallbox), sui km dell'utente.
8. **Esportazione** del risultato (testo o PDF semplice) per il pulsante condividi.

---

## 11. Validazione con tracce GPS e modello fisico (fase M5)

**Chi lo usa.** Il caricamento di tracce GPS **non è per gli utenti**: lo fa il gruppo, per validare il simulatore della settimana (9.12) e il modello dei consumi. Protocollo: una settimana di viaggi con app GPS (GPSLogger su Android, Tracks Logger su iPhone) più i dati dei pieni della termica e del computer di bordo. La modalità Precisa per utenti esperti resta facoltativa.

**Import.** Caricare file GPX o CSV (velocità, quota, tempo). Controllare l'intervallo tra i punti (atteso circa 1 s) e i buchi, dividere i viaggi dove la sosta supera una soglia, filtrare la velocità **prima** di calcolare l'accelerazione, ricavare la pendenza da un modello digitale del terreno, classificare ogni tratto in urbano/extraurbano/autostrada (soglie di velocità o classe della strada), mostrare un riepilogo da confermare ("23 viaggi, 312 km, 41% in città").

**Modello fisico dell'elettrica**, secondo per secondo:

```
P_ruota = (½·ρ·Cd·A·v² + Crr·m·g·cosθ + m·g·sinθ + m·a) · v
P_batt  = P_ruota / η_trazione + P_aux      se P_ruota > 0
P_batt  = η_rigen · P_ruota + P_aux          se P_ruota < 0
E_batt  = ∫ P_batt dt
```

**Calibrazione:** simulare il ciclo WLTP (profilo di velocità pubblico) e regolare `η_trazione`, `η_rigen` e `P_aux` finché l'energia coincide con il consumo dichiarato; i punti "città" e "110 km/h" del catalogo servono come ulteriori ancore. Poi applicare alla traccia e correggere con g_k(T).

**Uscite:** `alpha_*`, consumo `E_batt/km` e km annui (estrapolando la settimana con un'ipotesi dichiarata). **Validazione:** confronto con il consumo misurato dai pieni della termica e con un dataset aperto di viaggi reali.

---

## 12. Estensione opzionale: V2G e degradazione (fase M6)

Interruttore `z` (0 = TCO di base, 1 = scenario V2G):

```
TCO_E(z) = TCO_E,base + z · X
X        = ΔHCE + Σ_t (C_deg,t − R_V2G,t) / (1+r)^t
C_deg,t  = V_batt · ΔSoH_t / ΔSoH_fine_vita
ΔSoH_t   = (E_scarica,t / E_nom) · δ(DoD, C-rate, chimica)
R_V2G,t  = (1 − f_agg) · s · u · r_nom
```

Il ricavo nominale `r_nom` va dato come **intervallo** (scenario pessimistico circa 0 €, base circa 100 €/anno, ottimistico circa 1500 €/anno, con le rispettive fonti), perché le stime disponibili vengono da mercati diversi. **Attenzione al doppio conteggio:** se si usa `C_deg`, il valore residuo non va ridotto una seconda volta per lo stesso consumo di batteria.

---

## 13. Ipotesi da riportare nel paper e nell'interfaccia

- Prezzi e tariffe costanti nel tempo.
- I costi operativi sono costanti negli anni (scontarli e riannualizzarli darebbe lo stesso valore), tranne il bollo.
- L'assicurazione non dipende da α né dai km. La manutenzione ha una quota q che cresce con i km (5.3), uguale su ogni tipo di strada.
- Il valore residuo non dipende dai km (limite dichiarato). Se basta cambiarlo di meno del 25% per ribaltare il verdetto, il risultato lo dice.
- β è la quota dell'energia che entra nella batteria ricaricata a casa, non la quota dei km.
- Il bollo di ogni anno è attualizzato (5.5).
- Il fattore di temperatura è lineare tra i punti di ancoraggio; la termica non ha fattore di temperatura.
- Il consumo extraurbano dell'elettrica è un'interpolazione tra città e 110 km/h.
- Il fotovoltaico azzera il costo dell'energia autoconsumata (ignorando eventuali vendite).
- Una settimana di tracce non rappresenta un anno né le stagioni.
- La settimana tipo descritta dall'utente è estesa a `weeks_per_year` settimane (ipotesi); le persone tendono a sottostimare i viaggi occasionali (`km_underestimation`).
- I modelli di settimana (`week_templates.yaml`) e gli intervalli di "non so" sono ipotesi del gruppo finché non hanno una fonte.
- La confidenza è la quota di scenari plausibili, non una probabilità statistica.

---

## 14. Test e criteri di accettazione

I numeri sono **inventati**, solo per verificare il codice. Non vanno usati come parametri del progetto.

### 14.1 Caso base (M1)

Comuni: `r = 0.01`, `T = 6`, `adt_km = 10250`, `alpha_urban = 0.5`, `alpha_extra = 0.5`, `alpha_highway = 0`, `beta = 0.9`, `pv_share = 0`, `fuel_price = 1.80`, `price_home = 0.22`, `price_public = 0.45`, `eta_home = eta_public = 1/1.1`, `monthly_temps` tutte a 23 °C (quindi `g_k = 1`), `road_tax` costante.

| | Termica | Elettrica |
|---|---|---|
| `list_price` | 20000 | 30000 |
| `wallbox_cost` | – | 1000 |
| `residual_value` | 8000 | 11000 |
| `insurance` | 600 | 650 |
| `road_tax` (anno) | 200 | 150 |
| `maintenance_per_km` | 0.040 | 0.025 |
| `fe_urban` / `fe_extra` | 7 / 5 l/100 km | 14 / 18 kWh/100 km |

Risultati attesi (tolleranza 1%):

| Grandezza | Termica | Elettrica |
|---|---|---|
| fattore `a` | 0.172548 | |
| `depreciation_annual` | ≈ 2150.6 | ≈ 3561.0 |
| `F` | ≈ 2950.6 | ≈ 4361.0 |
| `c` | ≈ 0.1480 | ≈ 0.06777 |
| TCO per km a 10250 km/anno | ≈ 0.4359 | ≈ 0.4932 |

- **D\*(α = 0.5)** ≈ 17.579 km/anno, stato `ev_cheaper_above`; a 10250 km/anno la termica costa meno.
- **D\*(α = 0)** ≈ 24.790; **D\*(α = 1)** ≈ 13.620 (con `alpha_urban` = 0 o 1 e `alpha_extra` = 1 − `alpha_urban`).
- Con `incentive = 3000` per E: `incentive_annual` ≈ 517.6 e D\*(0.5) ≈ 11.127.
- Con `r = 0`: `a = 1/6`. Con `beta = 0`: la wallbox non entra in `P`.
- Un esempio per ciascuno degli stati della tabella 5.3.

### 14.2 Bollo e temperatura (M3)

- **Bollo:** esenzione 5 anni poi 25%, `tax_equivalent = 120 €/anno`, `T = 6`: media semplice `0.25·120/6 = 5.0 €/anno`; valore attualizzato che entra in F `road_tax_eq` ≈ **4,88 €/anno** a r = 1% e ≈ **4,64 €/anno** a r = 3%. Esenzione permanente: 0.
- **Manutenzione (A1):** con q = 1 e `m_km` = 0,040 / 0,025 €/km il pareggio del caso base è 17.579; con q = 0 e manutenzione fissa a 410 e 256,25 €/anno è **19.264**. Il calcolatore dettagliato e il modello dell'intervista danno lo stesso D\*.
- **Temperatura**, con la ë-C3 Standard Range 44 kWh (città: mite 114, freddo 172 Wh/km → `R_urban` = 1.5088):
  - tutti i mesi a 23 °C: `g_urban = 1`;
  - tutti i mesi a −10 °C: `g_urban = 1.5088`;
  - sei mesi a −10 °C e sei a 23 °C: `g_urban ≈ 1.2544`.
- **Fattibilità** (ë-C3 44 kWh, 43.8 kWh utili): autonomia in inverno a 110 km/h = 43.8 / 0.243 ≈ 180 km (coerente con il valore di EV Database).

### 14.3 Catalogo (M1)

- Il caricatore legge `catalog.yaml` e restituisce 7 veicoli, di cui 3 elettrici.
- Per la Dacia Sandero (consumo WLTP `null`) il calcolo si blocca con il messaggio "consumo WLTP mancante".
- Per la Yaris, che ha solo il consumo combinato, il modello usa lo stesso valore per le tre classi e lo segnala.

### 14.4 Criteri per milestone

- **M1:** tutti i test di 14.1 e 14.3 passano; nessun numero nel codice.
- **M2:** l'intervista completa i passi 0-4 (9.3) con la modalità Veloce; layout, barre, riepilogo, Volta e almeno tre grafici funzionano; 14.5 per `confidence` e Volta passa.
- **M3:** 14.2 passa; la scelta del comune cambia clima, bollo e RC auto; il simulatore della settimana (9.12) passa i test di 14.6.
- **M4:** intervallo, tornado, fattibilità e valore della ricarica a casa nel risultato; `next_question`, `flip_requirement`, `cumulative_cost`, pagina a scroll (9.6) e il resto di 14.5 passano.
- **M5:** import GPX, riepilogo da confermare, calibrazione WLTP riproducibile; confronto tra settimana descritta e traccia reale documentato.
- **M6:** interruttore `z` con ricavi come intervallo.
- **M7:** animazioni conformi a 9.13; pagina Metodologia e fonti; scommessa del pubblico (9.14) con i test di 14.6.

### 14.5 Esperienza e analisi (M2 e M4)

Sul caso base 14.1 (numeri inventati):

- **`flip_requirement`:** per far convenire l'elettrica a 10250 km/anno servirebbe `fuel_price` ≈ **2,756 €/l** (invece di 1,80); oppure `incentive` ≈ **3408 €** (equivale a uno sconto di pari importo). Tolleranza 1%. Per `adt_km` il valore coincide con D\* ≈ 17.579.
- **`cumulative_cost`:** esborso iniziale 20000 € (T) e 31000 € (E, con wallbox). Costi di esercizio annui ≈ 2317 € (T) e ≈ 1494,6 € (E); risparmio annuo dell'elettrica ≈ 822,4 €. Il sorpasso "di cassa" cade intorno al mese **161**, cioè **oltre** l'orizzonte di 72 mesi: nell'orizzonte non c'è sorpasso. `net_at_horizon` (con valore residuo, senza sconto) ≈ 25902 € (T) e ≈ 28968 € (E).
- **`confidence`:** vale tra 0 e 1; vale **1** se per tutti i parametri `min = base = max`; con `seed` fisso il risultato è **riproducibile**; non cambia se si riordinano i parametri.
- **`next_question`:** con un solo parametro adattivo non risposto restituisce quello; con più parametri restituisce quello con escursione di `TCO_E − TCO_T` maggiore (test con valori scelti a mano).
- **Volta:** `confidence = 0.2 → incerto`, `0.5 → pensa`, `0.9 → sicuro`; con `gap_surprise` superato → `sorpreso`.
- **Avanzamento:** non diminuisce dopo la modifica di una risposta; salta al Verdetto se `confidence ≥ robust_threshold`.
- **Storia (`export_story_json`):** il JSON contiene i passi 1-11 della sezione 9.6; ogni numero mostrato coincide con quello del modello (nessun valore scritto a mano).

### 14.6 Settimana tipo, confidenza e pubblico (v4)

Numeri inventati, calcolati a mano, con `weeks_per_year = 48`:

- **`weekly_profile_to_params`:** viaggi: casa-lavoro 15 km a tratta, 5 volte a settimana, andata e ritorno, 80% `urban` e 20% `extra`; weekend 40 km a tratta, 1 volta, andata e ritorno, tutto `extra`; 4 viaggi lunghi l'anno da 300 km a tratta, andata e ritorno, tutto `highway`.
  - settimana: `urban` 120 km, `extra` 30 + 80 = 110 km;
  - annuo: `urban` 5760, `extra` 5280, `highway` 4 · 600 = 2400; **`adt_km` = 13440**;
  - quote: `alpha_urban` ≈ 0.4286, `alpha_extra` ≈ 0.3929, `alpha_highway` ≈ 0.1786 (somma 1);
  - `longest_trip_km` = 300.
- **`km_underestimation`:** con valore 0.10, `max` di `adt_km` = 14784 e `min` = 13440; le quote non cambiano. Con valore 0 l'intervallo si riduce al valore calcolato.
- **`confidence_display`:** restituisce `None` se `min = base = max` per tutti i parametri del verdetto; con almeno un parametro con intervallo restituisce un numero tra 0 e 1; con un parametro con `data_quality = "esempio"` il risultato porta il flag `example = True`.
- **`audience_aggregate`:** per 5 stime `[10000, 15000, 18000, 25000, 12000]` km e `d_star = 17579`: mediana **15000**, stima più vicina **18000** (scarto 421). Con opinioni `[sì, sì, no, sì, no]`: sì 3, no 2.
- **Privacy della sessione pubblico:** dopo `session_ttl` la sessione non esiste più e non resta alcun dato in memoria o su disco.
- **Animazioni:** con `prefers-reduced-motion` attivo, nessuna animazione parte (test dell'interfaccia).
- **Testo interno:** nessuna stringa dell'interfaccia contiene "milestone", "M1"-"M7", "da fare" o "TODO" (test su tutte le schermate).

---

## 15. Struttura suggerita del codice

- Pacchetto `p5/` con dataclass `VehicleParams`, `CommonParams`, `TerritoryProfile`.
- Funzioni pure: `annuity_factor`, `capital_cost`, `road_tax_average`, `temperature_factor`, `energy_per_km`, `fixed_costs`, `variable_cost`, `annual_tco`, `breakeven`, `breakdown`, `sweep_alpha`, `sensitivity`, `scenario_verdict`, `winter_feasibility`, `home_charging_value`, `confidence`, `next_question`, `flip_requirement`, `cumulative_cost`, `export_story_json`, `weekly_profile_to_params`, `confidence_display`, `audience_aggregate`.
- Caricamento dati da YAML/CSV con validazione.
- Test `pytest` che implementano la sezione 14.
- `README.md` con istruzioni d'uso e una sezione **"Come è stato usato l'agente"** (prompt dati, decisioni prese, cosa è stato corretto a mano), come richiede la consegna.

## 16. Cosa non fare

- Non inventare valori mancanti né "completare" il catalogo.
- Non usare le cifre dei test come parametri reali.
- Non incorporare immagini da siti esterni né fare scraping di EV Database.
- Non mostrare all'utente testo interno o confidenze non motivate (9.15).
- Non salvare dati di posizione né le risposte della scommessa fuori dalla sessione.
- Non scrivere nell'interfaccia numeri che il modello non ha calcolato; non lasciare che un modello linguistico decida il verdetto.
- Non anticipare le fasi successive prima che i test della fase corrente passino.

---

## Appendice: dati ancora da compilare dal gruppo

- Catalogo: altri 13-17 veicoli, e per tutti massa, Cd, superficie frontale, costo di immatricolazione.
- Verifica di prezzi e kW sul configuratore delle case, e seconda fonte per i consumi.
- Valori di categoria: svalutazione per età, manutenzione per km, assicurazione.
- Temperature mensili per comune; tabella bollo (ACI) e regole regionali verificate.
- Incentivi 2026 da fonte ufficiale (requisiti, ISEE, fondi).
- Foto e silhouette con crediti e licenze.
- Modelli di settimana (`week_templates.yaml`): valori e fonti; intervalli di "non so" (`profiles.yaml`).
- Volta: altre immagini con altezze intermedie della coda (stesso corpo in tutte le pose) e `CREDITS.md` con strumento, prompt e data.

*Nota per il gruppo (non per l'agente): prima di usare l'agente, leggere la slide "Regole di ingaggio con l'agente di coding" e rispettarla; la consegna richiede di documentare come l'agente è stato usato.*
