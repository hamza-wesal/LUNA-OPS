"""Relay visibility (geometry + terrain horizon) and a simplified rover->relay link budget.

Geometric line of sight = elevation >= max(mask, terrain horizon). "Link" additionally needs a
non-negative margin in the ASSUMED budget below. Neither is a validated RF link (no antenna
pattern, pointing, multipath, relay scheduling or Earth backhaul).
"""
import numpy as np

from terrain.sun import elevation_gridaz

LINK = {  # all values assumed
    "frequency_hz": 2.25e9, "tx_power_w": 5.0, "tx_gain_dbi": 8.0, "rx_g_over_t_dbk": -7.0,
    "losses_db": 3.0, "data_rate_bps": 64000.0, "required_ebn0_db": 2.5, "reserve_db": 3.0}


def link_margin_db(range_km, link=LINK):
    lam = 299792458.0 / link["frequency_hz"]
    fspl = 20 * np.log10(4 * np.pi * np.asarray(range_km) * 1000.0 / lam)
    cn0 = (10 * np.log10(link["tx_power_w"]) + link["tx_gain_dbi"] - fspl + link["rx_g_over_t_dbk"]
           - link["losses_db"] + 228.6)
    return cn0 - 10 * np.log10(link["data_rate_bps"]) - link["required_ebn0_db"] - link["reserve_db"]


class RelayModel:
    def __init__(self, constellation, mask_deg=10.0, use_terrain=True):
        """constellation: object with .ids and .positions_mcmf(t_s) (None = no relays)."""
        self.c = constellation
        self.ids = list(constellation.ids) if constellation is not None else []
        self.mask = float(mask_deg)
        self.use_terrain = use_terrain

    @classmethod
    def from_config(cls, config):
        from lunar_orbit.constellation import Constellation
        return cls(Constellation(config), config.get("mask_deg", 10.0))

    def elevations(self, terrain, idx, t_s):
        """(m, S) relay elevation in degrees for cells idx at times t_s."""
        idx = np.atleast_1d(idx)
        if not self.ids:
            return np.zeros((idx.size, 0))
        sats = self.c.positions_mcmf(np.atleast_1d(np.asarray(t_s, dtype=float)))
        return np.stack([elevation_gridaz(terrain, idx, sats[:, s, :] - terrain.pos_km[idx])[0]
                         for s in range(len(self.ids))], 1)

    def evaluate(self, terrain, idx, t_s, sats=None):
        """For cells idx (m,) at times t_s (scalar or (m,)): (link (m, S) bool, margin_db (m, S))."""
        idx = np.atleast_1d(idx)
        if not self.ids:
            return np.zeros((idx.size, 0), bool), np.zeros((idx.size, 0))
        if sats is None:
            sats = self.c.positions_mcmf(np.atleast_1d(np.asarray(t_s, dtype=float)))  # (n_t, S, 3)
        links, margins = [], []
        for s in range(len(self.ids)):
            d = sats[:, s, :] - terrain.pos_km[idx]
            rng = np.linalg.norm(d, axis=1)
            el, az = elevation_gridaz(terrain, idx, d)
            m = link_margin_db(rng)
            ok = (el >= self.mask) & (m >= 0)
            if self.use_terrain and terrain.horizon is not None:
                # only cells whose elevation could be below the highest horizon need a lookup (exact)
                k = np.nonzero(ok & (el < terrain.horizon_max))[0]
                if k.size:
                    ok[k] = el[k] >= terrain.horizon_at(az[k], idx[k])
            links.append(ok)
            margins.append(m)
        return np.stack(links, 1), np.stack(margins, 1)
