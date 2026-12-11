"""Rover energy model. EVERY NUMBER HERE IS AN ENGINEERING ESTIMATE, not flight hardware data."""
from dataclasses import dataclass, fields

import numpy as np

from common.constants import G_MOON


@dataclass(frozen=True)
class RoverParams:
    mass_kg: float = 200.0
    length_m: float = 1.6
    width_m: float = 1.2
    speed_mps: float = 0.15          # average ground speed including hazard-checking
    max_slope_deg: float = 15.0
    battery_wh: float = 1500.0
    solar_w: float = 180.0           # vertical panel facing a fully visible Sun
    hotel_w: float = 60.0
    comm_w: float = 25.0             # extra draw while a link is closed
    crr: float = 0.20                # effective rolling/sinkage resistance in loose regolith
    drivetrain_eff: float = 0.50
    turn_wh_per_rad: float = 0.15    # skid-steer turning overhead
    turn_rate_dps: float = 5.0

    @classmethod
    def from_dict(cls, d):
        names = {f.name for f in fields(cls)}
        values = {}
        for k, v in (d or {}).items():
            if k not in names:
                continue
            lo, hi = LIMITS[k]
            try:
                x = float(v)
            except (TypeError, ValueError, OverflowError):
                raise ValueError(f"rover.{k} must be a number") from None
            if isinstance(v, bool) or not lo <= x <= hi:      # NaN fails the comparison
                raise ValueError(f"invalid rover parameter: {k} must be between {lo:g} and {hi:g}")
            values[k] = x
        return cls(**values)


# accepted request ranges; the speed floor keeps a traverse (and its time bins) bounded
LIMITS = {"mass_kg": (1, 5000), "length_m": (0.1, 20), "width_m": (0.1, 20), "speed_mps": (0.05, 2),
          "max_slope_deg": (0.5, 44), "battery_wh": (1, 1e6), "solar_w": (0, 1e5), "hotel_w": (0, 1e5),
          "comm_w": (0, 1e5), "crr": (0.01, 1), "drivetrain_eff": (0.05, 1), "turn_wh_per_rad": (0, 100),
          "turn_rate_dps": (0.5, 360)}


def motion_power_w(p: RoverParams, grade_rad):
    """Electrical drive power: m g (Crr cos th + sin th) v / eff; no regeneration downhill."""
    force = p.mass_kg * G_MOON * (p.crr * np.cos(grade_rad) + np.sin(grade_rad))
    return np.maximum(force, 0.0) * p.speed_mps / p.drivetrain_eff
