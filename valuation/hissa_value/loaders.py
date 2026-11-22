"""Normalise raw government exports (data/raw/, never committed) into the guidance/comps CSV schemas.

Raw portals (IGR Maharashtra Index-II / ready reckoner, Kaveri Karnataka EC / guidance value) have no
stable bulk format, so these loaders accept a CSV/XLSX export with *any* of the known column aliases
and a stated area/rate unit. Nothing here fetches data.

CLI (from valuation/):
  python -m hissa_value.loaders guidance RAW.csv --state mh --taluka "south solapur" --unit acre --date 2025-04-01 --revision 0.05
  python -m hissa_value.loaders comps RAW.csv --state ka --taluka kalaburagi --unit acre
Writes ../data/raw/{guidance,comps}.<state>-<taluka>.csv; merge with merge_raw() -> guidance.csv / comps.csv.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import pandas as pd
from .schemas import GUIDANCE_COLS, COMPS_COLS, load_guidance, load_comps

HA_PER_UNIT = {"ha": 1.0, "hectare": 1.0, "acre": 0.404686, "guntha": 0.01011714, "are": 0.01, "sqm": 1e-4}

ALIASES = {
    "village": ["village", "village_name", "gaon", "hobli_village", "village/hobli", "location"],
    "land_class": ["land_class", "land_type", "type", "category", "irrigation", "class"],
    "rate": ["rate", "rate_per_ha", "rate_per_acre", "guidance_value", "value", "rr_rate", "market_value_rate"],
    "survey": ["survey", "survey_no", "survey_number", "gat_no", "gut_no", "khata_survey", "sy_no"],
    "date": ["date", "registration_date", "reg_date", "doc_date", "date_of_registration"],
    "area": ["area", "area_ha", "land_area", "extent", "area_sold"],
    "consideration": ["consideration", "consideration_amount", "sale_price", "transaction_value", "price", "amount"],
    "stamp": ["market_value_stamp", "market_value", "stamp_value", "govt_value", "assessed_value"],
}
IRRIGATED_WORDS = ("irrig", "bagayat", "bagayati", "bagayat", "wet", "jirayat_irrigated", "bagayati")


def _read(path) -> pd.DataFrame:
    p = str(path)
    df = pd.read_excel(p) if p.lower().endswith((".xlsx", ".xls")) else pd.read_csv(p)
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    return df


def _col(df: pd.DataFrame, key: str, required: bool = True):
    for a in ALIASES[key]:
        if a in df.columns:
            return df[a]
    if required:
        raise ValueError(f"no column for '{key}'; tried {ALIASES[key]}; have {list(df.columns)}")
    return None


def _num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.astype(str).str.replace(r"[^\d.\-]", "", regex=True), errors="coerce")


def _unit(unit: str) -> float:
    if unit.lower() not in HA_PER_UNIT:
        raise ValueError(f"unit must be one of {sorted(HA_PER_UNIT)}")
    return HA_PER_UNIT[unit.lower()]


def _lc(s: pd.Series) -> pd.Series:
    t = s.astype(str).str.lower()
    return t.map(lambda x: "irrigated" if any(w in x for w in IRRIGATED_WORDS) else "dry")


def normalise_guidance(src, state: str, taluka: str, unit: str, effective_date: str,
                       annual_revision: float) -> pd.DataFrame:
    """Raw guidance/ready-reckoner rate table -> GUIDANCE_COLS (rate converted to INR per hectare)."""
    df = src if isinstance(src, pd.DataFrame) else _read(src)
    if isinstance(src, pd.DataFrame):
        df = df.copy(); df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    rate = _num(_col(df, "rate"))
    lc = _col(df, "land_class", required=False)
    out = pd.DataFrame({
        "state": state, "taluka": taluka, "village": _col(df, "village"),
        "land_class": _lc(lc) if lc is not None else "dry",
        "rate_per_ha": rate / _unit(unit), "annual_revision": annual_revision,
        "effective_date": effective_date})
    out = out.dropna(subset=["rate_per_ha"])
    out = out[out["rate_per_ha"] > 0]
    out = out.groupby(["state", "taluka", "village", "land_class"], as_index=False).agg(
        rate_per_ha=("rate_per_ha", "median"), annual_revision=("annual_revision", "first"),
        effective_date=("effective_date", "first"))
    return load_guidance(out[GUIDANCE_COLS])


def normalise_comps(src, state: str, taluka: str, unit: str, dayfirst: bool = True) -> pd.DataFrame:
    """Raw registered-sale export (Index-II / Kaveri) -> COMPS_COLS. Rows without area, price or a
    parseable date are dropped (never imputed)."""
    df = src if isinstance(src, pd.DataFrame) else _read(src)
    if isinstance(src, pd.DataFrame):
        df = df.copy(); df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    cons = _num(_col(df, "consideration"))
    stamp = _col(df, "stamp", required=False)
    lc = _col(df, "land_class", required=False)
    survey = _col(df, "survey", required=False)
    out = pd.DataFrame({
        "state": state, "taluka": taluka, "village": _col(df, "village"),
        "survey": survey if survey is not None else "", "date": pd.to_datetime(_col(df, "date"), dayfirst=dayfirst, errors="coerce"),
        "area_ha": _num(_col(df, "area")) * _unit(unit),
        "land_class": _lc(lc) if lc is not None else "dry",
        "consideration": cons, "market_value_stamp": _num(stamp) if stamp is not None else cons})
    out = out.dropna(subset=["date", "area_ha", "consideration"])
    out["market_value_stamp"] = out["market_value_stamp"].fillna(out["consideration"])
    return load_comps(out[COMPS_COLS])


def merge_raw(raw_dir: str | Path = "../data/raw") -> tuple[int, int]:
    """Concatenate per-taluka outputs (guidance.<x>.csv / comps.<x>.csv) into guidance.csv / comps.csv."""
    d = Path(raw_dir)
    n = []
    for kind, loader in (("guidance", load_guidance), ("comps", load_comps)):
        parts = sorted(d.glob(f"{kind}.*.csv"))
        if parts:
            df = pd.concat([loader(p) for p in parts], ignore_index=True)
            df.to_csv(d / f"{kind}.csv", index=False)
            n.append(len(df))
        else:
            n.append(0)
    return n[0], n[1]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["guidance", "comps", "merge"])
    ap.add_argument("src", nargs="?")
    ap.add_argument("--state"); ap.add_argument("--taluka")
    ap.add_argument("--unit", default="ha")
    ap.add_argument("--date", default=None); ap.add_argument("--revision", type=float, default=0.05)
    ap.add_argument("--raw", default="../data/raw")
    a = ap.parse_args(argv)
    if a.kind == "merge":
        print(merge_raw(a.raw)); return
    st, tl = a.state.lower(), a.taluka.lower()
    tag = f"{st}-{tl.replace(' ', '_')}"
    if a.kind == "guidance":
        df = normalise_guidance(a.src, st, tl, a.unit, a.date, a.revision)
    else:
        df = normalise_comps(a.src, st, tl, a.unit)
    out = Path(a.raw) / f"{a.kind}.{tag}.csv"
    df.to_csv(out, index=False)
    print(f"{len(df)} rows -> {out}")


if __name__ == "__main__":
    main()
