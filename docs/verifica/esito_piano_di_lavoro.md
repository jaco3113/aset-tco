# P5 – Esito del piano di lavoro del 2 dicembre 2026

Risposta al documento «P5 – Cosa va fatto sul modello». I numeri del controllo sono in
`verifica_modello.md`, generato da `scripts/verifica_modello.py`.

## 1. Controllo dei numeri (sezione 2 del piano)

Per ogni caso sono stati confrontati tre valori: quello atteso dalla specifica, un ricalcolo con l'aritmetica
scritta per esteso, che non usa il codice del sito, e il valore restituito dal sito. Il sito ha due calcolatori e
sono stati controllati entrambi: il modello dell'intervista (`p5/model.py`) e il calcolatore dettagliato della
pagina principale, chiamato attraverso la sua API.

**Esito: 19 valori su 20 coincidono entro l'1%**, quasi tutti sotto lo 0,1%.

**Unica differenza: il pareggio del calcolatore dettagliato**, 19.264 km/anno invece di 17.579. Il costo annuo a
10.250 km coincide, quindi la differenza nasce solo dalla manutenzione. Il calcolatore dettagliato la chiede in
€/anno e la tiene fissa al variare dei km, mentre il modello della specifica la tratta come costo per km.
È la stessa contraddizione del punto D06, ma nel codice del sito. Il controllo a mano lo conferma:
ΔF diventa 1.410,4 − (410 − 256,25) = 1.256,7 €/anno, Δc diventa 0,0652 €/km e D* vale 19.265 km/anno.

Il ricalcolo dello script non sostituisce il calcolo a mano del gruppo chiesto dal piano. Serve a vedere se il codice
fa quello che dicono le formule.

## 2. Correzioni (sezione 3 del piano)

| N. | Cosa | Stato |
|---|---|---|
| 1 (D13) | Rapporto dei test | **Fatto.** `scripts/verifica_modello.py` esegue pytest e scrive per ogni caso il valore atteso, osservato, lo scostamento e l'esito. Il riferimento di regressione è `riferimento_regressione.json` e `tests/test_verifica.py` lo controlla. |
| 2 (D06) | Manutenzione per km | **Fatto nel modello dell'intervista**: l'ipotesi contraddittoria è stata tolta dal sito, e un nuovo test controlla che D* cambi quando cambia la manutenzione per km. **Da decidere per il calcolatore dettagliato**, dove la manutenzione è ancora in €/anno (vedi sopra). In `parameters.yaml` la manutenzione per km resta vuota: le fonti trovate danno solo €/anno, 314 € termica e 182 € elettrica, e il gruppo deve scegliere come convertirle. |
| 3 (D03) | Bollo attualizzato | **Fatto.** Nuova funzione `road_tax_equivalent`: ogni pagamento è attualizzato e moltiplicato per il fattore di annualità. Dà 4,88 €/anno a r = 1% e 4,64 €/anno a r = 3%; con r = 0 coincide con la media semplice. Ora i flussi anno per anno e F + c·km danno lo stesso costo annuo anche con un bollo variabile. |
| 4 (D07) | Valore residuo e km | **Lasciato come limite dichiarato**, scritto tra le ipotesi del sito. Aggiungere la perdita per km è una scelta del gruppo. |
| 5 (D14) | Tipo e territorio dei dati | **Fatto.** Ogni parametro ha `kind`, cioè misurato, dichiarato o stimato, e `territory`. Compaiono nella pagina Metodologia. La classificazione è una proposta dell'agente letta dalle fonti e va controllata. Restano da completare i riferimenti bibliografici. |
| 6 (D09) | Stato della wallbox | **Fatto.** Quattro stati: da comprare, già disponibile, condivisa, assente. Il costo entra solo se va comprata. L'intervista chiede quale dei quattro. |
| 7 (D08) | Definizione di β | **Fatto nel sito**, nel codice e nella pagina Metodologia: β è la quota dell'energia lato batteria ricaricata a casa. Va riportata anche nella specifica. |
| 8 (D01, D05) | Testo del report | Da fare nel report. |
| 9 (D04) | Bisezione | **Fatto.** Il calcolatore dettagliato usa davvero la bisezione. Ora riconosce le rette parallele, cioè Δc quasi zero, e segnala dove cadrebbe il pareggio quando è fuori dall'intervallo cercato. Il modello dell'intervista usa la formula chiusa. |
| 10 (D11) | Correttivi non calibrati | Scritto tra le ipotesi del sito. Va dichiarato anche nel report. |

## 3. Già risolto nella v4 (sezione 4 del piano)

- **D02, conversione del consumo:** il caso 7 dà 600 €. C'è anche un test dedicato.
- **D10, viaggi:** il simulatore della settimana tipo è nel codice (`p5/weekly.py`) e nell'intervista.
- **D12, sensibilità:** tornado, scenari e Monte Carlo sono nel codice (`p5/analysis.py`).

## 4. Cosa serve per chiudere la revisione (sezione 5 del piano)

- Il codice delle funzioni di TCO, pareggio, consumo, finanziamento, wallbox e bollo si trova in `p5/model.py`,
  `p5/site_model.py` e `p5/cashflow.py`.
- La specifica v4 completa è in `docs/specifica_v4.md`.
- Il rapporto di esecuzione dei test è nella seconda parte di `verifica_modello.md`.
