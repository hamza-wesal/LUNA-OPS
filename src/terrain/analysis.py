"""Pure terrain-derivative functions. Arrays are (ny, nx), row 0 = ymax (north-up in map)."""
import numpy as np
from scipy import ndimage

CLASS_NAMES = ["flat (<5 deg)", "moderate (5-10 deg)", "steep (10 deg - max)", "hazard (> max slope)"]


def block_reduce(a, f, func=np.mean):
    """Reduce (ny, nx) by integer factor f with func over each f x f block."""
    ny, nx = a.shape[0] // f, a.shape[1] // f
    return func(a[:ny * f, :nx * f].reshape(ny, f, nx, f), axis=(1, 3))


def gradient(z, cell_m):
    """(dz/dx, dz/dy) with +x to the right and +y up (towards row 0)."""
    d_row, d_col = np.gradient(np.asarray(z, dtype=float), cell_m)
    return d_col, -d_row


def slope_deg(z, cell_m):
    gx, gy = gradient(z, cell_m)
    return np.degrees(np.arctan(np.hypot(gx, gy)))


def roughness_m(z, f):
    """RMS residual (m) about the least-squares plane in each f x f block (detrended roughness)."""
    ny, nx = z.shape[0] // f, z.shape[1] // f
    b = np.asarray(z[:ny * f, :nx * f], dtype=float).reshape(ny, f, nx, f).transpose(0, 2, 1, 3)
    u = np.arange(f) - (f - 1) / 2.0
    b = b - b.mean(axis=(2, 3), keepdims=True)
    suu = (u ** 2).sum() * f
    cx = (b * u[None, None, None, :]).sum(axis=(2, 3)) / suu
    cy = (b * u[None, None, :, None]).sum(axis=(2, 3)) / suu
    res = b - cx[..., None, None] * u[None, None, None, :] - cy[..., None, None] * u[None, None, :, None]
    return np.sqrt((res ** 2).mean(axis=(2, 3)))


def local_relief_m(z, window=5):
    return ndimage.maximum_filter(z, window) - ndimage.minimum_filter(z, window)


def hazard_mask(slope, max_slope_deg):
    return ~np.isfinite(slope) | (slope > max_slope_deg)


def classify(slope, max_slope_deg):
    c = np.zeros(slope.shape, dtype=np.int8)
    c[slope >= 5] = 1
    c[slope >= 10] = 2
    c[hazard_mask(slope, max_slope_deg)] = 3
    return c
