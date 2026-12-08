# Crediti

## Codice di terze parti

| Componente | Uso | Licenza | Dove |
|---|---|---|---|
| [Chart.js](https://www.chartjs.org) 4.4.1, © 2023 Chart.js Contributors | grafici del sito | MIT | `web/static/vendor/` (copia locale) |
| [KaTeX](https://katex.org) 0.16.11, © Khan Academy and other contributors | formule della pagina «Come è stato calcolato» | MIT | `web/static/vendor/katex/` (copia locale, con i caratteri) |
| [FastAPI](https://fastapi.tiangolo.com), [Uvicorn](https://www.uvicorn.org), [Pydantic](https://docs.pydantic.dev) | server del sito | MIT / BSD-3-Clause | dipendenze in `requirements*.txt` |
| [PyYAML](https://pyyaml.org) | lettura dei file dei dati | MIT | dipendenza |
| [pytest](https://pytest.org), [HTTPX](https://www.python-httpx.org) | test | MIT / BSD-3-Clause | dipendenze di sviluppo |
| [Playwright](https://playwright.dev) | test dell'interfaccia nel browser | Apache-2.0 | solo per i test, non incluso |
| [Streamlit](https://streamlit.io), [Altair](https://altair-viz.github.io), [pandas](https://pandas.pydata.org) | primo configuratore (`app/`) | Apache-2.0 / BSD-3-Clause | dipendenze |

## Caratteri

Lora, Montserrat e Playfair Display, da [Google Fonts](https://fonts.google.com), licenza SIL Open Font License 1.1.
Il sito li carica da `fonts.googleapis.com`.

## Immagini

| File | Contenuto | Autore | Licenza |
|---|---|---|---|
| `data/images/volta/volta_*.png` (5 file) | la mascotte Volta nei cinque umori | **da completare dal gruppo** | **da completare** |
| `data/images/home/hero.*` | immagine della home | **da fornire dal gruppo**: finché manca, la home mostra un riquadro neutro | se generata con un'AI: strumento, prompt e data |

Le foto delle auto, quando ci saranno, vanno elencate in `data/images/CREDITS.md` con file, autore, licenza e fonte.

## Dati

Le fonti di ogni numero sono scritte nei file dei dati, accanto al valore. L'elenco completo, generato da quei file,
è in [`docs/bibliografia.md`](docs/bibliografia.md); i dati ancora senza fonte o d'esempio sono in
[`docs/dati_da_verificare.md`](docs/dati_da_verificare.md). I valori in `data/demo/` sono inventati per provare il sito.

## Strumenti

Parte del codice e dei documenti è stata scritta con l'aiuto di un agente di programmazione (Claude Code);
come è stato usato è descritto nel `README.md`, sezione «Come è stato usato l'agente».
