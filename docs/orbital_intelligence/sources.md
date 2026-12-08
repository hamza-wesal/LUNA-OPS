# Sources

Checked 2026-12-09. "Opened" = page text read; "metadata" = bibliographic record verified at
api.crossref.org (full text not read).

1. Vallado, D. A., Crawford, P., Hujsak, R., Kelso, T. S. (2006). *Revisiting Spacetrack
   Report #3.* AIAA/AAS Astrodynamics Specialist Conference, AIAA 2006-6753.
   https://doi.org/10.2514/6.2006-6753 ; https://celestrak.org/publications/AIAA/2006-6753/
   - Type: conference paper (not journal peer review). Checked: metadata, publisher-mirror landing page.
   - Establishes a public, maintained SGP4 formulation with source code and test cases,
     compatible with DoD implementations. Our SGP4 test uses its verification values as
     shipped with python-sgp4.
2. Kelso, T. S. *A New Way to Obtain GP Data* (GP data formats documentation), CelesTrak.
   https://celestrak.org/NORAD/documentation/gp-data-formats.php
   - Type: official documentation. Checked: opened.
   - Defines the GP query interface and OMM-keyword CSV/JSON formats, and states that
     catalog numbers above 99999 cannot be represented in TLE format.
3. CelesTrak. *SOCRATES Plus* and its format documentation.
   https://celestrak.org/SOCRATES/ ; https://celestrak.org/SOCRATES/socrates-format.php
   - Type: official documentation / dataset. Checked: opened.
   - Describes screening of active payloads against the catalog over seven days with a 5 km
     threshold, and defines DSE, maximum probability and dilution threshold.
4. Kelso, T. S., Alfano, S. (2006). *Satellite orbital conjunction reports assessing
   threatening encounters in space (SOCRATES).* Proc. SPIE 6221, 622101.
   https://doi.org/10.1117/12.665612
   - Type: conference proceedings. Checked: metadata only.
   - The published description of the SOCRATES service whose report we ingest; we rely on
     source 3 for its method details.
5. Alfano, S. (2005). *Relating Position Uncertainty to Maximum Conjunction Probability.*
   J. Astronautical Sciences 53(2), 193-205. https://doi.org/10.1007/BF03546350
   - Type: peer-reviewed. Checked: metadata only.
   - The maximum-probability method (cited by SOCRATES in its AIAA 03-548 form): an upper
     bound on collision probability when position uncertainty is not reliably known.
6. Kessler, D. J., Cour-Palais, B. G. (1978). *Collision frequency of artificial satellites:
   The creation of a debris belt.* J. Geophys. Res. 83(A6), 2637-2646.
   https://doi.org/10.1029/JA083iA06p02637
   - Type: peer-reviewed. Checked: metadata and abstract.
   - Models how collisions between satellites produce fragments that raise further collision
     probability, so a debris belt can form; the basis for shell-density concern.
7. Boley, A. C., Byers, M. (2021). *Satellite mega-constellations create risks in Low Earth
   Orbit, the atmosphere and on Earth.* Scientific Reports 11, 10642.
   https://doi.org/10.1038/s41598-021-89909-7
   - Type: peer-reviewed. Checked: metadata and abstract.
   - Argues that mega-constellations create shared-resource risks, including potentially
     dangerous collisions with untracked debris inside densely used shells, plus
     atmospheric and astronomy effects.
8. ESA Space Debris Office (2026). *ESA Space Environment Report 2026.*
   https://www.esa.int/Space_Safety/Space_Debris/ESA_Space_Environment_Report_2026
   - Type: official agency report. Checked: summary web page opened (not the full PDF).
   - Reports data to end-2025: over 4,000 payloads added in 2025, insufficient disposal from
     congested orbits, and a long-term projection showing runaway growth.

Datasets used: CelesTrak GP and SATCAT (https://celestrak.org), usage policy
https://celestrak.org/usage-policy.php ; SatNOGS DB (https://db.satnogs.org), community data.
