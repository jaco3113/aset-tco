# Tempi di calcolo

Lista del 4/12, C3. Misurati con `python scripts/tempo_montecarlo.py` il 4/12/2026 nel container di sviluppo (Python 3.13),
coppia d'esempio, 10.250 km, strade miste, box, 5 anni. Monte Carlo: N = 1000, distribuzioni triangolari (min, base, max),
seme fisso 1; il verdetto è robusto sopra 0,90.

| Calcolo | Tempo (mediana di 5) |
|---|---|
| confidenza, N = 1000, seme 1 | 0.047 s |
| risposta dell'intervista (/api/interview) | 0.134 s |
| intervista con il racconto (story) | 0.218 s |
