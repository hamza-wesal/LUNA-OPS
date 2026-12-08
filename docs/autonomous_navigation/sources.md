# Sources (verified 2026-12-09)

Bibliographic data checked against api.crossref.org; descriptions rest on the abstract or an official
page as noted. Full texts were not read.

1. Mazarico, E., Neumann, G. A., Smith, D. E., Zuber, M. T., Torrence, M. H. (2011). Illumination conditions of the
   lunar polar regions using LOLA topography. *Icarus* 211, 1066-1081. https://doi.org/10.1016/j.icarus.2010.10.030
   Type: journal article. Computes polar illumination from LOLA topography using stored horizon profiles; the PGDA
   site numbering used here (Site01 = connecting ridge) follows it. Our shadow model is a much smaller version of the
   same horizon idea. (Checked: search summaries of the abstract and the PGDA README.)
2. Barker, M. K., Mazarico, E., Neumann, G. A., Smith, D. E., Zuber, M. T., Head, J. W. (2021). Improved LOLA elevation
   maps for south pole landing sites: error estimates and their impact on illumination conditions. *Planetary and Space
   Science* 203, 105119. https://doi.org/10.1016/j.pss.2020.105119 ; data https://pgda.gsfc.nasa.gov/products/78
   Type: journal article + dataset. Source of the 5 m/pix Site01 DEM used here. The product page states that about 90 %
   of 5 m pixels are interpolated and gives median RMS height errors of about 0.3-0.5 m and slope errors of 1.5-2.5 deg.
3. Speyerer, E. J., Lawrence, S. J., Stopar, J. D., Gläser, P., Robinson, M. S., Jolliff, B. L. (2016). Optimized traverse
   planning for future polar prospectors based on lunar topography. *Icarus* 273, 337-345.
   https://doi.org/10.1016/j.icarus.2016.03.011
   Type: journal article. Combines a wheel-regolith model with LRO data in a traverse planner and reports a route near
   Shackleton that stays sunlit for most of the year. It motivates planning in space and time against moving shadows.
4. Tompkins, P., Stentz, A., Wettergreen, D. (2006). Mission-level path planning and re-planning for rover exploration.
   *Robotics and Autonomous Systems* 54(2), 174-183. https://doi.org/10.1016/j.robot.2005.09.027
   Type: journal article. Treats route choice, activity timing and predictive energy management as one planning problem
   (TEMPEST). Our planner is far simpler (no waiting or recharge actions, one label per cell).
5. Lamarre, O., Malhotra, S., Kelly, J. (2024). Safe mission-level path planning for exploration of lunar shadowed
   regions by a solar-powered rover. *2024 IEEE Aerospace Conference*. https://doi.org/10.1109/aero58975.2024.10521136
   Type: conference paper. Chance-constrained spatio-temporal planning for a solar rover under random faults. It shows
   what our deterministic battery check omits.
6. Santra, S., Staudinger, E., Yoshida, K. (2024). Communication-constrained path planning for multi-rover exploration on
   the lunar surface. *IEEE CASE 2024*, 1562-1567. https://doi.org/10.1109/case59546.2024.10711719
   Type: conference paper. Weighted graph search that keeps links between surface agents using a radio propagation model.
   It concerns surface multi-hop links, not the orbital relays studied here.
7. Chen, Jackson, Allard, Beltrame (2025). Path planning algorithm for a South Pole lunar rover mission.
   *Acta Astronautica* 237, 349-360. https://doi.org/10.1016/j.actaastro.2025.07.059
   Type: journal article. Mission planner handling static obstacles together with changing illumination and
   communication (to Earth), ordering waypoints with a genetic algorithm before computing trajectories.
8. Hart, P. E., Nilsson, N. J., Raphael, B. (1968). A formal basis for the heuristic determination of minimum cost paths.
   *IEEE Transactions on Systems Science and Cybernetics* 4(2), 100-107. https://doi.org/10.1109/tssc.1968.300136
   Type: journal article. Defines A* and the admissibility condition behind our octile-distance heuristic.
