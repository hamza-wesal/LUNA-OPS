"""CelesTrak SOCRATES Plus report (published conjunction assessments)."""
import pandas as pd

from data_sources import celestrak


def load() -> pd.DataFrame | None:
    path = celestrak.data_path("socrates")
    if not path.exists():
        return None
    df = pd.read_csv(path, dtype={"NORAD_CAT_ID_1": str, "NORAD_CAT_ID_2": str,
                                  "OBJECT_NAME_1": str, "OBJECT_NAME_2": str, "TCA": str})
    return df.sort_values("TCA_RANGE", kind="stable")


def _opt(x):
    return None if pd.isna(x) else float(x)


def to_rows(df) -> list:
    return [{
        "primary_id": r.NORAD_CAT_ID_1, "primary_name": r.OBJECT_NAME_1,
        "secondary_id": r.NORAD_CAT_ID_2, "secondary_name": r.OBJECT_NAME_2,
        "tca": r.TCA.replace(" ", "T") + "Z", "min_range_km": _opt(r.TCA_RANGE),
        "rel_speed_kms": _opt(r.TCA_RELATIVE_SPEED), "max_probability": _opt(r.MAX_PROB),
        "dilution_km": _opt(r.DILUTION)} for r in df.itertuples(index=False)]
