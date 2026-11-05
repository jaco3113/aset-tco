# P5 – Termico o elettrico: specifica per l'agente di coding (v2)

Documento di specifica del progetto P5 (corso: Automazione dei sistemi elettrici di trasporto).
Il testo è in italiano, gli identificatori nel codice in inglese (snake_case).
**Sostituisce** la specifica precedente `P5_specifica_modello_costo.md`: le sue formule e i suoi test sono inclusi qui, ampliati.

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
| M2 | Configuratore web (Streamlit), modalità **Veloce**, grafici | da fare |
| M3 | Clima γ(T), territorio (bollo, RC auto), modalità **Guidata** | da fare |
| M4 | Sensibilità, verdetto robusto, controllo di fattibilità invernale, valore della ricarica a casa | da fare |
| M5 | Import GPX/CSV, modello fisico dei consumi (Livello 2), calibrazione WLTP, modalità **Precisa** | da fare |
| M6 | Estensione opzionale V2G e degradazione batteria | da fare |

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
│   └── specifica_v2.md          # questo documento
├── data/
│   ├── catalog.yaml             # catalogo veicoli (schema in sezione 7)
│   ├── parameters.yaml          # parametri comuni con min/base/max/source
│   ├── territory.yaml           # regole del bollo, RC auto per provincia, comuni
│   ├── climate_monthly_temp.csv # temperatura media mensile per comune (da compilare)
│   ├── incentives.yaml          # incentivi (da verificare su fonte ufficiale)
│   └── images/                  # foto e silhouette locali + file di crediti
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
| `maintenance_per_km` | €/km | costante |
| `fe_urban`, `fe_extra`, `fe_highway` | l/100 km (T), kWh/100 km alla batteria (E) | da catalogo, mappatura in 5.4 |

**Comuni:**

| Nome nel codice | Unità | Note |
|---|---|---|
| `r` | – | tasso di sconto |
| `T` | anni | orizzonte di possesso |
| `adt_km` | km/anno | |
| `alpha_urban`, `alpha_extra`, `alpha_highway` | – | quote di km, somma = 1 |
| `beta` | 0–1 | quota di ricarica a casa |
| `pv_share` | 0–1 | quota dell'energia domestica da fotovoltaico, default 0 |
| `fuel_price` | €/l | |
| `price_home`, `price_public` | €/kWh | |
| `eta_home`, `eta_public` | 0–1 | rendimento di ricarica (energia in batteria / energia pagata) |
| `monthly_temps` | °C (12 valori) | dal comune |
| `month_weights` | 12 valori, somma 1 | quota di km per mese, default 1/12 |

Validare: `alpha_*`, `beta`, `pv_share`, `eta_*` in [0, 1]; somma delle `alpha_*` = 1; `T > 0`; `adt_km > 0`. Altrimenti `ValueError` con messaggio leggibile.

### 5.3 Formule

**Annualità:**

```
a = r / (1 − (1+r)^(−T))        (se r = 0: a = 1/T)
```

**Costo capitale annuo (per ogni auto):**

```
P = list_price − discount + registration_cost + (wallbox_cost se E e beta > 0)

depreciation_annual = (P − residual_value / (1+r)^T) · a
incentive_annual    = incentive · a
capital_annual      = depreciation_annual − incentive_annual
```

**Costi fissi:**

```
F = capital_annual + insurance + road_tax_avg
```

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
c = energy + maintenance_per_km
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
road_tax_avg = (1/T) · Σ_{y=1..T} road_tax_y
```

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

## 9. Configuratore: flusso e interfaccia

Layout: area principale con foto e passi, **pannello di riepilogo sempre visibile** a destra (in Streamlit: `st.sidebar`).

1. **Auto:** griglia di schede con foto, nome, prezzo, etichetta di alimentazione. Filtri per segmento, alimentazione e fascia di prezzo.
2. **Versione:** chip per motore, batteria e allestimento. Il riepilogo si aggiorna a ogni scelta.
3. **Il tuo uso:** form veloce (sotto).
4. **Opzioni:** wallbox sì/no, incentivo (fascia ISEE), anni di possesso (3/5/8), fotovoltaico. Ognuna mostra l'effetto sul costo annuo.
5. **Alternativa:** altra auto dal catalogo, oppure "suggerisci l'equivalente" (stesso segmento, dimensione e fascia di prezzo).
6. **Risultato:** verdetto con intervallo, pareggio D\*, grafico, "cosa cambierebbe", pulsante condividi.

### Form veloce (8 domande, con "non so" che applica un profilo tipo)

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

### Le tre modalità

- **Veloce:** il form sopra, con i consumi del catalogo (Livello 1).
- **Guidata:** l'utente descrive viaggi tipo (per esempio "casa-lavoro 15 km, 5 giorni, soprattutto città"). Ogni tipo mappa una classe di strada e un chilometraggio, senza file.
- **Precisa:** caricamento di una traccia GPS (fase 5).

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

## 11. Dati reali e modello fisico (fase M5)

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
- Assicurazione e manutenzione non dipendono da α né dai km.
- Il valore residuo non dipende dai km (limite noto).
- Il fattore di temperatura è lineare tra i punti di ancoraggio; la termica non ha fattore di temperatura.
- Il consumo extraurbano dell'elettrica è un'interpolazione tra città e 110 km/h.
- Il fotovoltaico azzera il costo dell'energia autoconsumata (ignorando eventuali vendite).
- Una settimana di tracce non rappresenta un anno né le stagioni.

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

- **Bollo:** esenzione 5 anni poi 25%, `tax_equivalent = 120 €/anno`, `T = 6`: `road_tax_avg = 0.25·120/6 = 5.0 €/anno`. Esenzione permanente: 0.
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
- **M2:** il configuratore completa i passi 1-6 con la modalità Veloce, mostra riepilogo e grafici.
- **M3:** 14.2 passa; la scelta del comune cambia clima, bollo e RC auto.
- **M4:** intervallo, tornado, fattibilità e valore della ricarica a casa nel risultato.
- **M5:** import GPX, riepilogo da confermare, calibrazione WLTP riproducibile.
- **M6:** interruttore `z` con ricavi come intervallo.

---

## 15. Struttura suggerita del codice

- Pacchetto `p5/` con dataclass `VehicleParams`, `CommonParams`, `TerritoryProfile`.
- Funzioni pure: `annuity_factor`, `capital_cost`, `road_tax_average`, `temperature_factor`, `energy_per_km`, `fixed_costs`, `variable_cost`, `annual_tco`, `breakeven`, `breakdown`, `sweep_alpha`, `sensitivity`, `scenario_verdict`, `winter_feasibility`, `home_charging_value`.
- Caricamento dati da YAML/CSV con validazione.
- Test `pytest` che implementano la sezione 14.
- `README.md` con istruzioni d'uso e una sezione **"Come è stato usato l'agente"** (prompt dati, decisioni prese, cosa è stato corretto a mano), come richiede la consegna.

## 16. Cosa non fare

- Non inventare valori mancanti né "completare" il catalogo.
- Non usare le cifre dei test come parametri reali.
- Non incorporare immagini da siti esterni né fare scraping di EV Database.
- Non salvare dati di posizione.
- Non anticipare le fasi successive prima che i test della fase corrente passino.

---

## Appendice: dati ancora da compilare dal gruppo

- Catalogo: altri 13-17 veicoli, e per tutti massa, Cd, superficie frontale, costo di immatricolazione.
- Verifica di prezzi e kW sul configuratore delle case, e seconda fonte per i consumi.
- Valori di categoria: svalutazione per età, manutenzione per km, assicurazione.
- Temperature mensili per comune; tabella bollo (ACI) e regole regionali verificate.
- Incentivi 2026 da fonte ufficiale (requisiti, ISEE, fondi).
- Foto e silhouette con crediti e licenze.

*Nota per il gruppo (non per l'agente): prima di usare l'agente, leggere la slide "Regole di ingaggio con l'agente di coding" e rispettarla; la consegna richiede di documentare come l'agente è stato usato.*
