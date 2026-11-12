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
THERMAL_COLOR, ELECTRIC_COLOR = "#d9480f", "#0c8599"
STATUS_TEXT = {
    "ev_cheaper_above": "l'elettrica conviene sopra il pareggio",
    "ev_cheaper_below": "l'elettrica conviene sotto il pareggio",
    "ev_always_cheaper": "l'elettrica conviene sempre",
    "ev_never_cheaper": "l'elettrica non conviene mai",
    "equal": "costi identici",
}
PARAM_LABELS = {
    "common.r": "Tasso di sconto", "common.fuel_price": "Prezzo carburante",
    "common.price_home": "Prezzo elettricità a casa", "common.price_public": "Prezzo elettricità pubblica",
    "common.eta_home": "Rendimento ricarica a casa", "common.eta_public": "Rendimento ricarica pubblica",
    "category.registration_cost": "Immatricolazione e messa su strada", "category.wallbox_cost": "Wallbox",
    "category.insurance_ice": "Assicurazione (termica)", "category.insurance_bev": "Assicurazione (elettrica)",
    "category.road_tax_ice": "Bollo (termica)", "category.road_tax_bev": "Bollo (elettrica)",
    "category.maintenance_per_km_ice": "Manutenzione (termica)", "category.maintenance_per_km_bev": "Manutenzione (elettrica)",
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
    return f":{'blue' if entry.is_electric else 'orange'}-badge[{POWERTRAIN_LABELS[entry.powertrain]}]"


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
    st.caption("Modalità Veloce · consumi del catalogo (Livello 1). Clima, territorio e intervallo "
               "di incertezza arrivano nei prossimi milestone.")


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
    st.caption("Il comune (clima, bollo e RC auto per territorio) arriva con il prossimo milestone.")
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

def breakdown_chart(res) -> alt.Chart:
    labels = {"depreciation": "Svalutazione", "incentive": "Incentivo", "insurance": "Assicurazione",
              "road_tax": "Bollo", "energy": "Energia", "maintenance": "Manutenzione"}
    rows = []
    for key, name, color in (("thermal", "Termica", THERMAL_COLOR), ("electric", "Elettrica", ELECTRIC_COLOR)):
        for item, label in labels.items():
            rows.append({"Voce": label, "Auto": name, "€/anno": res[key]["breakdown"][item]})
    df = pd.DataFrame(rows)
    return (alt.Chart(df).mark_bar(cornerRadius=3)
            .encode(x=alt.X("€/anno:Q", title="€/anno"),
                    y=alt.Y("Voce:N", sort=list(labels.values()), title=None),
                    yOffset=alt.YOffset("Auto:N", sort=["Termica", "Elettrica"]),
                    color=alt.Color("Auto:N", scale=alt.Scale(domain=["Termica", "Elettrica"],
                                                              range=[THERMAL_COLOR, ELECTRIC_COLOR]),
                                    legend=alt.Legend(orient="top", title=None)),
                    tooltip=["Auto", "Voce", alt.Tooltip("€/anno:Q", format=",.0f")])
            .properties(height=320))


def lines_chart(res) -> alt.Chart:
    be, km = res["breakeven"], res["setup"].common.adt_km
    x_max = max(km * 2, (be.d_star or 0) * 1.4, 20000)
    rows = []
    for key, name in (("thermal", "Termica"), ("electric", "Elettrica")):
        for x in (0, x_max):
            rows.append({"km/anno": x, "€/anno": res[key]["F"] + res[key]["c"] * x, "Auto": name})
    df = pd.DataFrame(rows)
    color = alt.Color("Auto:N", scale=alt.Scale(domain=["Termica", "Elettrica"], range=[THERMAL_COLOR, ELECTRIC_COLOR]),
                      legend=alt.Legend(orient="top", title=None))
    base = alt.Chart(df).mark_line(strokeWidth=3).encode(
        x=alt.X("km/anno:Q", scale=alt.Scale(domain=[0, x_max])), y=alt.Y("€/anno:Q"), color=color)
    marks = [base]
    you = pd.DataFrame([{"km/anno": km, "label": "Tu"}])
    marks.append(alt.Chart(you).mark_rule(strokeDash=[4, 4], color="#868e96").encode(x="km/anno:Q"))
    if be.d_star is not None and 0 < be.d_star <= x_max:
        y = res["thermal"]["F"] + res["thermal"]["c"] * be.d_star
        pt = pd.DataFrame([{"km/anno": be.d_star, "€/anno": y}])
        marks.append(alt.Chart(pt).mark_point(shape="diamond", size=180, filled=True, color="#212529")
                     .encode(x="km/anno:Q", y="€/anno:Q",
                             tooltip=[alt.Tooltip("km/anno:Q", title="D* km/anno", format=",.0f")]))
    return alt.layer(*marks).properties(height=320)


def alpha_chart(res) -> alt.Chart:
    df = pd.DataFrame([{"Quota in città": r["alpha_urban"], "D* (km/anno)": r["d_star"]} for r in res["alpha_curve"]
                       if r["d_star"] is not None])
    current = res["setup"].common.alpha_urban
    line = alt.Chart(df).mark_line(strokeWidth=3, color="#3b5bdb").encode(
        x=alt.X("Quota in città:Q", axis=alt.Axis(format="%")), y="D* (km/anno):Q")
    rule = alt.Chart(pd.DataFrame([{"x": current}])).mark_rule(strokeDash=[4, 4], color="#868e96").encode(x="x:Q")
    return alt.layer(line, rule).properties(height=260)


if S.step == 5:
    if result_error:
        st.error(f"Il confronto non si può calcolare: {result_error}")
        st.caption("Il configuratore non completa i dati mancanti: va corretto il catalogo o data/parameters.yaml.")
    elif not result:
        st.info("Completa i passi precedenti.")
    else:
        t, e, be = result["thermal"], result["electric"], result["breakeven"]
        saving = result["annual_saving_ev"]
        winner = "elettrica" if saving > 0 else "termica" if saving < 0 else None
        with st.container(border=True):
            st.markdown(f"### {'Conviene la ' + winner if winner else 'Costano uguale'}"
                        f"{': ' + eur(abs(saving)) + ' all anno in meno' if winner else ''}".replace("all anno", "all'anno"))
            st.markdown(verdict_sentence(result))
            st.caption("Valore unico con i parametri base: l'intervallo di incertezza e il verdetto robusto arrivano con M4.")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric(f"Termica · {t['entry'].data['model']}", eur(t["breakdown"]["total"]) + "/anno",
                  f"{num(t['breakdown']['per_km'], 3)} €/km", delta_color="off")
        m2.metric(f"Elettrica · {e['entry'].data['model']}", eur(e["breakdown"]["total"]) + "/anno",
                  f"{num(e['breakdown']['per_km'], 3)} €/km", delta_color="off")
        m3.metric("Pareggio D*", f"{num(be.d_star)} km/anno" if be.d_star is not None else "—",
                  STATUS_TEXT[be.status], delta_color="off")
        m4.metric("I tuoi km", f"{num(result['setup'].common.adt_km)} km/anno",
                  f"{int(result['setup'].common.T)} anni", delta_color="off")

        g1, g2 = st.columns(2)
        with g1:
            st.markdown("**Costo per voce**")
            st.altair_chart(breakdown_chart(result), width="stretch")
        with g2:
            st.markdown("**Costo annuo in funzione dei km**")
            st.altair_chart(lines_chart(result), width="stretch")
            st.caption("Le rette sono F + c · km. Il rombo è il pareggio D*, la linea tratteggiata i tuoi km.")

        st.markdown("**Cosa cambierebbe con più strade di città**")
        st.altair_chart(alpha_chart(result), width="stretch")
        st.caption("Pareggio D* al variare della quota di km in città (la linea tratteggiata è la tua).")

        with st.expander("Ipotesi e dati usati", expanded=False):
            setup = result["setup"]
            rows = []
            for u in setup.used_values + t["used"] + e["used"]:
                key = u.label
                label = PARAM_LABELS.get(key, key.replace("category.", "").replace("_", " "))
                rows.append({"Dato": label, "Valore": num(u.value, 4 if abs(u.value) < 1 else 0), "Unità": u.unit,
                             "Fonte": ("⚠ " if key in borrowed else "") + u.source})
            st.dataframe(pd.DataFrame(rows).drop_duplicates(), hide_index=True, width="stretch")
            for note in setup.notes + [f"{t['entry'].display_name}: {n}" for n in t["notes"]] + \
                    [f"{e['entry'].display_name}: {n}" for n in e["notes"]]:
                st.info(note)
            st.markdown("- Prezzi e tariffe costanti nel tempo; costi operativi costanti, tranne il bollo.\n"
                        "- Assicurazione e manutenzione non dipendono dal tipo di strada né dai km.\n"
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
