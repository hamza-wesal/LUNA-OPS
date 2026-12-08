"""OMM (CSV/JSON keyword) parsing. Catalog numbers stay strings end to end."""
import csv

from sgp4 import omm
from sgp4.api import Satrec, WGS72

# python-sgp4 stores satnum in Alpha-5 form, whose ceiling is 339999.
SGP4_MAX_SATNUM = 339999

NUMERIC = ("MEAN_MOTION", "ECCENTRICITY", "INCLINATION", "RA_OF_ASC_NODE",
           "ARG_OF_PERICENTER", "MEAN_ANOMALY", "BSTAR", "MEAN_MOTION_DOT",
           "MEAN_MOTION_DDOT")


def read_csv(path) -> list:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return [row for row in csv.DictReader(fh) if row.get("NORAD_CAT_ID")]


def norm_id(value) -> str:
    return str(int(str(value).strip()))


def make_satrec(fields: dict) -> Satrec:
    """Build a Satrec from one OMM row.

    For IDs above the Alpha-5 ceiling a placeholder satnum of 0 is handed to
    SGP4 (the number plays no part in the propagation); callers keep the true ID.
    """
    f = dict(fields)
    f["NORAD_CAT_ID"] = norm_id(f["NORAD_CAT_ID"])
    if int(f["NORAD_CAT_ID"]) > SGP4_MAX_SATNUM:
        f["NORAD_CAT_ID"] = "0"
    f["EPOCH"] = f["EPOCH"].rstrip("Z")
    if "." not in f["EPOCH"]:
        f["EPOCH"] += ".000000"
    f.setdefault("CLASSIFICATION_TYPE", "U")
    f.setdefault("EPHEMERIS_TYPE", "0")
    f.setdefault("ELEMENT_SET_NO", "999")
    f.setdefault("REV_AT_EPOCH", "0")
    f["OBJECT_ID"] = f.get("OBJECT_ID") or ""
    sat = Satrec()
    omm.initialize(sat, f, WGS72)
    return sat
