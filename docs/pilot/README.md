# Prova pilota

Risposte raccolte con consenso dopo il verdetto (file del 16/12, fase 5). È una **prova pilota**: poche persone, campione non rappresentativo, nessuna conclusione generale.

- `aggregato.csv`: mediane dei divari (autonomia e costi, prima e dopo i moduli) per gruppo. Compaiono solo i gruppi con almeno 5 persone (`min_group` in `data/privacy.yaml`); nessuna riga singola. Si rigenera con `python scripts/export_pilota.py`.
- Le righe singole e i gruppi sotto le 5 persone si scrivono in `data/raw/pilot/`, ignorata da git: servono all'analisi interna del gruppo e non si pubblicano.

Colonne: `variabile` (per cosa si raggruppa), `gruppo` (il valore), `persone`, `con_seconda_stima` (quante hanno rifatto le stime), le mediane di `gap_range` (stima su 10 / 10 − quota di viaggi coperti) e di `gap_saving` (risparmio stimato − risparmio calcolato sull'energia, €/anno), prima (`pre`) e dopo (`post`).

## Vista aggregata (beta)

- Pagina `/vista-aggregata` (link nel menu della home, «Vista aggregata (beta)») e file `vista_aggregata.md`, generato da `python scripts/pilot_aggregato.py`.
- Mostra: quante persone per ognuno dei quattro profili («12 su 20»), la media dei due divari, quante persone hanno cambiato la stima dopo i moduli, gli incroci con la risposta sulla gomma e con la fascia d'età, e un **esempio di vista per un concessionario** (per zona e per auto elettrica: cosa spiegare per primo). È un mock-up, non un prodotto.
- Stessa regola dei 5 ovunque, nessuna riga singola, nessuna percentuale, nessun test di significatività.
- Finché le risposte vere sono meno di 5, la pagina e il file usano righe **inventate** (`pilot_view.example` in `data/privacy.yaml`, `kind: esempio`) e lo dicono in un riquadro ben visibile. Non vanno nel report come dati.
- Prova a voce con 2-3 persone prima del test: `note_prova.md`.
