# Stima dei consumi reali delle elettriche

Generato da `scripts/stima_consumi_ev.py` il 2026-12-15. **Sono dati stimati** (`kind: stimato`), non misurati:
nessuna fonte aperta dà il consumo reale città/autostrada delle elettriche proposte.

## Formule

$$c_{città} = W \cdot k \cdot r_{città} \cdot \eta_{home} \qquad c_{aut} = W \cdot k \cdot r_{aut} \cdot \eta_{home}$$

- $W$: consumo WLTP combinato RDW, Wh/km **alla presa** (dichiarato);
- $k$ = combinato NRCan / combinato WLTP UK VCA, sulla stessa auto: quanto il ciclo canadese a 5 prove supera il WLTP;
- $r_{città}$, $r_{aut}$ = città (autostrada) NRCan / combinato NRCan;
- $\eta_{home}$: rendimento di ricarica rete → batteria (`common.eta_home` in `data/parameters.yaml`, TCS/Green NCAP).
  Moltiplicare per $\eta$ porta il consumo dalla presa alla batteria, come vuole il modello: così le perdite di ricarica
  non si contano due volte (il modello poi divide per $\eta$ nel prezzo dell'energia).

Il valore base usa le mediane; il minimo usa i 10° percentili e $\eta$ minimo, il massimo i 90° percentili e $\eta$ massimo.

## Fattori ricavati dai dati

118 elettriche presenti in entrambe le fonti (NRCan dal 2024, potenza uguale entro 5 kW).

| Fattore | min (10°) | base (mediana) | max (90°) |
|---|---|---|---|
| $k$ | 1,101 | 1,197 | 1,334 |
| $r_{città}$ | 0,902 | 0,934 | 1,015 |
| $r_{aut}$ | 0,984 | 1,077 | 1,117 |
| $\eta_{home}$ | 0,84 | 0,89 | 0,93 |

## Risultato (Wh/km alla batteria, clima mite)

| Auto | WLTP alla presa | Città base (min–max) | Autostrada base (min–max) |
|---|---|---|---|
| `fiat_500_bev` | 138 | 137 (115–174) | 158 (126–191) |
| `dacia_spring_bev` | 133 | 132 (111–168) | 153 (121–184) |
| `renault_5_e_tech_electric_bev` | 151 | 150 (126–190) | 173 (137–209) |
| `peugeot_208_bev` | 141 | 140 (118–178) | 162 (128–195) |
| `volkswagen_id_3_bev` | 154 | 153 (128–194) | 177 (140–214) |
| `mg_mg4_bev` | 170 | 169 (142–214) | 195 (155–236) |
| `tesla_model_3_bev` | 130 | 129 (108–164) | 149 (118–180) |
| `volkswagen_id_7_bev` | 144 | 143 (120–181) | 165 (131–200) |

## Limiti

- Il ciclo canadese a 5 prove include una prova a −7 °C e una con aria condizionata: il valore «mite» è un po' pessimista.
- Il consumo col freddo (`city_cold`, `highway_cold`) non è stimato e resta null: il sito non mostra il caso freddo per queste auto.
- I fattori sono medi sul parco abbinato (soprattutto SUV e berline medio-grandi), non specifici della singola auto.
- Gli abbinamenti VCA–NRCan sono automatici (marca, inizio del nome del modello, potenza): l'elenco è sotto, da controllare.

## Coppie usate

| NRCan (anno, marca, modello) | Modello VCA (righe) | WLTP Wh/km | k | r_città | r_aut |
|---|---|---|---|---|---|
| 2024 Audi e-tron GT | e-tron GT (2) | 203 | 1,222 | 1,000 | 1,000 |
| 2024 Audi Q4 Sportback 55 e-tron | Q4 Sportback e-tron (2) | 169 | 1,243 | 0,929 | 1,081 |
| 2026 Audi Q4 Sportback 55 e-tron quattro | Q4 Sportback e-tron (2) | 169 | 1,272 | 0,926 | 1,088 |
| 2024 Audi Q8 e-tron | Q8 e-tron (2) | 228 | 1,127 | 1,016 | 0,984 |
| 2025 Audi Q8 e-tron (20" Wheels) | Q8 e-tron (2) | 228 | 1,171 | 1,019 | 0,978 |
| 2025 Audi Q8 e-tron (21" Wheels) | Q8 e-tron (2) | 228 | 1,307 | 1,020 | 0,970 |
| 2024 Audi Q8 Sportback e-tron | Q8 Sportback e-tron (2) | 221 | 1,095 | 1,029 | 0,963 |
| 2025 Audi Q8 Sportback e-tron (20" Wheels) | Q8 Sportback e-tron (2) | 221 | 1,208 | 1,019 | 0,978 |
| 2025 Audi Q8 Sportback e-tron (21" Wheels) | Q8 Sportback e-tron (2) | 221 | 1,348 | 1,020 | 0,970 |
| 2024 Audi RS e-tron GT | RS e-tron GT (2) | 207 | 1,198 | 1,000 | 1,000 |
| 2025 Audi SQ6 Sportback e-tron quattro | SQ6 Sportback e-tron (2) | 178 | 1,287 | 0,939 | 1,074 |
| 2025 BMW i4 eDrive35 Gran Coupe (18" Wheels) | i4 (3) | 146 | 1,240 | 0,989 | 1,017 |
| 2025 BMW i4 eDrive35 Gran Coupe (19" Wheels) | i4 (3) | 146 | 1,349 | 0,985 | 1,025 |
| 2026 BMW i4 eDrive40 Gran Coupe (18" Wheels) | i4 (4) | 151.5 | 1,168 | 0,977 | 1,034 |
| 2026 BMW i4 eDrive40 Gran Coupe (19" Wheels) | i4 (4) | 151.5 | 1,274 | 0,969 | 1,036 |
| 2026 BMW i4 M60 xDrive Gran Coupe (19" Wheels) | i4 (1) | 168 | 1,274 | 0,986 | 1,014 |
| 2026 BMW i4 M60 xDrive Gran Coupe (20" Wheels) | i4 (1) | 168 | 1,530 | 0,988 | 1,019 |
| 2026 BMW i7 M70 xDrive Sedan (20" Wheels) | i7 (1) | 211 | 1,327 | 1,036 | 0,954 |
| 2026 BMW i7 M70 xDrive Sedan (21" Wheels) | i7 (1) | 211 | 1,251 | 1,030 | 0,958 |
| 2026 BMW i7 xDrive60 Sedan (19" Wheels) | i7 (7) | 190 | 1,258 | 1,025 | 0,967 |
| 2026 BMW i7 xDrive60 Sedan (20" Wheels) | i7 (7) | 190 | 1,332 | 1,028 | 0,968 |
| 2026 BMW i7 xDrive60 Sedan (21" Wheels) | i7 (7) | 190 | 1,268 | 1,021 | 0,971 |
| 2025 BMW iX M60 (21" Wheels) | iX (2) | 196.5 | 1,405 | 1,014 | 0,982 |
| 2025 BMW iX M60 (22" Wheels) | iX (2) | 196.5 | 1,384 | 1,022 | 0,971 |
| 2026 BMW iX xDrive45 (20" Wheels) | iX (4) | 180 | 1,244 | 0,991 | 1,004 |
| 2026 BMW iX xDrive45 (21" Wheels) | iX (4) | 180 | 1,300 | 0,987 | 1,017 |
| 2026 BMW iX xDrive45 (22" Wheels) | iX (4) | 180 | 1,389 | 0,984 | 1,020 |
| 2026 BMW iX xDrive45 (23" Wheels) | iX (4) | 180 | 1,333 | 0,983 | 1,021 |
| 2026 BMW iX xDrive60 (20" Wheels) | iX (2) | 196.5 | 1,099 | 0,977 | 1,028 |
| 2026 BMW iX xDrive60 (21" Wheels) | iX (2) | 196.5 | 1,176 | 0,983 | 1,026 |
| 2026 BMW iX xDrive60 (22" Wheels) | iX (2) | 196.5 | 1,216 | 0,975 | 1,033 |
| 2026 BMW iX xDrive60 (23" Wheels) | iX (2) | 196.5 | 1,252 | 0,980 | 1,024 |
| 2026 FIAT 500e | 500 MY25 (4) | 144.5 | 1,315 | 0,916 | 1,100 |
| 2025 Genesis Electrified G80 | Electrified G80 MY25 (3) | 181 | 1,199 | 0,917 | 1,088 |
| 2026 Genesis GV60 Advanced AWD | GV60 MY24 (3) | 188 | 1,170 | 0,932 | 1,073 |
| 2026 Hyundai IONIQ 5 Long Range | IONIQ 5 MY22 (18) | 171 | 0,988 | 0,899 | 1,118 |
| 2024 Hyundai IONIQ 5 Long Range AWD | IONIQ 5 MY23 (12) | 181.5 | 1,185 | 0,907 | 1,116 |
| 2026 Hyundai IONIQ 5 Long Range AWD (19" Wheels) | IONIQ 5 MY23 (12) | 181.5 | 1,107 | 0,910 | 1,109 |
| 2026 Hyundai IONIQ 5 Long Range AWD (20" Wheels) | IONIQ 5 MY23 (12) | 181.5 | 1,185 | 0,916 | 1,107 |
| 2026 Hyundai IONIQ 5 Long Range AWD XRT | IONIQ 5 MY23 (12) | 181.5 | 1,223 | 0,914 | 1,108 |
| 2026 Hyundai IONIQ 5 N | IONIQ 5 MY24 (3) | 212 | 1,259 | 0,933 | 1,094 |
| 2025 Hyundai IONIQ 5 Standard Range | IONIQ 5 MY22 (9) | 167 | 1,108 | 0,897 | 1,119 |
| 2025 Hyundai IONIQ 6 Long Range (18" Wheels) | IONIQ 6 MY23 (6) | 160 | 1,012 | 0,901 | 1,074 |
| 2025 Hyundai IONIQ 6 Long Range (20" Wheels) | IONIQ 6 MY23 (6) | 160 | 1,163 | 0,903 | 1,134 |
| 2025 Hyundai IONIQ 6 Long Range AWD (18" Wheels) | IONIQ 6 MY23 (7) | 169 | 1,030 | 0,931 | 1,069 |
| 2025 Hyundai IONIQ 6 Long Range AWD (20" Wheels) | IONIQ 6 MY23 (7) | 169 | 1,213 | 0,917 | 1,093 |
| 2026 Hyundai IONIQ 9 | IONIQ 9 MY26 (3) | 199 | 1,156 | 0,891 | 1,109 |
| 2026 Hyundai IONIQ 9 AWD | IONIQ 9 MY26 (5) | 206 | 1,155 | 0,924 | 1,097 |
| 2026 Hyundai IONIQ 9 AWD Performance | IONIQ 9 MY26 (6) | 206 | 1,199 | 0,939 | 1,073 |
| 2026 Hyundai Kona Electric | KONA ELECTRIC MY23 (2) | 147 | 1,231 | 0,901 | 1,122 |
| 2025 Hyundai Kona Electric (17" Wheels) | KONA ELECTRIC MY23 (2) | 147 | 1,231 | 0,901 | 1,122 |
| 2025 Hyundai Kona Electric (19" Wheels) | KONA ELECTRIC MY23 (2) | 147 | 1,395 | 0,907 | 1,093 |
| 2024 Hyundai Kona Electric Long Range | KONA ELECTRIC MY23 (2) | 147 | 1,231 | 0,901 | 1,122 |
| 2026 Kia EV4 GT-Line | EV4 MY26/MY27 (6) | 152.5 | 1,266 | 0,933 | 1,062 |
| 2026 Kia EV4 Light | EV4 MY26/MY27 (6) | 152.5 | 1,102 | 0,923 | 1,107 |
| 2026 Kia EV4 Wind | EV4 MY26/MY27 (6) | 152.5 | 1,102 | 0,923 | 1,071 |
| 2026 Kia EV4 Wind Premium | EV4 MY26/MY27 (6) | 152.5 | 1,180 | 0,933 | 1,106 |
| 2025 Kia EV6 Land AWD (19" Wheels) | EV6 MY25 (6) | 177 | 1,124 | 0,905 | 1,106 |
| 2025 Kia EV6 Land AWD (20" Wheels) | EV6 MY25 (6) | 177 | 1,215 | 0,916 | 1,102 |
| 2025 Kia EV6 Wind | EV6 MY25 (8) | 164 | 1,122 | 0,891 | 1,130 |
| 2026 Kia EV9 GT | EV9 MY26 (2) | 217 | 1,230 | 0,933 | 1,094 |
| 2026 Kia EV9 Land AWD | EV9 MY25 (6) | 220 | 1,132 | 0,900 | 1,124 |
| 2026 Kia EV9 Land AWD GT-Line | EV9 MY25 (6) | 220 | 1,159 | 0,902 | 1,145 |
| 2026 Kia EV9 Wind | EV9 MY25 (2) | 199 | 1,186 | 0,894 | 1,131 |
| 2026 Kia Niro EV | Niro EV MY25 (4) | 162 | 1,148 | 0,903 | 1,102 |
| 2026 Lexus ES 350e (19" Wheels) | ES 350e NG26 (5) | 159 | 1,082 | 0,936 | 1,070 |
| 2026 Lexus ES 350e (21" Wheels) | ES 350e NG26 (5) | 159 | 1,088 | 0,936 | 1,081 |
| 2026 Lexus RZ 350e | RZ 350e MY26 (11) | 147 | 1,156 | 0,929 | 1,088 |
| 2026 Lexus RZ 550e AWD | RZ 550e MY26 (6) | 180 | 1,222 | 0,932 | 1,086 |
| 2026 Lotus Eletre R Long Range | Eletre (2) | 254 | 1,157 | 0,986 | 1,014 |
| 2026 Lotus Eletre R Performance | Eletre (2) | 254 | 1,197 | 0,990 | 1,010 |
| 2026 Lotus Eletre S Long Range | Eletre (4) | 239 | 1,151 | 0,985 | 1,022 |
| 2026 Lotus Eletre S Performance | Eletre (4) | 239 | 1,188 | 0,986 | 1,014 |
| 2025 Nissan ARIYA Engage | ARIYA (1) | 176 | 1,176 | 0,932 | 1,082 |
| 2025 Nissan ARIYA Evolve+ | ARIYA (1) | 181 | 1,182 | 0,935 | 1,079 |
| 2026 Nissan ARIYA SL+ | ARIYA (1) | 181 | 1,182 | 0,935 | 1,079 |
| 2026 Nissan ARIYA SV | ARIYA (1) | 176 | 1,176 | 0,932 | 1,082 |
| 2026 Nissan LEAF Platinum PLUS | LEAF (6) | 146.5 | 1,386 | 0,941 | 1,079 |
| 2026 Nissan LEAF S PLUS | LEAF (6) | 146.5 | 1,181 | 0,925 | 1,087 |
| 2025 Nissan LEAF SV | LEAF (3) | 206 | 0,917 | 0,899 | 1,122 |
| 2026 Nissan LEAF SV PLUS | LEAF (6) | 146.5 | 1,256 | 0,929 | 1,082 |
| 2026 Porsche Taycan GTS | Taycan (5) | 185 | 1,308 | 0,983 | 1,021 |
| 2026 Porsche Taycan GTS Sport Turismo | Taycan (5) | 185 | 1,378 | 0,980 | 1,024 |
| 2026 Porsche Taycan Turbo | Taycan (2) | 182.5 | 1,337 | 0,980 | 1,029 |
| 2026 Porsche Taycan Turbo (21" Aero Design Wheels) | Taycan (2) | 182.5 | 1,233 | 0,991 | 1,009 |
| 2026 Porsche Taycan Turbo Cross Turismo | Taycan (2) | 182.5 | 1,463 | 0,978 | 1,026 |
| 2026 Tesla Model 3 Premium-I | Model 3 (9) | 132 | 1,159 | 0,954 | 1,052 |
| 2025 Tesla Model Y Long Range-I | Model Y (10) | 139 | 1,201 | 0,940 | 1,072 |
| 2026 Tesla Model Y Performance-B | Model Y (5) | 151 | 1,272 | 0,953 | 1,052 |
| 2026 Tesla Model Y RWD-B | Model Y (10) | 139 | 1,108 | 0,948 | 1,058 |
| 2026 Tesla Model Y Standard-B | Model Y (10) | 139 | 1,108 | 0,948 | 1,058 |
| 2025 Toyota bZ4X | BZ4X (5) | 148 | 1,189 | 0,909 | 1,108 |
| 2024 Toyota bZ4X AWD | BZ4X (5) | 155 | 1,297 | 0,915 | 1,109 |
| 2025 Toyota bZ4X AWD (18" Wheels) | BZ4X (5) | 155 | 1,297 | 0,915 | 1,109 |
| 2025 Toyota bZ4X AWD (20" Wheels) | BZ4X (5) | 155 | 1,323 | 0,917 | 1,107 |
| 2026 Toyota C-HR | C-HR+ (6) | 148 | 1,095 | 0,926 | 1,099 |
| 2026 Volkswagen ID.4 | ID.4 (6) | 163 | 1,135 | 0,924 | 1,092 |
| 2026 Volkswagen ID.4 AWD | ID.4 (1) | 172 | 1,192 | 0,946 | 1,068 |
| 2025 Volkswagen ID.4 AWD Pro | ID.4 (1) | 172 | 1,192 | 0,946 | 1,068 |
| 2025 Volkswagen ID.4 AWD Pro S | ID.4 (1) | 172 | 1,192 | 0,946 | 1,068 |
| 2025 Volkswagen ID.4 Pro | ID.4 (6) | 163 | 1,135 | 0,924 | 1,092 |
| 2025 Volkswagen ID.4 Pro S | ID.4 (6) | 163 | 1,135 | 0,924 | 1,092 |
| 2024 Volvo C40 Recharge Twin | C40, MY23 (5) | 176 | 1,205 | 0,934 | 1,085 |
| 2026 Volvo EC40 | EC40, MY25 (16) | 165.5 | 1,190 | 0,904 | 1,117 |
| 2026 Volvo EC40 Twin | EC40, MY25 (8) | 175 | 1,234 | 0,921 | 1,097 |
| 2026 Volvo EX30 Cross Country (18" Wheels) | EX30, MY24 (11) | 175 | 1,343 | 0,940 | 1,072 |
| 2026 Volvo EX30 Cross Country (19" Wheels) | EX30, MY24 (11) | 175 | 1,211 | 0,934 | 1,080 |
| 2026 Volvo EX30 Single Motor Extended Range | EX30, MY24 (20) | 170 | 1,065 | 0,912 | 1,110 |
| 2025 Volvo EX30 Single Motor Extended Range (18" Wheels) | EX30, MY24 (20) | 170 | 1,082 | 0,918 | 1,109 |
| 2025 Volvo EX30 Single Motor Ext Range (19" and 20" Wheels) | EX30, MY24 (20) | 170 | 1,065 | 0,912 | 1,110 |
| 2026 Volvo EX30 Twin Performance | EX30, MY24 (11) | 175 | 1,103 | 0,933 | 1,083 |
| 2026 Volvo EX40 | EX40, MY25 (19) | 171 | 1,152 | 0,898 | 1,127 |
| 2026 Volvo EX40 Twin | EX40, MY25 (8) | 177 | 1,266 | 0,911 | 1,107 |
| 2025 Volvo EX90 Twin Motor (20" and 22" Wheels) | EX90, MY25 (3) | 211 | 1,237 | 0,977 | 1,023 |
| 2025 Volvo EX90 Twin Motor (21" Wheels) | EX90, MY25 (3) | 211 | 1,180 | 0,972 | 1,032 |
| 2025 Volvo EX90 Twin Motor Performance (20" and 22" Wheels) | EX90, MY25 (3) | 211 | 1,237 | 0,977 | 1,023 |
| 2025 Volvo EX90 Twin Motor Performance (21" Wheels) | EX90, MY25 (3) | 211 | 1,180 | 0,972 | 1,032 |
| 2024 Volvo XC40 Recharge Twin | XC40, MY23 (5) | 180 | 1,189 | 0,925 | 1,093 |
