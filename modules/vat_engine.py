"""
vat_engine.py — Hybrid VAT Engine supporting mixed 19%/21% rates.
Romanian VAT changed from 19% to 21%. This engine handles both rates,
including per-row rate selection for transitional projects.
All calculations use decimal.Decimal exclusively.
"""

from decimal import Decimal
from typing import List, Dict

import pandas as pd

from modules.decimal_utils import (
    to_decimal, q, ZERO, VAT_19, VAT_21, VAT_RATES,
    compute_vat, compute_total_with_vat,
)
from modules.models import DevizGeneral


def build_vat_dataframe(deviz: DevizGeneral) -> pd.DataFrame:
    """
    Build a flat DataFrame from a DevizGeneral for display in st.data_editor.
    Each row has columns: Capitol, Descriere, Valoare_Fara_TVA, Cota_TVA, TVA, Valoare_Cu_TVA
    """
    rows: List[Dict] = []

    for cap_code, cap in deviz.capitole.items():
        for sub_code, sub in cap.subcapitole.items():
            if sub.linii:
                for line in sub.linii:
                    rows.append({
                        "Capitol": line.nr_crt or sub_code,
                        "Descriere": line.denumire,
                        "Valoare_Fara_TVA": line.valoare_fara_tva,
                        "Cota_TVA": line.vat_rate,
                        "TVA": line.tva,
                        "Valoare_Cu_TVA": line.valoare_cu_tva,
                    })
            else:
                rows.append({
                    "Capitol": sub_code,
                    "Descriere": sub.denumire,
                    "Valoare_Fara_TVA": sub.valoare_fara_tva,
                    "Cota_TVA": "19%",
                    "TVA": sub.tva,
                    "Valoare_Cu_TVA": sub.valoare_cu_tva,
                })

    if not rows:
        return pd.DataFrame(columns=[
            "Capitol", "Descriere", "Valoare_Fara_TVA",
            "Cota_TVA", "TVA", "Valoare_Cu_TVA",
        ])

    df = pd.DataFrame(rows)
    return df


def recalculate_vat(df: pd.DataFrame) -> pd.DataFrame:
    """
    Recalculate TVA and Valoare_Cu_TVA based on the selected Cota_TVA per row.
    Uses .map() for Decimal conversion (NEVER .applymap()).
    Returns a new DataFrame with updated values.
    """
    result = df.copy()

    # Ensure Valoare_Fara_TVA is Decimal
    result["Valoare_Fara_TVA"] = result["Valoare_Fara_TVA"].map(to_decimal)

    def _calc_row_tva(row_idx: int) -> Decimal:
        base = to_decimal(result.at[row_idx, "Valoare_Fara_TVA"])
        rate_key = str(result.at[row_idx, "Cota_TVA"]).strip()
        rate = VAT_RATES.get(rate_key, VAT_19)
        return compute_vat(base, rate)

    def _calc_row_total(row_idx: int) -> Decimal:
        base = to_decimal(result.at[row_idx, "Valoare_Fara_TVA"])
        tva = to_decimal(result.at[row_idx, "TVA"])
        return q(base + tva)

    # Recalculate TVA for each row
    new_tva = []
    new_total = []
    for idx in result.index:
        t = _calc_row_tva(idx)
        new_tva.append(t)
        base = to_decimal(result.at[idx, "Valoare_Fara_TVA"])
        new_total.append(q(base + t))

    result["TVA"] = new_tva
    result["Valoare_Cu_TVA"] = new_total

    return result


def get_vat_summary(df: pd.DataFrame) -> Dict[str, Decimal]:
    """Compute aggregate totals from the VAT dataframe."""
    total_fara = ZERO
    total_tva = ZERO
    total_cu = ZERO

    for idx in df.index:
        total_fara += to_decimal(df.at[idx, "Valoare_Fara_TVA"])
        total_tva += to_decimal(df.at[idx, "TVA"])
        total_cu += to_decimal(df.at[idx, "Valoare_Cu_TVA"])

    return {
        "total_fara_tva": q(total_fara),
        "total_tva": q(total_tva),
        "total_cu_tva": q(total_cu),
    }
