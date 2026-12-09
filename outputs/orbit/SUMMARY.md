# Orbital intelligence results

SGP4-propagated public CelesTrak GP elements (not telemetry).

- GP data retrieved: 2026-12-08T22:50:15Z (UTC)
- Element epochs: 2026-11-09T03:23:11Z to 2026-12-12T02:37:22Z
- Experiment start time: 2026-12-08T22:50:15Z
- Groups: active 16,915, stations 18, gnss 155, weather 75, oneweb 651, fengyun-1c-debris 1,990, iridium-33-debris 108, cosmos-2251-debris 582, rocket-bodies 2,204, starlink 11,165
- SOCRATES retrieved: 2026-12-08T22:51:04Z

## 1. Population
Total objects: **21,795**.

- Regime: LEO 19,788, HEO 791, GEO 649, MEO 349, OTHER 218
- Type: PAYLOAD 16,929, DEBRIS 2,696, ROCKET BODY 2,170
- Constellations (name-matched): Starlink 11,165, OneWeb 651, Kuiper 427, Qianfan 275, Hulianwang 270, Planet 122, Spire 95, Iridium 81, GPS 40, BeiDou 39, Globalstar 36, Galileo 32, GLONASS 28, Orbcomm 14

## 2. Altitude / inclination
Busiest cell: 450-500 km, 50-55 deg with 3,823 objects.

## 3. Shell density
Densest 50 km shells: 450-500 km: 9,932 objects (336.6 per 1e9 km^3); 350-400 km: 1,174 objects (41.0 per 1e9 km^3); 500-550 km: 871 objects (29.1 per 1e9 km^3).

## 4. Passes by ground station (72 h, 10 deg mask)

| station | object | passes | mean s | contact min |
|---|---|---|---|---|
| Delhi | ISS (ZARYA) | 10 | 320.4 | 53.4 |
| Delhi | NOAA 20 (JPSS-1) | 11 | 518.4 | 95.0 |
| Bengaluru | ISS (ZARYA) | 9 | 285.7 | 42.9 |
| Bengaluru | NOAA 20 (JPSS-1) | 11 | 466.8 | 85.6 |
| Svalbard | ISS (ZARYA) | 0 | None | 0.0 |
| Svalbard | NOAA 20 (JPSS-1) | 37 | 547.2 | 337.5 |
| Quito | ISS (ZARYA) | 8 | 324.1 | 43.2 |
| Quito | NOAA 20 (JPSS-1) | 10 | 479.7 | 80.0 |
| Punta Arenas | ISS (ZARYA) | 14 | 340.6 | 79.5 |
| Punta Arenas | NOAA 20 (JPSS-1) | 17 | 491.5 | 139.2 |

## 5. Doppler
ISS pass over Delhi rising 2026-12-09T01:43:37Z, max elevation 72.67 deg, 399 s. Carrier 435.400 MHz: SatNOGS DB listing 'Mode U - Possibly Voice' (community data, retrieved 2026-12-08T22:55:03Z); on-air state not verified. Shift runs +9.84 to -9.84 kHz.

## 6. Conjunction screen (educational; no collision probability)
Sample: 1,500 of 16,915 active objects (evenly thinned), 24 h from 2026-12-08T18:29:12Z, 5 km threshold: 326 approaches among 1,124,250 possible pairs, 1283 pairs refined, 7.53 s. Closest: STARLINK-30083 / STARLINK-31594 0.587 km.

Comparison with SOCRATES Plus (closest published pairs with TCA inside the window, relative speed > 0.5 km/s). These are the very closest published pairs, so updated elements tend to move them farther apart:

- socrates_pairs_tested: 150
- recovered_within_10km_and_120s: 61
- recovered_median_abs_range_diff_km: 1.948
- recovered_median_abs_tca_diff_s: 0.322
- pairs_with_identical_element_epochs: 0
- gap_under_24h: {'pairs': 43, 'recovered': 30, 'median_abs_range_diff_km': 4.825}
- gap_over_24h: {'pairs': 107, 'recovered': 31, 'median_abs_range_diff_km': 34.616}
- n_objects_screened: 284
- screen_start: 2026-12-08T18:29:12Z

Not like-for-like: SOCRATES computed from older element sets than those cached here (see max_epoch_gap_h, derived from its DSE column), so range differences mix element updates with method and many published approaches move beyond the 10 km threshold. This is a consistency check, not a validation of either against truth.

## 7. Parking orbit comparison

| altitude km | objects crossing +/-25 km | density percentile |
|---|---|---|
| 200 | 87 | 36.8 |
| 300 | 428 | 57.9 |
| 400 | 1,174 | 89.5 |
| 550 | 1,390 | 84.2 |
| 800 | 2,626 | 78.9 |
| 1200 | 1,574 | 60.5 |
