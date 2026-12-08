"""US Standard Atmosphere 1976 (0-86 km, layer formulae in geopotential altitude)
with an exponential tail above 86 km (tail is an approximation, drag there is tiny)."""
import math

R_AIR = 287.05287  # J/(kg K)
_G = 9.80665
_RE = 6356766.0    # m, USSA76 effective Earth radius

# (base geopotential height m, base T K, lapse K/m, base pressure Pa)
_LAYERS = [(0.0, 288.15, -0.0065, 101325.0), (11000.0, 216.65, 0.0, 22632.06),
           (20000.0, 216.65, 0.001, 5474.889), (32000.0, 228.65, 0.0028, 868.0187),
           (47000.0, 270.65, 0.0, 110.9063), (51000.0, 270.65, -0.0028, 66.93887),
           (71000.0, 214.65, -0.002, 3.956420)]


def density(alt_m: float) -> float:
    """Air density kg/m^3 at geometric altitude."""
    z = max(alt_m, 0.0)
    if z >= 86000.0:
        return 0.0 if z > 200000.0 else 6.958e-6 * math.exp(-(z - 86000.0) / 6000.0)
    h = _RE * z / (_RE + z)
    for hb, tb, lapse, pb in reversed(_LAYERS):
        if h >= hb:
            break
    if lapse == 0.0:
        t, p = tb, pb * math.exp(-_G * (h - hb) / (R_AIR * tb))
    else:
        t = tb + lapse * (h - hb)
        p = pb * (t / tb) ** (-_G / (R_AIR * lapse))
    return p / (R_AIR * t)
