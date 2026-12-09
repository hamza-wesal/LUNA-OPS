"""Planar (2D) multistage ascent over a spherical Earth, fixed-step RK4, SI units.

State: x, y, vx, vy (Earth-centred inertial plane), mass, and four integrals used
for delta-v bookkeeping. With u = thrust direction and vhat = inertial velocity
direction, d|v|/dt = (T/m) u.vhat + a_drag.vhat - g sin(gamma), hence exactly
    |v_f| - |v_0| = ideal_used - steering_loss - drag_loss - gravity_loss.

Guidance
 1. vertical rise, then a linear pitch-over ("kick") to `kick_deg` from vertical;
 2. gravity turn: thrust along the air-relative velocity (zero angle of attack);
 3. upper stages (above 40 km): explicit closed-loop pitch that targets altitude
    h_t with zero radial rate at the estimated time-to-go (linear radial-accel law);
    engine cutoff when orbital energy equals that of the circular target orbit.
"""
import math

from common.constants import G0, MU_EARTH, OMEGA_EARTH, R_EARTH

from .atmosphere import density

MU = MU_EARTH * 1e9      # m^3/s^2
RE = R_EARTH * 1e3       # m
CLOSED_LOOP_ALT = 40e3


def ascent(v: dict, target_alt_m: float, kick_deg: float, dt: float = 0.5,
           record: bool = False) -> dict:
    stages = v["stages"]
    n_st = len(stages)
    payload, fairing = v["payload_kg"], v["fairing_kg"]
    area = math.pi * v["diameter_m"] ** 2 / 4.0
    cd = v["cd"]
    jet_alt = v["fairing_jettison_alt_km"] * 1e3
    g_lim = v["max_accel_g"] * G0
    sep_coast = v["stage_sep_coast_s"]
    t_vert, t_kick = v["vertical_rise_s"], v["pitch_over_s"]
    kick = math.radians(kick_deg)
    we = OMEGA_EARTH * math.cos(math.radians(v["launch_lat_deg"])) if v["earth_rotation"] else 0.0
    r_t = RE + target_alt_m
    v_t = math.sqrt(MU / r_t)
    e_t = -MU / (2.0 * r_t)

    mass = payload + fairing + sum(s["dry_kg"] + s["prop_kg"] for s in stages)
    # s = [x, y, vx, vy, m, ideal, gravity, drag, steering]
    s = [0.0, RE, we * RE, 0.0, mass, 0.0, 0.0, 0.0, 0.0]
    v0 = we * RE
    stage, prop = 0, stages[0]["prop_kg"]
    t, coast_until = 0.0, 0.0
    fairing_on = fairing > 0
    series, events = [], []
    max_q, max_q_ev, max_acc = 0.0, None, 0.0
    status, thrusting = "timeout", True

    def event(name):
        r = math.hypot(s[0], s[1])
        events.append({"t_s": round(t, 2), "name": name, "alt_km": round((r - RE) / 1e3, 3),
                       "vel_ms": round(math.hypot(s[2], s[3]), 2)})

    def steer(st, tt, acc_t):
        """Unit thrust vector for state st at time tt."""
        x, y, vx, vy = st[0], st[1], st[2], st[3]
        r = math.hypot(x, y)
        ux, uy = x / r, y / r          # radial
        ex, ey = uy, -ux               # local horizontal, downrange (+x at launch)
        alt = r - RE
        closed = (stage >= 1 and alt > CLOSED_LOOP_ALT) or (n_st == 1 and alt > 50e3)
        if closed:
            vr, vh = vx * ux + vy * uy, vx * ex + vy * ey
            sin_p = (a_r_cmd(r, vr, vh) + MU / r ** 2 - vh * vh / r) / max(acc_t, 1e-6)
            sin_p = min(max(sin_p, -0.6), 0.92)
            cos_p = math.sqrt(1.0 - sin_p * sin_p)
            return sin_p * ux + cos_p * ex, sin_p * uy + cos_p * ey
        if tt < t_vert:
            return ux, uy
        if tt < t_vert + t_kick:
            a = kick * (tt - t_vert) / t_kick
        else:
            rx, ry = vx - we * y, vy + we * x          # air-relative velocity
            sp = math.hypot(rx, ry)
            if sp > 1.0:
                return rx / sp, ry / sp
            a = kick
        return math.cos(a) * ux + math.sin(a) * ex, math.cos(a) * uy + math.sin(a) * ey

    def a_r_cmd(r, vr, vh):
        T = max(t_go, 25.0)
        return 6.0 * (r_t - r) / T ** 2 - 4.0 * vr / T

    def time_to_go():
        """Time to gain the missing horizontal speed, chaining the remaining stages."""
        r = math.hypot(s[0], s[1])
        v_go = max(v_t - (s[2] * s[1] - s[3] * s[0]) / r, 0.0)
        total, m, p, k = 0.0, s[4], prop, stage
        while True:
            ve = stages[k]["isp_s"] * G0
            mdot = stages[k]["thrust_kN"] * 1e3 / ve
            dv_k = ve * math.log(m / max(m - p, 1.0))
            if v_go <= dv_k or k == n_st - 1:
                return total + (m / mdot) * (1.0 - math.exp(-min(v_go, dv_k) / ve))
            v_go -= dv_k
            total += p / mdot
            m -= p + stages[k]["dry_kg"]
            k += 1
            p = stages[k]["prop_kg"]

    def deriv(st, tt, thrust, mdot):
        x, y, vx, vy, m = st[0], st[1], st[2], st[3], st[4]
        r = math.hypot(x, y)
        g = MU / (r * r)
        acc_t = thrust / m
        ux, uy = steer(st, tt, acc_t) if thrust > 0 else (x / r, y / r)
        rx, ry = vx - we * y, vy + we * x
        sp = math.hypot(rx, ry)
        k = 0.5 * density(r - RE) * sp * cd * area / m
        dx, dy = -k * rx, -k * ry
        sv = math.hypot(vx, vy)
        hx, hy = (vx / sv, vy / sv) if sv > 1e-6 else (x / r, y / r)
        return [vx, vy,
                -g * x / r + acc_t * ux + dx,
                -g * y / r + acc_t * uy + dy,
                -mdot,
                acc_t,
                g * (hx * x + hy * y) / r,
                -(dx * hx + dy * hy),
                acc_t * (1.0 - (ux * hx + uy * hy))]

    def energy(st):
        return 0.5 * (st[2] ** 2 + st[3] ** 2) - MU / math.hypot(st[0], st[1])

    event("Liftoff")
    thrust0 = stages[0]["thrust_kN"] * 1e3
    if thrust0 <= mass * (MU / RE ** 2):
        status = "no_liftoff"
        event("No liftoff: thrust below weight")
    kicked = False
    t_go = 300.0
    while status == "timeout" and t < 3000.0:
        r = math.hypot(s[0], s[1])
        st_def = stages[stage]
        thrust = mdot = 0.0
        h = dt
        if thrusting and t >= coast_until - 1e-9:
            thrust = min(st_def["thrust_kN"] * 1e3, s[4] * g_lim)
            mdot = thrust / (st_def["isp_s"] * G0)
            h = min(dt, prop / mdot)
        elif t < coast_until:
            h = min(dt, coast_until - t)
        if not kicked and t >= t_vert:
            kicked = True
            event("Pitch-over")
        t_go = time_to_go()

        k1 = deriv(s, t, thrust, mdot)
        k2 = deriv([a + 0.5 * h * b for a, b in zip(s, k1)], t + 0.5 * h, thrust, mdot)
        k3 = deriv([a + 0.5 * h * b for a, b in zip(s, k2)], t + 0.5 * h, thrust, mdot)
        k4 = deriv([a + h * b for a, b in zip(s, k3)], t + h, thrust, mdot)
        new = [a + h / 6.0 * (b + 2 * c + 2 * d + e) for a, b, c, d, e in zip(s, k1, k2, k3, k4)]

        # trim the step so cutoff lands on the target energy
        cutoff = False
        if thrust > 0 and new[4] > 0:
            e0, e1 = energy(s), energy(new)
            if e1 >= e_t > e0:
                f = (e_t - e0) / (e1 - e0)
                new = [a + f * (b - a) for a, b in zip(s, new)]
                h *= f
                cutoff = True

        rx, ry = s[2] - we * s[1], s[3] + we * s[0]
        q = 0.5 * density(r - RE) * (rx * rx + ry * ry)
        acc = math.hypot(k1[2] + MU * s[0] / r ** 3, k1[3] + MU * s[1] / r ** 3)  # sensed
        max_acc = max(max_acc, acc)
        if q > max_q:
            max_q = q
            max_q_ev = {"t_s": round(t, 2), "name": "Max-Q", "alt_km": round((r - RE) / 1e3, 3),
                        "vel_ms": round(math.hypot(s[2], s[3]), 2)}
        if record:
            series.append((t, s[0], s[1], s[2], s[3], s[4], acc, q, stage + 1, we * t))

        s = new
        t += h
        if thrust > 0:
            prop -= mdot * h
        r = math.hypot(s[0], s[1])
        if fairing_on and r - RE >= jet_alt:
            fairing_on = False
            s[4] -= fairing
            event("Fairing jettison")

        if cutoff:
            status = "cutoff"
            event("Engine cutoff (target orbital energy)")
        elif thrust > 0 and prop <= 1e-6:
            event(f"{st_def['name']} burnout")
            if stage + 1 < n_st:
                s[4] -= st_def["dry_kg"]
                event(f"{st_def['name']} separation")
                stage += 1
                prop = stages[stage]["prop_kg"]
                coast_until = t + sep_coast
                event(f"{stages[stage]['name']} ignition (after {sep_coast:g} s coast)")
            else:
                status = "depleted"
                thrusting = False
        if r < RE - 1.0:
            status = "impact"
            event("Impact with surface")

    if record:
        r = math.hypot(s[0], s[1])
        rx, ry = s[2] - we * s[1], s[3] + we * s[0]
        series.append((t, s[0], s[1], s[2], s[3], s[4], series[-1][6] if series else 0.0,
                       0.5 * density(r - RE) * (rx * rx + ry * ry), stage + 1, we * t))
        if max_q_ev:
            events.append(max_q_ev)
    events.sort(key=lambda e: e["t_s"])

    x, y, vx, vy = s[0], s[1], s[2], s[3]
    r, v2 = math.hypot(x, y), vx * vx + vy * vy
    en = 0.5 * v2 - MU / r
    h_ang = x * vy - y * vx
    ecc = math.sqrt(max(1.0 + 2.0 * en * h_ang ** 2 / MU ** 2, 0.0))
    p = h_ang ** 2 / MU
    perigee = p / (1 + ecc) - RE
    apogee = p / (1 - ecc) - RE if ecc < 1 - 1e-9 else None
    achieved = (status in ("cutoff", "depleted") and apogee is not None
                and perigee >= max(160e3, target_alt_m - 30e3)
                and apogee <= target_alt_m + 60e3)
    return {"status": status, "achieved": achieved, "perigee_m": perigee, "apogee_m": apogee,
            "r_m": r, "v_ms": math.sqrt(v2), "v0_ms": v0, "t_s": t, "stage": stage,
            "prop_left": max(prop, 0.0), "mass": s[4], "ideal_used": s[5], "gravity": s[6],
            "drag": s[7], "steering": s[8], "max_q": max_q, "max_acc": max_acc,
            "events": events, "series": series}
