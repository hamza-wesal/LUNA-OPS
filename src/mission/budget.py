"""Delta-v ledger for the whole chain: upper stage for TLI, a separate lander afterwards.

The launcher payload is declared to BE the lander, with its own engine. Descent values are
assumptions (configs/mission.json "lander"), not simulated trajectories.
"""
import json
import math

from common.constants import G0
from common.paths import CONFIGS


def lander_config() -> dict:
    return json.loads((CONFIGS / "mission.json").read_text())["lander"]


def build_ledger(remaining_dv_ms, transfer_result, payload_kg, lander=None) -> dict:
    """Rows in flight order; "closes" is False as soon as any balance goes negative."""
    ld = lander or lander_config()
    wet = float(payload_kg)
    # a lander cannot be almost all propellant: small payloads carry proportionally less
    prop = min(float(ld["propellant_kg"]), wet * float(ld.get("max_propellant_fraction", 0.65)))
    capacity = float(ld["isp_s"]) * G0 * math.log(wet / (wet - prop)) if 0 < prop < wet else 0.0
    rows = []

    def row(step, stage, dv, balance, basis):
        rows.append({"step": step, "stage": stage, "dv_ms": None if dv is None else round(dv, 1),
                     "balance_ms": None if balance is None else round(balance, 1),
                     "ok": balance is None or balance >= 0, "basis": basis})

    tli = transfer_result["dv_tli_ms"]
    if remaining_dv_ms is not None:
        row("Trans-lunar injection", "launcher upper stage", tli, remaining_dv_ms - tli,
            "simulated ascent remainder minus integrated transfer")
    balance = capacity
    loi = (transfer_result.get("arrival") or {}).get("loi_dv_ms")
    for step, dv, basis in (("Lunar orbit insertion", loi, "integrated transfer"),
                            ("Descent orbit insertion", float(ld["doi_dv_ms"]), "assumed"),
                            ("Powered descent and landing", float(ld["descent_dv_ms"]), "assumed")):
        if dv is None:
            break
        balance -= dv
        row(step, "lander", dv, balance, basis)
    failed = next((r["step"] for r in rows if not r["ok"]), None)
    return {"rows": rows, "closes": failed is None and loi is not None, "failed_step": failed,
            "lander": {"wet_kg": wet, "propellant_kg": prop, "isp_s": float(ld["isp_s"]),
                       "capacity_ms": round(capacity, 1)},
            "not_budgeted": "Relay delivery: the relays are assumed to arrive on a separate carrier."}
