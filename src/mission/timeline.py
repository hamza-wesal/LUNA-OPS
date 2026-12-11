"""Mission timeline: stitches ascent, transfer, relay coverage and rover summary."""
import json
from datetime import datetime, timedelta, timezone

from common.paths import CONFIGS

from .budget import build_ledger

DESCENT_H = 1.0
PARKING_COAST_ORBITS = 1.0


def _parse(s):
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return t.replace(tzinfo=timezone.utc) if t.tzinfo is None else t.astimezone(timezone.utc)


def build_timeline(rocket_result, transfer_result, coverage_result, rover_summary=None) -> dict:
    cfg = json.loads((CONFIGS / "mission.json").read_text())
    launch = _parse(cfg["launch_epoch_utc"])
    surface_h = (_parse(cfg["surface_epoch_utc"]) - launch).total_seconds() / 3600.0
    phases, events = [], []

    def utc(h):
        return (launch + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")

    def phase(pid, name, a, b, view, desc):
        phases.append({"id": pid, "name": name, "start_utc": utc(a), "end_utc": utc(b),
                       "t_rel_h": round(a, 4), "description": desc, "view": view})

    def ev(h, pid, kind, text):
        events.append({"t_rel_h": round(h, 4), "utc": utc(h), "phase": pid, "kind": kind, "text": text})

    def done():
        events.sort(key=lambda e: e["t_rel_h"])
        return {"phases": phases, "events": events}

    orbit = rocket_result["orbit"]
    asc_h = rocket_result["series"]["t_s"][-1] / 3600.0 if rocket_result["series"]["t_s"] else 0.0
    phase("ascent", "Launch and ascent", 0.0, asc_h, "rocket", "Multistage ascent to the parking orbit.")
    for e in rocket_result["events"]:
        ev(e["t_s"] / 3600.0, "ascent", "ascent", f"{e['name']} at {e['alt_km']:.0f} km, {e['vel_ms']:.0f} m/s")
    sep = next((e for e in rocket_result["events"] if "separation" in e["name"].lower()), None)
    if sep:
        sep_h = sep["t_s"] / 3600.0
        phases[-1]["end_utc"] = utc(sep_h)
        phase("staging", "Stage separation", sep_h, asc_h, "rocket",
              f"{sep['name']} at {sep['alt_km']:.0f} km; upper stage continues to orbit.")
    if not orbit["achieved"]:
        ev(asc_h, "ascent", "failure", "Parking orbit NOT achieved; mission ends here.")
        return done()

    alt = 0.5 * (orbit["perigee_km"] + orbit["apogee_km"])
    period_h = 2 * 3.141592653589793 * ((6378.137 + alt) ** 3 / 398600.4418) ** 0.5 / 3600.0
    tli = asc_h + PARKING_COAST_ORBITS * period_h
    phase("parking", "Parking orbit", asc_h, tli, "rocket",
          f"{orbit['perigee_km']:.0f} x {orbit['apogee_km']:.0f} km orbit; one revolution of checkout.")

    margin = None
    remaining = rocket_result["dv"].get("remaining_ms")
    if remaining is not None:
        margin = remaining - transfer_result["dv_tli_ms"]
    if margin is not None and margin < 0:
        ev(tli, "parking", "failure",
           f"Insufficient delta-v for TLI: short by {-margin:.0f} m/s; mission ends here.")
        return done()
    ev(tli, "parking", "burn", f"Trans-lunar injection, {transfer_result['dv_tli_ms']:.0f} m/s"
       + ("" if margin is None else f" (vehicle margin {margin:.0f} m/s)"))

    ledger = build_ledger(remaining, transfer_result, rocket_result.get("payload_kg", 0.0), cfg["lander"])
    balances = {r["step"]: r for r in ledger["rows"]}

    def burn_fails(h, pid, step):
        r = balances.get(step)
        if r is None or r["ok"]:
            return False
        ev(h, pid, "failure",
           f"{step} needs {r['dv_ms']:.0f} m/s: lander short by {-r['balance_ms']:.0f} m/s; mission ends here.")
        return True

    arrive = tli + transfer_result["tof_h"]
    arr = transfer_result["arrival"]
    phase("cruise", "Translunar coast", tli, arrive, "transfer",
          f"{transfer_result['tof_h']:.1f} h coast under Earth and Moon gravity.")
    if not transfer_result["reaches_moon"] or arr.get("loi_dv_ms") is None:
        why = "impacts the Moon" if arr.get("impact") else "misses the Moon"
        ev(arrive, "cruise", "failure", f"Trajectory {why}; mission ends here.")
        return done()
    if burn_fails(arrive, "cruise", "Lunar orbit insertion"):
        return done()
    ev(arrive, "cruise", "burn",
       f"Lunar orbit insertion, {arr['loi_dv_ms']:.0f} m/s at {arr['perilune_alt_km']:.0f} km")

    descent = max(arrive, surface_h - DESCENT_H)
    land = descent + DESCENT_H
    deploy = arrive + 0.5 * (descent - arrive)
    phase("lunar_orbit", "Lunar arrival", arrive, deploy, "lunar",
          "Capture into low lunar orbit, then wait for the surface epoch (not trajectory-modelled).")
    phase("relay_deploy", "Relay deployment (simulated)", deploy, descent, "lunar",
          "The hypothetical relays are assumed to be placed in their orbits; deployment delta-v, "
          "mass and phasing are not modelled or budgeted.")
    ev(deploy, "relay_deploy", "milestone",
       f"Relay constellation assumed deployed ({len(cfg['constellation']['satellites'])} satellites).")
    phase("landing", "Descent and landing (assumed)", descent, land, "lunar",
          "Placeholder duration; powered descent is not simulated. Its delta-v is budgeted as an assumption.")
    if burn_fails(descent, "landing", "Descent orbit insertion") or \
            burn_fails(descent, "landing", "Powered descent and landing"):
        return done()
    if land > surface_h + 1e-6:
        ev(land, "landing", "warning",
           f"Arrival is {land - surface_h:.1f} h later than the configured surface epoch.")
    ev(land, "landing", "milestone", "Touchdown near the lunar south pole (assumed nominal).")

    dur = float(cfg["surface_duration_h"])
    # relay times are relative to the surface epoch
    phase("surface", "Surface relay operations", land, surface_h + max(dur, land - surface_h), "lunar",
          f"Relay availability {coverage_result['availability_pct']:.1f} % at the site; "
          f"longest gap {coverage_result['longest_gap_s'] / 60:.0f} min.")
    for h in coverage_result["handovers"]:
        ev(surface_h + h["t_s"] / 3600.0, "surface", "handover", f"Relay handover {h['from']} to {h['to']}")
    for g in coverage_result["gaps"]:
        ev(surface_h + g["start_s"] / 3600.0, "surface", "blackout",
           f"Relay outage for {(g['end_s'] - g['start_s']) / 60:.0f} min")

    if rover_summary:
        time_h = float(rover_summary.get("time_h") or 0.0)
        # a depleted rover stops where it is: the phase ends there, not at the planned arrival
        stopped = next((e["t_s"] / 3600.0 for e in rover_summary.get("events", [])
                        if e.get("kind") == "battery_empty"), None)
        end_h = time_h if stopped is None else stopped
        phase("rover", "Rover traverse", land, land + end_h, "rover",
              f"The rover plans a {float(rover_summary.get('length_m') or 0) / 1000:.1f} km drive taking "
              f"{time_h:.1f} h, in contact with a relay {float(rover_summary.get('comm_pct') or 0):.0f} % of the time"
              + ("" if rover_summary.get('feasible') else "; the plan is NOT feasible")
              + ("." if stopped is None else f"; battery empty after {stopped:.1f} h."))
        for e in rover_summary.get("events", []):
            ev(land + e["t_s"] / 3600.0, "rover", e.get("kind", "rover"), e.get("text", ""))
        finish = land + end_h
        ok = bool(rover_summary.get("feasible"))
        phase("complete", "Mission completion", finish, finish, "rover",
              "Rover reached its destination within the energy budget." if ok
              else "Rover traverse is NOT feasible with the configured energy budget.")
        ev(finish, "complete", "milestone" if ok else "failure",
           "Destination reached; scenario complete." if ok else "Traverse infeasible.")
    return done()
