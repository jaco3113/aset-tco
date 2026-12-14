# Verifica dei numeri del sito

Generato da `scripts/verifica_modello.py` il 2026-12-14. Tolleranza 1%. I numeri sono inventati (specifica v4, §14.1) e servono solo alla verifica.

Colonne: **atteso** è il valore della specifica o del piano di lavoro; **ricalcolo** è l'aritmetica scritta per esteso nello script, senza usare il codice del sito; **sito** è il valore del codice del sito. Lo scostamento è quello del sito rispetto all'atteso. Il ricalcolo non sostituisce il calcolo a mano del gruppo: serve a vedere se il codice e le formule scritte coincidono.

| Caso | Grandezza | Atteso | Ricalcolo | Sito | Scost. sito/atteso | Scost. sito/ricalcolo | Esito |
|---|---|---|---|---|---|---|---|
| 1 | fattore di annualità a | 0,172548 | 0,172548 | 0,172548 | 0,00% | 0,00% | OK |
| 1 | F termica (€/anno) | 2.950,6 | 2.950,6 | 2.950,6 | 0,00% | 0,00% | OK |
| 1 | F elettrica (€/anno) | 4.361,0 | 4.361,0 | 4.361,0 | 0,00% | 0,00% | OK |
| 1 | c termica (€/km) | 0,148 | 0,148 | 0,148 | 0,00% | 0,00% | OK |
| 1 | c elettrica (€/km) | 0,06777 | 0,067768 | 0,067768 | 0,00% | 0,00% | OK |
| 1 | D* (km/anno) | 17.579,0 | 17.578,9 | 17.578,9 | 0,00% | 0,00% | OK |
| 1 | TCO annuo termica a 10 250 km, calcolatore dettagliato | 4.467,6 | 4.467,6 | 4.467,6 | 0,00% | 0,00% | OK |
| 1 | TCO annuo elettrica a 10 250 km, calcolatore dettagliato | 5.055,6 | 5.055,6 | 5.055,6 | 0,00% | 0,00% | OK |
| 1 | D* nel calcolatore dettagliato, q = 1 | 17.579,0 | 17.578,9 | 17.578,9 | 0,00% | 0,00% | OK |
| A1 | D* con manutenzione tutta fissa, q = 0: modello | 19.264,0 | 19.264,1 | 19.264,1 | 0,00% | 0,00% | OK |
| A1 | D* con manutenzione tutta fissa, q = 0: calcolatore dettagliato | 19.264,0 | 19.264,1 | 19.264,1 | 0,00% | 0,00% | OK |
| 2 | D* con α urbano = 0 | 24.790,0 | 24.793,2 | 24.793,2 | 0,01% | 0,00% | OK |
| 2 | D* con α urbano = 1 | 13.620,0 | 13.616,7 | 13.616,7 | 0,02% | 0,00% | OK |
| 3 | incentivo 3000 €: quota annua | 517,6 | 517,6 | 517,6 | 0,01% | 0,00% | OK |
| 3 | incentivo 3000 €: D* | 11.127,0 | 11.127,0 | 11.127,0 | 0,00% | 0,00% | OK |
| 4 | r = 0: a | 0,166667 | 0,166667 | 0,166667 | 0,00% | 0,00% | OK |
| 4 | r = 0: TCO nominale − attualizzato (termica) | 0 | 0 | 0 | 0,00% | 0,00% | OK |
| 5 | β = 0: prezzo dell'elettrica senza wallbox (€) | 30.000,0 | 30.000,0 | 30.000,0 | 0,00% | 0,00% | OK |
| 6 | bollo, media semplice (€/anno) | 5 | 5 | 5 | 0,00% | 0,00% | OK |
| 6 | bollo attualizzato, r = 1% (€/anno) | 4,88 | 4,87645 | 4,87645 | 0,07% | 0,00% | OK |
| 6 | bollo attualizzato, r = 3% (€/anno) | 4,64 | 4,63793 | 4,63793 | 0,04% | 0,00% | OK |
| 7 | energia: 10 000 km, 18 kWh/100 km, η 90%, 0,30 €/kWh (€) | 600,0 | 600,0 | 600,0 | 0,00% | 0,00% | OK |

Note:

- caso 1, D* (km/anno): stato ev_cheaper_above: a 10 250 km vince la termica.
- caso 1, TCO annuo termica a 10 250 km, calcolatore dettagliato: costo annuo equivalente dalla API /api/compute.
- caso 1, TCO annuo elettrica a 10 250 km, calcolatore dettagliato: costo annuo equivalente dalla API /api/compute.
- caso 1, D* nel calcolatore dettagliato, q = 1: stessa formula del modello dell'intervista (A2).
- caso 6, bollo, media semplice (€/anno): solo confronto: non entra più in F.
- caso 6, bollo attualizzato, r = 1% (€/anno): entra in F.
- caso 6, bollo attualizzato, r = 3% (€/anno): entra in F.

## Test automatici

335 test: 334 passati, 0 falliti, 1 saltati.

| File | Passati | Falliti | Saltati |
|---|---|---|---|
| `tests/test_analysis.py` | 9 | 0 | 0 |
| `tests/test_catalog.py` | 12 | 0 | 1 |
| `tests/test_catalog_import.py` | 9 | 0 | 0 |
| `tests/test_configurator.py` | 10 | 0 | 0 |
| `tests/test_contrast.py` | 39 | 0 | 0 |
| `tests/test_contrib.py` | 6 | 0 | 0 |
| `tests/test_engine.py` | 4 | 0 | 0 |
| `tests/test_equivalenza.py` | 6 | 0 | 0 |
| `tests/test_experience.py` | 21 | 0 | 0 |
| `tests/test_experiments.py` | 6 | 0 | 0 |
| `tests/test_formulas.py` | 13 | 0 | 0 |
| `tests/test_impact.py` | 7 | 0 | 0 |
| `tests/test_interview.py` | 27 | 0 | 0 |
| `tests/test_levers.py` | 6 | 0 | 0 |
| `tests/test_model.py` | 56 | 0 | 0 |
| `tests/test_parameters.py` | 10 | 0 | 0 |
| `tests/test_ranking.py` | 10 | 0 | 0 |
| `tests/test_rdw.py` | 5 | 0 | 0 |
| `tests/test_risk.py` | 9 | 0 | 0 |
| `tests/test_site_model.py` | 17 | 0 | 0 |
| `tests/test_tracks.py` | 9 | 0 | 0 |
| `tests/test_ui.py` | 13 | 0 | 0 |
| `tests/test_verifica.py` | 5 | 0 | 0 |
| `tests/test_volta_logic.py` | 5 | 0 | 0 |
| `tests/test_web.py` | 11 | 0 | 0 |
| `tests/test_weekly.py` | 9 | 0 | 0 |

Il valore atteso, osservato e lo scostamento dei test numerici sono nella tabella sopra; il riferimento di regressione è `docs/verifica/riferimento_regressione.json`, controllato da `tests/test_verifica.py`.
