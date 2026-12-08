"""Formule mostrate nella pagina «Come è stato calcolato» (richiesta del gruppo dell'8/12, punto 1).

Ogni formula ha:
- `latex`: la formula come la vede l'utente (KaTeX, nel repository);
- `expr`: la stessa formula in Python, con i **nomi dei simboli di parameters.yaml e del codice**:
  `tests/test_formulas.py` la valuta e controlla che dia lo stesso numero della funzione del modello;
- `symbols`: per ogni simbolo il nome nel codice, la scrittura LaTeX, il significato e l'unità.

I passi del racconto (`STEP_TEXT`) dicono cosa entra, cosa esce e perché.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# Grandezze calcolate (non sono parametri): il nome è quello usato nel codice.
DERIVED = {"a", "P", "F", "c", "tco", "D_star", "delta_F", "delta_c", "delta", "price_eff", "road_tax_eq",
           "maintenance_fixed", "maintenance_per_km", "energy_per_km", "confidence", "N", "same_winner",
           "g", "cold_ratio", "hot_factor", "temp", "spent", "month", "running", "x_flip", "F_T", "F_E", "c_T", "c_E",
           "tco_T", "tco_E", "fe_urban", "fe_extra", "fe_highway", "g_urban", "g_extra", "g_highway"}


@dataclass(frozen=True)
class Symbol:
    name: str          # nome nel codice o in parameters.yaml
    tex: str
    meaning: str
    unit: str


@dataclass(frozen=True)
class Formula:
    id: str
    title: str
    latex: str
    expr: str
    symbols: tuple[Symbol, ...] = field(default_factory=tuple)


S = Symbol
_a = S("a", "a", "fattore di annualità: trasforma una spesa di oggi in una rata annua costante", "1/anno")
_r = S("r", "r", "tasso di sconto (costo del denaro)", "% all'anno")
_T = S("T", "T", "anni di possesso", "anni")
_km = S("adt_km", r"\mathit{km}", "chilometri percorsi in un anno", "km/anno")
_F = S("F", "F", "costi fissi annui: non dipendono dai km", "€/anno")
_c = S("c", "c", "costo per ogni km percorso", "€/km")

FORMULAS: dict[str, Formula] = {f.id: f for f in (
    Formula("annuity", "Fattore di annualità",
            r"a = \dfrac{r}{1-(1+r)^{-T}}", "r / (1 - (1 + r) ** (-T))", (_a, _r, _T)),
    Formula("purchase", "Prezzo pagato",
            r"P = \mathit{list\_price} - \mathit{discount} + \mathit{registration\_cost} + \mathit{wallbox\_cost}",
            "list_price - discount + registration_cost + wallbox_cost",
            (S("P", "P", "prezzo pagato all'acquisto", "€"), S("list_price", r"\mathit{list\_price}", "prezzo di listino", "€"),
             S("discount", r"\mathit{discount}", "sconto", "€"),
             S("registration_cost", r"\mathit{registration\_cost}", "immatricolazione e messa su strada", "€"),
             S("wallbox_cost", r"\mathit{wallbox\_cost}", "wallbox, solo per l'elettrica e solo se va comprata", "€"))),
    Formula("road_tax", "Bollo annuo equivalente",
            r"\mathit{road\_tax}_{eq} = a \cdot \sum_{y=1}^{T} \dfrac{\mathit{road\_tax}_y}{(1+r)^y}",
            "a * sum(road_tax[y - 1] / (1 + r) ** y for y in range(1, int(T) + 1))",
            (S("road_tax_eq", r"\mathit{road\_tax}_{eq}", "bollo annuo equivalente", "€/anno"), _a,
             S("road_tax", r"\mathit{road\_tax}_y", "bollo pagato nell'anno y", "€/anno"), _r, _T)),
    Formula("maintenance", "Manutenzione: parte fissa e parte per km",
            r"M_{fissa} = (1-q)\,M_{rif}, \qquad m_{km} = \dfrac{q\,M_{rif}}{\mathit{km}_{rif}}",
            "((1 - maintenance_km_share) * maintenance_annual_ref, maintenance_km_share * maintenance_annual_ref / maintenance_km_ref)",
            (S("maintenance_fixed", "M_{fissa}", "manutenzione fissa", "€/anno"),
             S("maintenance_per_km", "m_{km}", "manutenzione per km", "€/km"),
             S("maintenance_km_share", "q", "quota della manutenzione che cresce con i km", "% (0–100)"),
             S("maintenance_annual_ref", "M_{rif}", "manutenzione annua media della fonte", "€/anno"),
             S("maintenance_km_ref", r"\mathit{km}_{rif}", "km all'anno a cui si riferisce la media", "km/anno"))),
    Formula("fixed", "Costi fissi annui",
            r"F = \Big(P - \dfrac{R}{(1+r)^T}\Big)\,a - I\,a + \mathit{insurance} + \mathit{road\_tax}_{eq} + M_{fissa}",
            "(P - residual_value / (1 + r) ** T) * a - incentive * a + insurance + road_tax_eq + maintenance_fixed",
            (_F, S("P", "P", "prezzo pagato all'acquisto", "€"), S("residual_value", "R", "valore residuo a fine possesso", "€"),
             _r, _T, _a, S("incentive", "I", "incentivo all'acquisto", "€"),
             S("insurance", r"\mathit{insurance}", "assicurazione", "€/anno"),
             S("road_tax_eq", r"\mathit{road\_tax}_{eq}", "bollo annuo equivalente", "€/anno"),
             S("maintenance_fixed", "M_{fissa}", "manutenzione fissa", "€/anno"))),
    Formula("price_eff", "Prezzo dell'elettricità per kWh in batteria",
            r"p_{eff} = \beta\,\dfrac{(1-\mathit{pv})\,p_{casa}}{\eta_{casa}} + (1-\beta)\,\dfrac{p_{pub}}{\eta_{pub}}",
            "beta * (1 - pv_share) * price_home / eta_home + (1 - beta) * price_public / eta_public",
            (S("price_eff", "p_{eff}", "prezzo medio dell'energia che entra in batteria", "€/kWh"),
             S("beta", r"\beta", "quota dell'energia ricaricata a casa", "% (0–100)"),
             S("pv_share", r"\mathit{pv}", "quota della ricarica di casa coperta dal fotovoltaico", "% (0–100)"),
             S("price_home", "p_{casa}", "prezzo dell'elettricità a casa", "€/kWh"),
             S("eta_home", r"\eta_{casa}", "rendimento della ricarica a casa", "% (0–100)"),
             S("price_public", "p_{pub}", "prezzo della ricarica pubblica", "€/kWh"),
             S("eta_public", r"\eta_{pub}", "rendimento della ricarica pubblica", "% (0–100)"))),
    Formula("variable_thermal", "Costo per km della termica",
            r"c_T = \sum_k \alpha_k\,\dfrac{\mathit{fe}_k}{100}\,\mathit{fuel\_price} + m_{km}",
            "(alpha_urban * fe_urban + alpha_extra * fe_extra + alpha_highway * fe_highway) / 100 * fuel_price + maintenance_per_km",
            (S("c_T", "c_T", "costo per km della termica", "€/km"),
             S("alpha_urban", r"\alpha_k", "quota dei km sulla strada k (città, extraurbano, autostrada)", "% (0–100)"),
             S("fe_urban", r"\mathit{fe}_k", "consumo sulla strada k", "l/100 km"),
             S("fuel_price", r"\mathit{fuel\_price}", "prezzo del carburante", "€/l"),
             S("maintenance_per_km", "m_{km}", "manutenzione per km", "€/km"))),
    Formula("variable_electric", "Costo per km dell'elettrica",
            r"c_E = \sum_k \alpha_k\,\dfrac{\mathit{fe}_k\,g_k}{100}\,p_{eff} + m_{km}",
            "(alpha_urban * fe_urban * g_urban + alpha_extra * fe_extra * g_extra + alpha_highway * fe_highway * g_highway) / 100 * price_eff + maintenance_per_km",
            (S("c_E", "c_E", "costo per km dell'elettrica", "€/km"),
             S("alpha_urban", r"\alpha_k", "quota dei km sulla strada k", "% (0–100)"),
             S("fe_urban", r"\mathit{fe}_k", "consumo sulla strada k, misurato alla batteria", "kWh/100 km"),
             S("g_urban", "g_k", "correttivo della stagione (1 = nessun effetto)", "adimensionale"),
             S("price_eff", "p_{eff}", "prezzo medio dell'energia in batteria", "€/kWh"),
             S("maintenance_per_km", "m_{km}", "manutenzione per km", "€/km"))),
    Formula("tco", "Costo annuo di possesso",
            r"\mathit{TCO}(\mathit{km}) = F + c \cdot \mathit{km}", "F + c * adt_km",
            (S("tco", r"\mathit{TCO}", "costo totale di possesso in un anno", "€/anno"), _F, _c, _km)),
    Formula("delta", "Differenza tra le due auto",
            r"\Delta = \mathit{TCO}_E(\mathit{km}) - \mathit{TCO}_T(\mathit{km})", "tco_E - tco_T",
            (S("delta", r"\Delta", "differenza: se è negativa conviene l'elettrica", "€/anno"),
             S("tco_E", r"\mathit{TCO}_E", "costo annuo dell'elettrica", "€/anno"),
             S("tco_T", r"\mathit{TCO}_T", "costo annuo della termica", "€/anno"))),
    Formula("breakeven", "Punto di pareggio",
            r"D^* = \dfrac{\Delta F}{\Delta c} = \dfrac{F_E - F_T}{c_T - c_E}", "(F_E - F_T) / (c_T - c_E)",
            (S("D_star", "D^*", "km all'anno in cui le due auto costano uguale", "km/anno"),
             S("F_E", "F_E", "costi fissi dell'elettrica", "€/anno"), S("F_T", "F_T", "costi fissi della termica", "€/anno"),
             S("c_T", "c_T", "costo per km della termica", "€/km"), S("c_E", "c_E", "costo per km dell'elettrica", "€/km"))),
    Formula("season", "Correttivo della stagione",
            r"g_k = \dfrac{1}{12}\sum_{m=1}^{12} \Big[1 + (R_k - 1)\,\min\!\Big(1, \dfrac{23 - T_m}{33}\Big)\Big]",
            "sum(1 + (cold_ratio - 1) * min(1.0, (23 - t) / 33) for t in temp) / 12",
            (S("g", "g_k", "quanto il consumo cresce per il freddo nella strada k", "adimensionale"),
             S("cold_ratio", "R_k", "rapporto tra consumo d'inverno e consumo a 23 °C", "adimensionale"),
             S("temp", "T_m", "temperatura media del mese m (sotto i 23 °C)", "°C"))),
    Formula("confidence", "Confidenza",
            r"\mathit{conf} = \dfrac{1}{N}\sum_{i=1}^{N} \mathbf{1}\big[\operatorname{segno}\Delta_i = \operatorname{segno}\Delta_{base}\big]",
            "sum(same_winner) / N",
            (S("confidence", r"\mathit{conf}", "quota di scenari con lo stesso verdetto del caso base", "% (0–100)"),
             S("N", "N", "numero di scenari (dati incerti estratti con distribuzione triangolare)", "scenari"),
             S("same_winner", r"\mathbf{1}[\cdot]", "vale 1 se nello scenario i vince la stessa auto, altrimenti 0", "-"))),
    Formula("cumulative", "Spesa cumulata",
            r"S(m) = P - I + \sum_{j=1}^{m} \dfrac{C_{anno(j)}}{12}",
            "P - incentive + sum(running[(j - 1) // 12] / 12 for j in range(1, month + 1))",
            (S("spent", "S(m)", "soldi spesi fino al mese m, senza attualizzare e senza rivendere", "€"),
             S("P", "P", "prezzo pagato all'acquisto", "€"), S("incentive", "I", "incentivo all'acquisto", "€"),
             S("running", "C_{anno}", "costi di esercizio dell'anno: assicurazione, bollo, energia, manutenzione", "€/anno"),
             S("month", "m", "mese", "mesi"))),
    Formula("flip", "Valore che ribalta il verdetto",
            r"x^* : \ \Delta(x^*) = 0", "x_flip",
            (S("x_flip", "x^*", "valore di un solo dato, a parità di tutti gli altri, per cui le due auto costano uguale",
               "unità del dato"),)),
)}

STEP_TEXT: dict[str, dict] = {
    "thermal_line": {"formulas": ["annuity", "purchase", "road_tax", "maintenance", "fixed", "variable_thermal", "tco"],
                     "in": "prezzo, valore residuo, assicurazione, bollo, manutenzione, consumi per tipo di strada, prezzo del carburante, anni e tasso",
                     "out": "una retta: i costi fissi F (dove parte) e il costo per km c (quanto sale)",
                     "why": "il costo di un'auto cresce con i km in modo lineare: una parte non dipende da quanto guidi, l'altra sì"},
    "electric_line": {"formulas": ["price_eff", "variable_electric", "tco"],
                      "in": "gli stessi costi fissi, più i consumi in kWh e il prezzo dell'energia tra casa e colonnina",
                      "out": "la retta dell'elettrica: di solito parte più in alto e sale più piano",
                      "why": "l'elettrica costa di più all'acquisto ma meno per ogni km"},
    "breakeven": {"formulas": ["breakeven"],
                  "in": "costi fissi e costi per km delle due auto",
                  "out": "D*, i km all'anno in cui le due rette si incrociano, e quale auto conviene sopra e sotto",
                  "why": "con D* basta confrontare i tuoi km: non serve rifare il calcolo per ogni percorrenza"},
    "you_are_here": {"formulas": ["delta"], "in": "i tuoi km all'anno", "out": "la differenza di costo annuo tra le due auto",
                     "why": "è il verdetto per te: il segno dice quale conviene, il valore di quanto"},
    "incentive": {"formulas": ["fixed"], "in": "l'incentivo", "out": "la nuova retta dell'elettrica e il nuovo D*",
                  "why": "l'incentivo abbassa solo i costi fissi: sposta la retta in giù senza cambiarne la pendenza"},
    "season": {"formulas": ["season"], "in": "le temperature medie mensili del comune",
               "out": "un correttivo del consumo dell'elettrica", "why": "col freddo la batteria e il riscaldamento consumano di più"},
    "scenarios": {"formulas": ["delta"], "in": "minimo e massimo di ogni dato incerto",
                  "out": "la differenza nel caso più favorevole e meno favorevole all'elettrica",
                  "why": "mostra quanto può cambiare il risultato se i dati incerti vanno tutti nella stessa direzione"},
    "tornado": {"formulas": ["breakeven"], "in": "un dato alla volta portato al suo minimo e al suo massimo",
                "out": "di quanti km si sposta D* per ogni dato", "why": "dice quali dati conviene verificare per primi"},
    "alpha": {"formulas": ["variable_thermal", "variable_electric", "breakeven"], "in": "la quota di km in città, da 0 a 100%",
              "out": "D* per ogni quota", "why": "in città l'elettrica consuma meno della termica, in autostrada la differenza si riduce"},
    "cloud": {"formulas": ["confidence"], "in": "1000 scenari: i dati a cui hai risposto restano fissi, quelli incerti cambiano",
              "out": "la confidenza: la quota di scenari con lo stesso verdetto", "why": "dice quanto il verdetto resiste ai dati che non conosciamo"},
    "cumulative": {"formulas": ["cumulative"], "in": "prezzo pagato, incentivo, costi di esercizio di ogni anno",
                   "out": "quanti soldi sono usciti mese per mese", "why": "è il punto di vista del portafoglio, senza attualizzazione né rivendita"},
    "flip": {"formulas": ["flip", "delta"], "in": "un dato alla volta, gli altri fermi", "out": "il valore di quel dato che pareggia le due auto",
             "why": "dice quanto dovrebbe sbagliare un dato per cambiare il verdetto"},
    "hypotheses": {"formulas": [], "in": "", "out": "", "why": ""},
}


def as_dict() -> dict:
    """Per l'API: formule (senza l'espressione Python) e testi dei passi."""
    return {"formulas": {k: {"title": f.title, "latex": f.latex,
                             "symbols": [{"name": s.name, "tex": s.tex, "meaning": s.meaning, "unit": s.unit} for s in f.symbols]}
                         for k, f in FORMULAS.items()},
            "steps": STEP_TEXT}
