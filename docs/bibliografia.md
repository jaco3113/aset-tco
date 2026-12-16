# Bibliografia

Generata da `scripts/bibliografia.py` a partire dalle fonti scritte nei file dei dati:
non modificare a mano, rilancia lo script. Le fonti sono riportate come sono scritte nei file; dove
manca l'indirizzo o la data, il dato va completato nei file dei dati, non qui.

## Fonti esterne (41)

- ACI lautomobile.aci.it, valori di riferimento (regioni possono variare). Usata per: `territorio: road_tax_ice.by_euro_class[0]`, `territorio: road_tax_ice.by_euro_class[1]`, `territorio: road_tax_ice.by_euro_class[2]`, `territorio: road_tax_ice.by_euro_class[3]`, `territorio: road_tax_ice.by_euro_class[4]`.
- ARERA, prezzo di riferimento vulnerabili tasse incluse (Q3 2026, comunicato 25/06/2026); min Q1 2026; max media famiglie 2025 (informazionefiscale.it su ARERA) (consultata: 2026-07-01). Usata per: `common.price_home`.
- Decisione del gruppo del 16/12/2026: le adattive passano da 3 a 2 per far posto alla domanda sulla batteria (budget di 8: 5 di base + batteria + 2 adattive) (consultata: 2026-12-16). Usata per: `bias.max_adaptive`.
- Fascia suggerita per «Indovina il conto», carburante della termica; base = centro della fascia (ipotesi) (consultata: 2026-12-16). Usata per: `bias.fuel_bill_1`, `bias.fuel_bill_2`, `bias.fuel_bill_3`, `bias.fuel_bill_4`.
- Fascia suggerita per «Indovina il conto», carburante della termica; ultima fascia aperta, chiusa a 4.500 per avere un centro (ipotesi) (consultata: 2026-12-16). Usata per: `bias.fuel_bill_5`.
- Fascia suggerita per «Indovina il conto», energia dell'elettrica; base = centro della fascia (ipotesi) (consultata: 2026-12-16). Usata per: `bias.power_bill_1`, `bias.power_bill_2`, `bias.power_bill_3`, `bias.power_bill_4`.
- Fascia suggerita per «Indovina il conto», energia dell'elettrica; ultima fascia aperta, chiusa a 2.500 per avere un centro (ipotesi) (consultata: 2026-12-16). Usata per: `bias.power_bill_5`.
- File del 16/12/2026, fase 2: al massimo 5 domande di base + 3 come oggi; i giochi «Indovina» contano come la scommessa, fuori budget (decisione del gruppo del 16/12) (consultata: 2026-12-16). Usata per: `bias.question_budget`.
- Franke e Krems 2013: margine di autonomia di circa l'80% (quota della batteria usata prima di ricaricare). Letto solo da abstract; min e max ipotesi dell'agente. Sostituito da 1 − riserva se l'utente risponde alla domanda sulla batteria (consultata: 2026-12-16). Usata per: `bias.usable_share`.
- ISPRA, Rapporti 430/2026 «Settore elettrico: emissioni di CO2 e altri impatti», Tabella 1.7, fattore di emissione per i consumi elettrici (incluse perdite di rete e quota importata): 2025 preliminare 199,6 g/kWh (base), 2024 192,6 (min), 2023 234,7 (max) (consultata: 2026-12-13). Usata per: `emissions.ef_grid`.
- ISPRA, Rapporti 430/2026, Tabella 1.4: benzina, valore di default IPCC 2006 (69,3 t CO2/TJ) (consultata: 2026-12-13). Usata per: `emissions.ef_petrol`.
- ISPRA, Rapporti 430/2026, Tabella 1.4: gasolio, valore di default IPCC 2006 (74,1 t CO2/TJ) (consultata: 2026-12-13). Usata per: `emissions.ef_diesel`.
- IVASS IPER Q2 2025 (auto.it 03/10/2025). Usata per: `territorio: insurance.values[10]`, `territorio: insurance.values[11]`, `territorio: insurance.values[12]`, `territorio: insurance.values[6]`, `territorio: insurance.values[7]`, `territorio: insurance.values[8]` e altri 1.
- IVASS IPER Q2 2026. Usata per: `territorio: insurance.values[2]`.
- IVASS IPER Q2 2026 (Teleborsa 24/09/2026). Usata per: `territorio: insurance.values[0]`.
- IVASS IPER Q2 2026, media nazionale (Teleborsa 24/09/2026) (consultata: 2026-09-24). Usata per: `category.insurance_ice`.
- MIMIT Osservatorio prezzi carburanti, media nazionale self, tramite stampa (affaritaliani.it 14/11; ANSA 1/11) (consultata: 2026-11-14). Usata per: `common.fuel_price_diesel`.
- MIMIT Osservatorio prezzi carburanti, media nazionale self, tramite stampa (affaritaliani.it 14/11; ANSA via soldionline 1/11) (consultata: 2026-11-14). Usata per: `common.fuel_price_petrol`.
- Norma EN 228, densità a 15 °C tra 720 e 775 kg/m³; base = punto medio (ipotesi), da verificare sul testo della norma. Usata per: `emissions.density_petrol`.
- Norma EN 590, densità a 15 °C tra 820 e 845 kg/m³; base = punto medio (ipotesi), da verificare sul testo della norma. Usata per: `emissions.density_diesel`.
- Osservatorio Adiconsum/TariffEV, 437 tariffe, ricarica pubblica AC (quifinanza.it) (consultata: 2026-08). Usata per: `common.price_public`.
- Report IPER IVASS (ivass.it): da qui non raggiungibile. Usata per: `territorio: insurance.values[13]`.
- Richiesta del gruppo del 13/12/2026, §1.1: intervalli di quantili per approssimare il valore dell'informazione di un parametro. Usata per: `experience.evppi_bins`.
- Richiesta del gruppo del 13/12/2026, §1.1: percentile del rimpianto in euro (regret_p90). Usata per: `experience.regret_percentile`.
- Richiesta del gruppo del 13/12/2026, §1.2: fine del grafico delle rette di tutte le auto, come il selettore dei km. Usata per: `experience.envelope_km_max`.
- Richiesta del gruppo del 13/12/2026, §1.2: inizio del grafico delle rette di tutte le auto, come il selettore dei km. Usata per: `experience.envelope_km_min`.
- Segugio.it. Usata per: `territorio: insurance.values[4]`, `territorio: insurance.values[5]`.
- Segugio.it (preventivi, non IVASS). Usata per: `territorio: insurance.values[3]`.
- Survey Sicurauto 2019 via AutoScout24.it, media elettrico (consultata: 2026-05-11). Usata per: `category.maintenance_annual_ref_bev`.
- Survey Sicurauto 2019 via AutoScout24.it, media termico (benzina e diesel insieme) (consultata: 2026-05-11). Usata per: `category.maintenance_annual_ref_ice`.
- TCS (Svizzera) / Green NCAP, 26 auto elettriche testate 2022-2025, comunicato 'perdita di carica' (consultata: 2025-12-09). Usata per: `common.eta_home`.
- Validazione del gruppo, tracce Fuelio del 5-6/12/2026: velocità media su finestre di 15 s, perché il singolo punto ha picchi fino a 270 km/h dovuti ai tempi registrati; ipotesi da validare. Usata per: `validation.speed_window_s`.
- assicurazione.it. Usata per: `territorio: insurance.values[1]`.
- auto.it, 'Ricarica domestica elettrica: quanto costa davvero' (stima indicativa di mercato, apparecchio + installazione, IVA esclusa) (consultata: 2026-05-14). Usata per: `category.wallbox_cost`.
- carVertical via Sicurauto.it, dati richieste storico veicolo di clienti italiani (campione non indicato) (consultata: 2023-11-16). Usata per: `category.residual_share_bev_5y`, `category.residual_share_ice_5y`.
- dieselnet.com/standards/cycles/wltp.php, ciclo WLTC classe 3b (fonte non ufficiale UNECE). Usata per: `model.wltc_low_distance_km`, `model.wltc_medium_distance_km`.
- go-electra. Usata per: `territorio: road_tax_bev.regions[2]`.
- go-electra, quotidianomotori.it. Usata per: `territorio: road_tax_bev.regions[1]`.
- go-electra, quotidianomotori.it (22/10/2026). Usata per: `territorio: road_tax_bev.regions[0]`.
- money.it, auto.it. Usata per: `territorio: road_tax_bev.regions[3]`.
- motorimagazine.it. Usata per: `territorio: road_tax_bev.regions[4]`.

## Scelte di modello, ipotesi e dati da compilare (28)

Non sono fonti bibliografiche: sono scritte qui perché si veda quali valori non hanno ancora una fonte.

- Ipotesi del gruppo (proposta dell'agente), file del 16/12: divario autonomia oltre 2 viaggi su 10 = sottostima o sovrastima. Nessuna fonte; non si mostra all'utente (consultata: 2026-12-16). Usata per: `bias.gap_range_threshold`.
- Ipotesi del gruppo (proposta dell'agente), file del 16/12: divario sul risparmio annuo di energia oltre 200 € = sottostima o sovrastima. Nessuna fonte; non si mostra all'utente (consultata: 2026-12-16). Usata per: `bias.gap_saving_threshold`.
- Ipotesi del gruppo (proposta dell'agente), richiesta del 13/12/2026 §1.3: quanti viaggi lunghi in più all'anno si considerano ancora possibili come leva. Usata per: `experience.lever_max_long_trips_added`.
- Lista del 4/12/2026, B2: sotto questa confidenza il fumetto «Ho già la risposta per te» sparisce (isteresi rispetto a robust_threshold). Usata per: `experience.ready_hide_threshold`.
- Lista del 4/12/2026, C4: durata del possesso come scenario del tornado; il valore base resta la risposta dell'utente. Usata per: `experience.scenario_years`.
- Lista del 4/12/2026, C4: tasso di attualizzazione come scenario del tornado; il valore base resta quello del modello. Usata per: `experience.scenario_rate`.
- Proposta dell'agente: scommessa sul pareggio sbagliata di oltre il 50% → Volta sorpreso (da validare). Usata per: `experience.gap_surprise`.
- Specifica v2 §10.6: quota dell'autonomia invernale usabile prima di dover ricaricare (ipotesi). Usata per: `model.winter_reserve`.
- Specifica v2 §5.4: interpolazione tra consumo in città e a 110 km/h (ipotesi da dichiarare). Usata per: `model.extra_interp`.
- Specifica v3 §5.6: studio AAA 2026 (−10,4% di efficienza a 35 °C), da verificare. Il file dati del 17/11 cita AAA 2019 (−17% di autonomia). Usata per: `experience.hot_factor`.
- Specifica v3 §9.5. Usata per: `experience.mc_samples`.
- Specifica v3 §9.5: seme fisso per la riproducibilità. Usata per: `experience.mc_seed`.
- Specifica v3 §9.5: sopra, Volta è sicuro. Usata per: `experience.volta_high`.
- Specifica v3 §9.5: sopra, il verdetto è robusto e l'intervista si chiude. Usata per: `experience.robust_threshold`.
- Specifica v3 §9.5: sotto, Volta è incerto. Usata per: `experience.volta_low`.
- Specifica v4 §5.2: settimane utili per estendere la settimana tipo all'anno (ipotesi da validare). Usata per: `experience.weeks_per_year`.
- da compilare (consultata: 2026-03-02). Usata per: `category.insurance_bev`, `category.registration_cost`, `category.residual_share_bev_3y`, `category.residual_share_bev_8y`, `category.residual_share_ice_3y`, `category.residual_share_ice_8y` e altri 3.
- da compilare: la tabella ACI per potenza è in data/territory.yaml. Usata per: `category.road_tax_ice`.
- da compilare: le regole regionali sono in data/territory.yaml. Usata per: `category.road_tax_bev`.
- da compilare: percorrenza media annua di un'auto privata in Italia, fonte da trovare e verificare (richiesta del gruppo dell'8/12: segno di riferimento sul selettore dei km). Usata per: `experience.km_reference_it`.
- da compilare: scelta di modello (consultata: 2026-11-03). Usata per: `common.r`.
- ipotesi da verificare: la fonte della manutenzione non dice a quanti km si riferisce; intervallo proposto dall'agente. Usata per: `category.maintenance_km_ref`.
- ipotesi dell'agente: se basta cambiare il valore residuo di meno del 25% per ribaltare il verdetto, il risultato avvisa che il residuo non dipende dai km (da validare). Usata per: `experience.residual_sensitive_share`.
- ipotesi: base 0 finché la validazione non è chiusa. Validazione del gruppo 5-6/12/2026 (4 tracce, 281 km): GPS contro cruscotto da -0,5% a +1,6% per traccia; fino al 28% per giornata, ma per registrazioni non avviate, non per errore del GPS: nessun numero unico. Il max 0,2 (proposta dell'agente) allarga solo l'intervallo. Usata per: `experience.km_underestimation`.
- ipotesi: due punti a più di 5 minuti di distanza appartengono a due viaggi diversi (sosta), il tratto non si conta. Usata per: `validation.max_gap_s`.
- ipotesi: quota della manutenzione che cresce con i km, valore provvisorio da decidere dal gruppo. Usata per: `category.maintenance_km_share`.
- ipotesi: velocità media di tratto fino al limite urbano del Codice della strada (art. 142, 50 km/h) = città; da validare con le tracce. Usata per: `validation.speed_urban_max`.
- ipotesi: velocità media di tratto oltre il limite delle extraurbane principali (art. 142, 110 km/h) = autostrada; da validare con le tracce. Usata per: `validation.speed_highway_min`.
