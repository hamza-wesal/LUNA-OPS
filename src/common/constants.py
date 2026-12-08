"""Shared physical constants. Units: km, s, kg unless the name says otherwise."""
MU_EARTH = 398600.4418        # km^3/s^2 (WGS-84)
R_EARTH = 6378.137            # km, WGS-84 equatorial
F_EARTH = 1.0 / 298.257223563  # WGS-84 flattening
J2_EARTH = 1.08262668e-3
OMEGA_EARTH = 7.2921150e-5    # rad/s
MU_MOON = 4902.800066         # km^3/s^2
R_MOON = 1737.4               # km, LOLA reference sphere
MOON_SIDEREAL_PERIOD_S = 27.321661 * 86400.0
OMEGA_MOON = 6.283185307179586 / MOON_SIDEREAL_PERIOD_S  # rad/s
MU_SUN = 1.32712440018e11     # km^3/s^2
EARTH_MOON_DIST = 384400.0    # km, mean
G0 = 9.80665                  # m/s^2
G_MOON = 1.625                # m/s^2
C_KM_S = 299792.458           # km/s
