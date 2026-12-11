# Data sources

Everything below was downloaded on **2026-12-08 (UTC)** by this project. Raw files live under `data/raw/`
(excluded from git; `python scripts/fetch_data.py` restores them and checks SHA-256 against
`configs/data_manifest.json`).

## Earth orbital catalogue (real)

| Item | Source | Retrieved (UTC) | Notes |
|---|---|---|---|
| Active satellites | CelesTrak GP, `GROUP=active`, CSV (OMM keywords) | 22:50:15 | 16,915 objects; Starlink (11,165) is derived from this group by name |
| Stations, GNSS, weather, OneWeb | CelesTrak GP groups | 22:50:19-22:50:29 | 18 / 155 / 75 / 651 |
| Debris clouds | Fengyun-1C, Iridium-33, Cosmos-2251 | 22:50:32-22:50:39 | 1,990 / 108 / 582; only three fragmentation events, so debris figures are lower bounds |
| Rocket bodies | CelesTrak GP, `NAME=R/B` | 22:50:42 | 2,204 |
| Object type and status | CelesTrak SATCAT | 22:50 | Joined on catalogue number |
| Conjunction report | CelesTrak SOCRATES Plus, `sort-minRange.csv` | 22:51:04 | 199,398 rows, published 2026-12-08 18:29 GMT |
| Transmitter metadata | SatNOGS DB API (ISS only, optional) | 22:55 | Never used to invent frequencies |

After merging and de-duplicating: **21,795 objects** (16,929 payloads, 2,170 rocket bodies, 2,696 debris);
element epochs from 2026-11-09 to 2026-12-12 (median age 11.4 h at retrieval).
Catalogue numbers are kept as strings; the largest is 101581.
CelesTrak's policy of at most one download per group every two hours is enforced by the code.
The running dashboard refreshes a stale copy (including the SOCRATES report) into `data/live/orbit/`, and the
close-approach table lists only encounters that are still in the future; after any CelesTrak HTTP error automatic
refreshing pauses until a manual refresh succeeds. The counts above describe the committed snapshot.
Space-Track is optional and not used (it needs an account).

## Space weather (real, present time)

NOAA Space Weather Prediction Center public JSON (https://services.swpc.noaa.gov/), no key: planetary K index, NOAA
R/S/G scales, solar wind speed and magnetic field, GOES >=10 MeV proton flux, latest X-ray flare class and recent alert
headlines. Cached in `data/live/spaceweather.json`, requested at most every 5 minutes. US government data; credit NOAA
SWPC and do not imply endorsement. The quiet / caution / hold flag (10 and 100 pfu, NOAA's S1 and S2) is this
project's own simplification and does not feed the simulation.

## Lunar terrain (real)

| Item | Source | Size |
|---|---|---|
| Site01 5 m/pixel DEM, `Site01_final_adj_5mpp_surf.tif` | NASA PGDA LOLA 5 m products, https://pgda.gsfc.nasa.gov/data/LOLA_5mpp/Site01/ | 41.0 MB |
| South polar 240 m/pixel DEM, `LDEM_75S_240M_FLOAT.IMG` | LOLA GDR via MIT Imbrium mirror of the PDS archive | 58.1 MB |

Barker et al. (2021) report that about 90 % of the 5 m pixels are interpolated and give slope errors of
1.5-2.5 degrees, so the DEM is real but is not a measurement at every pixel.
The coarse DEM is used only for horizon (shadow and relay obstruction) calculations beyond the fine tile.

## Ephemerides (real)

JPL/NAIF `de421.bsp`, `moon_pa_de421_1900-2050.bpc` and `moon_080317.tf` for the Sun direction in the Moon-fixed frame.

## Imagery (real, display only)

Earth: NASA Blue Marble Next Generation, August 2004, topography and bathymetry (credit NASA Earth Observatory),
downloaded 2026-12-11 from
https://assets.science.nasa.gov/content/dam/science/esd/eo/images/bmng/bmng-topography-bathymetry/august/world.topo.bathy.200408.3x5400x2700.jpg
and resized to 4096x2048. Moon: NASA SVS LRO colour mosaic (CGI Moon Kit, https://svs.gsfc.nasa.gov/4720).

## Simulated inputs (not data)

Rocket stage values, relay orbit elements, rover mass and power, radio parameters and the mission epochs are
assumptions listed in `configs/mission.json` and the module documentation.
