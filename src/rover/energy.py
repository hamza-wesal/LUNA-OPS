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
        p = cls(**{k: float(v) for k, v in (d or {}).items() if k in names})
        if not (p.mass_kg > 0 and p.speed_mps > 0.01 and p.battery_wh > 0 and 0 < p.drivetrain_eff <= 1
                and 0 < p.max_slope_deg < 45 and p.crr > 0 and p.turn_rate_dps > 0):
            raise ValueError("invalid rover parameters")
        return p


def motion_power_w(p: RoverParams, grade_rad):
    """Electrical drive power: m g (Crr cos th + sin th) v / eff; no regeneration downhill."""
    force = p.mass_kg * G_MOON * (p.crr * np.cos(grade_rad) + np.sin(grade_rad))
    return np.maximum(force, 0.0) * p.speed_mps / p.drivetrain_eff
