# Dati da verificare

Generato da `scripts/dati_da_verificare.py`: non modificare a mano, rilancia lo script.

Ordine: effetto sul pareggio D* (coppia d'esempio test_suv_petrol / test_bev_a, 10.250 km, strade miste, box, 5 anni;
D* di partenza 10.803 km/anno). L'effetto è lo spostamento massimo di D* portando il solo parametro
al min e al max. «—» vuol dire che manca l'intervallo, quindi l'effetto non si calcola: sono in fondo,
ma non sono meno importanti. Effetto 0 vuol dire che il parametro non entra in questo caso (per esempio il
valore residuo a 3 o 8 anni con un possesso di 5, o le settimane l'anno quando i km sono dati come numero).

| # | Parametro | Perché | Effetto su D* (km/anno) | min | base | max | Tipo | Fonte |
|---|---|---|---|---|---|---|---|---|
| 1 | `category.insurance_bev` | valore d'esempio (manca il dato reale) | 2.564 | 480 | 650 | 950 | esempio | DATO DI PROVA INVENTATO |
| 2 | `category.road_tax_bev` | valore d'esempio (manca il dato reale) | 1.282 | 0 | 150 | 200 | esempio | DATO DI PROVA INVENTATO |
| 3 | `category.wallbox_cost` | valore d'esempio (manca il dato reale) | 1.056 | 700 | 1.000 | 1.600 | esempio | DATO DI PROVA INVENTATO |
| 4 | `category.road_tax_ice` | valore d'esempio (manca il dato reale) | 684 | 150 | 200 | 280 | esempio | DATO DI PROVA INVENTATO |
| 5 | `common.r` | valore d'esempio (manca il dato reale) | 560 | 0 | 0,01 | 0,03 | esempio | DATO DI PROVA INVENTATO |
| 6 | `model.extra_interp` | fonte da verificare o ipotesi | 241 | 0,3 | 0,5 | 0,7 | stimato | Specifica v2 §5.4: interpolazione tra consumo in città e a 110 km/h (ipotesi da dichiarare) |
| 7 | `category.maintenance_km_ref` | fonte da verificare o ipotesi | 103 | 10.000 | 12.000 | 15.000 | stimato | ipotesi da verificare: la fonte della manutenzione non dice a quanti km si riferisce; intervallo proposto dall'agente |
| 8 | `common.eta_public` | valore d'esempio (manca il dato reale) | 88 | 0,85 | 0,909 | 0,95 | esempio | DATO DI PROVA INVENTATO |
| 9 | `category.maintenance_km_share` | fonte da verificare o ipotesi | 59 | 0 | 0,5 | 1 | stimato | ipotesi: quota della manutenzione che cresce con i km, valore provvisorio da decidere dal gruppo |
| 10 | `bias.fuel_bill_1` | fonte da verificare o ipotesi | 0 | 0 | 400 | 800 | ipotesi | Fascia suggerita per «Indovina il conto», carburante della termica; base = centro della fascia (ipotesi) |
| 11 | `bias.fuel_bill_2` | fonte da verificare o ipotesi | 0 | 800 | 1.150 | 1.500 | ipotesi | Fascia suggerita per «Indovina il conto», carburante della termica; base = centro della fascia (ipotesi) |
| 12 | `bias.fuel_bill_3` | fonte da verificare o ipotesi | 0 | 1.500 | 1.850 | 2.200 | ipotesi | Fascia suggerita per «Indovina il conto», carburante della termica; base = centro della fascia (ipotesi) |
| 13 | `bias.fuel_bill_4` | fonte da verificare o ipotesi | 0 | 2.200 | 2.600 | 3.000 | ipotesi | Fascia suggerita per «Indovina il conto», carburante della termica; base = centro della fascia (ipotesi) |
| 14 | `bias.fuel_bill_5` | fonte da verificare o ipotesi | 0 | 3.000 | 3.750 | 4.500 | ipotesi | Fascia suggerita per «Indovina il conto», carburante della termica; ultima fascia aperta, chiusa a 4.500 per avere un centro (ipotesi) |
| 15 | `bias.gap_range_threshold` | fonte da verificare o ipotesi | 0 | 0,1 | 0,2 | 0,3 | ipotesi | Ipotesi del gruppo (proposta dell'agente), file del 16/12: divario autonomia oltre 2 viaggi su 10 = sottostima o sovrastima. Nessuna fonte; non si mostra all'utente |
| 16 | `bias.gap_saving_threshold` | fonte da verificare o ipotesi | 0 | 100 | 200 | 300 | ipotesi | Ipotesi del gruppo (proposta dell'agente), file del 16/12: divario sul risparmio annuo di energia oltre 200 € = sottostima o sovrastima. Nessuna fonte; non si mostra all'utente |
| 17 | `bias.power_bill_1` | fonte da verificare o ipotesi | 0 | 0 | 150 | 300 | ipotesi | Fascia suggerita per «Indovina il conto», energia dell'elettrica; base = centro della fascia (ipotesi) |
| 18 | `bias.power_bill_2` | fonte da verificare o ipotesi | 0 | 300 | 450 | 600 | ipotesi | Fascia suggerita per «Indovina il conto», energia dell'elettrica; base = centro della fascia (ipotesi) |
| 19 | `bias.power_bill_3` | fonte da verificare o ipotesi | 0 | 600 | 800 | 1.000 | ipotesi | Fascia suggerita per «Indovina il conto», energia dell'elettrica; base = centro della fascia (ipotesi) |
| 20 | `bias.power_bill_4` | fonte da verificare o ipotesi | 0 | 1.000 | 1.250 | 1.500 | ipotesi | Fascia suggerita per «Indovina il conto», energia dell'elettrica; base = centro della fascia (ipotesi) |
| 21 | `bias.power_bill_5` | fonte da verificare o ipotesi | 0 | 1.500 | 2.000 | 2.500 | ipotesi | Fascia suggerita per «Indovina il conto», energia dell'elettrica; ultima fascia aperta, chiusa a 2.500 per avere un centro (ipotesi) |
| 22 | `bias.usable_share` | fonte da verificare o ipotesi | 0 | 0,7 | 0,8 | 0,9 | da fonte | Franke e Krems 2013: margine di autonomia di circa l'80% (quota della batteria usata prima di ricaricare). Letto solo da abstract; min e max ipotesi dell'agente. Sostituito da 1 − riserva se l'utente risponde alla domanda sulla batteria |
| 23 | `category.registration_cost` | valore d'esempio (manca il dato reale) | 0 | 400 | 600 | 900 | esempio | DATO DI PROVA INVENTATO |
| 24 | `category.residual_share_bev_3y` | valore d'esempio (manca il dato reale) | 0 | 0,4 | 0,5 | 0,58 | esempio | DATO DI PROVA INVENTATO |
| 25 | `category.residual_share_bev_8y` | valore d'esempio (manca il dato reale) | 0 | 0,14 | 0,22 | 0,3 | esempio | DATO DI PROVA INVENTATO |
| 26 | `category.residual_share_ice_3y` | valore d'esempio (manca il dato reale) | 0 | 0,48 | 0,55 | 0,62 | esempio | DATO DI PROVA INVENTATO |
| 27 | `category.residual_share_ice_8y` | valore d'esempio (manca il dato reale) | 0 | 0,18 | 0,25 | 0,32 | esempio | DATO DI PROVA INVENTATO |
| 28 | `emissions.density_diesel` | fonte da verificare o ipotesi | 0 | 0,82 | 0,833 | 0,845 | stimato | Norma EN 590, densità a 15 °C tra 820 e 845 kg/m³; base = punto medio (ipotesi), da verificare sul testo della norma |
| 29 | `emissions.density_petrol` | fonte da verificare o ipotesi | 0 | 0,72 | 0,748 | 0,775 | stimato | Norma EN 228, densità a 15 °C tra 720 e 775 kg/m³; base = punto medio (ipotesi), da verificare sul testo della norma |
| 30 | `experience.hot_factor` | fonte da verificare o ipotesi | 0 | 1 | 1,12 | 1,2 | stimato | Specifica v3 §5.6: studio AAA 2026 (−10,4% di efficienza a 35 °C), da verificare. Il file dati del 17/11 cita AAA 2019 (−17% di autonomia) |
| 31 | `experience.km_underestimation` | fonte da verificare o ipotesi | 0 | 0 | 0 | 0,2 | stimato | ipotesi: base 0 finché la validazione non è chiusa. Validazione del gruppo 5-6/12/2026 (4 tracce, 281 km): GPS contro cruscotto da -0,5% a +1,6% per traccia; fino al 28% per giornata, ma per registrazioni non avviate, non per errore del GPS: nessun numero unico. Il max 0,2 (proposta dell'agente) allarga solo l'intervallo |
| 32 | `experience.lever_max_long_trips_added` | fonte da verificare o ipotesi | 0 | 3 | 6 | 12 | stimato | Ipotesi del gruppo (proposta dell'agente), richiesta del 13/12/2026 §1.3: quanti viaggi lunghi in più all'anno si considerano ancora possibili come leva |
| 33 | `experience.weeks_per_year` | fonte da verificare o ipotesi | 0 | 44 | 48 | 52 | stimato | Specifica v4 §5.2: settimane utili per estendere la settimana tipo all'anno (ipotesi da validare) |
| 34 | `experience.gap_surprise` | fonte da verificare o ipotesi | — | — | 0,5 | — | stimato | Proposta dell'agente: scommessa sul pareggio sbagliata di oltre il 50% → Volta sorpreso (da validare) |
| 35 | `experience.km_reference_it` | manca il valore | — | — | — | — | dichiarato | da compilare: percorrenza media annua di un'auto privata in Italia, fonte da trovare e verificare (richiesta del gruppo dell'8/12: segno di riferimento sul selettore dei km) |
| 36 | `experience.residual_sensitive_share` | fonte da verificare o ipotesi | — | — | 0,25 | — | stimato | ipotesi dell'agente: se basta cambiare il valore residuo di meno del 25% per ribaltare il verdetto, il risultato avvisa che il residuo non dipende dai km (da validare) |
| 37 | `model.winter_reserve` | fonte da verificare o ipotesi | — | — | 0,8 | — | stimato | Specifica v2 §10.6: quota dell'autonomia invernale usabile prima di dover ricaricare (ipotesi) |
| 38 | `validation.max_gap_s` | fonte da verificare o ipotesi | — | — | 300 | — | stimato | ipotesi: due punti a più di 5 minuti di distanza appartengono a due viaggi diversi (sosta), il tratto non si conta |
| 39 | `validation.speed_highway_min` | fonte da verificare o ipotesi | — | — | 110 | — | stimato | ipotesi: velocità media di tratto oltre il limite delle extraurbane principali (art. 142, 110 km/h) = autostrada; da validare con le tracce |
| 40 | `validation.speed_urban_max` | fonte da verificare o ipotesi | — | — | 50 | — | stimato | ipotesi: velocità media di tratto fino al limite urbano del Codice della strada (art. 142, 50 km/h) = città; da validare con le tracce |
| 41 | `validation.speed_window_s` | fonte da verificare o ipotesi | — | — | 15 | — | stimato | Validazione del gruppo, tracce Fuelio del 5-6/12/2026: velocità media su finestre di 15 s, perché il singolo punto ha picchi fino a 270 km/h dovuti ai tempi registrati; ipotesi da validare |

Totale: 41 parametri.

## Catalogo delle auto

| Auto | Da verificare |
|---|---|
| `fiat_500_bev` | price.list_eur, price.date, price.source, cd, frontal_area_m2, real_world_wh_km.combined_mild, real_world_wh_km.city_cold, real_world_wh_km.highway_cold, real_world_wh_km.combined_cold, image_file, image_credit, image_license |
| `dacia_spring_bev` | cd, frontal_area_m2, real_world_wh_km.combined_mild, real_world_wh_km.city_cold, real_world_wh_km.highway_cold, real_world_wh_km.combined_cold, image_file, image_credit, image_license |
| `kia_picanto_ice_petrol` | fuel_tank_l, cd, frontal_area_m2, image_file, image_credit, image_license |
| `hyundai_i10_ice_petrol` | fuel_tank_l, cd, frontal_area_m2, image_file, image_credit, image_license |
| `fiat_panda_ice_hybrid_mild` | price.list_eur, price.date, price.source, fuel_tank_l, cd, frontal_area_m2, image_file, image_credit, image_license |
| `toyota_aygo_x_ice_hybrid_full` | fuel_tank_l, cd, frontal_area_m2, image_file, image_credit, image_license |
| `renault_5_e_tech_electric_bev` | cd, frontal_area_m2, real_world_wh_km.combined_mild, real_world_wh_km.city_cold, real_world_wh_km.highway_cold, real_world_wh_km.combined_cold, image_file, image_credit, image_license |
| `peugeot_208_bev` | price.list_eur, price.date, price.source, cd, frontal_area_m2, real_world_wh_km.combined_mild, real_world_wh_km.city_cold, real_world_wh_km.highway_cold, real_world_wh_km.combined_cold, image_file, image_credit, image_license |
| `dacia_sandero_ice_petrol` | price.list_eur, price.date, price.source, fuel_tank_l, cd, frontal_area_m2, image_file, image_credit, image_license |
| `volkswagen_polo_ice_petrol` | fuel_tank_l, cd, frontal_area_m2, image_file, image_credit, image_license |
| `toyota_yaris_ice_hybrid_full` | fuel_tank_l, cd, frontal_area_m2, image_file, image_credit, image_license |
| `renault_clio_ice_hybrid_full` | fuel_tank_l, cd, frontal_area_m2, image_file, image_credit, image_license |
| `volkswagen_id_3_bev` | battery_chemistry, cd, frontal_area_m2, real_world_wh_km.combined_mild, real_world_wh_km.city_cold, real_world_wh_km.highway_cold, real_world_wh_km.combined_cold, image_file, image_credit, image_license |
| `mg_mg4_bev` | price.list_eur, price.date, price.source, cd, frontal_area_m2, real_world_wh_km.combined_mild, real_world_wh_km.city_cold, real_world_wh_km.highway_cold, real_world_wh_km.combined_cold, image_file, image_credit, image_license |
| `volkswagen_golf_ice_petrol` | fuel_tank_l, cd, frontal_area_m2, wltp_l_100km.low, wltp_l_100km.medium, wltp_l_100km.high, wltp_l_100km.extra_high, image_file, image_credit, image_license |
| `peugeot_308_ice_petrol` | price.list_eur, price.date, price.source, fuel_tank_l, cd, frontal_area_m2, wltp_l_100km.low, wltp_l_100km.medium, wltp_l_100km.high, wltp_l_100km.extra_high, image_file, image_credit, image_license |
| `toyota_corolla_ice_hybrid_full` | fuel_tank_l, cd, frontal_area_m2, image_file, image_credit, image_license |
| `kia_niro_ice_hybrid_full` | fuel_tank_l, cd, frontal_area_m2, image_file, image_credit, image_license |
| `tesla_model_3_bev` | price.list_eur, price.date, price.source, cd, frontal_area_m2, real_world_wh_km.combined_mild, real_world_wh_km.city_cold, real_world_wh_km.highway_cold, real_world_wh_km.combined_cold, image_file, image_credit, image_license |
| `volkswagen_id_7_bev` | battery_chemistry, cd, frontal_area_m2, real_world_wh_km.combined_mild, real_world_wh_km.city_cold, real_world_wh_km.highway_cold, real_world_wh_km.combined_cold, image_file, image_credit, image_license |
| `skoda_superb_ice_petrol` | fuel_tank_l, cd, frontal_area_m2, wltp_l_100km.low, wltp_l_100km.medium, wltp_l_100km.high, wltp_l_100km.extra_high, image_file, image_credit, image_license |
| `volkswagen_passat_ice_diesel` | fuel_tank_l, cd, frontal_area_m2, wltp_l_100km.low, wltp_l_100km.medium, wltp_l_100km.high, wltp_l_100km.extra_high, image_file, image_credit, image_license |
| `toyota_camry_ice_hybrid_full` | price.list_eur, price.date, price.source, fuel_tank_l, cd, frontal_area_m2, wltp_l_100km.low, wltp_l_100km.medium, wltp_l_100km.high, wltp_l_100km.extra_high, image_file, image_credit, image_license |
| `toyota_rav4_ice_hybrid_full` | fuel_tank_l, cd, frontal_area_m2, wltp_l_100km.low, wltp_l_100km.medium, wltp_l_100km.high, wltp_l_100km.extra_high, image_file, image_credit, image_license |

## Proposte di catalogo (da approvare)

Da `data/catalog_proposte.yaml` (RDW Open Data). Prezzo, batteria e consumi per strada non vengono da RDW.

| Auto | Segmento | Alimentazione | Da verificare |
|---|---|---|---|
| `fiat_500_bev` | A | bev | price.list_eur, price.date, price.source, cd, frontal_area_m2, real_world_wh_km.combined_mild, real_world_wh_km.city_cold, real_world_wh_km.highway_cold, real_world_wh_km.combined_cold, verified_by, image_file, image_credit, image_license |
| `dacia_spring_bev` | A | bev | cd, frontal_area_m2, real_world_wh_km.combined_mild, real_world_wh_km.city_cold, real_world_wh_km.highway_cold, real_world_wh_km.combined_cold, verified_by, image_file, image_credit, image_license |
| `kia_picanto_ice_petrol` | A | ice_petrol | fuel_tank_l, cd, frontal_area_m2, verified_by, image_file, image_credit, image_license |
| `hyundai_i10_ice_petrol` | A | ice_petrol | fuel_tank_l, cd, frontal_area_m2, verified_by, image_file, image_credit, image_license |
| `fiat_panda_ice_hybrid_mild` | A | ice_hybrid_mild | price.list_eur, price.date, price.source, fuel_tank_l, cd, frontal_area_m2, verified_by, image_file, image_credit, image_license |
| `toyota_aygo_x_ice_hybrid_full` | A | ice_hybrid_full | fuel_tank_l, cd, frontal_area_m2, verified_by, image_file, image_credit, image_license |
| `renault_5_e_tech_electric_bev` | B | bev | cd, frontal_area_m2, real_world_wh_km.combined_mild, real_world_wh_km.city_cold, real_world_wh_km.highway_cold, real_world_wh_km.combined_cold, verified_by, image_file, image_credit, image_license |
| `peugeot_208_bev` | B | bev | price.list_eur, price.date, price.source, cd, frontal_area_m2, real_world_wh_km.combined_mild, real_world_wh_km.city_cold, real_world_wh_km.highway_cold, real_world_wh_km.combined_cold, verified_by, image_file, image_credit, image_license |
| `dacia_sandero_ice_petrol` | B | ice_petrol | price.list_eur, price.date, price.source, fuel_tank_l, cd, frontal_area_m2, verified_by, image_file, image_credit, image_license |
| `volkswagen_polo_ice_petrol` | B | ice_petrol | fuel_tank_l, cd, frontal_area_m2, verified_by, image_file, image_credit, image_license |
| `toyota_yaris_ice_hybrid_full` | B | ice_hybrid_full | fuel_tank_l, cd, frontal_area_m2, verified_by, image_file, image_credit, image_license |
| `renault_clio_ice_hybrid_full` | B | ice_hybrid_full | fuel_tank_l, cd, frontal_area_m2, verified_by, image_file, image_credit, image_license |
| `volkswagen_id_3_bev` | C | bev | battery_chemistry, cd, frontal_area_m2, real_world_wh_km.combined_mild, real_world_wh_km.city_cold, real_world_wh_km.highway_cold, real_world_wh_km.combined_cold, verified_by, image_file, image_credit, image_license |
| `mg_mg4_bev` | C | bev | price.list_eur, price.date, price.source, cd, frontal_area_m2, real_world_wh_km.combined_mild, real_world_wh_km.city_cold, real_world_wh_km.highway_cold, real_world_wh_km.combined_cold, verified_by, image_file, image_credit, image_license |
| `volkswagen_golf_ice_petrol` | C | ice_petrol | fuel_tank_l, cd, frontal_area_m2, wltp_l_100km.low, wltp_l_100km.medium, wltp_l_100km.high, wltp_l_100km.extra_high, verified_by, image_file, image_credit, image_license |
| `peugeot_308_ice_petrol` | C | ice_petrol | price.list_eur, price.date, price.source, fuel_tank_l, cd, frontal_area_m2, wltp_l_100km.low, wltp_l_100km.medium, wltp_l_100km.high, wltp_l_100km.extra_high, verified_by, image_file, image_credit, image_license |
| `toyota_corolla_ice_hybrid_full` | C | ice_hybrid_full | fuel_tank_l, cd, frontal_area_m2, verified_by, image_file, image_credit, image_license |
| `kia_niro_ice_hybrid_full` | C | ice_hybrid_full | fuel_tank_l, cd, frontal_area_m2, verified_by, image_file, image_credit, image_license |
| `tesla_model_3_bev` | D | bev | price.list_eur, price.date, price.source, cd, frontal_area_m2, real_world_wh_km.combined_mild, real_world_wh_km.city_cold, real_world_wh_km.highway_cold, real_world_wh_km.combined_cold, verified_by, image_file, image_credit, image_license |
| `volkswagen_id_7_bev` | D | bev | battery_chemistry, cd, frontal_area_m2, real_world_wh_km.combined_mild, real_world_wh_km.city_cold, real_world_wh_km.highway_cold, real_world_wh_km.combined_cold, verified_by, image_file, image_credit, image_license |
| `skoda_superb_ice_petrol` | D | ice_petrol | fuel_tank_l, cd, frontal_area_m2, wltp_l_100km.low, wltp_l_100km.medium, wltp_l_100km.high, wltp_l_100km.extra_high, verified_by, image_file, image_credit, image_license |
| `volkswagen_passat_ice_diesel` | D | ice_diesel | fuel_tank_l, cd, frontal_area_m2, wltp_l_100km.low, wltp_l_100km.medium, wltp_l_100km.high, wltp_l_100km.extra_high, verified_by, image_file, image_credit, image_license |
| `toyota_camry_ice_hybrid_full` | D | ice_hybrid_full | price.list_eur, price.date, price.source, fuel_tank_l, cd, frontal_area_m2, wltp_l_100km.low, wltp_l_100km.medium, wltp_l_100km.high, wltp_l_100km.extra_high, verified_by, image_file, image_credit, image_license |
| `toyota_rav4_ice_hybrid_full` | D | ice_hybrid_full | fuel_tank_l, cd, frontal_area_m2, wltp_l_100km.low, wltp_l_100km.medium, wltp_l_100km.high, wltp_l_100km.extra_high, verified_by, image_file, image_credit, image_license |
