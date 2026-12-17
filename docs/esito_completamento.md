# Esito della lista per completare il sito (4 dicembre 2026)

Una riga per punto della lista: stato, prova e cosa resta da decidere. «Fatto» vuol dire con un test o un file
che lo dimostra; «del gruppo» vuol dire che serve un dato o una scelta che l'agente non può inventare.
Il punto di partenza è in [`audit_completamento.md`](audit_completamento.md).

Ultima esecuzione: `python -m pytest` → tutti i test passati (1 saltato: il catalogo vero, ancora vuoto);
`python scripts/verifica_modello.py --check` → «regressione: nessuna differenza». Rapporto completo in
[`verifica/verifica_modello.md`](verifica/verifica_modello.md).

Tutto è sul ramo `claude/funny-sagan-1mmlx6`. **Render pubblica `main`**: il sito online cambierà solo dopo
l'unione del ramo in `main`, che è una scelta del gruppo.

## A. Modello

| Punto | Stato | Prova |
|---|---|---|
| A1 Manutenzione con quota q | fatto | `maintenance_split` in `p5/model.py`; `tests/test_model.py`: q = 1 → D* 17.579, q = 0 → 19.264, q sposta D* |
| A2 Un solo modello | fatto | il calcolatore dettagliato usa la stessa formula D* = ΔF/Δc e `classify_breakeven`; `tests/test_equivalenza.py` (5 casi, stesso stato, D* ed EAC) |
| A3 Regressione contro valori indipendenti | fatto | `scripts/verifica_modello.py` ricalcola a mano; il riferimento contiene solo valori attesi e a mano; `tests/test_verifica.py` |
| A4 Limite del valore residuo nel risultato | fatto | `residual_sensitivity`, nota nel verdetto quando basta cambiare il residuo di meno del 25%; `test_residual_sensitivity` |
| A5 Specifica aggiornata | fatto | `docs/specifica_v4.md`: β, q, bollo attualizzato, un solo pareggio |

## B. Intervista e Volta

| Punto | Stato | Prova |
|---|---|---|
| B1 Confidenza vicino a Volta | fatto | `#volta-conf`; senza intervalli «ancora nessuna incertezza dichiarata»; segno «esempio»; `test_keyboard_and_confidence` |
| B2 «Ho già la risposta per te» | fatto | `volta_logic.js`: compare a 0,90, sparisce sotto 0,88, una volta per sessione; `tests/test_volta_logic.py`, `test_ready_bubble_hidden_when_confidence_low` |
| B3 Spiegazione della confidenza | fatto | `confidence_explanation` e `confidence_drivers`; `test_confidence_explanation` |
| B4 Fumetto di avanzamento | fatto | `remainingQuestions`, `progressSentence`; `test_remaining_questions`, `test_week_and_progress` |
| B5 Animazione di Volta | livello A fatto | respiro e inclinazione in CSS, ferme con movimento ridotto (`test_reduced_motion_stops_animations`). **Livello B (coda e corpo animati a parte) richiede immagini separate di coda e corpo: del gruppo** |
| B6 La scommessa non cambia il calcolo | fatto | test che confronta il verdetto con e senza scommessa in `tests/test_interview.py` |
| B7 Coppia d'esempio | fatto | `suggested_pair`: Prova SUV benzina e Prova elettrica A, D* ≈ 11.948 km con km tipici 11.500, confidenza ≈ 0,23 |
| B8 Settimana tipo | fatto | `p5/weekly.py`, `tests/test_weekly.py` (casi 14.6), interfaccia Guidata provata nel browser |

## C. Risultato

| Punto | Stato | Prova |
|---|---|---|
| C1 Pagina a scroll | fatto | 13 passi: rette, pareggio, tu sei qui, incentivo, stagione, scenari, tornado, D*(α), nuvola con ciò che muove la confidenza, costo cumulato, cosa cambierebbe il verdetto, ipotesi; `test_story_sections_c1`; tutti i grafici disegnati senza errori nel browser |
| C2 Cinque stati del pareggio | fatto | `breakeven_sentence`: una frase per stato, usata nel passo 3; `test_breakeven_sentence_five_states`; nel calcolatore dettagliato `breakevenSentence` |
| C3 Monte Carlo | fatto | N = 1000, triangolare, seme 1, soglia 0,90; tempi in [`verifica/tempi.md`](verifica/tempi.md): confidenza ≈ 0,05 s, intervista ≈ 0,13 s, con racconto ≈ 0,22 s |
| C4 Tornado | fatto | durata 4–10 anni e tasso 0–6% come scenari (`experience.scenario_years`, `scenario_rate`); energia, km, residuo, consumo, β, q; le variabili senza intervallo sono dichiarate sotto il grafico; `test_tornado_scenarios_c4` |
| C5 Veloce e Guidata | fatto | cambiare modo mette da parte le risposte e le ritrova; `test_mode_switch_keeps_week` nel browser |
| C6 Coerenza dell'esportazione | fatto | il racconto usa N = 1000 e lo stesso seme del riepilogo (prima 400); `test_story_coherent_with_summary_c6` |

## D. Dati

| Punto | Stato | Prova |
|---|---|---|
| D1 Parametri completi | fatto per la struttura | tipo «esempio» aggiunto; [`dati_da_verificare.md`](dati_da_verificare.md) generato e ordinato per effetto su D*; `test_dati_da_verificare_up_to_date`. **I valori mancanti sono del gruppo** (primo per effetto: assicurazione dell'elettrica, 2.564 km) |
| D2 Catalogo 20–24 auto | del gruppo | `data/catalog.yaml` è vuoto e il file `P5_catalogo_veicoli_v0.2.yaml` non è nel repository: nessun dato inventato. Il sito usa il catalogo di prova e lo dice |
| D3 Territorio e stagione | parziale, del gruppo | `temperature_factor` testato sui casi 14.2; ogni parametro ha `territory`. Le temperature mensili dei comuni mancano in `climate_monthly_temp.csv`: il passo «stagione» lo dichiara |
| D4 Bibliografia | fatto | [`bibliografia.md`](bibliografia.md) generata dalle fonti dei file dei dati; `test_bibliografia_up_to_date` |

## E. Pagine

| Punto | Stato | Prova |
|---|---|---|
| E1 Metodologia con limiti dichiarati | fatto | sezione «Limiti dichiarati»: residuo senza km, coefficienti non calibrati, settimane l'anno, q, numeri d'esempio, con i valori letti da `parameters.yaml`; `test_methodology_declared_limits_e1` |
| E2 CREDITS.md | fatto, con una voce del gruppo | [`../CREDITS.md`](../CREDITS.md): librerie e licenze, caratteri, dati. **Autore e licenza delle immagini di Volta: del gruppo** |
| E3 README | fatto | installazione, avvio FastAPI, test, rigenerazione della regressione, script generati |
| E4 «esempio» e «da verificare» nell'interfaccia | fatto | `needs_check` in `p5/parameters.py`; segni in Metodologia e nel pannello esperto; `test_ui_flags_to_check_e4`, `test_needs_check_e4` |

## F. Validazione

| Punto | Stato | Prova |
|---|---|---|
| F1 Script GPX/CSV | fatto | `scripts/km_da_traccia.py` e `p5/tracks.py`; `tests/test_tracks.py` con tracce sintetiche calcolate a mano |
| F2 Tabella di confronto | pronta, da compilare | [`validazione/confronto_km.md`](validazione/confronto_km.md): procedura e tabella vuota. **Le tracce vere sono del gruppo** |
| F3 `km_underestimation` | fatto | resta ipotesi con base 0 finché la tabella è vuota; `test_km_underestimation_stays_hypothesis_f3` |
| F4 Consumi da tracce | non fatto | facoltativo |

## G. Qualità

| Punto | Stato | Prova |
|---|---|---|
| G1 Test e rapporto | fatto | rapporto in `verifica/verifica_modello.md` |
| G2 Nessun testo interno | fatto | controllo su ogni schermata visualizzata nel browser (`test_no_internal_text_on_screens`) e su HTML, JS e API |
| G3 Accessibilità | fatto | tastiera, movimento ridotto, nomi di campi e pulsanti, testo alternativo, lingua (`test_accessibility_names_and_alt`); contrasto WCAG ≥ 4,5:1 (`tests/test_contrast.py`). Corretto il testo bianco sul blu chiaro (3,7:1): pulsanti e scelte attive ora su `#2563EB` (5,2:1) |
| G4 Privacy della scommessa del pubblico | non applicabile | la scommessa del pubblico (H) non c'è |
| G5 Deploy | fatto | avvio da zero con Python 3.12 e solo `requirements-web.txt`, come su Render: tutte le pagine e le API rispondono 200 |
| G6 `--check` | fatto | `python scripts/verifica_modello.py --check` → nessuna differenza |

## H. Facoltativi

Scommessa del pubblico, V2G e modalità Precisa: non fatti.

## Decisioni lasciate al gruppo (§9 della lista)

Valori provvisori in uso, ognuno segnato «ipotesi» o «da verificare» nel sito:

| Decisione | Valore provvisorio | Dove |
|---|---|---|
| Quota q della manutenzione legata ai km | 0,5, intervallo 0–1 | `category.maintenance_km_share` |
| Km a cui si riferisce la manutenzione annua | 12.000, intervallo 10.000–15.000 | `category.maintenance_km_ref` |
| Valore residuo | resta un limite dichiarato, non dipende dai km | Metodologia, nota nel verdetto |
| Soglia di sorpresa della scommessa | 50% | `experience.gap_surprise` |
| Intervalli di `profiles.yaml` | «da validare» | `data/profiles.yaml` |
| Sottostima dei km | 0 (massimo 20%) | `experience.km_underestimation`, da fissare con F2 |
| Soglie di velocità per le tracce | città ≤ 50 km/h, autostrada > 110 km/h | `validation.*`, nuove, ipotesi |
| Soglia del residuo che conta | 25% | `experience.residual_sensitive_share` |
| Unione in `main` per pubblicare su Render | — | ramo `claude/funny-sagan-1mmlx6` |

---

# Modifiche richieste dal gruppo (8 dicembre 2026)

Sul ramo `claude/funny-sagan-1mmlx6`; **non ancora unite in `main`**, quindi non ancora su Render.
Ultima esecuzione: tutti i test passati (1 saltato: il catalogo vero, vuoto); `verifica_modello.py --check` →
nessuna differenza. Nessun numero del modello è cambiato per i punti 1, 2, 3, 6 e 7.

| Punto | Stato | Prova |
|---|---|---|
| 1 Formule e unità nella pagina a scroll | fatto | KaTeX 0.16.11 nel repository (nessun CDN); `p5/formulas.py`: 15 formule, ogni simbolo con significato e unità, e per ogni passo cosa entra, cosa esce e perché. `tests/test_formulas.py` valuta ogni formula con i nomi del codice e la confronta con la funzione del modello; `test_story_formulas_rendered_locally` controlla nel browser che siano disegnate e che nessuna richiesta esca dal sito |
| 2 Selettore dei km | fatto | valore grande con unità («23.500 km/anno»), cursore e traccia più visibili, estremi etichettati, segno del profilo tipo. `test_km_slider_value_enters_calculation` (il valore scelto è `adt_km` del calcolo), `test_km_slider_on_phone` (375 px, nessuna sovrapposizione). **Segno «media italiana»: manca una fonte**, il parametro `experience.km_reference_it` è vuoto e il segno compare quando sarà compilato |
| 3 Immagine della home | segnaposto | Volta tolto dalla home; riquadro neutro finché il gruppo non mette `hero.*` in `data/images/home/` (istruzioni in `LEGGIMI.md`); il sito lo mostra da solo (`/api/home-image`, `test_home_image_placeholder_until_provided`). **Del gruppo: il file e, in `CREDITS.md`, autore o strumento, prompt e data** |
| 4 Solo la modalità con Volta | fatto | «volta» nel codice è l'intervista (`/intervista`): la home porta lì; il calcolatore con tutti i dati è in `/esperto`, raggiungibile dal pulsante «Calcolatore dettagliato» della modalità esperto. Nessun parametro cancellato. `test_only_volta_on_home`; l'intervista completa resta provata da `tests/ui_check.js` |
| 5 Catalogo con auto reali | strumento fatto, **dati del gruppo** | `scripts/importa_catalogo.py` e `p5/catalog_import.py`: un CSV con le colonne del catalogo (modello in `data/catalogo_modello.csv`), fonte, data e tipo per prezzo, dati tecnici e consumi, validato con le regole del sito (`tests/test_catalog_import.py`). Le celle vuote finiscono in `docs/dati_da_verificare.md`. Le auto vere non sono state inserite: servono fonti con licenza verificata, scelte dal gruppo |
| 6 Grafici più curati | fatto | `web/static/chart_theme.js`: una palette, un carattere, tooltip e titoli degli assi con le unità in home esperto, intervista e pagina a scroll. `test_charts_use_one_palette`; i test numerici non sono cambiati |
| 7 Barra di confidenza spiegata | fatto | frase «Conviene … nel X% degli scenari che considero plausibili» sotto la barra; riquadro «Come si calcola» (1000 scenari, dati risposti fissi, triangolare, quota con lo stesso verdetto, soglia 90%); aspetto diverso da avanzamento (segmenti blu in alto, con etichetta) e km (cursore dentro la domanda). Logica invariata. `test_confidence_explained` |
| 8 Settimana simulata e tracce GPS | fatto per quanto possibile | `data/validazione.yaml` con l'esito del 5–6/12; `km_underestimation` resta 0 con la fonte che spiega perché non c'è un numero unico; protocollo (odometro, logger) in `docs/validazione/confronto_km.md`; velocità su finestre di 15 s (`validation.speed_window_s`, `test_window_smooths_timestamp_spikes`); soglie 50/110 km/h dichiarate in Metodologia con le quote 54%/34%. **Scarto simulato–GPS: nessun numero finché il gruppo non consegna descrizione e output** |

Testo interno: la parola «esempio» non compare più nel sito; i valori provvisori sono segnati «provvisorio».
Il controllo delle schermate vieta anche nomi di file (`.yaml`, `.py`, `.json`).

## Da confermare con il gruppo

- Etichetta «provvisorio» al posto di «esempio» per i valori senza dato reale (la regola chiede di dichiararli, la
  «definizione di fatto» di non mostrare la parola «esempio»).
- Fonte per la percorrenza media italiana (segno sul selettore dei km).
- Immagine della home e suoi crediti.
- Auto del catalogo, con fonti e licenze.
- Soglie di velocità 50/110 km/h e finestra di 15 s.
- Unione del ramo in `main` per pubblicare su Render.

# Idee avanzate (13 dicembre 2026)

Lavoro a fasi, una alla volta, come chiede il documento del 13/12.

**N0 (chiudere i file precedenti): non chiudibile dall'agente.** Il catalogo con le auto vere richiede che il gruppo
scelga le versioni (§2bis, punto 1). Il file `P5_intervista_e_catalogo_10dic.md` non è stato consegnato all'agente:
senza di esso mancano i «dieci profili» per i confronti. Il limite di 8 domande prima del risultato è già rispettato
(5 fisse + al massimo 3 adattive, `MAX_ADAPTIVE` in `web/static/interview.js`).

## N1.1 Rischio in euro

| Cosa | Stato | Prova |
|---|---|---|
| `regret_summary`, `value_of_information` | fatto | `p5/risk.py`. Stessi scenari della confidenza (`scenario_samples` in `p5/experience.py`: stesse variabili, stesso ordine, stesso seme), quindi la quota in cui vince l'auto del verdetto coincide con la confidenza (`test_same_scenarios_as_confidence`) |
| EVPPI | fatto, approssimato | intervalli di quantili sugli stessi campioni, 20 gruppi (`experience.evppi_bins`). Rispetta 0 ≤ EVPPI ≤ rimpianto atteso per costruzione. Con pochi campioni per gruppo tende a sovrastimare: dichiarato in `p5/risk.py` e in Metodologia |
| Frase nell'intervista | fatto | «Se scegli X, nell'84% degli scenari spenderesti in media 265 €/anno in più dell'elettrica», sotto la barra di confidenza. Se in media sugli scenari costa meno l'altra auto, la frase lo dice |
| `next_question` con EVPPI | fatto, dietro un parametro | `next_question_criterion` in `data/profiles.yaml` (`swing` predefinito, `evppi` alternativo). Se il valore è nullo per tutte le domande decide l'escursione |
| Confronto dei due criteri sui dieci profili | **non fatto** | servono i dieci profili del file del 10/12 |

Test a mano (numeri inventati, `tests/test_risk.py`): due scenari equiprobabili, s1 A = 5000, B = 5100;
s2 A = 5300, B = 5000. Medie A = 5150, B = 5050, quindi la scelta è B. Rimpianti: s1 = 100, s2 = 0. Rimpianto atteso
50, quota in cui B è la migliore 0,5, percentile 90 = 90. Un parametro che separa i due scenari vale EVPPI = 50
(= rimpianto atteso); con un solo gruppo vale 0. Senza incertezza il rimpianto è 0.

Osservazione sul catalogo di prova (Prova SUV benzina contro Prova Elettrica A, 11.500 km, strade miste, posto
condominiale): il verdetto con i valori più probabili è la termica, ma sugli scenari costa meno in media l'elettrica.
Il motivo sono gli intervalli asimmetrici (incentivo 0/0/3.000 €, fotovoltaico 0/0/50%). Spesso il valore
dell'informazione di un singolo dato è nullo anche se il rimpianto non lo è: nessun dato da solo cambia la scelta.

Nessun numero del modello è cambiato: `verifica_modello.py --check` → nessuna differenza.

## N1.2 Migliore per te

| Cosa | Stato | Prova |
|---|---|---|
| Inviluppo inferiore, auto dominate, incroci | fatto | `lower_envelope` in `p5/ranking.py`. A parità di costo decide la `c` più bassa, poi l'identificativo: il risultato non dipende dall'ordine (`test_dominated_and_order_independent`) |
| `rank_catalog` | fatto | tutte le auto del segmento delle auto scelte (carrozzeria filtrabile), con le risposte dell'utente. Le auto con dati mancanti escono con il motivo |
| Scenari condivisi | fatto, ipotesi dichiarata | un numero uniforme per dato incerto, trasformato da ogni auto con la propria triangolare (stessa formula di `random.triangular`, `test_triangular_matches_python`): correlazione piena tra auto. Per una coppia termica–elettrica la quota coincide con la confidenza (`test_rank_same_scenarios_as_confidence`) |
| `best_by_group`, `flip_to_next` | fatto | migliore per elettrica, ibrida, termica; per la seconda in classifica, lo sconto sul prezzo che la porta in pari = differenza annua / a(r, T), e i km dell'incrocio |
| Viaggio più lungo d'inverno | fatto | `winter_feasibility` per le elettriche, se l'utente ha indicato un viaggio |
| Scheda nell'intervista | fatto | «La migliore per te nel catalogo» al verdetto: migliore per alimentazione, avviso se un'auto del catalogo costa meno di entrambe le scelte, tabella di tutte le auto, limiti dichiarati. API `POST /api/interview/best` |
| Grafico dell'inviluppo (livello 2) | **non fatto** | i dati ci sono già nella risposta (`envelope.segments`, `crossings`); manca solo il disegno |
| Intervallo dei km del grafico | parametri nuovi | `experience.envelope_km_min` 1.000 e `envelope_km_max` 60.000, `kind: stimato`, allargato sempre fino a includere i km dell'utente |

Test a mano (numeri inventati, `tests/test_ranking.py`): A termica F = 2.950, c = 0,148; B elettrica F = 4.361,
c = 0,0678; C ibrida F = 3.400, c = 0,105. Incroci A–C a 450 / 0,043 ≈ 10.465 km e C–B a 961 / 0,0372 ≈ 25.833 km.
A 17.579 km (il pareggio A–B del confronto a coppie) C costa ≈ 5.246 €, A e B ≈ 5.552 €: il confronto a due non
vedrebbe l'ibrida. Un'auto con F e c più alti di A è dominata.

Limiti dichiarati nella scheda e in Metodologia: valore residuo, manutenzione, assicurazione e bollo sono valori di
categoria, quindi dentro lo stesso segmento e alimentazione la classifica dipende soprattutto da prezzo e consumi;
è la migliore del nostro catalogo, non del mercato; conta solo il costo. Con il catalogo di prova la scheda porta
l'etichetta «provvisorio».

## N2 Leve di comportamento e scenari di vita

| Cosa | Stato | Prova |
|---|---|---|
| `behavioural_levers` | fatto | `p5/levers.py`: per ogni tessera della settimana i km di una volta alla settimana (km a tratta · 2 · settimane utili), per ogni viaggio lungo i km di un viaggio; unità possibili = volte già fatte (da togliere) e giorni liberi (da aggiungere) |
| `flip_in_habits` | fatto | il costo è lineare nei km di ogni tipo di strada, quindi Δ è lineare nelle unità: due valutazioni del modello danno le unità al pareggio, arrotondate all'intero superiore. «Nessuna leva basta» se superano quelle possibili. Il test verifica che con quelle unità il verdetto cambi e con una in meno no |
| Viaggi lunghi in più | parametro nuovo | `experience.lever_max_long_trips_added` 3/6/12 viaggi all'anno, `kind: stimato`, ipotesi del gruppo da confermare |
| Senza settimana tipo | dichiarato | si usano le tessere del simulatore con i loro km iniziali; si possono solo aggiungere con certezza, per il «togliere» la scheda dice «se oggi le fai» |
| `scenario_km_eff`, `life_scenario` | fatto | km equivalente scontato; le quote di strada restano quelle di oggi (ipotesi dichiarata in Metodologia) |
| Scheda nell'intervista | fatto | «Quanto regge la scelta» al verdetto: le abitudini che ribaltano il verdetto e la prova «dall'anno N i km diventano X». API `POST /api/interview/habits` |

Test a mano (numeri inventati, `tests/test_levers.py`): casa-lavoro 15 km a tratta, andata e ritorno, 48 settimane:
un giorno di ufficio vale 2 · 15 · 48 = 1.440 km/anno. Scenario di vita km_y = 10.000, 10.000, 6.000, 6.000, 6.000 con
r = 0 → km_eff = 7.600; con r > 0 i primi anni pesano di più e, per km che calano, km_eff sale sopra 7.600.
Verifica della formula: il capitale annualizzato non dipende dai km, la parte variabile attualizzata è
c · Σ km_y (1+r)^−y e annualizzata con a = 1 / Σ (1+r)^−y dà c · km_eff.

Esempio sul catalogo di prova (Prova SUV benzina contro Prova Elettrica A, settimana «Pendolare», posto
condominiale): conviene l'elettrica; basta un giorno di casa-lavoro in meno alla settimana per ribaltare il verdetto.
Con 6.000 km l'anno dal terzo anno il verdetto passa alla termica.

## N3 Generatore di anni, CO₂ e soste di ricarica

| Cosa | Stato | Prova |
|---|---|---|
| CO₂ in uso | fatto | `p5/impact.py`: termica = km · consumo · densità · fattore del carburante; elettrica = km · consumo · kWh prelevati dalla rete · fattore della rete. Fotovoltaico proprio a emissione nulla. Solo l'uso, non il ciclo di vita: dichiarato nella scheda e in Metodologia |
| Fattori di emissione | fonti ufficiali | rete: ISPRA Rapporti 430/2026, Tabella 1.7, consumi elettrici 199,6 g/kWh (2025, preliminare), intervallo 192,6 (2024) – 234,7 (2023). Benzina 3,070 e gasolio 3,186 t CO₂/t: ISPRA Rapporti 430/2026, Tabella 1.4 (default IPCC 2006) |
| Densità dei carburanti | **da verificare** | norme EN 228 (720–775 kg/m³) ed EN 590 (820–845 kg/m³), base = punto medio; il testo delle norme non è stato consultato. Ne risultano circa 2,29 kg CO₂/l per la benzina e 2,65 per il gasolio |
| Soste di ricarica in viaggio | fatto | ⌈km tratta / (riserva · autonomia invernale)⌉ − 1 per tratta, partenza a batteria piena a ogni tratta (ipotesi dichiarata) |
| Generatore di anni | fatto | settimane utili triangolari (44/48/52), viaggi lunghi con Poisson sulla media indicata, km non descritti uniformi tra 0 e il massimo della correzione; seme fisso. Stagioni non modellate oltre le settimane utili |
| Generatore nella confidenza | **decisione del gruppo** | `week_km_range` in `data/profiles.yaml`: `underestimation` (predefinito, come prima) oppure `generator` (percentili 10 e 90 degli anni simulati come intervallo dei km). Il valore base dei km non cambia |
| Scheda nell'intervista | fatto | «Oltre al costo» al verdetto: CO₂ delle due auto, soste di ricarica all'anno, intervallo dei km degli anni simulati (solo con la settimana tipo). API `POST /api/interview/impact` |
| Profilo di ricarica a fasce orarie | non fatto | facoltativo nel documento |

Test a mano (numeri inventati, `tests/test_impact.py`): 10.000 km a 6 l/100 km, 0,75 kg/l, 3 t/t → 1.350 kg; elettrica
tutta da fotovoltaico → 0 kg in uso. Soste: 4 viaggi l'anno da 300 km a tratta, A/R, 0,8 · 180 = 144 km →
⌈300/144⌉ − 1 = 2 soste per tratta, 16 all'anno; il generatore con media Poisson 4 dà in media 16 (±5%). Con
settimane fisse e nessun km in più il generatore ridà i km della settimana tipo.

Correzione: una settimana tutta in città dava una quota extraurbana di −6·10⁻¹⁷ per arrotondamento e il modello la
rifiutava; ora i valori negativi più piccoli di 10⁻⁹ valgono 0 (`tests/test_weekly.py::test_all_urban_week_builds`).

## N4 Esperimenti comportamentali e raccolta dati con consenso

| Cosa | Stato | Prova |
|---|---|---|
| Archivio | fatto | Postgres se c'è `DATABASE_URL` (proposta: Neon gratuito, da impostare su Render), altrimenti SQLite se c'è `CONTRIB_SQLITE`, altrimenti raccolta spenta. Una tabella, dati in JSON, impronta sha256 del codice casuale del browser |
| Consenso e cancellazione | fatto | si salva solo con la casella spuntata, dopo il verdetto; «Cancella i miei dati» funziona dallo stesso browser. Test: senza consenso nulla, dopo la cancellazione nulla (`tests/test_contrib.py`) |
| Conservazione | decisione del gruppo | un anno (`data/privacy.yaml`, 13/12/2026); le righe scadute si cancellano a ogni scrittura e lettura |
| Minimizzazione | fatto | solo i campi elencati in `build_record` (`web/contrib.py`); comune → regione; settimana tipo solo come riassunto; campi non previsti o fuori scala scartati; nessun IP. Render tiene i propri registri di accesso: dichiarato nel consenso |
| Gruppi minimi | fatto | nessun aggregato con meno di 5 persone (`summary_if_enough`, `by_arm`) |
| Bracci degli esperimenti | fatto | `assign_arm`: sha256 di seme, esperimento e identificativo di sessione; si registra solo il braccio. Ancoraggio: il cursore dei km parte dalla fascia più bassa, dalla più alta o dal profilo tipo; formulazione: €/mese, €/anno o kg di CO₂, con «Quanto ti convince?» da 1 a 5 |
| Coppie episodio → stima | fatto | km: «l'ultima settimana quanti km?» → km · settimane utili, poi il cursore per correggere (si registrano ricavato, finale, modificato, delta, braccio, provenienza «dichiarato»); anni: «l'ultima auto per quanti anni?»; viaggi lunghi: «l'ultima volta oltre 300 km in un giorno?». Stanno dentro le domande esistenti: il limite di 8 domande non cambia |
| Domanda sul pieno | fatto, solo analisi | nel blocco facoltativo dopo il verdetto; non entra nella fattibilità (punto di aggancio) |
| Blocco facoltativo dopo il verdetto | fatto | giorni in sede, soste pianificate, spesa che pesa di più, anni di rientro; non cambia verdetto né ordine dei risultati |
| Controlli di qualità | fatto, soglie da confermare | meno di 30 secondi o più di 150.000 km l'anno: segnalati e esclusi dagli aggregati (ipotesi in `data/privacy.yaml`) |
| Analisi | fatto | `scripts/analisi_esperimenti.py`: mediana per braccio e differenza delle medie con intervallo di ricampionamento al 90%, sempre con il numero di persone |
| Premi del livello 3 (settimana verificata) | non fatto | richiede regole sui concorsi a premio |

Test a mano (numeri inventati, `tests/test_experiments.py`): episodio di 40 km in una settimana tipica, 48 settimane →
1.920 km ricavati; se l'utente conferma, delta 0; se corregge a 15.000, delta 13.080 e modificato vero.

**Da approvare dal gruppo:** il testo del consenso in `data/privacy.yaml` (bozza dell'agente) e le due soglie di
qualità. **Da fare dal gruppo:** creare il database e impostare `DATABASE_URL` su Render; finché manca, la raccolta
sul sito pubblicato resta spenta.

Correzione: a 390 px di larghezza la pagina dell'intervista scorreva di 9 px in orizzontale al verdetto, perché
l'etichetta della tappa corrente usciva dalla sua colonna; ora per le ultime tappe è allineata a destra.

## N5 Pannello «Motore»

| Cosa | Stato | Prova |
|---|---|---|
| Pagina `/motore` | fatto | scelta della coppia, del segmento e dei km; tutto viene da `POST /api/interview/engine`, calcolato al momento della richiesta (il pannello mostra il tempo di calcolo). Nessun replay: `replay: false` |
| Nuvola di scenari | fatto | Δ di ciascuno dei 1.000 scenari nell'ordine di estrazione, con il seme; colore del vincitore |
| Convergenza della confidenza | fatto | quota di scenari con lo stesso vincitore dopo 1, 2, …, n scenari (`p5/engine.py`); all'ultimo coincide con la confidenza dell'intervista (`tests/test_engine.py`) |
| Corsa del catalogo | fatto | rette F + c · km di tutte le auto del segmento, inviluppo evidenziato, dominate tratteggiate; la classifica si riordina col cursore usando le rette del modello |
| Rischio in euro | fatto | rimpianto atteso, percentile 90 e frase dell'intervista |
| Componente di apprendimento | non presente | il modello non ne ha (N6 non fatto): il pannello non mostra curve di addestramento |
| Modalità presentazione | fatto | interruttore: grafici più grandi, testo più grande, niente intestazione |
| Grafici animati e interattivi | fatto | gli scenari entrano nell'ordine di estrazione con i contatori che salgono; la convergenza avanza con un punto e la quota corrente; passando su uno scenario lo stesso si accende nell'altro grafico; le rette del catalogo si disegnano in meno di mezzo secondo; l'indicatore «tu sei qui» segue il cursore e il clic sul grafico, la classifica scivola al nuovo posto; «Percorri i km» fa scorrere l'indicatore valutando le rette del modello a ogni km; il rischio sale fino al valore calcolato. Nessuna animazione finge un calcolo |
| Nuovo seme | fatto | ricalcola davvero con un altro seme (`seed` in `POST /api/interview/engine`) e lo dichiara: «un'altra estrazione, l'intervista usa il seme 1»; un bottone torna al seme dell'intervista (`tests/test_engine.py`) |
| Movimento ridotto, uso offline | fatto | con «riduci movimento» si vede solo il risultato finale; Chart.js è nella repository, nessun carattere da servizi esterni su questa pagina; se i grafici non partono restano i testi con i numeri |

## N6

Non fatto: è facoltativo («solo se avanza tempo») e dipende da decisioni aperte del gruppo (emissione per lo scenario
Comune) e da dati che non ci sono ancora (settimane reali per una componente di apprendimento o per i priori).

# Stato generale del sito e del modello (13 dicembre 2026)

**Cosa blocca un uso «vero» del sito**
1. Catalogo vuoto: `data/catalog.yaml` non ha auto, il sito usa il catalogo di prova (etichetta «provvisorio»).
2. Undici parametri vengono dal file di prova perché quelli reali mancano: tasso di sconto r, valori residui
   (termica ed elettrica a 3 e 8 anni), assicurazione dell'elettrica, bollo (termica ed elettrica), immatricolazione,
   wallbox, rendimento della ricarica pubblica. Il tasso r è il più importante: sposta tutto il capitale annualizzato.
3. Diciassette parametri hanno una fonte da verificare o sono ipotesi (elenco in `docs/dati_da_verificare.md`).

**Decisioni del gruppo ancora aperte**: testo del consenso e soglie di qualità (`data/privacy.yaml`); criterio della
domanda successiva (`next_question_criterion`); intervallo dei km con la settimana tipo (`week_km_range`); numero
massimo di viaggi lunghi in più come leva; fonte della percorrenza media italiana; immagine della home; soglie di
velocità per le tracce GPS; data di consegna; emissione per lo scenario Comune; cosa indica «volta» nel codice.

**Da fare fuori dal codice**: database per i contributi e variabile `DATABASE_URL` su Render; tracce GPS e
tabella di confronto dei km (`docs/validazione/confronto_km.md`); dieci profili del file del 10/12 per confrontare i
due criteri della domanda successiva.

**Limiti noti del modello (dichiarati)**: valore residuo che non dipende dai km; manutenzione, assicurazione e bollo
per categoria, non per modello; consumi per tipo di strada interpolati; stagione e clima non entrano nel costo; il
comune non cambia il risultato; CO₂ solo in uso; soste di ricarica con partenza a batteria piena; confidenza come quota
di scenari, non probabilità.


# Aggiunta del 16 dicembre 2026: i due bias, domande leggere e landing

File di riferimento: `P5_pivot_bias_16dic.md`. Fasi 1–6 fatte, una alla volta; i passi B2–B3 aspettano l'OK del
gruppo sulla licenza di OpenEV. Il riepilogo è qui sotto, il dettaglio di ogni fase nelle sezioni seguenti.

## Riepilogo: una riga per punto

| Punto del file | Stato | Prova |
|---|---|---|
| Regola 3: il verdetto non dipende dalle risposte sulle stime | Fatto | `test_verdict_never_depends_on_bias_answers`, `test_model_code_never_imports_bias` |
| Regola 2: soglie e valori nuovi in `parameters.yaml` con fonte e `kind` | Fatto (gruppo `bias`) | `docs/bibliografia.md`, `docs/dati_da_verificare.md` |
| Regola 4: nessun testo interno, nessuna etichetta sulla persona | Fatto | `test_no_internal_text_in_ui`, `test_no_internal_text_on_screens` |
| Regola 5: catalogo, consumi e parametri economici non toccati | Fatto (catalogo fermo al 15/12) | `git log data/catalog.yaml` |
| B1 OpenEV: licenza, campi, consumi per strada | Fatto: nessun consumo, solo autonomia per ciclo | `docs/fonti.md`, «Verifica B1» |
| B2–B3 OpenEV: importazione e controlli | Non iniziato: serve l'OK del gruppo sulla licenza | — |
| F1 Landing con Volta e un pulsante | Fatto (menu e spiegazioni sotto la prima schermata, su richiesta del gruppo) | `test_landing_only_volta_and_start` |
| F1 Tolta la domanda di livello | Fatto | `test_no_level_question_in_interview`, `test_no_level_question_and_tyre_first` |
| F1 «Sai cambiare una gomma?» solo in sessione | Fatto | `test_tyre_answer_changes_no_number`, `test_tyre_answer_never_sent` |
| F2 Viaggio più lungo (km e volte) | Fatto | `test_longest_trip_and_battery_session_only` |
| F2 «Indovina» l'autonomia, come gioco | Fatto | `test_guess_game_session_only_and_back` |
| F2 Batteria 40/30/20/10 % → `reserve` | Fatto | `test_longest_trip_and_battery_session_only` |
| F2 «Indovina il conto» a fasce | Fatto, poi tolto dal sito il 17/12 su decisione del gruppo (sviluppo futuro); fasce e funzioni restano | `test_bias_bands_from_parameters` |
| F2 Budget ≤ 8 domande | Fatto | `test_question_budget`, `test_question_budget_in_browser` |
| F3 Funzioni pure `coverage_share`, `gap_range`, `gap_saving`, `classify_profile` | Fatto, con la prova a mano del file | `tests/test_bias.py` |
| F4 Due moduli in quattro passi, solo se previsti | Fatto | `tests/test_bias_cases.py`, `test_report_modules_only_with_answers` |
| F4 Animazioni (stima poi calcolo, batteria, colonne con intervallo) e movimento ridotto | Fatto | `test_animations_run_and_reduced_motion_stops_them`, `docs/prove/moduli_stime_*.png` |
| F4 Seconda stima `pre` e `post`, senza giudizio | Fatto | `test_bias_modules_and_second_estimate` |
| F4 Profilo come frase neutra, soglie mai mostrate | Fatto | `PROFILE_TEXT` in `web/static/bias_story.js` |
| F5 Consenso esplicito e separato | Fatto | `test_no_save_without_consent` |
| F5 Solo i campi elencati, due fasce larghe | Fatto | `test_pilot_fields_saved_with_consent_and_nothing_else` |
| F5 «Cancella le mie risposte» e durata in una riga | Fatto | `test_nothing_left_after_delete` |
| F5 Aggregato solo gruppi ≥ 5, nessuna riga singola | Fatto | `test_groups_under_five_never_in_public_aggregate`, `test_pilot_view_has_no_single_rows` |
| F5 Vista aggregata e vista per un concessionario (mock-up) | Fatto: `/vista-aggregata`, `scripts/pilot_aggregato.py` | `test_pilot_view_page_uses_example_until_five` |
| F5 Prova a voce con 2-3 persone | Da fare dal gruppo: modulo pronto in `docs/pilot/note_prova.md` | — |
| F6 README, sezione sull'agente | Fatto | `README.md`, «Uso dell'agente di programmazione» |
| F6 Fonti dei due bias con livello di lettura | Fatto, con livello «non letta» dove l'agente non ha potuto leggere | `docs/fonti.md`, «Fonti dei due bias» |

**Scelta del gruppo diversa dal file:** il file dice «nessun export di righe singole»; il gruppo ha deciso il 17/12 di
tenere tutte le righe e tutti i gruppi in un export interno fuori dal repository. Nel repository resta solo
l'aggregato con la soglia di 5.

**Da fare prima del test con le persone:** `DATABASE_URL` su Render; approvare testo del consenso e fasce; leggere
le tre fonti dei bias e correggere titolo e DOI; prova a voce con 2-3 persone.

**Caso non coperto (per il report):** chi sa che l'elettrica conviene e non cambia per inerzia o abitudine non rientra
nei due divari: è un limite e uno sviluppo futuro.

## Blocco B, passo B1 – OpenEV Data

| Punto | Stato | Prova |
|---|---|---|
| Licenza e obblighi | Fatto | `docs/fonti.md`, sezione «Verifica B1»: CDLA-Permissive-2.0 dal file `LICENCE` |
| Versione e data | Fatto | commit 8edb266 (30/12/2025), file del 15/12/2026; nessuna release compilata scaricata |
| Elenco dei campi | Fatto | autonomia omologata combinata per ciclo, batteria lorda e netta, potenza di ricarica, fonte per file |
| Consumi di città e autostrada | **Non esistono** | nessun campo di consumo nei file; ci si ferma qui come chiede il B1 |

In attesa del gruppo: OK sulla licenza; scelta del metodo per i consumi.

## Fase 1 – Landing e prima domanda

| Punto | Stato | Prova |
|---|---|---|
| Landing: Volta al centro e un solo pulsante «Inizia» | Fatto | `web/static/landing.html` servita su `/`; screenshot `docs/prove/landing_telefono.png` e `docs/prove/landing_computer.png`; test `test_landing_only_volta_and_start` (un solo link, nessun menu, elenco o paragrafo) |
| Tolta la domanda «quanto ne sai di auto e costi» | Fatto | test `test_no_level_question_and_tyre_first` (nel browser) e `test_no_level_question_in_interview` |
| Tolta la logica dei livelli | Fatto | il dettaglio dipende solo da «formule e fonti»: spento solo il verdetto, acceso «Perché questo numero?» e i parametri. Il pulsante sotto il riepilogo ora dice «Mostra formule e fonti» e accende lo stesso interruttore |
| Nuova prima domanda «Sai cambiare una gomma?» | Fatto | tre risposte come da testo; salvata in sessione come `tyre_self_efficacy`; screenshot `docs/prove/prima_domanda_telefono.png` |
| La risposta sulla gomma non cambia nessun numero | Fatto | non è nella richiesta al server (`test_tyre_answer_never_sent`, nessuna richiesta la contiene); anche inviata a mano, la risposta del server è identica per le tre scelte (`test_tyre_answer_changes_no_number`) |
| Unico interruttore «formule e fonti» | Tenuto | invariato nella prima schermata |

Altre modifiche della fase:
- il calcolatore dettagliato resta su `/esperto` (link nell'intervista e nel finale); il link dell'intervista
  puntava a `/#calcolatore`, ora punta a `/esperto`;
- corretto un difetto già presente: il pulsante sotto il riepilogo restava visibile anche quando era nascosto;
- le sezioni della vecchia home in `index.html` (come funziona, confidenza, domande frequenti) non sono più
  raggiungibili da `/`; restano nel file. Il gruppo decide se toglierle o spostarle in `/metodologia`.

Prove: `pytest` 351 test passati (5 nuovi).

## Fase 2 – Nuove domande (tono leggero)

Decisioni del gruppo del 16/12 sul budget (le 4 domande non ci stavano nelle 8 già occupate):
i due «Indovina» contano come la scommessa, fuori budget, in una sola schermata; il viaggio più lungo entra nella
domanda dei km; la batteria prende un posto adattivo (le adattive passano da 3 a 2). Del viaggio più lungo si
chiedono solo km e volte l'anno, **senza il luogo**.

| Punto | Stato | Prova |
|---|---|---|
| Viaggio più lungo (km e volte l'anno) | Fatto, dentro la domanda dei km (veloce e guidata), facoltativo | `docs/prove/viaggio_lungo_telefono.png`; test `test_longest_trip_and_battery_session_only` |
| «Indovina» autonomia, come gioco, risultato non mostrato | Fatto, subito dopo la scelta delle auto. X = autonomia reale dell'elettrica scelta (batteria / consumo in autostrada con clima mite, arrotondata a 10 km), funzione pura `p5/bias.py::real_range_km` | `docs/prove/indovina_telefono.png`; test `test_guess_game_session_only_and_back`, `test_real_range_for_guess` |
| «Indovina il conto», due numeri a fasce | Fatto, nella stessa schermata; 5 fasce per la termica e 5 per l'elettrica in `parameters.yaml` (`bias.fuel_bill_*`, `bias.power_bill_*`, `kind: ipotesi`) | test `test_bias_bands_from_parameters` |
| Batteria 40/30/20/10 % | Fatto, dopo gli anni; se si salta al verdetto con «Vedi il verdetto», la batteria viene chiesta prima | `docs/prove/batteria_telefono.png` |
| Dove parcheggia: non duplicato | Fatto | resta la domanda della ricarica |
| Ogni risposta solo in sessione | Fatto: le risposte stanno in `bias` nella memoria di sessione; nessuna richiesta al server le contiene | test `test_longest_trip_and_battery_session_only` (`bias_in_requests == 0`) |
| «Indietro» toglie l'ultima risposta | Fatto: `bias` è nella pila delle risposte | test `test_guess_game_session_only_and_back` (dopo Indietro le tre risposte del gioco non ci sono più) |
| Totale domande ≤ 8 | Fatto: 5 di base + batteria + al massimo 2 adattive = 8 (`bias.max_adaptive`, `bias.question_budget` in `parameters.yaml`) | test `test_question_budget` e `test_question_budget_in_browser` |

Note:
- durante il gioco i grafici e il riepilogo sono nascosti, per non suggerire la risposta. Resta visibile la
  confidenza sotto Volta, che dice quale auto conviene ma non i costi dell'energia;
- `reserve` è salvata ma non usata: la fase 3 la userà per la quota usabile della batteria (copertura dei viaggi);
- `kind: ipotesi` è un tipo di dato nuovo, accettato da `p5/parameters.py`;
- le risposte «Non so» sono ammesse anche nei giochi: in quel caso il profilo non si calcolerà (fase 3).

Prove: `pytest` 357 test passati.

## Fase 3 – Calcolo dei divari e dei profili

| Punto | Stato | Prova |
|---|---|---|
| Funzioni pure `coverage_share`, `gap_range`, `gap_saving`, `classify_profile` | Fatto in `p5/bias.py`, con `annual_trips`, `usable_share`, `band_value` | `tests/test_bias.py` |
| Nessun numero a mano | Fatto: `bias.usable_share` (0,8, `kind: da fonte`, Franke e Krems 2013, letto solo da abstract), `bias.gap_range_threshold` (0,2) e `bias.gap_saving_threshold` (200 €/anno), `kind: ipotesi`, in `parameters.yaml` | `test_thresholds_from_parameters` |
| Prova a mano del file | Fatto: 10 viaggi, 8 entro l'autonomia utile → copertura 0,8; stima 5 su 10 → −0,3; modello 900/300 €, stima 800/500 € → −300 € | `test_hand_example_from_the_file` |
| Il verdetto non dipende dai divari | Fatto: stessa risposta del server con qualunque risposta sui divari; il codice del verdetto non importa `p5.bias` | `test_verdict_never_depends_on_bias_answers`, `test_model_code_never_imports_bias` |

Approssimazioni dichiarate nel codice (`p5/bias.py`):
- viaggio della settimana tipo = giro completo (andata e ritorno insieme), senza ricaricare alla meta;
- viaggio lungo e «viaggio più lungo» = due viaggi (andata e ritorno), con ricarica alla meta;
- il «viaggio più lungo» si aggiunge ai viaggi lunghi della settimana: se è già tra quelli si conta due volte;
- autonomia utile = autonomia reale mostrata nel gioco (batteria / consumo in autostrada, clima mite) × quota
  usabile; la quota usabile è 1 − riserva se l'utente ha risposto alla domanda sulla batteria, altrimenti 0,8.

**Da decidere dal gruppo:**
1. **Modalità veloce**: senza settimana tipo i viaggi di tutti i giorni non si conoscono, quindi la copertura (e il
   profilo) non si calcola. Oggi la modalità veloce è quella che parte per prima: molti utenti non avranno il profilo.
   Possibili scelte: lasciare così; chiedere la settimana a chi gioca; stimare i viaggi dai km (sarebbe un dato inventato).
2. **Sovrastima**: la tabella dei quattro profili non dice cosa fare se l'utente sovrastima oltre soglia. Oggi il
   profilo non si calcola (come per una risposta mancante).
3. **Soglie**: 2 viaggi su 10 e 200 €/anno sono proposte senza fonte.

Prove: `pytest` 370 test passati (13 nuovi in `tests/test_bias.py`).

Decisione del gruppo del 16/12 sulle tre domande: proposte accettate (niente profilo autonomia in modalità veloce,
nessun profilo per chi sovrastima, soglie 2 viaggi su 10 e 200 €/anno da rivedere dopo il test con le persone).

## Fase 4 – Scrollytelling finale e seconda stima

| Punto | Stato | Prova |
|---|---|---|
| Modulo autonomia: viaggi che si colorano, «Avevi detto X su 10: … sono Y» | Fatto in fondo a «Come è stato calcolato»: Volta, 10 pallini che si colorano uno alla volta, elenco dei viaggi con «senza fermarsi» o «serve una sosta». Se la stima era giusta: «ci sei andato vicino», senza insistere | `docs/prove/moduli_stime_telefono.png`, `docs/prove/moduli_stime_computer.png`; test `test_bias_modules_and_second_estimate` |
| Modulo costi: spesa stimata accanto a quella calcolata | Fatto: per termica ed elettrica, fascia scelta contro energia annua del modello con i km dell'utente | stesse prove |
| Moduli solo se previsti | Fatto: ogni modulo compare solo se il suo divario si calcola (modalità veloce: niente modulo autonomia; «Non so» sui conti: niente modulo costi; nessuno dei due: niente sezione) | `test_report_modules_only_with_answers`, `test_bias_endpoint_and_fast_mode` |
| Seconda stima «E adesso?», `pre` e `post` | Fatto: stesse domande dell'inizio, salvate in sessione come `bias.pre` e `bias.post` | `test_bias_modules_and_second_estimate` |
| Profilo non come diagnosi | Fatto: una frase neutra su cosa capita spesso, più l'invito a guardare i numeri; mai le soglie, mai etichette sulla persona | `PROFILE_TEXT` in `web/static/bias_story.js` |
| Test su profili di prova | Fatto: i quattro profili con numeri inventati dichiarati | `test_report_profiles` |
| Nessun testo interno | Fatto | controllo `texts(page, "stime")` in `tests/ui_check.js` |

Come funziona: la pagina legge le risposte dalla sessione e le manda a `POST /api/interview/bias`, che calcola i
divari con `p5/bias.py::bias_report` e **non salva nulla**. È l'unica richiesta che contiene le risposte dei giochi
e parte solo dopo il verdetto; il verdetto resta calcolato da `POST /api/interview`, che non le riceve.

Corretto anche un difetto già presente: sul telefono un riquadro del racconto usciva dallo schermo (fonti lunghe).

Prove: `pytest` 377 test passati.

## Fase 4 – Completamento delle animazioni (17/12)

| Punto del file | Stato | Prova |
|---|---|---|
| Quattro passi per modulo che compaiono scorrendo | Fatto: gancio di Volta («Quanti dei tuoi viaggi li fa davvero la …?», «Quanto ti costa davvero l'energia in un anno?»), il tuo numero contro il dato, «Capita a molti» con la fonte, «Una prova semplice» (segnare i viaggi per una settimana; guardare la bolletta o lo scontrino) | `tests/test_bias_cases.py`; `pytest` 394 test passati |
| Stima vicina: una riga, senza insistere | Fatto: restano solo gancio e confronto, «la tua stima è vicina al calcolo» | `test_right_estimate_one_line_no_insisting` |
| Autonomia: prima la stima, poi il calcolo | Fatto: due file di 10 puntini, gialli per la stima («La tua stima») e poi blu per il calcolo; la batteria accanto a Volta si riempie fino alla copertura; Volta passa da «incerto» a «sicuro» (copertura non sotto la stima) o a «pensa» | `docs/prove/moduli_stime_animazione.png` |
| Viaggio lungo detto con onestà | Fatto: «Il tuo viaggio più lungo, 400 km: succede N volte l'anno e lì serve una sosta», N dalla risposta della persona; nessun costo o tempo di sosta | `test_low_estimate` |
| Costi: stima tratteggiata, poi il modello con l'intervallo | Fatto: la linea tratteggiata arriva prima, poi le colonne del calcolo e la barretta dell'intervallo, minimo e massimo sugli stessi scenari della confidenza più il caso base (`p5/experience.py::energy_range`, nessuna soglia nuova). Nei due sensi, con lo stesso tono | `test_high_estimate_same_tone`, `test_bias_modules_and_second_estimate` |
| Volta | Volta è fatto di 5 immagini fisse: la versione minima è il cambio di faccia con dissolvenza e una batteria disegnata in SVG accanto | — |
| `prefers-reduced-motion` | Fatto: nessuna animazione, tutti i passi visibili negli stati finali, testo leggibile | `test_animations_run_and_reduced_motion_stops_them`, `docs/prove/moduli_stime_movimento_ridotto.png` |
| Fonti con livello di lettura | In `docs/fonti.md`: Herberz 2022 e Turrentine e Kurani 2007 non lette dall'agente, Franke e Krems solo abstract. Da riverificare prima della consegna | — |

Corretto anche: l'elenco dei viaggi conta le tratte (andata e ritorno = 2), ora lo dice; il testo «ci sei andato
vicino» diventa «la tua stima è vicina al calcolo», che vale per tutti.

## Fase 5 – Raccolta con consenso per la prova pilota

| Punto | Stato | Prova |
|---|---|---|
| Consenso esplicito, facoltativo e separato, dopo il verdetto | Fatto: «Vuoi aiutarci con il nostro progetto? Le tue risposte restano anonime», casella da spuntare, senza spunta il pulsante resta spento e il server risponde 422 | `test_no_save_without_consent`, `docs/prove/consenso_pilota.png` |
| Solo i campi elencati | Fatto in `p5/pilot.py::pilot_fields`: gomma, viaggio più lungo (km e volte), viaggi su 10 prima e dopo, margine della batteria, fasce di spesa prima e dopo, divari prima e dopo, profilo, vincitore del verdetto. Valori fuori scala o non previsti: scartati. Niente IP, nome, email, posizione, testo libero | `test_pilot_fields_saved_with_consent_and_nothing_else`, `test_pilot_fields_by_hand` |
| Due fasce larghe | Fatto: fascia d'età (18–24 … 65 o più) e zona (città, periferia, paese o campagna), facoltative, con i valori in `data/privacy.yaml` | `test_clean_demo_only_allowed_values` |
| Seconda stima salvata | Fatto: se la persona ha già dato il consenso, la seconda stima nella pagina «Come è stato calcolato» aggiorna la stessa riga (stesso codice anonimo); senza consenso non parte nessuna richiesta | `test_second_estimate_replaces_same_record` |
| «Cancella le mie risposte» e durata | Fatto: il pulsante cancella la riga; sotto, una riga dice che le risposte restano un anno | `test_nothing_left_after_delete` |
| Export aggregato, gruppi di almeno 5 | Fatto: `scripts/export_pilota.py` scrive `docs/pilot/aggregato.csv` con le mediane dei divari per gruppo, solo gruppi con almeno 5 persone, nessuna riga singola | `test_groups_under_five_never_in_public_aggregate` |
| Vista aggregata di dimostrazione, con «esempio di vista per un concessionario» | Fatto: pagina `/vista-aggregata` (beta, link nel menu della home) e `scripts/pilot_aggregato.py` → `docs/pilot/vista_aggregata.md`. Persone per profilo in numeri interi («7 su 20»), media dei due divari arrotondata, quante persone hanno cambiato la stima e quante si sono avvicinate al calcolo, incroci con la gomma e con la fascia d'età, e un riquadro «Mock-up · non è un prodotto» per zona e per auto elettrica con «da spiegare per primo». Solo gruppi di almeno 5, nessuna riga singola, nessuna percentuale né test statistico | `test_pilot_view_by_hand_and_groups_under_five_hidden`, `test_pilot_view_has_no_single_rows`, `test_pilot_view_page_uses_example_until_five`, `docs/prove/vista_aggregata_computer.png`, `docs/prove/vista_aggregata_telefono.png` |
| Dati di esempio finché mancano risposte | Finché le risposte vere sono meno di 5 la vista usa 20 righe **inventate** (`pilot_view.example` in `data/privacy.yaml`, `kind: esempio`), con un riquadro «Dati di esempio, inventati» ben visibile. Non sono dati e non vanno nel report | stesso test |
| Prova a voce con 2-3 persone prima del test | Preparato il modulo `docs/pilot/note_prova.md`: la prova la fate voi | — |
| «Prova pilota» nel report | Fatto in `docs/pilot/README.md`: poche persone, campione non rappresentativo, nessuna conclusione generale | — |

**Scelta del gruppo (17/12): tenere tutto, anche i gruppi sotto le 5 persone.** Lo stesso script scrive anche
l'export completo, cioè tutte le righe (`righe.csv`) e tutti i gruppi (`gruppi_completi.csv`), in `data/raw/pilot/`,
che è ignorata da git: resta sul computer di chi lo lancia e non si pubblica. Nel repository resta solo l'aggregato con
la soglia di 5, come chiede il file del 16/12. Il testo del consenso ora lo dice: «Il gruppo le analizza anche una per
una, senza nomi; in pubblico mostriamo solo gruppi di almeno 5 persone». Per questo `consent_version` passa a
`2026-12-17`: le righe salvate con la versione precedente si riconoscono.

Il verdetto resta calcolato da `POST /api/interview`, che non riceve le risposte dei giochi; il contributo le riceve solo
dopo la spunta e calcola i divari con la stessa funzione dei moduli (`bias_report`).

Corretto anche un difetto già presente: il pulsante di cancellazione si vedeva anche senza risposte salvate.

Da fare da parte vostra: mettere `DATABASE_URL` su Render, altrimenti la raccolta resta spenta. Export:
`DATABASE_URL=... python scripts/export_pilota.py`. Testo del consenso e fasce sono una proposta: da approvare.

Prove: `pytest` 389 test passati (12 nuovi in `tests/test_pilot.py`).

## Fase 6 – Chiusura

| Punto | Stato | Prova |
|---|---|---|
| README: richieste date, decisioni del gruppo, correzioni dopo le prove | Fatto: tre sottosezioni nuove in «Uso dell'agente di programmazione». Tutti i commit sono dell'agente: le «correzioni a mano» sono quelle chieste dal gruppo dopo aver provato il sito | `README.md` |
| Esito: una riga per punto | Fatto: «Riepilogo: una riga per punto» in cima a questa parte | questo file |
| Fonti dei due bias con livello di lettura e data | Fatto. L'agente ha provato a leggere gli abstract il 17/12 ma la rete della sessione non raggiunge l'editore né Crossref: per Herberz 2022 e Turrentine e Kurani 2007 il livello è «non letta», per Franke e Krems 2013 «abstract» secondo la nota del gruppo | `docs/fonti.md`, «Fonti dei due bias» |

## 17/12 – Solo il bias sull'autonomia

Decisione del gruppo: sul sito resta solo il gioco sull'autonomia. Il divario sui costi dell'energia diventa uno
sviluppo futuro, perché con il catalogo reale il risparmio sull'energia è piccolo (a 15.000 km l'anno, da circa
770 € con la ricarica in box a valori negativi con la ricarica pubblica): una domanda «quanto risparmieresti»
rischia di dare un messaggio sbagliato.

| Punto | Stato | Prova |
|---|---|---|
| Intervista: solo «Indovina» l'autonomia | Fatto: tolta la domanda sul conto e il disegno ⛽/⚡ | `test_guess_game_session_only_and_back` |
| Pagina dei risultati: solo il modulo autonomia; seconda stima con una domanda | Fatto | `test_bias_modules_and_second_estimate`, `tests/test_bias_cases.py` |
| Resoconto: nessun modulo costi anche se arrivano stime sul conto; profilo solo dall'autonomia | Fatto: `classify_range_profile` in `p5/bias.py` | `test_bias_endpoint_and_fast_mode` |
| Vista aggregata e righe di esempio: solo autonomia | Fatto | `test_pilot_view_page_uses_example_until_five`, `docs/pilot/vista_aggregata.md` |
| Cosa resta nel codice per il futuro | `gap_saving`, `classify_profile`, `bill_bands`, `costsModule`, fasce `bias.fuel_bill_*` e `bias.power_bill_*` | `tests/test_bias.py` |

Prove: `pytest` 394 test passati.

## Da decidere prima della fase 2 (scritto dopo la fase 1)

1. **Regola 5 e catalogo**: il file chiede di non toccare `data/catalog.yaml` in questo giro. Il catalogo era già
   stato pubblicato il 15/12 (24 auto, 16 selezionabili) su richiesta: non l'ho più toccato.
2. **B2 «non stimare»**: le proposte delle elettriche hanno già consumi per strada `stimato` (fattori NRCan,
   dichiarati). Il gruppo decide se tenerli o lasciare i campi vuoti come chiede il B2.
3. **EV Database**: il gruppo ha chiesto di consultarlo a mano, con citazione, per le 8 elettriche. Il file del
   16/12 lo vieta ancora: serve la decisione scritta (chi e quando) prima di usare i valori.
4. **Budget delle domande (fase 2)**: oggi sono 5 di base + 3 adattive. Le quattro domande nuove devono stare
   dentro questo numero: alla fase 2 dirò quali tagliare.
