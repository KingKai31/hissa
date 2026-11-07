"""CSV schemas + loaders. Real data lives in data/raw/ (never committed)."""
from __future__ import annotations
from pathlib import Path
import pandas as pd

LAND_CLASSES = ("irrigated", "dry")

# Guidance / ready-reckoner rates (MH Ready Reckoner, KA guidance value), per hectare.
GUIDANCE_COLS = ["state", "taluka", "village", "land_class", "rate_per_ha",
                 "annual_revision", "effective_date"]
# Sale deeds: MH IGR Index-II / KA Kaveri. consideration = declared price (INR);
# market_value_stamp = value assessed for stamp duty (INR).
COMPS_COLS = ["state", "taluka", "village", "survey", "date", "area_ha",
              "land_class", "consideration", "market_value_stamp"]
PARCEL_COLS = ["parcel_id", "state", "taluka", "village", "survey", "area_ha",
               "record_area_ha", "irrigated", "distance_km", "nonag_flag",
               "title_unresolved", "valuation_date"]


def _check(df: pd.DataFrame, cols: list[str], name: str) -> None:
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ValueError(f"{name}: missing columns {missing}")


def _norm_classes(s: pd.Series, name: str) -> pd.Series:
    s = s.astype(str).str.strip().str.lower()
    bad = set(s) - set(LAND_CLASSES)
    if bad:
        raise ValueError(f"{name}: land_class must be irrigated/dry, got {sorted(bad)}")
    return s


def _norm_text(df: pd.DataFrame, cols: list[str]) -> None:
    for c in cols:
        df[c] = df[c].astype(str).str.strip().str.lower()


def load_guidance(src) -> pd.DataFrame:
    df = pd.read_csv(src) if not isinstance(src, pd.DataFrame) else src.copy()
    _check(df, GUIDANCE_COLS, "guidance")
    _norm_text(df, ["state", "taluka", "village"])
    df["land_class"] = _norm_classes(df["land_class"], "guidance")
    df["effective_date"] = pd.to_datetime(df["effective_date"])
    df["rate_per_ha"] = df["rate_per_ha"].astype(float)
    df["annual_revision"] = df["annual_revision"].astype(float)
    if (df["rate_per_ha"] <= 0).any():
        raise ValueError("guidance: rate_per_ha must be > 0")
    return df[GUIDANCE_COLS].reset_index(drop=True)


def load_comps(src) -> pd.DataFrame:
    df = pd.read_csv(src) if not isinstance(src, pd.DataFrame) else src.copy()
    _check(df, COMPS_COLS, "comps")
    _norm_text(df, ["state", "taluka", "village"])
    df["survey"] = df["survey"].astype(str)
    df["land_class"] = _norm_classes(df["land_class"], "comps")
    df["date"] = pd.to_datetime(df["date"])
    for c in ("area_ha", "consideration", "market_value_stamp"):
        df[c] = df[c].astype(float)
    df = df[(df["area_ha"] > 0) & (df["consideration"] > 0)]
    return df[COMPS_COLS].reset_index(drop=True)


def load_parcels(src) -> pd.DataFrame:
    df = pd.read_csv(src) if not isinstance(src, pd.DataFrame) else src.copy()
    _check(df, PARCEL_COLS, "parcels")
    _norm_text(df, ["state", "taluka", "village"])
    for c in ("irrigated", "nonag_flag", "title_unresolved"):
        df[c] = df[c].astype(str).str.lower().isin(["1", "true", "yes", "t"])
    df["valuation_date"] = pd.to_datetime(df["valuation_date"])
    return df[PARCEL_COLS].reset_index(drop=True)


def load_real(raw_dir: str | Path = "data/raw"):
    """Return (guidance, comps) from data/raw/{guidance,comps}.csv, or None if absent."""
    d = Path(raw_dir)
    g, c = d / "guidance.csv", d / "comps.csv"
    if g.exists() and c.exists():
        return load_guidance(g), load_comps(c)
    return None
