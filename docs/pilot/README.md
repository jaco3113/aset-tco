# Prova pilota

Risposte raccolte con consenso dopo il verdetto (file del 16/12, fase 5). È una **prova pilota**: poche persone, campione non rappresentativo, nessuna conclusione generale.

- `aggregato.csv`: mediane dei divari (autonomia e costi, prima e dopo i moduli) per gruppo. Compaiono solo i gruppi con almeno 5 persone (`min_group` in `data/privacy.yaml`); nessuna riga singola. Si rigenera con `python scripts/export_pilota.py`.
- Le righe singole e i gruppi sotto le 5 persone si scrivono in `data/raw/pilot/`, ignorata da git: servono all'analisi interna del gruppo e non si pubblicano.

Colonne: `variabile` (per cosa si raggruppa), `gruppo` (il valore), `persone`, `con_seconda_stima` (quante hanno rifatto le stime), le mediane di `gap_range` (stima su 10 / 10 − quota di viaggi coperti) e di `gap_saving` (risparmio stimato − risparmio calcolato sull'energia, €/anno), prima (`pre`) e dopo (`post`).
