# Related work and existing software

| Area | Existing work or tool | What it offers | Where LUNA-OPS differs |
|---|---|---|---|
| Orbit visualisation | CelesTrak, Stellarium-style and commercial trackers | Catalogue plots and pass predictions | Same data path (GP, SGP4); adds frame tests, provenance panel and offline cache. Not more accurate |
| Mission design | NASA GMAT, NAIF SPICE, Orekit, poliastro, Ansys STK | High-fidelity propagation, optimisation, ephemerides | Far lower fidelity; value is one small readable chain from ascent to rover link |
| Conjunction awareness | CelesTrak SOCRATES Plus, operator services | Published screening and maximum probability | Ingests SOCRATES unchanged; adds a bounded educational screen without probability |
| Lunar relay design | Ely, Ely and Lieb, Park et al.; ESA Moonlight and NASA LunaNet planning | Frozen elliptical orbit design, programme architecture | Hypothetical set; used only to drive rover link availability |
| Polar terrain and illumination | Mazarico et al.; Barker et al.; NASA PGDA products | Calibrated illumination and elevation maps | Consumes the data; simplified shadows from a ray-marched horizon |
| Rover planning | Speyerer et al.; Tompkins et al.; Lamarre et al.; Chen et al. | Slope, energy, illumination and Earth-link aware planning | Adds orbital-relay visibility to an open cost function and tests it statistically |

Software named in the table other than GMAT and SPICE was not reviewed in depth, and no claim is made about its internals.

## Positioning

LUNA-OPS does not claim new methods. A*, SGP4, Keplerian propagation and horizon shadowing are all established.
The contribution is an integrated, reproducible, open testbed that couples four subsystems in one scenario and an
honest evaluation of one coupling.
