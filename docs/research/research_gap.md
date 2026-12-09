# Research gap and experimental opportunity

## What already exists
* Planning with slope, energy and illumination: Speyerer et al., Tompkins et al., Lamarre et al., Chen et al.
* Planning with communication constraints between surface agents: Santra et al.
* Frozen elliptical relay constellations: Ely, Ely and Lieb, Park et al.
* Illumination and elevation data for the south pole: Mazarico et al., Barker et al.

## What we could not find in the reviewed sources
A paired, open and reproducible comparison between a rover planner that weights **orbital relay visibility** in its route
cost and an otherwise identical planner, evaluated over many start and goal pairs on real lunar terrain.
This is a statement about the sources we read, not a proof that no such study exists.

## Defensible research question
*Does jointly optimising rover motion and orbital relay availability improve mission-level connectivity and resource efficiency?*

## Hypotheses tested
* H1: route choice that includes relay availability raises linked time and cuts blackout versus a comm-blind route.
* H2: it does so without a resource penalty (energy, steep-slope exposure).
* H3: if the relay geometry leaves gaps that vary over the site, the effect grows with the gap size.
* Control: with full coverage, nothing should change.

## Outcome (details in the report and `outputs/rover/SUMMARY.md`)
H1 holds only marginally (at most +0.6 points of linked time, with intervals near zero for weight 2),
H2 is not supported (the apparent blackout reduction comes with shorter routes over steeper ground and about 8-77 Wh
more net energy), and H3 is not supported because the relay orbit phase affects the whole 16 km site almost at once.
Choosing the departure time gave a larger connectivity gain than any route change, at about 349-527 Wh extra net energy (hotel load while waiting), and it is not a like-for-like comparison with a planner that cannot wait. The control behaved as expected.
This is a negative result for this site, these assumed parameters and this planner. It is not a general claim.
