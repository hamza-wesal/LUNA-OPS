"""Merged in-memory catalog built from the cached GP files plus SATCAT."""
import csv
import re
import threading

import numpy as np
from sgp4.api import SatrecArray

from common.constants import MU_EARTH, R_EARTH
from data_sources import celestrak
from data_sources.omm import NUMERIC, make_satrec, norm_id, read_csv
from orbit import frames

R_GEO = 42164.0
TYPE_MAP = {"PAY": "PAYLOAD", "R/B": "ROCKET BODY", "DEB": "DEBRIS", "UNK": "UNKNOWN"}
# derived groups are cut out of "active" so the same data is not downloaded twice
DERIVED = {"starlink": ("active", lambda name: name.startswith("STARLINK"))}
CONSTELLATIONS = (
    ("Starlink", r"^STARLINK"), ("OneWeb", r"^ONEWEB"), ("Kuiper", r"^KUIPER"),
    ("Qianfan", r"^QIANFAN"), ("Hulianwang", r"^HULIANWANG"), ("Iridium", r"^IRIDIUM"),
    ("Globalstar", r"^GLOBALSTAR"), ("Orbcomm", r"^ORBCOMM"), ("GPS", r"^(GPS |NAVSTAR)"),
    ("GLONASS", r"GLONASS"), ("Galileo", r"GALILEO|^GSAT0\d{3}"), ("BeiDou", r"^BEIDOU"), ("Planet", r"^(FLOCK|SKYSAT)"),
    ("Spire", r"^LEMUR"))


def classify_regime(a_km, ecc):
    """LEO: apogee < 2000 km. GEO: a within 200 km of 42164 and e < 0.1.
    HEO: e >= 0.25. MEO: perigee >= 2000 km and apogee below GEO. Else OTHER."""
    apo = a_km * (1 + ecc) - R_EARTH
    per = a_km * (1 - ecc) - R_EARTH
    if apo < 2000:
        return "LEO"
    if abs(a_km - R_GEO) < 200 and ecc < 0.1:
        return "GEO"
    if ecc >= 0.25:
        return "HEO"
    if per >= 2000 and apo < R_GEO - R_EARTH - 200:
        return "MEO"
    return "OTHER"


def constellation_of(name, obj_type, in_glonass=False):
    if obj_type != "PAYLOAD":
        return None
    for label, pattern in CONSTELLATIONS:
        if re.search(pattern, name):
            return label
    if in_glonass and re.match(r"^COSMOS \d{4} \(\d{3}", name):
        return "GLONASS"
    return None


def _type_from_name(name):
    if re.search(r"\bDEB\b", name):
        return "DEBRIS"
    if "R/B" in name:
        return "ROCKET BODY"
    return None


class Catalog:
    def __init__(self):
        records, groups = {}, {}
        self.group_ids = {}
        source = {}
        for group in celestrak.GP_GROUPS:
            path = celestrak.data_path(group)
            if not path.exists():
                continue
            ids = []
            for row in read_csv(path):
                cid = norm_id(row["NORAD_CAT_ID"])
                ids.append(cid)
                groups.setdefault(cid, []).append(group)
                if cid not in records or row["EPOCH"] > records[cid]["EPOCH"]:
                    records[cid] = row
                    source[cid] = group
            self.group_ids[group] = ids
        for name, (parent, test) in DERIVED.items():
            ids = [i for i in self.group_ids.get(parent, []) if test(records[i]["OBJECT_NAME"])]
            if ids:
                self.group_ids[name] = ids
                for i in ids:
                    groups[i].append(name)

        satcat = {}
        path = celestrak.data_path("satcat")
        if path.exists():
            with open(path, newline="", encoding="utf-8-sig") as fh:
                for row in csv.DictReader(fh):
                    cid = row["NORAD_CAT_ID"].strip()
                    if cid in records:
                        satcat[cid] = (row["OBJECT_TYPE"], row["OPS_STATUS_CODE"], row["OWNER"])

        ids, sats, rows = [], [], []
        self.rejected = 0
        for cid in sorted(records, key=int):
            try:
                sats.append(make_satrec(records[cid]))
            except (ValueError, KeyError):
                self.rejected += 1
                continue
            ids.append(cid)
            rows.append(records[cid])
        self.ids, self.sats, self.rows = ids, sats, rows
        self.index = {cid: i for i, cid in enumerate(ids)}
        self.groups = [groups[c] for c in ids]
        self.source_group = [source[c] for c in ids]       # file the used element set came from
        self.name = [r["OBJECT_NAME"] for r in rows]
        self.intl = [r.get("OBJECT_ID") or "" for r in rows]
        self.type, self.ops_status, self.owner, self.constellation = [], [], [], []
        for cid, name, grp in zip(ids, self.name, self.groups):
            t, ops, own = satcat.get(cid, ("", "", ""))
            kind = TYPE_MAP.get(t)
            if kind in (None, "UNKNOWN"):
                kind = _type_from_name(name) or ("PAYLOAD" if "active" in grp else "UNKNOWN")
            self.type.append(kind)
            self.ops_status.append(ops or None)
            self.owner.append(own or None)
            self.constellation.append(constellation_of(name, kind, "gnss" in grp))
        self.satcat_joined = len([c for c in ids if c in satcat])

        col = {k: np.array([float(r[k]) for r in rows], dtype=float) for k in NUMERIC[:4]}
        n_rad = col["MEAN_MOTION"] * 2 * np.pi / 86400.0
        self.a_km = (MU_EARTH / n_rad ** 2) ** (1.0 / 3.0) if ids else np.array([])
        self.ecc = col["ECCENTRICITY"]
        self.inc = col["INCLINATION"]
        self.raan = col["RA_OF_ASC_NODE"]
        self.period_min = 1440.0 / col["MEAN_MOTION"] if ids else np.array([])
        self.apogee = self.a_km * (1 + self.ecc) - R_EARTH
        self.perigee = self.a_km * (1 - self.ecc) - R_EARTH
        self.regime = [classify_regime(a, e) for a, e in zip(self.a_km, self.ecc)]
        self.epoch = [r["EPOCH"][:19] + "Z" for r in rows]
        self.epoch_unix = np.array([frames.parse_utc(r["EPOCH"]).timestamp() for r in rows])
        self._array = SatrecArray(sats) if sats else None

    def lookup(self, cat_id) -> int:
        try:
            return self.index[norm_id(cat_id)]
        except ValueError:
            raise KeyError(cat_id) from None

    def propagate_all(self, dt):
        """(ok_mask, r_teme (n,3), v_teme (n,3), jd, fr) at one instant."""
        jd, fr = frames.jd_pair(dt)
        if self._array is None:
            return np.zeros(0, bool), np.zeros((0, 3)), np.zeros((0, 3)), jd, fr
        err, r, v = self._array.sgp4(jd, fr)
        r, v = r[:, 0, :], v[:, 0, :]
        with np.errstate(invalid="ignore"):
            radius = np.linalg.norm(r, axis=1)
            ok = (err[:, 0] == 0) & np.isfinite(radius) & (radius > R_EARTH + 80) & (radius < 1e6)
        return ok, r, v, jd, fr


_lock = threading.Lock()
_cache = (None, None)


def _signature():
    sig = [str(celestrak.raw_dir())]
    for name in celestrak.GP_GROUPS + ("satcat",):
        p = celestrak.data_path(name)
        sig.append(p.stat().st_mtime_ns if p.exists() else 0)
    return tuple(sig)


def get() -> Catalog:
    """Catalog singleton, rebuilt only when a cache file changes."""
    global _cache
    with _lock:
        sig = _signature()
        if _cache[0] != sig:
            _cache = (sig, Catalog())
        return _cache[1]
