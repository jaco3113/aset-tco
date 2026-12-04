"""Configuratore P5 – Termico o elettrico (specifica v2, §9, modalità Veloce).

Avvio, dalla cartella p5_v2:
    python -m streamlit run app/streamlit_app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from p5 import MissingDataError, load_catalog, load_parameters  # noqa: E402
from p5.analysis import (  # noqa: E402
    home_charging_value,
    monte_carlo,
    scenario_verdict,
    sensitivity,
    spider,
    winter_feasibility,
)
from p5.configurator import (  # noqa: E402
    POWERTRAIN_LABELS,
    Answers,
    compare,
    filter_catalog,
    load_profiles,
    merge_parameters,
    option_effects,
    suggest_equivalent,
    summary_text,
    verdict_sentence,
)

DATA = ROOT / "data"
STEPS = ["Auto", "Versione", "Il tuo uso", "Opzioni", "Alternativa", "Risultato"]
# Palette: blu chiaro per l'interfaccia, blu per l'elettrica, grigio ardesia per la termica.
THERMAL_COLOR, ELECTRIC_COLOR = "#5c6b7a", "#1c7ed6"
ACCENT, ACCENT_LIGHT, INK = "#339af0", "#a5d8ff", "#1b2733"
STATUS_TEXT = {
    "ev_cheaper_above": "l'elettrica conviene sopra il pareggio",
    "ev_cheaper_below": "l'elettrica conviene sotto il pareggio",
    "ev_always_cheaper": "l'elettrica conviene sempre",
    "ev_never_cheaper": "l'elettrica non conviene mai",
    "equal": "costi identici",
}
PARAM_LABELS = {
    "common.r": "Tasso di sconto", "common.fuel_price_petrol": "Prezzo benzina",
    "common.fuel_price_diesel": "Prezzo gasolio",
    "common.price_home": "Prezzo elettricità a casa", "common.price_public": "Prezzo elettricità pubblica",
    "common.eta_home": "Rendimento ricarica a casa", "common.eta_public": "Rendimento ricarica pubblica",
    "category.registration_cost": "Immatricolazione e messa su strada", "category.wallbox_cost": "Wallbox",
    "category.insurance_ice": "Assicurazione (termica)", "category.insurance_bev": "Assicurazione (elettrica)",
    "category.road_tax_ice": "Bollo (termica)", "category.road_tax_bev": "Bollo (elettrica)",
    "category.maintenance_annual_ref_ice": "Manutenzione annua (termica)", "category.maintenance_annual_ref_bev": "Manutenzione annua (elettrica)", "category.maintenance_km_ref": "Km di riferimento della manutenzione", "category.maintenance_km_share": "Quota della manutenzione che dipende dai km",
}

st.set_page_config(page_title="Termico o elettrico", page_icon="🚗", layout="wide")


# ── Dati ────────────────────────────────────────────────────────────────────

@st.cache_data
def load_data(use_demo: bool):
    real_catalog = load_catalog(DATA / "catalog.yaml")
    catalog_is_demo = len(real_catalog) == 0
    catalog = load_catalog(DATA / "demo" / "catalog_demo.yaml") if catalog_is_demo else real_catalog
    real_params = load_parameters(DATA / "parameters.yaml")
    fallback = load_parameters(DATA / "demo" / "parameters_demo.yaml") if use_demo else None
    params, borrowed = merge_parameters(real_params, fallback)
    return catalog, catalog_is_demo, params, sorted(borrowed), real_params.missing(), load_profiles(DATA / "profiles.yaml")


def eur(v: float) -> str:
    return f"{v:,.0f} €".replace(",", ".")


def num(v: float, digits: int = 0) -> str:
    return f"{v:,.{digits}f}".replace(",", "X").replace(".", ",").replace("X", ".")


# ── Stato ───────────────────────────────────────────────────────────────────

S = st.session_state
S.setdefault("step", 0)
S.setdefault("model_key", None)
S.setdefault("entry_id", None)
S.setdefault("alt_id", None)
S.setdefault("answers", {})


def go(step: int) -> None:
    S.step = max(0, min(step, len(STEPS) - 1))


def answers() -> Answers:
    return Answers(**S.answers)


def remember(key: str, value) -> None:
    S.answers[key] = value


# ── Silhouette locali (§8: nessuna immagine esterna) ────────────────────────

SILHOUETTES = {
    "citycar": "M14 46 Q16 30 34 28 L52 18 Q60 14 74 16 L92 18 Q104 20 110 34 L118 38 Q124 40 124 46 Z",
    "berlina": "M6 46 Q8 34 24 32 L44 20 Q52 16 66 16 L90 18 Q100 20 108 30 L126 34 Q134 36 134 46 Z",
    "suv": "M8 46 L8 30 Q10 24 20 24 L36 14 Q42 10 54 10 L98 10 Q108 10 114 20 L126 24 Q132 26 132 36 L132 46 Z",
}


def silhouette(body_type: str, color: str) -> str:
    path = SILHOUETTES.get(str(body_type).lower(), SILHOUETTES["berlina"])
    return (f'<svg viewBox="0 0 140 56" width="100%" height="78" role="img" aria-label="Silhouette {body_type}">'
            f'<path d="{path}" fill="{color}" opacity="0.85"/>'
            f'<circle cx="38" cy="46" r="8" fill="#2a2d34"/><circle cx="104" cy="46" r="8" fill="#2a2d34"/>'
            f'<circle cx="38" cy="46" r="3" fill="#f1f3f5"/><circle cx="104" cy="46" r="3" fill="#f1f3f5"/></svg>')


def car_image(entry) -> None:
    image_file = entry.get("image_file")
    if image_file and (DATA / "images" / image_file).exists():
        st.image(str(DATA / "images" / image_file), width="stretch")
        if entry.get("image_credit"):
            st.caption(f"Foto: {entry.get('image_credit')} · {entry.get('image_license') or 'licenza non indicata'}")
    else:
        color = ELECTRIC_COLOR if entry.is_electric else THERMAL_COLOR
        st.markdown(silhouette(entry.data["body_type"], color), unsafe_allow_html=True)


def powertrain_badge(entry) -> str:
    color = ELECTRIC_COLOR if entry.is_electric else THERMAL_COLOR
    return f":{'blue' if entry.is_electric else 'gray'}-badge[{POWERTRAIN_LABELS[entry.powertrain]}]"


# ── Barra laterale: dati e riepilogo ────────────────────────────────────────

with st.sidebar:
    st.markdown("### Riepilogo")
    use_demo = st.toggle("Completa i dati mancanti con i dati di prova", value=True,
                         help="I valori non ancora compilati in data/parameters.yaml vengono presi da data/demo/. "
                              "Sono numeri inventati, solo per provare il configuratore.")

catalog, catalog_is_demo, params, borrowed, real_missing, profiles = load_data(use_demo)
entry = catalog.by_id(S.entry_id) if S.entry_id else None
alt_entry = catalog.by_id(S.alt_id) if S.alt_id else None

if catalog_is_demo or borrowed:
    parts = []
    if catalog_is_demo:
        parts.append("il catalogo è quello di prova")
    if borrowed:
        parts.append(f"{len(borrowed)} parametri vengono dai dati di prova")
    st.warning("**Dati di prova inventati:** " + " e ".join(parts) +
               ". I risultati servono solo a provare il configuratore, non a scegliere un'auto.", icon="⚠️")

result, result_error = None, None
if entry and alt_entry:
    try:
        result = compare(entry, alt_entry, answers(), params, profiles)
    except MissingDataError as exc:
        result_error = str(exc)
    except ValueError as exc:
        result_error = str(exc)

with st.sidebar:
    def line(label: str, value: str) -> None:
        st.markdown(f"<div style='display:flex;justify-content:space-between;gap:8px;font-size:0.9rem'>"
                    f"<span style='color:#6c757d'>{label}</span><span style='text-align:right'>{value}</span></div>",
                    unsafe_allow_html=True)

    line("Auto", entry.display_name if entry else "—")
    line("Alternativa", alt_entry.display_name if alt_entry else "—")
    a = answers()
    if S.answers:
        km = a.adt_km or profiles.option("km_bands", a.km_band or profiles.default("km_bands"))["adt_km"]
        line("Km annui", num(km))
        line("Strade", profiles.option("road_mix", a.road_mix or profiles.default("road_mix"))["label"])
        line("Parcheggio", profiles.option("parking", a.parking or profiles.default("parking"))["label"])
        line("Anni", str(a.years or profiles.default("years")))
        if a.incentive:
            line("Incentivo", eur(a.incentive))
    if result:
        st.divider()
        line("Costo annuo termica", eur(result["thermal"]["breakdown"]["total"]))
        line("Costo annuo elettrica", eur(result["electric"]["breakdown"]["total"]))
        be = result["breakeven"]
        line("Pareggio D*", f"{num(be.d_star)} km/anno" if be.d_star is not None else "—")
    if real_missing:
        st.divider()
        st.caption(f"Da compilare in data/parameters.yaml: {len(real_missing)} parametri.")
    st.divider()
    st.caption("Modalità Veloce: consumi del catalogo. Clima e territorio usano i valori medi nazionali.")


# ── Intestazione e passi ────────────────────────────────────────────────────

st.title("Termico o elettrico?")
st.caption("Scegli due auto, racconta come guidi e confronta quanto costano davvero ogni anno.")

done = [bool(S.model_key), bool(entry), bool(S.answers), bool(S.answers), bool(alt_entry), bool(result)]
cols = st.columns(len(STEPS))
for i, (col, name) in enumerate(zip(cols, STEPS)):
    label = f"{i + 1}. {name}"
    kind = "primary" if i == S.step else "secondary"
    reachable = i == 0 or all(done[:i]) or i <= S.step
    col.button(label, key=f"nav_{i}", type=kind, width="stretch", disabled=not reachable,
               on_click=go, args=(i,))
st.divider()


def nav(back: bool = True, forward_label: str = "Avanti", forward_ok: bool = True) -> None:
    left, _, right = st.columns([1, 3, 1])
    if back and S.step > 0:
        left.button("Indietro", on_click=go, args=(S.step - 1,), width="stretch")
    if S.step < len(STEPS) - 1:
        right.button(forward_label, type="primary", on_click=go, args=(S.step + 1,),
                     disabled=not forward_ok, width="stretch")


def card_grid(entries, on_pick, picked_id=None, button_label="Scegli") -> None:
    if not entries:
        st.info("Nessuna auto corrisponde ai filtri.")
        return
    per_row = 3
    for start in range(0, len(entries), per_row):
        row = st.columns(per_row)
        for col, e in zip(row, entries[start:start + per_row]):
            with col.container(border=True):
                car_image(e)
                st.markdown(f"**{e.data['brand']} {e.data['model']}**  \n{e.data['version']}")
                price = e.get("price.list_eur")
                st.markdown(f"{powertrain_badge(e)} · segmento {e.data['segment']}  \n"
                            f"{'da ' + eur(price) if price is not None else 'prezzo mancante'}")
                is_picked = picked_id == e.id
                st.button("Scelta" if is_picked else button_label, key=f"pick_{button_label}_{e.id}",
                          type="primary" if is_picked else "secondary", width="stretch",
                          on_click=on_pick, args=(e,))


# ── 1. Auto ─────────────────────────────────────────────────────────────────

def pick_model(e) -> None:
    S.model_key = e.model_key
    versions = catalog.models()[e.model_key]
    S.entry_id = versions[0].id
    if S.alt_id and catalog.by_id(S.alt_id).is_electric == e.is_electric:
        S.alt_id = None
    S.step = 1


if S.step == 0:
    st.subheader("Quale auto stai considerando?")
    f1, f2, f3 = st.columns(3)
    segments = sorted({e.data["segment"] for e in catalog.entries})
    seg = f1.multiselect("Segmento", segments)
    pts = f2.multiselect("Alimentazione", list(POWERTRAIN_LABELS), format_func=POWERTRAIN_LABELS.get)
    prices = [e.get("price.list_eur") for e in catalog.entries if e.get("price.list_eur") is not None]
    lo, hi = (int(min(prices)), int(max(prices))) if prices else (0, 0)
    price_range = f3.slider("Fascia di prezzo (€)", lo, hi, (lo, hi), step=500) if hi > lo else None
    filtered = filter_catalog(catalog, seg or None, pts or None, price_range)
    models, seen = [], set()
    for e in filtered:            # una scheda per modello: le versioni si scelgono al passo 2
        if e.model_key not in seen:
            seen.add(e.model_key)
            models.append(e)
    current = catalog.models()[S.model_key][0].id if S.model_key else None
    card_grid(models, pick_model, picked_id=current)
    nav(forward_ok=bool(S.model_key))


# ── 2. Versione ─────────────────────────────────────────────────────────────

def show_entry_details(e) -> None:
    if e.is_electric:
        rw = e.get("real_world_wh_km") or {}
        facts = {
            "Batteria utile": f"{num(e.get('battery_usable_kwh'), 1)} kWh" if e.get("battery_usable_kwh") else "dato mancante",
            "Consumo in città (mite)": f"{rw['city_mild']} Wh/km" if rw.get("city_mild") is not None else "dato mancante",
            "Consumo a 110 km/h (mite)": f"{rw['highway_mild']} Wh/km" if rw.get("highway_mild") is not None else "dato mancante",
        }
    else:
        w = e.get("wltp_l_100km") or {}
        facts = {
            "Potenza": f"{num(e.get('power_kw'))} kW" if e.get("power_kw") else "dato mancante",
            "Consumo WLTP combinato": f"{num(w['combined'], 1)} l/100 km" if w.get("combined") is not None else "dato mancante",
            "Consumo per fase WLTP": "disponibile" if all(w.get(p) is not None for p in ("low", "medium", "high", "extra_high")) else "non disponibile",
        }
    price = e.get("price.list_eur")
    facts["Prezzo di listino"] = f"{eur(price)} ({e.get('price.date') or 'data non indicata'})" if price is not None else "dato mancante"
    for k, v in facts.items():
        a, b = st.columns([2, 3])
        a.caption(k)
        b.markdown(v)
    try:
        from p5 import road_class_consumption
        cons = road_class_consumption(e, params)
        for note in cons.notes:
            st.info(f"Per questa versione: {note}.")
    except MissingDataError as exc:
        st.error(f"Non si può calcolare: {exc}. Scegli un'altra versione o completa il catalogo.")


if S.step == 1:
    if not S.model_key:
        st.info("Scegli prima un'auto.")
    else:
        versions = catalog.models()[S.model_key]
        st.subheader(f"{S.model_key[0]} {S.model_key[1]}: quale versione?")
        left, right = st.columns([1, 2])
        with left:
            car_image(versions[0])
        with right:
            labels = {v.id: f"{v.data['version']} · {eur(v.get('price.list_eur')) if v.get('price.list_eur') is not None else 'prezzo mancante'}"
                      for v in versions}
            choice = st.pills("Versione", list(labels), format_func=labels.get, default=S.entry_id,
                              selection_mode="single")
            if choice and choice != S.entry_id:
                S.entry_id = choice
                st.rerun()
            if entry:
                show_entry_details(entry)
        nav(forward_ok=bool(entry))


# ── 3. Il tuo uso ───────────────────────────────────────────────────────────

if S.step == 2:
    st.subheader("Come usi l'auto?")
    st.caption("Se non conosci una risposta scegli «Non so»: applichiamo un profilo tipo e te lo mostriamo nel riepilogo.")
    a = answers()

    st.markdown("**Quanto guidi in un anno?**")
    bands = {**{k: v["label"] for k, v in profiles.options("km_bands").items()}, "unknown": "Non so"}
    band = st.pills("Km annui", list(bands), format_func=bands.get, label_visibility="collapsed",
                    default=a.km_band or ("unknown" if not S.answers.get("adt_km") else None))
    exact = st.toggle("Conosco il numero esatto", value=a.adt_km is not None)
    if exact:
        remember("adt_km", st.number_input("Km all'anno", min_value=500, max_value=150000, step=500,
                                           value=int(a.adt_km or profiles.option("km_bands", profiles.default("km_bands"))["adt_km"])))
    else:
        remember("adt_km", None)
    remember("km_band", None if band in (None, "unknown") else band)

    st.markdown("**Che tipo di strade fai di solito?**")
    mixes = {**{k: v["label"] for k, v in profiles.options("road_mix").items()}, "unknown": "Non so"}
    mix = st.pills("Strade", list(mixes), format_func=mixes.get, label_visibility="collapsed",
                   default=a.road_mix or "unknown")
    remember("road_mix", None if mix in (None, "unknown") else mix)

    st.markdown("**Dove parcheggi la notte?**")
    parkings = {k: v["label"] for k, v in profiles.options("parking").items()}
    park = st.radio("Parcheggio", list(parkings), format_func=parkings.get, horizontal=True,
                    label_visibility="collapsed",
                    index=list(parkings).index(a.parking or profiles.default("parking")))
    remember("parking", park)

    remember("work_charging", st.toggle("Posso ricaricare al lavoro", value=a.work_charging))

    st.markdown("**Viaggi lunghi**")
    c1, c2 = st.columns(2)
    remember("long_trips_per_year", int(c1.number_input("Quante volte all'anno?", min_value=0, max_value=100,
                                                        value=a.long_trips_per_year)))
    remember("long_trip_km", float(c2.number_input("Quanti km per viaggio (andata e ritorno)?", min_value=0,
                                                   max_value=5000, step=50, value=int(a.long_trip_km))))
    st.caption("Per ora il comune non cambia il risultato: clima, bollo e assicurazione sono quelli medi.")
    nav()


# ── 4. Opzioni ──────────────────────────────────────────────────────────────

if S.step == 3:
    st.subheader("Opzioni")
    a = answers()
    parking = profiles.option("parking", a.parking or profiles.default("parking"))
    c1, c2 = st.columns(2)
    with c1:
        remember("wallbox", st.toggle("Installo una wallbox", value=a.wallbox and parking["wallbox_possible"],
                                      disabled=not parking["wallbox_possible"],
                                      help=None if parking["wallbox_possible"] else "Con il parcheggio in strada la wallbox non si può installare."))
        remember("incentive", float(st.number_input("Incentivo per l'elettrica (€)", min_value=0, max_value=20000,
                                                    step=500, value=int(a.incentive),
                                                    help="Solo un incentivo già certo. Le fasce ISEE da fonte ufficiale arrivano con incentives.yaml.")))
    with c2:
        years_opts = profiles.data["years"]["options"]
        y = st.pills("Per quanti anni la tieni?", years_opts, default=a.years or profiles.default("years"),
                     format_func=lambda v: f"{v} anni")
        remember("years", y or profiles.default("years"))
        remember("pv_share", st.slider("Quota dell'energia di casa da fotovoltaico", 0.0, 1.0, float(a.pv_share), 0.05,
                                       format="%.2f"))

    ev = entry if entry and entry.is_electric else (alt_entry if alt_entry and alt_entry.is_electric else
                                                     (suggest_equivalent(catalog, entry) if entry else None))
    if ev:
        try:
            eff = option_effects(ev, answers(), params, profiles)
            st.markdown(f"**Effetto sul costo annuo di {ev.display_name}**")
            rows = []
            if eff["wallbox"] is not None:
                rows.append(("Wallbox", eff["wallbox"]))
            if eff["incentive"] is not None:
                rows.append(("Incentivo", eff["incentive"]))
            if eff["pv_share"] is not None:
                rows.append(("Fotovoltaico", eff["pv_share"]))
            for label, delta in rows:
                st.markdown(f"- {label}: {'+' if delta > 0 else ''}{eur(delta)}/anno")
            years_line = " · ".join(f"{y} anni: {eur(c)}/anno" for y, c in eff["years"].items())
            st.markdown(f"- Anni di possesso: {years_line}")
            if not rows:
                st.caption("Attiva un'opzione per vederne l'effetto.")
        except MissingDataError as exc:
            st.error(f"Non si può calcolare l'effetto: {exc}.")
    nav()


# ── 5. Alternativa ──────────────────────────────────────────────────────────

def pick_alt(e) -> None:
    S.alt_id = e.id


if S.step == 4:
    if not entry:
        st.info("Scegli prima un'auto.")
    else:
        other = "elettrica" if not entry.is_electric else "termica o ibrida"
        st.subheader(f"Con quale auto {other} la confronti?")
        suggestion = suggest_equivalent(catalog, entry)
        if suggestion:
            st.button(f"Suggerisci l'equivalente: {suggestion.display_name}", on_click=pick_alt, args=(suggestion,))
            st.caption("Stesso segmento, poi stessa carrozzeria, poi prezzo più vicino.")
        options = [e for e in catalog.entries if e.is_electric != entry.is_electric]
        card_grid(options, pick_alt, picked_id=S.alt_id, button_label="Confronta")
        nav(forward_label="Vedi il risultato", forward_ok=bool(alt_entry))


# ── 6. Risultato ────────────────────────────────────────────────────────────

ITEM_LABELS = {"purchase": "Acquisto", "wallbox": "Wallbox", "incentive": "Incentivo", "energy": "Energia",
               "maintenance": "Manutenzione", "insurance": "Assicurazione", "road_tax": "Bollo",
               "resale": "Rivendita"}
ITEM_COLORS = ["#1864ab", "#74c0fc", "#3bc9db", "#339af0", "#adb5bd", "#5c7cfa", "#91a7ff", "#0b7285"]
PHASE_COLORS = ["#1864ab", "#74c0fc", "#0b7285"]
PHASE_LABELS = {"acquisition": "Acquisizione", "use": "Utilizzo", "end_of_ownership": "Fine possesso"}
CAR_SCALE = alt.Scale(domain=["Termica", "Elettrica"], range=[THERMAL_COLOR, ELECTRIC_COLOR])
CAR_LEGEND = alt.Legend(orient="top", title=None)
CAR_SCALE_COST = alt.Scale(domain=["Termica", "Elettrica"], range=[THERMAL_COLOR, ELECTRIC_COLOR])


def kpi_card(col, title: str, t_val: float, e_val: float, fmt) -> None:
    with col.container(border=True):
        st.caption(title)
        best_t, best_e = t_val < e_val - 1e-9, e_val < t_val - 1e-9
        st.markdown(f"<div style='display:flex;justify-content:space-between'><span style='color:{THERMAL_COLOR};font-weight:600'>Termica</span>"
                    f"<b>{fmt(t_val)}{' ▼' if best_t else ''}</b></div>"
                    f"<div style='display:flex;justify-content:space-between'><span style='color:{ELECTRIC_COLOR};font-weight:600'>Elettrica</span>"
                    f"<b>{fmt(e_val)}{' ▼' if best_e else ''}</b></div>", unsafe_allow_html=True)


def cumulative_chart(res) -> alt.Chart:
    rows = [{"Anno": r["t"], "€": r["cumulative_pv"], "Auto": name}
            for key, name in (("thermal", "Termica"), ("electric", "Elettrica")) for r in res[key]["tco"]["rows"]]
    return (alt.Chart(pd.DataFrame(rows)).mark_line(point=True, strokeWidth=3)
            .encode(x=alt.X("Anno:Q", axis=alt.Axis(tickMinStep=1, format="d")),
                    y=alt.Y("€:Q", title="€ (valore attuale cumulato)", scale=alt.Scale(zero=False)),
                    color=alt.Color("Auto:N", scale=CAR_SCALE, legend=CAR_LEGEND),
                    tooltip=["Auto", "Anno", alt.Tooltip("€:Q", format=",.0f")])
            .properties(height=300))


def stacked_chart(res, field: str, labels: dict, colors: list) -> alt.Chart:
    rows = [{"Auto": name, "Voce": labels[k], "€": res[key]["tco"][field][k], "ord": i}
            for key, name in (("thermal", "Termica"), ("electric", "Elettrica"))
            for i, k in enumerate(labels) if abs(res[key]["tco"][field][k]) > 0.5]
    present = [labels[k] for k in labels if any(r["Voce"] == labels[k] for r in rows)]
    used_colors = [c for k, c in zip(labels, colors) if labels[k] in present]
    return (alt.Chart(pd.DataFrame(rows)).mark_bar(cornerRadius=2)
            .encode(y=alt.Y("Auto:N", sort=["Termica", "Elettrica"], title=None),
                    x=alt.X("sum(€):Q", title="€ (valore attuale)"),
                    color=alt.Color("Voce:N", scale=alt.Scale(domain=present, range=used_colors),
                                    legend=alt.Legend(orient="top", title=None, columns=4)),
                    order=alt.Order("ord:Q"),
                    tooltip=["Auto", "Voce", alt.Tooltip("€:Q", format=",.0f")])
            .properties(height=230))


def lines_chart(res) -> alt.Chart:
    be, km = res["breakeven"], res["setup"].common.adt_km
    x_max = max(km * 1.8, (be.d_star or 0) * 1.4, 20000)
    rows = [{"km/anno": x, "€/anno": res[key]["F"] + res[key]["c"] * x, "Auto": name}
            for key, name in (("thermal", "Termica"), ("electric", "Elettrica")) for x in (0, x_max)]
    base = alt.Chart(pd.DataFrame(rows)).mark_line(strokeWidth=3).encode(
        x=alt.X("km/anno:Q", scale=alt.Scale(domain=[0, x_max])),
        y=alt.Y("€/anno:Q", scale=alt.Scale(zero=False)),
        color=alt.Color("Auto:N", scale=CAR_SCALE, legend=CAR_LEGEND))
    marks = [base]
    you = pd.DataFrame([{"km/anno": km, "€/anno": res[k]["breakdown"]["total"], "Auto": n}
                        for k, n in (("thermal", "Termica"), ("electric", "Elettrica"))])
    marks.append(alt.Chart(you).mark_point(size=80, filled=True, color="#868e96")
                 .encode(x="km/anno:Q", y="€/anno:Q", tooltip=[alt.Tooltip("€/anno:Q", format=",.0f")]))
    marks.append(alt.Chart(you.head(1)).mark_rule(strokeDash=[4, 4], color="#868e96").encode(x="km/anno:Q"))
    if be.d_star is not None and 0 < be.d_star <= x_max:
        y = res["thermal"]["F"] + res["thermal"]["c"] * be.d_star
        marks.append(alt.Chart(pd.DataFrame([{"km/anno": be.d_star, "€/anno": y}]))
                     .mark_point(shape="diamond", size=200, filled=True, color=INK)
                     .encode(x="km/anno:Q", y="€/anno:Q",
                             tooltip=[alt.Tooltip("km/anno:Q", title="D* km/anno", format=",.0f")]))
    return alt.layer(*marks).properties(height=300)


def alpha_chart(res) -> alt.Chart:
    df = pd.DataFrame([{"Quota in città": r["alpha_urban"], "D* (km/anno)": r["d_star"]}
                       for r in res["alpha_curve"] if r["d_star"] is not None])
    current = res["setup"].common.alpha_urban
    line = alt.Chart(df).mark_line(strokeWidth=3, color=ACCENT).encode(
        x=alt.X("Quota in città:Q", axis=alt.Axis(format="%")), y="D* (km/anno):Q")
    marks = [line]
    if res["breakeven"].d_star is not None:
        marks.append(alt.Chart(pd.DataFrame([{"Quota in città": current, "D* (km/anno)": res["breakeven"].d_star}]))
                     .mark_point(shape="diamond", size=160, filled=True, color=INK)
                     .encode(x="Quota in città:Q", y="D* (km/anno):Q"))
    return alt.layer(*marks).properties(height=260)


def smart(v: float) -> str:
    """Numero con le cifre decimali adatte alla sua grandezza."""
    a = abs(v)
    return num(v, 0 if a >= 100 else 2 if a >= 1 else 3)


def plabel(key: str) -> str:
    """Etichetta leggibile di un parametro."""
    if key in PARAM_LABELS:
        return PARAM_LABELS[key]
    name = key.split(".", 1)[1]
    if name.startswith("residual_share_"):
        _, _, kind, years = name.split("_")
        return f"Quota residua {'elettrica' if kind == 'bev' else 'termica'} a {years.rstrip('y')} anni"
    return {"extra_interp": "Interpolazione consumo extraurbano (elettrica)"}.get(name, name.replace("_", " "))


def tornado_chart(rows: list, metric: str) -> alt.Chart:
    low_k, high_k = ("low_tco_shift", "high_tco_shift") if metric == "tco" else ("low_d_shift", "high_d_shift")
    impact = "impact_tco" if metric == "tco" else "impact_d_star"
    rows = sorted([r for r in rows if r[impact] > 0.5], key=lambda r: -r[impact])[:12]
    data = []
    for r in rows:
        for tag, key, value in (("al minimo", low_k, r["low_value"]), ("al massimo", high_k, r["high_value"])):
            if r[key] is not None:
                data.append({"Parametro": plabel(r["key"]), "Spostamento": r[key], "Valore": tag,
                             "Valore del parametro": value})
    order = [plabel(r["key"]) for r in rows]
    return (alt.Chart(pd.DataFrame(data)).mark_bar(cornerRadius=2)
            .encode(y=alt.Y("Parametro:N", sort=order, title=None, axis=alt.Axis(labelLimit=260, labelOverlap=False)),
                    x=alt.X("Spostamento:Q", title="Δ ΔTCO (€)" if metric == "tco" else "Δ D* (km/anno)"),
                    color=alt.Color("Valore:N", scale=alt.Scale(domain=["al minimo", "al massimo"],
                                                                range=[ACCENT_LIGHT, "#1864ab"]),
                                    legend=alt.Legend(orient="top", title="Parametro")),
                    tooltip=["Parametro", "Valore", "Valore del parametro", alt.Tooltip("Spostamento:Q", format=",.0f")])
            .properties(height=max(200, 28 * len(order))))


def spider_chart(sp: dict) -> alt.Chart:
    data = [{"Posizione": pt["position"], "ΔTCO (€)": pt["delta_tco"], "Parametro": plabel(sr["key"])}
            for sr in sp["series"] for pt in sr["points"] if pt["delta_tco"] is not None]
    blues = ["#1864ab", "#339af0", "#74c0fc", "#0b7285", "#3bc9db", "#5c7cfa", "#5c6b7a", "#adb5bd"]
    return (alt.Chart(pd.DataFrame(data)).mark_line(point=True, strokeWidth=2)
            .encode(x=alt.X("Posizione:Q", scale=alt.Scale(domain=[-1, 1]),
                            axis=alt.Axis(values=[-1, 0, 1], labelExpr="datum.value == -1 ? 'min' : datum.value == 0 ? 'base' : 'max'"),
                            title="posizione nell'intervallo del parametro"),
                    y=alt.Y("ΔTCO (€):Q"),
                    color=alt.Color("Parametro:N", scale=alt.Scale(range=blues), legend=alt.Legend(orient="bottom", columns=2, labelLimit=260)),
                    tooltip=["Parametro", alt.Tooltip("ΔTCO (€):Q", format=",.0f")])
            .properties(height=340))


def histogram_chart(mc: dict) -> alt.Chart:
    edges, counts = mc["histogram"]["edges"], mc["histogram"]["counts"]
    data = [{"da": edges[i], "a": edges[i + 1], "Frequenza": c / mc["valid"],
             "Chi costa meno": "Elettrica" if (edges[i] + edges[i + 1]) / 2 < 0 else "Termica"}
            for i, c in enumerate(counts)]
    return (alt.Chart(pd.DataFrame(data)).mark_rect(stroke="#ffffff", strokeWidth=1)
            .encode(x=alt.X("da:Q", title="ΔTCO attualizzato, elettrica − termica (€)"), x2="a:Q",
                    y=alt.Y("Frequenza:Q", axis=alt.Axis(format="%")), y2=alt.datum(0),
                    color=alt.Color("Chi costa meno:N", scale=CAR_SCALE_COST, legend=alt.Legend(orient="top")),
                    tooltip=[alt.Tooltip("da:Q", format=",.0f"), alt.Tooltip("a:Q", format=",.0f"),
                             alt.Tooltip("Frequenza:Q", format=".1%")])
            .properties(height=300))


def items_table(res) -> pd.DataFrame:
    t, e = res["thermal"]["tco"], res["electric"]["tco"]
    rows = [{"Voce (valore attuale)": label, "Termica": t["items_pv"][k], "Elettrica": e["items_pv"][k],
             "Elettrica − Termica": e["items_pv"][k] - t["items_pv"][k]}
            for k, label in ITEM_LABELS.items() if abs(t["items_pv"][k]) > 0.5 or abs(e["items_pv"][k]) > 0.5]
    rows.append({"Voce (valore attuale)": "TCO attualizzato", "Termica": t["tco_pv"], "Elettrica": e["tco_pv"],
                 "Elettrica − Termica": e["tco_pv"] - t["tco_pv"]})
    rows.append({"Voce (valore attuale)": "TCO nominale", "Termica": t["tco_nominal"], "Elettrica": e["tco_nominal"],
                 "Elettrica − Termica": e["tco_nominal"] - t["tco_nominal"]})
    rows.append({"Voce (valore attuale)": "Svalutazione P − R (non sommata)", "Termica": t["depreciation"],
                 "Elettrica": e["depreciation"], "Elettrica − Termica": e["depreciation"] - t["depreciation"]})
    df = pd.DataFrame(rows)
    for col in ("Termica", "Elettrica"):
        df[col] = df[col].map(eur)
    df["Elettrica − Termica"] = df["Elettrica − Termica"].map(lambda v: ("+" if v > 0 else "") + eur(v))
    return df


def cashflow_table(tco) -> pd.DataFrame:
    rows = tco["rows"]
    cols = [k for k in ITEM_LABELS if any(abs(r[k]) > 0.005 for r in rows)]
    data = []
    for r in rows:
        d = {"Anno": str(r["t"]), "Km": r["km"]}
        d.update({ITEM_LABELS[k]: r[k] for k in cols})
        d.update({"Totale": r["total"], "1/(1+r)^t": r["discount_factor"], "Attualizzato": r["discounted"],
                  "Cumulato attualizzato": r["cumulative_pv"]})
        data.append(d)
    total = {"Anno": "Somma", "Km": None}
    total.update({ITEM_LABELS[k]: tco["items_nominal"][k] for k in cols})
    total.update({"Totale": tco["tco_nominal"], "1/(1+r)^t": None, "Attualizzato": tco["tco_pv"],
                  "Cumulato attualizzato": None})
    data.append(total)
    df = pd.DataFrame(data)
    for col in df.columns:
        if col == "Km":
            df[col] = df[col].map(lambda v: "" if v is None or pd.isna(v) else num(v))
        elif col == "1/(1+r)^t":
            df[col] = df[col].map(lambda v: "" if v is None or pd.isna(v) else num(v, 4))
        elif col != "Anno":
            df[col] = df[col].map(lambda v: "" if v is None or pd.isna(v) or abs(v) < 0.005 else eur(v))
    return df


if S.step == 5:
    if result_error:
        st.error(f"Il confronto non si può calcolare: {result_error}")
        st.caption("Il configuratore non completa i dati mancanti: va corretto il catalogo o data/parameters.yaml.")
    elif not result:
        st.info("Completa i passi precedenti.")
    else:
        t, e, be = result["thermal"], result["electric"], result["breakeven"]
        c = result["setup"].common
        delta = result["delta_tco_pv"]

        with st.container(border=True):
            v1, v2 = st.columns(2)
            v1.caption(f"Differenza di costo in {int(c.T)} anni, in valore attuale (elettrica − termica)")
            v1.markdown(f"<span style='font-size:2.2rem;font-weight:700;color:{ELECTRIC_COLOR if delta < 0 else THERMAL_COLOR}'>"
                        f"{'+' if delta > 0 else ''}{eur(delta)}</span>", unsafe_allow_html=True)
            v2.caption("Punto di pareggio D*")
            v2.markdown(f"<span style='font-size:2.2rem;font-weight:700'>"
                        f"{num(be.d_star) + ' km/anno' if be.d_star is not None else 'nessuno'}</span> "
                        f"<code>{be.status}</code>", unsafe_allow_html=True)
            st.markdown(verdict_sentence(result) +
                        f" Differenza nominale: {'+' if result['delta_tco_nominal'] > 0 else ''}{eur(result['delta_tco_nominal'])}."
                        f" ΔF = {eur(be.delta_f)}/anno, Δc = {num(be.delta_c, 4)} €/km.")
            sv = scenario_verdict(t["entry"], e["entry"], answers(), params, profiles)
            lo, hi = sv["interval"]
            st.markdown(f"**{sv['verdict_text']}.** Tra gli scenari favorevole e sfavorevole all'elettrica la "
                        f"differenza va da {'+' if lo > 0 else ''}{eur(lo)} a {'+' if hi > 0 else ''}{eur(hi)} "
                        f"({len(sv['moved'])} parametri portati al loro min o max).")

        tab_sum, tab_unc, tab_mc, tab_trip, tab_cf, tab_hyp = st.tabs(
            ["Sintesi", "Incertezza e sensibilità", "Monte Carlo", "Viaggi e ricarica", "Flussi di cassa", "Ipotesi e dati"])

        with tab_sum:
            k = st.columns(3)
            kpi_card(k[0], "TCO attualizzato", t["tco"]["tco_pv"], e["tco"]["tco_pv"], eur)
            kpi_card(k[1], "TCO nominale", t["tco"]["tco_nominal"], e["tco"]["tco_nominal"], eur)
            kpi_card(k[2], "Costo annuo equivalente (EAC)", t["tco"]["eac"], e["tco"]["eac"], lambda v: eur(v) + "/anno")
            k = st.columns(3)
            kpi_card(k[0], "Costo per km (TCO nominale / km totali)", t["tco"]["cost_per_km_nominal"],
                     e["tco"]["cost_per_km_nominal"], lambda v: num(v, 3) + " €/km")
            kpi_card(k[1], "Costi fissi F", t["F"], e["F"], lambda v: eur(v) + "/anno")
            kpi_card(k[2], "Costo per km variabile c", t["c"], e["c"], lambda v: num(v, 4) + " €/km")

            g1, g2 = st.columns(2)
            with g1.container(border=True):
                st.markdown("**Costo cumulato attualizzato**")
                st.caption("Somma dei flussi attualizzati dall'acquisto (anno 0) alla rivendita.")
                st.altair_chart(cumulative_chart(result), width="stretch")
            with g2.container(border=True):
                st.markdown("**Costo annuo in funzione dei km**")
                st.caption("Rette F + c · km. Il rombo è il pareggio D*, i punti grigi sono i tuoi km.")
                st.altair_chart(lines_chart(result), width="stretch")

            g1, g2 = st.columns(2)
            with g1.container(border=True):
                st.markdown("**TCO attualizzato per voce**")
                st.caption("Incentivo e rivendita sono entrate (negative).")
                st.altair_chart(stacked_chart(result, "items_pv", ITEM_LABELS, ITEM_COLORS), width="stretch")
            with g2.container(border=True):
                st.markdown("**TCO attualizzato per fase**")
                st.caption("Acquisizione (anno 0), utilizzo (anni 1…T), fine possesso (rivendita).")
                st.altair_chart(stacked_chart(result, "phases_pv", PHASE_LABELS, PHASE_COLORS),
                                width="stretch")

            with st.container(border=True):
                st.markdown("**Scomposizione per voce**")
                st.dataframe(items_table(result), hide_index=True, width="stretch")

            with st.container(border=True):
                st.markdown("**Curva D\\*(quota in città)**")
                st.caption("Pareggio al variare della quota di km in città; il rombo è la tua.")
                st.altair_chart(alpha_chart(result), width="stretch")

        with tab_unc:
            with st.container(border=True):
                st.markdown("**Scenari favorevole, base e sfavorevole all'elettrica**")
                st.caption("Ogni parametro con un intervallo va al suo minimo o massimo, nella direzione che "
                           "aiuta (o penalizza) l'elettrica.")
                rows = []
                for key, label in (("favourable", "Favorevole all'elettrica"), ("base", "Base"),
                                   ("unfavourable", "Sfavorevole all'elettrica")):
                    r = sv[key]
                    rows.append({"Scenario": label, "Costo annuo termica": eur(r["annual_thermal"]),
                                 "Costo annuo elettrica": eur(r["annual_electric"]),
                                 "ΔTCO attualizzato": ("+" if r["delta_tco"] > 0 else "") + eur(r["delta_tco"]),
                                 "Pareggio D*": f"{num(r['d_star'])} km/anno" if r["d_star"] is not None else "—",
                                 "Stato": r["status"]})
                st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
                st.markdown(f"**Verdetto robusto: {sv['verdict_text'].lower()}.**")

            sens = sensitivity(t["entry"], e["entry"], answers(), params, profiles)
            u1, u2 = st.columns(2)
            with u1.container(border=True):
                st.markdown("**Tornado: un parametro alla volta**")
                metric = st.segmented_control("Metrica", ["ΔTCO", "D*"], default="ΔTCO", label_visibility="collapsed")
                key = "tco" if metric != "D*" else "d"
                if key == "d" and sens["base"]["d_star"] is None:
                    st.info("Nel caso base il pareggio non esiste: guarda la tabella per i cambi di stato.")
                else:
                    base_txt = (f"{('+' if sens['base']['delta_tco'] > 0 else '')}{eur(sens['base']['delta_tco'])}"
                                if key == "tco" else f"{num(sens['base']['d_star'])} km/anno")
                    st.caption(f"Spostamento rispetto al caso base ({base_txt}) portando ogni parametro al suo min e max.")
                    st.altair_chart(tornado_chart(sens["rows"], key), width="stretch")
            with u2.container(border=True):
                st.markdown("**Spider**")
                st.caption("ΔTCO attualizzato quando un parametro va dal suo minimo al base al massimo.")
                sp = spider(t["entry"], e["entry"], answers(), params, profiles)
                if sp["series"]:
                    st.altair_chart(spider_chart(sp), width="stretch")
                else:
                    st.info("Nessun parametro con intervallo sposta il risultato.")

            with st.container(border=True):
                st.markdown("**Tabella di sensibilità**")
                table = []
                for r in sens["rows"]:
                    if r["impact_tco"] < 0.5 and r["impact_d_star"] < 0.5:
                        continue
                    table.append({
                        "Parametro": plabel(r["key"]), "Base": smart(r["base_value"]), "Min": smart(r["low_value"]),
                        "Δ ΔTCO al min": ("+" if (r["low_tco_shift"] or 0) > 0 else "") + eur(r["low_tco_shift"]) if r["low_tco_shift"] is not None else "errore",
                        "D* al min": num(r["low_d_star"]) if r["low_d_star"] is not None else "—",
                        "Max": smart(r["high_value"]),
                        "Δ ΔTCO al max": ("+" if (r["high_tco_shift"] or 0) > 0 else "") + eur(r["high_tco_shift"]) if r["high_tco_shift"] is not None else "errore",
                        "D* al max": num(r["high_d_star"]) if r["high_d_star"] is not None else "—",
                        "Cambia lo stato": "sì" if r["status_change"] else "",
                    })
                st.dataframe(pd.DataFrame(table), hide_index=True, width="stretch")
                st.caption("Sono esclusi i parametri che con le tue scelte non contano (per esempio le quote "
                           "residue di anni di possesso diversi dai tuoi).")

        with tab_mc:
            st.caption("Ogni parametro con un intervallo è estratto da una distribuzione triangolare (min, base, max), "
                       "indipendente dagli altri. È un'estensione: le distribuzioni andrebbero motivate.")
            m1, m2, m3 = st.columns([1, 1, 2])
            samples = m1.number_input("Campioni", min_value=100, max_value=5000, value=500, step=100)
            seed = m2.number_input("Seme", min_value=0, value=1, step=1)
            if m3.button("Esegui la simulazione", type="primary"):
                S.mc = monte_carlo(t["entry"], e["entry"], answers(), params, profiles, samples=int(samples), seed=int(seed))
                S.mc_key = (t["entry"].id, e["entry"].id, tuple(sorted(S.answers.items())), use_demo)
            mc = S.get("mc")
            if mc and S.get("mc_key") == (t["entry"].id, e["entry"].id, tuple(sorted(S.answers.items())), use_demo):
                d = mc["delta_tco"]
                k = st.columns(3)
                k[0].metric("Probabilità che l'elettrica costi meno", f"{num(mc['prob_ev_cheaper'] * 100, 1)}%")
                k[1].metric("ΔTCO mediano", ("+" if d["p50"] > 0 else "") + eur(d["p50"]))
                if mc["d_star"]:
                    k[2].metric("D* mediano", f"{num(mc['d_star']['p50'])} km/anno")
                st.markdown(f"Nel 90% dei casi la differenza sta tra **{eur(d['p5'])}** e **{eur(d['p95'])}**"
                            + (f"; il pareggio tra **{num(mc['d_star']['p5'])}** e **{num(mc['d_star']['p95'])} km/anno**."
                               if mc["d_star"] else "."))
                st.altair_chart(histogram_chart(mc), width="stretch")
                st.caption(f"{mc['valid']} campioni validi su {mc['samples']}, {len(mc['parameters'])} parametri incerti.")
            else:
                st.info("Premi «Esegui la simulazione» per calcolarla con le scelte attuali.")

        with tab_trip:
            w1, w2 = st.columns(2)
            with w1.container(border=True):
                st.markdown("**Il viaggio più lungo, d'inverno**")
                default_leg = int(answers().long_trip_km / 2) if answers().long_trip_km else 0
                leg = st.number_input("Tratta più lunga senza soste (km)", min_value=0, max_value=2000, step=10,
                                      value=default_leg, help="Di default metà del viaggio lungo indicato al passo 3 (andata).")
                if leg > 0:
                    try:
                        wf = winter_feasibility(e["entry"], leg, params)
                        st.metric("Autonomia d'inverno in autostrada", f"{num(wf['range_winter_km'])} km",
                                  f"usabile {num(wf['usable_km'])} km con riserva del {num(wf['reserve'] * 100)}%",
                                  delta_color="off")
                        if wf["needs_charging"]:
                            st.warning(f"Per {num(leg)} km serve ricaricare durante il viaggio: circa {wf['stops']} "
                                       f"sost{'a' if wf['stops'] == 1 else 'e'} con il consumo freddo di {num(wf['cold_wh_km'])} Wh/km.")
                        else:
                            st.success(f"{num(leg)} km si fanno senza ricaricare, anche d'inverno.")
                        st.caption("Consumo a −10 °C con riscaldamento, a 110 km/h costanti: è un caso peggiore.")
                    except MissingDataError as exc:
                        st.error(f"Non si può calcolare: {exc}.")
                else:
                    st.info("Indica la tratta più lunga che fai senza soste.")
            with w2.container(border=True):
                st.markdown("**Quanto vale ricaricare a casa**")
                try:
                    hv = home_charging_value(t["entry"], e["entry"], answers(), params, profiles)
                    if hv["beta"] == 0:
                        st.info("Con le tue risposte non ricarichi a casa: il confronto usa solo la ricarica pubblica.")
                    else:
                        st.metric("Risparmio annuo rispetto alla sola ricarica pubblica",
                                  ("+" if hv["annual_value"] > 0 else "") + eur(hv["annual_value"]) + "/anno",
                                  f"{eur(hv['total_value'])} in {int(c.T)} anni", delta_color="off")
                        st.caption(f"Elettrica con la tua ricarica ({num(hv['beta'] * 100)}% a casa e al lavoro): "
                                   f"{eur(hv['annual_with'])}/anno, wallbox inclusa se installata. Con sola ricarica "
                                   f"pubblica: {eur(hv['annual_without'])}/anno.")
                except MissingDataError as exc:
                    st.error(f"Non si può calcolare: {exc}.")

        with tab_cf:
            which = st.segmented_control("Auto", ["Termica", "Elettrica"], default="Termica",
                                         label_visibility="collapsed")
            tco = (e if which == "Elettrica" else t)["tco"]
            st.caption("Uscite positive, entrate negative. TCO nominale = somma della colonna Totale; "
                       "TCO attualizzato = somma della colonna Attualizzato.")
            st.dataframe(cashflow_table(tco), hide_index=True, width="stretch")

        with tab_hyp:
            setup = result["setup"]
            rows = []
            for u in setup.used_values + t["used"] + e["used"]:
                label = plabel(u.label) if u.label.split(".")[0] in ("common", "category", "model") else u.label
                digits = 4 if abs(u.value) < 1 else 3 if abs(u.value) < 10 else 0
                rows.append({"Dato": label, "Valore": num(u.value, digits), "Unità": u.unit,
                             "Fonte": ("⚠ " if u.label in borrowed else "") + u.source})
            st.dataframe(pd.DataFrame(rows).drop_duplicates(), hide_index=True, width="stretch")
            if borrowed:
                st.caption("⚠ = valore preso dai dati di prova inventati.")
            for note in setup.notes + [f"{t['entry'].display_name}: {n}" for n in t["notes"]] + \
                    [f"{e['entry'].display_name}: {n}" for n in e["notes"]]:
                st.info(note)
            st.markdown("- Prezzi e tariffe costanti nel tempo; costi operativi costanti, tranne il bollo.\n"
                        "- L'assicurazione non dipende dai km; la manutenzione è un costo per km.\n"
                        "- Il valore residuo non dipende dai km.\n"
                        "- Consumo extraurbano dell'elettrica interpolato tra città e 110 km/h.\n"
                        "- Senza wallbox si ricarica a casa con la presa domestica, se il parcheggio lo permette.\n"
                        "- La ricarica al lavoro costa come quella di casa.\n"
                        "- Il fotovoltaico azzera il costo dell'energia autoconsumata.")
            for label, ent in (("Termica", t["entry"]), ("Elettrica", e["entry"])):
                if ent.missing:
                    st.caption(f"{label}: campi del catalogo ancora vuoti: {', '.join(ent.missing)}")

        st.download_button("Condividi: scarica il riepilogo", summary_text(result),
                           file_name="confronto_tco.txt", mime="text/plain")
        nav(back=True)
