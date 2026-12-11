from mission.budget import build_ledger, lander_config

TRANSFER = {"dv_tli_ms": 3150.0, "arrival": {"loi_dv_ms": 889.0}}


def test_default_lander_closes():
    led = build_ledger(3856.0, TRANSFER, 4000.0)
    assert led["closes"] and all(r["balance_ms"] >= 0 for r in led["rows"])
    assert [r["step"] for r in led["rows"]][-1] == "Powered descent and landing"


def test_short_lander_fails_at_the_right_burn():
    short = dict(lander_config(), propellant_kg=1200)     # about 1085 m/s: LOI only
    led = build_ledger(3856.0, TRANSFER, 4000.0, short)
    assert not led["closes"] and led["failed_step"] == "Powered descent and landing"
    led = build_ledger(3856.0, TRANSFER, 4000.0, dict(short, propellant_kg=500))
    assert led["failed_step"] == "Lunar orbit insertion"


def test_upper_stage_shortfall_is_reported():
    led = build_ledger(3000.0, TRANSFER, 4000.0)
    assert led["failed_step"] == "Trans-lunar injection" and not led["closes"]
