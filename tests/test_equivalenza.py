"""A2: il calcolatore dettagliato e il modello dell'intervista danno lo stesso D* a parità di input.

I numeri sono INVENTATI (caso base della specifica v4, §14.1, e sue varianti).
"""
from dataclasses import replace

import pytest

from p5 import CommonParams, VehicleParams, annual_tco, breakeven, maintenance_split
from p5.site_model import CarInputs, SiteInputs, WallboxInputs, breakeven_km, summary

BASE = dict(r=0.01, T=6, km=10250, alpha_u=0.5, beta=0.9, fuel=1.80, home=0.22, public=0.45, eta=1 / 1.1,
            q=1.0, km_ref=10250, incentive=0.0, tax_t=[200] * 6, tax_e=[150] * 6)
TH = dict(price=20000, residual=8000, insurance=600, maint=0.040 * 10250, fe_u=7, fe_e=5)
EV = dict(price=30000, wallbox=1000, residual=11000, insurance=650, maint=0.025 * 10250, fe_u=14, fe_e=18)

CASES = {
    "caso base": {},
    "tutta città, q = 0,5": dict(alpha_u=1.0, q=0.5, km_ref=12000),
    "extraurbano, q = 0": dict(alpha_u=0.0, q=0.0),
    "incentivo e bollo variabile": dict(incentive=3000, tax_e=[0, 0, 0, 0, 0, 30]),
    "r 3%, 8 anni, ricarica a casa 60%": dict(r=0.03, T=8, beta=0.6, q=0.5, km_ref=12000,
                                              tax_t=[200] * 8, tax_e=[150] * 8),
}


def _model(c):
    alphas = dict(alpha_urban=c["alpha_u"], alpha_extra=1 - c["alpha_u"], alpha_highway=0.0)
    common = CommonParams(r=c["r"], T=c["T"], adt_km=c["km"], beta=c["beta"], fuel_price=c["fuel"],
                          price_home=c["home"], price_public=c["public"], eta_home=c["eta"], eta_public=c["eta"],
                          **alphas)

    def car(kind, d, tax, **extra):
        fixed, per_km = maintenance_split(d["maint"], c["km_ref"], c["q"])
        return VehicleParams(kind=kind, list_price=d["price"], registration_cost=0, residual_value=d["residual"],
                             insurance=d["insurance"], road_tax_schedule=tax, maintenance_fixed=fixed,
                             maintenance_per_km=per_km, fe={"urban": d["fe_u"], "extra": d["fe_e"], "highway": d["fe_e"]},
                             **extra)

    return (car("thermal", TH, c["tax_t"]),
            car("electric", EV, c["tax_e"], wallbox_cost=EV["wallbox"], incentive=c["incentive"]), common)


def _site(c):
    mix = lambda d: c["alpha_u"] * d["fe_u"] + (1 - c["alpha_u"]) * d["fe_e"]
    ice = CarInputs(price=TH["price"], consumption=mix(TH), resale_net=TH["residual"], maintenance=TH["maint"],
                    insurance=TH["insurance"], road_tax=tuple(c["tax_t"]))
    bev = CarInputs(price=EV["price"], consumption=mix(EV), resale_net=EV["residual"], maintenance=EV["maint"],
                    insurance=EV["insurance"], road_tax=tuple(c["tax_e"]), incentive_national=c["incentive"])
    return SiteInputs(years=c["T"], annual_km=c["km"], discount_rate=c["r"], public_share=1 - c["beta"],
                      price_home=c["home"], price_public=c["public"], fuel_price=c["fuel"],
                      charging_efficiency=c["eta"], ice=ice, bev=bev, wallbox=WallboxInputs(cost=EV["wallbox"]),
                      consumption_is_real=True, maintenance_km_share=c["q"], maintenance_km_ref=c["km_ref"])


@pytest.mark.parametrize("name", list(CASES))
def test_same_breakeven_and_annual_cost(name):
    c = {**BASE, **CASES[name]}
    t, e, common = _model(c)
    site = _site(c)
    model_be = breakeven(t, e, common)
    site_be = breakeven_km(site, 1000, 100000)
    assert site_be["status"] == model_be.status
    assert site_be["d_star"] == pytest.approx(model_be.d_star, rel=1e-9)
    assert summary(site, "ice")["eac"] == pytest.approx(annual_tco(t, common), rel=1e-9)
    assert summary(site, "bev")["eac"] == pytest.approx(annual_tco(e, common), rel=1e-9)


def test_base_case_values():
    c = dict(BASE)
    assert breakeven_km(_site(c), 1000, 100000)["d_star"] == pytest.approx(17579, rel=0.01)
    q0 = {**c, "q": 0.0}
    assert breakeven_km(_site(q0), 1000, 100000)["d_star"] == pytest.approx(19264, rel=0.01)
