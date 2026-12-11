"""Real LOLA DEM readers, planning-grid construction and the cached Terrain object."""
import hashlib
import json
from dataclasses import dataclass, field
from functools import cached_property

import numpy as np
from scipy import ndimage

from common.constants import R_MOON
from common.lunar_frame import enu_basis, stereo_south_to_latlon
from common.paths import DATA_PROCESSED, DATA_RAW

from .analysis import block_reduce, local_relief_m, roughness_m, slope_deg

RAW = DATA_RAW / "rover"
PROC = DATA_PROCESSED / "rover"
SITE_TIF = RAW / "pgda_site01" / "Site01_final_adj_5mpp_surf.tif"
WIDE_IMG = RAW / "lola_gdr" / "LDEM_75S_240M_FLOAT.IMG"
WIDE_LBL = WIDE_IMG.with_suffix(".LBL")
SITE_URL = "https://pgda.gsfc.nasa.gov/data/LOLA_5mpp/Site01/Site01_final_adj_5mpp_surf.tif"
WIDE_URL = "https://imbrium.mit.edu/DATA/LOLA_GDR/POLAR/FLOAT_IMG/LDEM_75S_240M_FLOAT.IMG"
CACHE = PROC / "terrain_site01_50m.npz"
CELL_M = 50.0


def read_geotiff(path):
    """Return (z_m, x_left, y_top, pixel_m). Verifies the south-polar stereographic tags."""
    import tifffile
    with tifffile.TiffFile(path) as tf:
        page = tf.pages[0]
        tags = page.tags
        sx, sy, _ = tags["ModelPixelScaleTag"].value
        i, j, _, x, y, _ = tags["ModelTiepointTag"].value[:6]
        keys = tags["GeoKeyDirectoryTag"].value
        doubles = tags["GeoDoubleParamsTag"].value if "GeoDoubleParamsTag" in tags else ()
        kv = {}
        for n in range(keys[3]):
            key, loc, _, val = keys[4 + 4 * n: 8 + 4 * n]
            kv[key] = doubles[val] if loc == 34736 else val
        if kv.get(3075, 15) != 15 or abs(kv.get(3081, -90.0) + 90.0) > 1e-6:
            raise ValueError("expected a south polar stereographic GeoTIFF")
        if 2057 in kv and abs(kv[2057] - R_MOON * 1000) > 1.0:
            raise ValueError(f"unexpected reference radius {kv[2057]}")
        if abs(sx - sy) > 1e-9:
            raise ValueError("non-square pixels")
        z = page.asarray().astype(np.float32)
    x_left, y_top = x - i * sx, y + j * sy
    if kv.get(1025, 1) == 2:   # PixelIsPoint: the tiepoint is a pixel centre
        x_left, y_top = x_left - sx / 2, y_top + sy / 2
    return z, float(x_left), float(y_top), float(sx)


def parse_pds_label(text):
    """Flat {KEY: value-string} for the scalar PDS3 keywords we need (units stripped)."""
    out = {}
    for line in text.splitlines():
        if "=" in line and not line.lstrip().startswith("/*"):
            k, v = line.split("=", 1)
            out.setdefault(k.strip(), v.split("<")[0].strip().strip('"'))
    return out


def read_pds_polar(img, lbl):
    """Memory-map a LOLA polar FLOAT_IMG. Returns (dn, meta) with metres = dn * meta['to_m']."""
    d = parse_pds_label(open(lbl, encoding="latin-1").read())
    if d["SAMPLE_TYPE"] != "PC_REAL" or d["SAMPLE_BITS"] != "32":
        raise ValueError("expected 32-bit PC_REAL")
    if float(d["CENTER_LATITUDE"]) != -90 or abs(float(d["OFFSET"]) - R_MOON) > 1e-6:
        raise ValueError("unexpected projection centre or reference radius")
    ny, nx = int(d["LINES"]), int(d["LINE_SAMPLES"])
    unit_m = 1000.0 if d["UNIT"].upper().startswith("KILOMETER") else 1.0
    meta = {"pixel_m": float(d["MAP_SCALE"]), "to_m": float(d["SCALING_FACTOR"]) * unit_m,
            "col0": float(d["SAMPLE_PROJECTION_OFFSET"]), "row0": float(d["LINE_PROJECTION_OFFSET"])}
    return np.memmap(img, dtype="<f4", mode="r", shape=(ny, nx)), meta


@dataclass
class Terrain:
    """Planning grid. (x_left, y_top) is the outer corner in south polar stereographic metres."""
    z: np.ndarray
    slope: np.ndarray
    rough: np.ndarray
    x_left: float
    y_top: float
    cell_m: float
    is_synthetic: bool = False
    horizon: np.ndarray | None = None      # (n_az, ny*nx) deg; grid azimuth clockwise from +y
    meta: dict = field(default_factory=dict)

    def __post_init__(self):
        self.ny, self.nx = self.z.shape
        self.n = self.ny * self.nx
        col, row = np.meshgrid(np.arange(self.nx), np.arange(self.ny))
        self.x = (self.x_left + (col + 0.5) * self.cell_m).ravel()
        self.y = (self.y_top - (row + 0.5) * self.cell_m).ravel()
        lat, lon = stereo_south_to_latlon(self.x, self.y)
        self.lat, self.lon = lat, lon
        la, lo = np.radians(lat), np.radians(lon)
        up = np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], axis=1)
        north = np.stack([-np.sin(la) * np.cos(lo), -np.sin(la) * np.sin(lo), np.cos(la)], axis=1)
        east = np.stack([-np.sin(lo), np.cos(lo), np.zeros_like(lo)], axis=1)
        self.up = up
        self.gy = np.cos(lo)[:, None] * north - np.sin(lo)[:, None] * east   # grid +y in MCMF
        self.gx = np.sin(lo)[:, None] * north + np.cos(lo)[:, None] * east   # grid +x in MCMF
        self.pos_km = up * (R_MOON + (self.z.ravel() + 1.5) / 1000.0)[:, None]  # 1.5 m mast

    @cached_property
    def horizon_max(self):
        """Highest horizon anywhere (computed once: the table has millions of entries)."""
        return float(self.horizon.max()) if self.horizon is not None else 0.0

    @property
    def relief(self):
        return local_relief_m(self.z, 5)

    def horizon_at(self, grid_az_deg, idx):
        """Terrain horizon (deg) for cells idx at grid azimuths (broadcast against idx)."""
        if self.horizon is None:
            return np.zeros(np.broadcast(grid_az_deg, idx).shape)
        n_az = self.horizon.shape[0]
        f = np.mod(grid_az_deg, 360.0) * n_az / 360.0
        k = np.floor(f).astype(int)
        w = f - k
        k %= n_az
        return (1 - w) * self.horizon[k, idx] + w * self.horizon[(k + 1) % n_az, idx]


def _bilinear(a, row, col):
    return ndimage.map_coordinates(a, [row, col], order=1, mode="nearest", prefilter=False)


class HeightSampler:
    """Fine site DEM inside its footprint, wide-area GDR outside. Heights in metres."""

    def __init__(self, fine, fine_left, fine_top, fine_m, wide, wide_meta):
        self.f, self.fl, self.ft, self.fm = fine, fine_left, fine_top, fine_m
        self.w = np.asarray(wide, dtype=np.float32)
        self.wm = wide_meta

    def __call__(self, x, y):
        col = (x - self.fl) / self.fm - 0.5
        row = (self.ft - y) / self.fm - 0.5
        inside = (col >= 0) & (row >= 0) & (col <= self.f.shape[1] - 1) & (row <= self.f.shape[0] - 1)
        m = self.wm
        out = _bilinear(self.w, m["row0"] - y / m["pixel_m"], x / m["pixel_m"] + m["col0"]) * m["to_m"]
        if inside.any():
            out[inside] = _bilinear(self.f, row[inside], col[inside])
        return out


def build_cache(verbose=False):
    """Build the 50 m planning grid and its 72-azimuth terrain horizon from the raw LOLA files."""
    from .horizon import compute_horizon
    PROC.mkdir(parents=True, exist_ok=True)
    z5, left, top, px = read_geotiff(SITE_TIF)
    if abs(px - 5.0) > 1e-9 or not np.isfinite(z5).all():
        raise ValueError("unexpected site DEM")
    z25 = block_reduce(z5, 5).astype(np.float32)
    z50 = block_reduce(z5, 10).astype(np.float32)
    # slope: central difference on the 25 m grid = 50 m baseline; each 50 m cell takes the worst of its four (conservative)
    slope = block_reduce(slope_deg(z25, 25.0), 2, np.max).astype(np.float32)
    rough = roughness_m(z5, 10).astype(np.float32)
    wide, wm = read_pds_polar(WIDE_IMG, WIDE_LBL)
    t = Terrain(z50, slope, rough, left, top, CELL_M)
    sampler = HeightSampler(z25, left, top, 25.0, wide, wm)
    # validation: site DEM against the independent GDR product
    xs, ys = t.x[::97], t.y[::97]
    gdr = _bilinear(np.asarray(wide), wm["row0"] - ys / wm["pixel_m"], xs / wm["pixel_m"] + wm["col0"]) * wm["to_m"]
    diff = t.z.ravel()[::97] - gdr
    horizon = compute_horizon(t.x, t.y, sampler(t.x, t.y) + 1.5, sampler, verbose=verbose)
    validation = {"site_minus_gdr_median_m": float(np.median(diff)), "site_minus_gdr_std_m": float(diff.std()),
                  "corners_latlon": [[round(float(v), 4) for v in stereo_south_to_latlon(x, y)]
                                     for x, y in ((left, top), (left + 16000, top),
                                                  (left, top - 16000), (left + 16000, top - 16000))]}
    np.savez(CACHE, z=z50, slope=slope, rough=rough, x_left=left, y_top=top,
             horizon=np.round(horizon * 100).astype(np.int16))
    (PROC / "validation.json").write_text(json.dumps(validation, indent=1))
    write_provenance()
    return validation


def write_provenance():
    import datetime as dt
    naif = "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/"
    items = [(SITE_TIF, SITE_URL), (WIDE_IMG, WIDE_URL), (WIDE_LBL, WIDE_URL[:-3] + "LBL"),
             (RAW / "ephem/de421.bsp", naif + "spk/planets/a_old_versions/de421.bsp"),
             (RAW / "ephem/moon_pa_de421_1900-2050.bpc", naif + "pck/moon_pa_de421_1900-2050.bpc"),
             (RAW / "ephem/moon_080317.tf", naif + "fk/satellites/moon_080317.tf")]
    out = []
    for p, url in items:
        h = hashlib.sha256()
        with open(p, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        mtime = dt.datetime.fromtimestamp(p.stat().st_mtime, dt.timezone.utc)
        out.append({"file": str(p.relative_to(RAW.parents[2])), "url": url, "bytes": p.stat().st_size,
                    "sha256": h.hexdigest(), "retrieved_utc": mtime.strftime("%Y-%m-%dT%H:%M:%SZ")})
    (PROC / "PROVENANCE.json").write_text(json.dumps(out, indent=1))


def synthetic_terrain(n=64, cell_m=50.0, seed=1):
    """SYNTHETIC fixture (random smooth hills). Used for tests / when real data are absent."""
    rng = np.random.default_rng(seed)
    z = ndimage.gaussian_filter(rng.standard_normal((n, n)), n / 12)
    z = (z / np.abs(z).max() * 6 * cell_m * n / 64).astype(np.float32)
    return Terrain(z, slope_deg(z, cell_m).astype(np.float32), np.zeros_like(z), -12000.0, -9000.0,
                   cell_m, is_synthetic=True)


_cached = None


def load_terrain():
    """Real Site01 terrain (built once, then cached); synthetic fixture only if raw files are absent."""
    global _cached
    if _cached is None:
        if not CACHE.exists() and SITE_TIF.exists() and WIDE_IMG.exists():
            build_cache()
        if CACHE.exists():
            d = np.load(CACHE)
            _cached = Terrain(d["z"], d["slope"], d["rough"], float(d["x_left"]), float(d["y_top"]), CELL_M,
                              horizon=d["horizon"].astype(np.float32) / 100.0)
        else:
            _cached = synthetic_terrain(160)
    return _cached
