# Validazione: km dichiarati e km misurati

Lista del 4/12, F1–F3. Questa tabella si compila con le tracce GPS **vere** dei membri del gruppo: qui non c'è
nessun valore inventato. Finché è vuota, la sottostima dei km (`experience.km_underestimation`) resta un'**ipotesi**
con base 0 e massimo 20%, e il sito lo dichiara tra i limiti della pagina Metodologia.

## Come si raccoglie un dato

1. Per una settimana tipica registra i viaggi in auto con un'app che esporta GPX o CSV (colonne `time, lat, lon`).
2. **Prima** di guardare le tracce, fai l'intervista sul sito e scrivi i km/anno che hai dichiarato
   (Veloce o Guidata, indicalo) e le quote di strada.
3. Lancia, dal tuo computer:

   ```bash
   python scripts/km_da_traccia.py tracce/*.gpx --giorni 7 --dichiarati <km dichiarati>
   ```

   Le tracce restano sul tuo computer: nel repository va solo la riga della tabella, senza nome e senza percorsi.
4. Copia i valori nella tabella sotto. Le soglie di velocità per città e autostrada sono in
   `data/parameters.yaml`, gruppo `validation`, e sono anch'esse ipotesi da validare.

## Tabella

| Persona (sigla) | Modo dell'intervista | km/anno dichiarati | km/anno misurati | Sottostima | Città dichiarata | Città misurata | Autostrada dichiarata | Autostrada misurata | Giorni di traccia | Note |
|---|---|---|---|---|---|---|---|---|---|---|
| | | | | | | | | | | |

## Cosa farne

- Con almeno 3–4 righe si può proporre al gruppo un valore di `experience.km_underestimation` con il suo intervallo
  (media e minimo/massimo della colonna «Sottostima»), da scrivere in `data/parameters.yaml` con fonte «validazione
  del gruppo, N persone, data».
- Se le quote di strada misurate sono molto diverse da quelle dichiarate, vanno riviste le soglie di velocità o i
  modelli di settimana in `data/week_templates.yaml`.
- Fino ad allora il valore resta «ipotesi»: è una decisione del gruppo (§9 della lista).
