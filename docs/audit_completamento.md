# Audit iniziale – lista di completamento del 4 dicembre 2026

Fatto **prima** di scrivere codice, sul ramo `claude/funny-sagan-1mmlx6`, commit `559e902`.

Esecuzione di partenza:
- `python -m pytest -q` → **160 passati, 1 saltato**, 0 falliti.
- `python scripts/verifica_modello.py --check` → «regressione: nessuna differenza». Però il riferimento confronta il
  sito con il valore del sito salvato, non con il valore atteso (vedi A3). Nella tabella di verifica c'è una riga
  DIVERSO: il pareggio del calcolatore dettagliato è 19.264 invece di 17.579.
- Tempo di una chiamata `/api/interview` con Monte Carlo a 1000 campioni: **0,11–0,14 s**.

Legenda: **fatto**, **parziale**, **mancante**, **n.a.** (non applicabile).

| Punto | Stato | Prova | Cosa resta |
|---|---|---|---|
| A1 Manutenzione con quota q | mancante | `p5/model.py`: c'è solo `maintenance_per_km`; il calcolatore dettagliato (`p5/site_model.py`) usa €/anno | modello M_fissa + m_km·km, parametri, test |
| A2 Un solo modello | mancante | due modelli separati; `docs/verifica/verifica_modello.md`, riga «D* nel calcolatore dettagliato» 19.264 contro 17.579 | stesso D* a parità di input, test su 5 casi |
| A3 Regressione contro valori indipendenti | parziale | `tests/test_verifica.py` confronta con il valore del sito salvato in `riferimento_regressione.json` | confrontare con il valore atteso o con il ricalcolo |
| A4 Valore residuo senza km | parziale | ipotesi in `p5/experience.py` (HYPOTHESES), visibile nella pagina Metodologia | dirlo nel risultato quando il verdetto è sensibile al residuo |
| A5 Specifica aggiornata | mancante | `docs/specifica_v4.md` non tocca β, q, bollo attualizzato | aggiornare la specifica |
| B1 Confidenza | parziale | `confidence_display` in `p5/experience.py`; barra nella scheda di riepilogo a destra; con `None` mostra «dati insufficienti» | barra vicino a Volta, testo «ancora nessuna incertezza dichiarata», test |
| B2 Fumetto «Ho già la risposta» | mancante | `interview.js`: a confidenza robusta salta da solo al verdetto (`S.jumped`) | fumetto con isteresi 0,90/0,88, una volta per sessione, due pulsanti, test |
| B3 Spiegazione della confidenza | mancante | — | frase su cosa la rende alta o cosa manca |
| B4 Fumetto di avanzamento | parziale | sotto la barra delle tappe «Mancano N tappe, circa X secondi» | fumetto sopra Volta con le domande rimaste |
| B5 Animazione di Volta | parziale | `interview.css`: respiro, dissolvenza, salto; `prefers-reduced-motion` nel CSS | ali e coda (livello A), test dell'interfaccia; il livello B richiede immagini separate |
| B6 Scommessa iniziale | fatto | passo «bet» in `interview.js`; confronto in `renderVerdict`; `Bet` non entra in `build_interview_state` | test che la scommessa non cambi il calcolo |
| B7 Coppia dimostrativa | parziale | coppia iniziale con D* ≈ 30.100 km e km tipici 11.500: confidenza 0,975 senza risposte, verdetto banale | coppia con pareggio vicino ai km tipici |
| B8 Settimana tipo | fatto | `p5/weekly.py`, `tests/test_weekly.py` (13.440 km, quote, 300 km, 14.784 con 0,10), interfaccia Guidata | verifica nel browser durante il blocco B |
| C1 Pagina a scroll | parziale | `/come-e-calcolato`, `export_story_json`, 11 passi | mancano costo cumulato e «cosa cambierebbe il verdetto» |
| C2 Cinque stati del pareggio | parziale | `classify_breakeven` e test di stato in `tests/test_model.py` | testo e grafico per ogni stato nell'interfaccia, test |
| C3 Monte Carlo | parziale | `confidence` con 1000 campioni triangolari, seme fisso, soglia 0,90 | misurare e riportare il tempo di calcolo |
| C4 Tornado | parziale | `sensitivity_d_star`: i parametri con intervallo | aggiungere q della manutenzione, durata e tasso come scenari |
| C5 Livelli Veloce e Guidata | parziale | interruttore Veloce/Guidata nel passo dei km | passando da Guidata a Veloce si perde la settimana |
| C6 Esportazione | parziale | `export_story_json`; `test_story_json` | test di coerenza con verdetto, confidenza, parametri, fonti mostrati |
| D1 Parametri completi | parziale | `kind` e `territory` su tutti i 34 parametri; 13 valori `null` | tipo «esempio», `docs/dati_da_verificare.md` ordinato per effetto |
| D2 Catalogo 20–24 vetture | mancante | `data/catalog.yaml` vuoto; catalogo di prova con 7 vetture inventate | dati veri: lavoro del gruppo, nessun dato da inventare |
| D3 Territorio e stagione | parziale | `temperature_factor` testato su §14.2; il comune non cambia nulla, lo dice l'intervista; `climate_monthly_temp.csv` ha solo medie annuali | temperature mensili, bollo e RC per territorio |
| D4 Bibliografia | mancante | fonti nel campo `source`, senza bibliografia | elenco dei riferimenti collegato ai parametri |
| E1 Metodologia con limiti | parziale | `web/static/metodologia.html`, ipotesi da `/api/interview/methodology` | sezione «limiti dichiarati» completa |
| E2 CREDITS.md | parziale | `data/images/volta/CREDITS.md`: prompt e data «da compilare dal gruppo» | prompt e data dal gruppo; fonti dei dati e licenze |
| E3 README | parziale | il capitolo «Avvio» parte da Streamlit | avvio FastAPI, test, rigenerazione della regressione |
| E4 Dichiarazioni in interfaccia | parziale | etichetta «esempio» e banner del catalogo di prova | «da verificare» dove il dato manca |
| F1 Strumento GPX/CSV | mancante | — | script per il gruppo |
| F2 Confronto settimana–traccia | mancante | — | output per persona e tabella in `docs/validazione/` |
| F3 `km_underestimation` | parziale | in `parameters.yaml` con base 0 e max 0,2 | marcarlo «ipotesi» |
| F4 Consumi | mancante | — | facoltativo |
| G1 Test e rapporto | parziale | rapporto in `docs/verifica/verifica_modello.md` | nuovi test per A1, B2, C2, B8, C6 |
| G2 Nessun testo interno | parziale | `test_no_internal_text_in_ui` su HTML, JS e risposte API | controllo sulle schermate visualizzate |
| G3 Accessibilità | parziale | reduced motion nel CSS e nei grafici; pulsanti veri | test con la tastiera e del contrasto |
| G4 Privacy della sessione pubblico | n.a. | la scommessa del pubblico non c'è | diventa applicabile con H1 |
| G5 Deploy | parziale | `render.yaml`, Procfile; il sito su Render legge `main` | prova di avvio da zero |
| G6 Regressione | fatto | `--check` passa | da rifare dopo A3 |
