"""Modello del sito «Termico vs Elettrico». I valori sono quelli dimostrativi del mockup del gruppo."""
from dataclasses import replace

import pytest

from p5.model import annual_tco, CommonParams, VehicleParams
from p5.site_model import (
    CarInputs,
    Loan,
    SiteInputs,
    WallboxInputs,
    applied_consumption,
    breakeven_km,
    cash_flows,
    compare,
    delta_pv,
    loan_balance,
    loan_payment,
    summary,
)


@pytest.fixture
def mockup():
    """Scenario «Citycar, misto, media annuale» delle schermate (docs/riferimenti_design)."""
    return SiteInputs(
        years=5, annual_km=15000, discount_rate=0.03, public_share=0.3,
        price_home=0.25, price_public=0.55, fuel_price=1.8, charging_efficiency=0.9,
        ice=CarInputs(price=18000, consumption=5.2, resale_net=9000, maintenance=450, insurance=480),
        bev=CarInputs(price=27000, consumption=15, resale_net=13500, maintenance=250, insurance=560),
        ice_corrective=1.07, bev_corrective=1.14,
    )


def test_matches_mockup_bev(mockup):
    bev = summary(mockup, "bev")
    assert bev["tco_nominal"] == pytest.approx(22395.00, abs=0.01)
    assert bev["tco_pv"] == pytest.approx(23502.08, abs=0.01)
    assert bev["eac"] == pytest.approx(5131.79, abs=0.01)
    assert bev["items_pv"]["energy"] == pytest.approx(4437.74, abs=0.01)
    assert bev["items_pv"]["resale"] == pytest.approx(-11645.22, abs=0.01)


def test_matches_mockup_ice_and_breakeven(mockup):
    ice = summary(mockup, "ice")
    assert ice["tco_pv"] == pytest.approx(21375.65, rel=0.001)    # il mockup arrotonda il consumo a 5,56
    assert ice["items_pv"]["resale"] == pytest.approx(-7763.48, abs=0.01)
    be = breakeven_km(mockup, 1000, 100000)
    assert be["status"] == "ev_cheaper_above"
    assert be["km"] == pytest.approx(28060, rel=0.01)
    assert delta_pv(mockup, be["km"]) == pytest.approx(0, abs=1)


def test_applied_consumption(mockup):
    c = applied_consumption(mockup)
    assert c["ice_l_100km"] == pytest.approx(5.564)
    assert c["bev_kwh_100km_grid"] == pytest.approx(19.0)
    assert c["electricity_tariff"] == pytest.approx(0.34)
    real = applied_consumption(replace(mockup, consumption_is_real=True, bev_measured_at_grid=True))
    assert real["ice_l_100km"] == 5.2 and real["bev_kwh_100km_grid"] == 15


def test_items_and_groups_sum_to_total(mockup):
    for kind in ("ice", "bev"):
        s = summary(mockup, kind)
        assert sum(s["items_pv"].values()) == pytest.approx(s["tco_pv"])
        assert sum(s["groups_pv"].values()) == pytest.approx(s["tco_pv"])
        assert sum(s["groups_nominal"].values()) == pytest.approx(s["tco_nominal"])
        assert s["cost_per_km"] == pytest.approx(s["tco_nominal"] / (5 * 15000))


def test_consistent_with_v2_model_when_no_extras():
    """Senza voci extra, l'EAC coincide con F + c·km del modello della specifica v2."""
    inputs = SiteInputs(years=6, annual_km=10250, discount_rate=0.01, public_share=0.1,
                        price_home=0.22, price_public=0.45, fuel_price=1.8, charging_efficiency=1 / 1.1,
                        ice=CarInputs(price=20000, consumption=6, resale_net=8000, insurance=800),
                        bev=CarInputs(price=30000, consumption=16, resale_net=11000, insurance=800))
    common = CommonParams(r=0.01, T=6, adt_km=10250, alpha_urban=1, alpha_extra=0, alpha_highway=0, beta=0.9,
                          fuel_price=1.8, price_home=0.22, price_public=0.45, eta_home=1 / 1.1, eta_public=1 / 1.1)
    ice = VehicleParams(kind="thermal", list_price=20000, registration_cost=0, residual_value=8000, insurance=800,
                        road_tax_schedule=0, maintenance_per_km=0, fe={"urban": 6, "extra": 6, "highway": 6})
    assert summary(inputs, "ice")["eac"] == pytest.approx(annual_tco(ice, common))


def test_wallbox_and_incentives(mockup):
    inputs = replace(mockup, wallbox=WallboxInputs(cost=900, installation=500, contribution=200, share=0.5,
                                                   terminal_value=300),
                     bev=replace(mockup.bev, incentive_national=2000, incentive_regional=500))
    rows = cash_flows(inputs, "bev")
    assert rows[0]["wallbox"] == pytest.approx(600)
    assert rows[0]["incentive_national"] == -2000 and rows[0]["incentive_regional"] == -500
    assert rows[-1]["wallbox_terminal"] == pytest.approx(-150)
    no_home = cash_flows(replace(inputs, public_share=1.0), "bev")
    assert no_home[0]["wallbox"] == 0 and no_home[-1]["wallbox_terminal"] == 0


def test_road_tax_calendar_and_extraordinary(mockup):
    inputs = replace(mockup, bev=replace(mockup.bev, road_tax=[0, 0, 0, 0, 40], extraordinary=1500,
                                         extraordinary_year=4))
    rows = cash_flows(inputs, "bev")
    assert [r["road_tax"] for r in rows] == [0, 0, 0, 0, 0, 40]
    assert rows[4]["extraordinary"] == 1500 and rows[3]["extraordinary"] == 0
    with pytest.raises(ValueError, match="calendario del bollo"):
        replace(mockup, bev=replace(mockup.bev, road_tax=[0, 0]))


def test_loan_flows():
    loan = Loan(capital=10000, rate=0.06, years=5, fees=300)
    a = loan_payment(loan)
    assert a == pytest.approx(10000 * 0.06 / (1 - 1.06 ** -5))
    assert loan_balance(loan, 5) == 0
    assert loan_balance(loan, 0) == pytest.approx(10000)
    assert loan_payment(Loan(capital=1000, rate=0, years=4)) == 250


def test_loan_in_cash_flows(mockup):
    loan = Loan(capital=10000, rate=0.06, years=7, fees=200)
    inputs = replace(mockup, ice=replace(mockup.ice, loan=loan))
    rows = cash_flows(inputs, "ice")
    assert rows[0]["financing"] == pytest.approx(-10000 + 200)
    a = loan_payment(loan)
    assert rows[1]["financing"] == pytest.approx(a)
    assert rows[5]["financing"] == pytest.approx(a + loan_balance(loan, 5))   # debito residuo estinto alla vendita
    # in nominale il capitale si compensa: restano interessi e spese
    nominal_financing = sum(r["financing"] for r in rows)
    assert nominal_financing == pytest.approx(a * 5 + loan_balance(loan, 5) - 10000 + 200)
    assert nominal_financing > 200


def test_breakeven_statuses(mockup):
    cheap_ev = replace(mockup, bev=replace(mockup.bev, price=15000))
    assert breakeven_km(cheap_ev, 1000, 100000)["status"] == "ev_always_cheaper"
    pricey_ev = replace(mockup, bev=replace(mockup.bev, price=80000))
    # pareggio oltre l'intervallo: stato del modello, km fuori intervallo segnalati (A2, D04)
    be = breakeven_km(pricey_ev, 1000, 100000)
    assert be["status"] == "ev_cheaper_above" and be["km"] is None and be["root_outside_km"] > 100000


def test_compare_curve(mockup):
    out = compare(mockup, 1000, 100000, 60000, chart_points=11)
    assert len(out["curve"]) == 11
    assert out["delta_pv"] == pytest.approx(out["bev"]["tco_pv"] - out["ice"]["tco_pv"])


@pytest.mark.parametrize("change, message", [
    ({"years": 0}, "anni"), ({"annual_km": 0}, "chilometri"), ({"public_share": 1.2}, "ricarica pubblica"),
    ({"charging_efficiency": 0}, "rendimento"),
])
def test_validation(mockup, change, message):
    with pytest.raises(ValueError, match=message):
        replace(mockup, **change)


def test_extraordinary_year_must_be_in_horizon(mockup):
    with pytest.raises(ValueError, match="intervento straordinario"):
        replace(mockup, ice=replace(mockup.ice, extraordinary=500, extraordinary_year=9))


def test_breakeven_root_outside_and_parallel(mockup):
    """D04: radice fuori dall'intervallo segnalata; Δc nullo → rette parallele."""
    pricey_ev = replace(mockup, bev=replace(mockup.bev, price=80000))
    be = breakeven_km(pricey_ev, 1000, 100000)
    assert be["root_outside_km"] is not None and be["root_outside_km"] > 100000
    assert delta_pv(pricey_ev, be["root_outside_km"]) == pytest.approx(0, abs=1e-6)
    inside = breakeven_km(mockup, 1000, 100000)
    assert inside["root_outside_km"] is None and not inside["parallel"]
    flat = replace(mockup, annual_km=10000, fuel_price=0.0, price_home=0.0, price_public=0.0)
    be_flat = breakeven_km(replace(flat, bev=replace(flat.bev, price=80000)), 1000, 100000)
    assert be_flat["parallel"] and be_flat["km"] is None and be_flat["root_outside_km"] is None
    assert be_flat["status"] == "ev_never_cheaper"
