"""8-connected grid A* (optionally Dijkstra, optionally time-dependent costs).

Edge cost [m] = L * (f_i + f_j)/2 + climb_w * max(0, z_j - z_i) / crr + L * dyn(t_j, j)
with f >= 1 and every extra term >= 0, so the octile distance is an admissible, consistent
heuristic and static searches are optimal. With dyn (time-varying) one label per cell is kept:
time is that of the cheapest-known path, so dynamic results are a heuristic approximation.
Diagonal moves require both orthogonal neighbours to be passable (no corner cutting).
"""
import heapq
import math

import numpy as np
from scipy import ndimage

SQ2 = math.sqrt(2.0)


def astar(passable, factor, cell_m, start, goal, z=None, climb_w=0.0, dyn=None, speed=0.15, t0=0.0,
          bin_s=600.0, heuristic=True):
    """start/goal are flat indices. dyn(bin_index) -> per-cell extra factors (flat, unpadded sequence).
    Returns {path:[flat idx], cost, expanded} or None."""
    ny, nx = passable.shape
    w = nx + 2
    ok = np.zeros((ny + 2, w), bool)
    ok[1:-1, 1:-1] = passable
    ok = ok.ravel().tolist()

    def pad(a):
        out = np.zeros((ny + 2, w))
        out[1:-1, 1:-1] = a
        return out.ravel().tolist()

    f = pad(factor)
    zz = pad(z) if z is not None and climb_w else None
    s = (start // nx + 1) * w + start % nx + 1
    g_ = (goal // nx + 1) * w + goal % nx + 1
    if not (ok[s] and ok[g_]):
        return None
    moves = [(-1, cell_m, 0, 0), (1, cell_m, 0, 0), (-w, cell_m, 0, 0), (w, cell_m, 0, 0)]
    moves += [(dy + dx, SQ2 * cell_m, dy, dx) for dy in (-w, w) for dx in (-1, 1)]
    gr, gc = divmod(g_, w)

    def h(n):
        if not heuristic:
            return 0.0
        r, c = divmod(n, w)
        a, b = abs(r - gr), abs(c - gc)
        return cell_m * (a + b + (SQ2 - 2) * min(a, b))

    inf = float("inf")
    size = (ny + 2) * w
    best = [inf] * size
    parent = [-1] * size
    time = [0.0] * size
    closed = bytearray(size)
    best[s] = 0.0
    time[s] = t0
    heap = [(h(s), 0.0, s)]
    bins = {}
    expanded = 0
    while heap:
        _, gcur, n = heapq.heappop(heap)
        if closed[n]:
            continue
        closed[n] = 1
        expanded += 1
        if n == g_:
            path = []
            while n != -1:
                r, c = divmod(n, w)
                path.append((r - 1) * nx + c - 1)
                n = parent[n]
            return {"path": path[::-1], "cost": gcur, "expanded": expanded}
        fn, tn = f[n], time[n]
        for off, length, oy, ox in moves:
            m = n + off
            if not ok[m] or closed[m] or (oy and not (ok[n + oy] and ok[n + ox])):
                continue
            c = gcur + length * 0.5 * (fn + f[m])
            if zz is not None:
                dz = zz[m] - zz[n]
                if dz > 0:
                    c += climb_w * dz
            tm = tn + length / speed
            if dyn is not None:
                b = int(tm // bin_s)
                extra = bins.get(b)
                if extra is None:
                    extra = bins[b] = dyn(b)
                r, col = divmod(m, w)
                c += length * extra[(r - 1) * nx + col - 1]
            if c < best[m]:
                best[m] = c
                parent[m] = n
                time[m] = tm
                heapq.heappush(heap, (c + h(m), c, m))
    return None


def components(passable):
    """Labels of 4-connected passable regions (equals reachability under the no-corner-cut rule)."""
    return ndimage.label(passable)[0]


def snap_to(mask, idx):
    """Nearest True cell of mask (2-D) to flat index idx."""
    ny, nx = mask.shape
    if mask.ravel()[idx]:
        return int(idx)
    rr, cc = np.nonzero(mask)
    if rr.size == 0:
        raise ValueError("no passable terrain for this max_slope_deg")
    k = np.argmin((rr - idx // nx) ** 2 + (cc - idx % nx) ** 2)
    return int(rr[k] * nx + cc[k])
