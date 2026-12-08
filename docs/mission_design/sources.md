# Sources (checked 2026-12-09)

"Checked" says what was actually opened; where only metadata was checked, no claim relies on the full text.

1. T. A. Ely, "Stable Constellations of Frozen Elliptical Inclined Lunar Orbits", J. Astronautical Sciences 53(3),
   301-316, 2005. https://doi.org/10.1007/BF03546355. Type: peer-reviewed.
   Basis for using inclined elliptical frozen orbits for long-lived relays. Checked: Crossref metadata only.
2. T. A. Ely and E. Lieb, "Constellations of elliptical inclined lunar orbits providing polar and global coverage",
   J. Astronautical Sciences 54(1), 53-67, 2006. https://doi.org/10.1007/BF03256476. Type: peer-reviewed.
   Follow-on coverage design of such constellations. Checked: Crossref metadata only.
3. B. Park, K. C. Howell, D. Brack, "Elliptical Lunar Frozen Orbit Constellations: Torus-Based Design and
   Analysis", arXiv:2608.10417, 2026. https://arxiv.org/abs/2608.10417. Type: preprint (not peer-reviewed here).
   Gives the frozen condition w = 90 deg, e = sqrt(1 - (5/3) cos^2 i) used above and treats south-pole coverage.
   Checked: abstract and the first part of the HTML version.
4. A. Miele and S. Mancuso, "Optimal trajectories for Earth-Moon-Earth flight", Acta Astronautica 49(2), 59-71,
   2001. https://doi.org/10.1016/S0094-5765(01)00007-8. Type: peer-reviewed.
   Reference work on optimising impulsive Earth-Moon transfers; a natural next step beyond our phase targeting.
   Checked: Crossref metadata only.
5. A. J. Schwaniger, "Lunar Flight Study Series: Volume 5. Trajectories in the Earth-Moon Space with Symmetrical
   Free Return Properties", NASA TN D-1833, 1963. https://ntrs.nasa.gov/citations/19630007117.
   Type: agency technical report. Uses a restricted three-body Earth-Moon model and distinguishes passes in front
   of and behind the Moon. Checked: NTRS record and abstract.
6. G. A. Dukeman, "Atmospheric Ascent Guidance for Rocket-Powered Launch Vehicles", AIAA 2002-4559, 2002.
   https://doi.org/10.2514/6.2002-4559 ; https://ntrs.nasa.gov/citations/20030000844. Type: conference paper.
   Closed-loop ascent guidance solving a two-point boundary value problem; our guidance is far simpler.
   Checked: NTRS abstract and Crossref record.
7. NASA / ESA / JAXA, "LunaNet Interoperability Specification", version 5 (2025).
   https://www.nasa.gov/directorates/heo/scan/engineering/lunanet_interoperability. Type: official specification page.
   Defines interoperable lunar communication and PNT services. We model geometry only, not these interfaces.
   Checked: NASA page.
8. ESA, "ESA launches Moonlight to establish lunar communications and navigation infrastructure", press release
   60-2024, 15 October 2024.
   https://www.esa.int/Newsroom/Press_Releases/ESA_launches_Moonlight_to_establish_lunar_communications_and_navigation_infrastructure
   Type: agency page (programme plans, not results). Five satellites prioritising south-pole coverage, initial
   services planned for end 2028. No orbit elements are given there. Checked: page.

## Existing software

NASA's GMAT is a free open-source mission design tool covering low Earth orbit to lunar and deep space
(current release shown on its wiki: R2026a, https://gmat.atlassian.net/wiki/spaces/GW/overview). NAIF SPICE
provides ephemerides and lunar reference frames (https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/req/frames.html).
Ansys STK (commercial), Orekit (Java library) and poliastro (Python) are other common choices; they were not
reviewed for this document. All of these exceed LUNA-OPS in fidelity. LUNA-OPS only aims to be a small, readable,
reproducible chain from ascent to rover communications, and its results should be cross-checked in such tools.
