# Validazione: km dichiarati e km misurati

Lista del 4/12, F1–F3. Questa tabella si compila con le tracce GPS **vere** dei membri del gruppo: qui non c'è
nessun valore inventato. Finché è vuota, la sottostima dei km (`experience.km_underestimation`) resta un'**ipotesi**
con base 0 e massimo 20%, e il sito lo dichiara tra i limiti della pagina Metodologia.

## Esito della prima prova (5 e 6 dicembre 2026)

Dati in `data/validazione.yaml`, come comunicati dal gruppo: 4 tracce GPS (Fuelio), 281 km in due giorni,
3 foto del cruscotto abbinate per orario (la quarta traccia non ha foto).

| Confronto pulito | GPS | Cruscotto | Scarto |
|---|---|---|---|
| tratta 1 | 38,4 km | 38,6 km | −0,5% |
| tratta 2 | 110,9 km | 109,1 km | +1,6% |

- Il GPS è preciso (circa ±2%). I km mancanti nascono dal logger non avviato a ogni partenza: il 5/12 il parziale
  del cruscotto dice 91,6 km contro 66,2 tracciati (copertura circa 72%); il 6/12 mancano circa 10 km tra le due tracce.
- Quindi `experience.km_underestimation` **non** ha un numero unico: 0–2% per traccia, fino al 28% per giornata per
  colpa delle registrazioni. Il sito continua a usare 0 finché la validazione non è chiusa.
- Consumo letto sul cruscotto: circa 5,0 l/100 km (media 48 km/h) e 5,8 l/100 km (media 75 km/h, quasi metà dei km
  oltre 110 km/h).
- Soglie di velocità per i tipi di strada: 50 e 110 km/h su finestre di 15 s (il singolo punto ha picchi fino a
  270 km/h). La quota «autostrada» dipende molto dalla soglia: 54% con 90 km/h, 34% con 110 km/h. Provvisorie,
  dichiarate nella Metodologia.
- **Scarto simulato–GPS** = (sim − GPS) / GPS: si calcola quando il gruppo consegna la descrizione della settimana fatta
  prima e l'output del sito. Finché mancano, nessun numero.

## Come si raccoglie un dato

0. **Protocollo:** foto dell'odometro all'inizio e alla fine di ogni giornata; logger acceso a ogni partenza, anche
   per i tragitti brevi.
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
