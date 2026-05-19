"""
diffing_engine.py — Cost Evolution / Diffing Engine.
Compares a Reference Document (PT/Contract) against a Current Document (Situație de Lucrări).
Performs an outer merge on Capitol codes and calculates exact Decimal differences.
"""

from decimal import Decimal
from typing import List, Dict

import pandas as pd

from modules.decimal_utils import to_decimal, q, ZERO
from modules.models import DevizGeneral


def build_comparison_df(reference: DevizGeneral, current: DevizGeneral) -> pd.DataFrame:
    """
    Build a comparison DataFrame by performing an outer merge on Capitol codes.
    Returns a DataFrame with columns:
        Capitol, Descriere_Ref, Val_Ref, Val_Curent, Diferenta, Pct_Variatie
    """
    ref_rows = _flatten_deviz(reference, suffix="_ref")
    cur_rows = _flatten_deviz(current, suffix="_cur")

    df_ref = pd.DataFrame(ref_rows)
    df_cur = pd.DataFrame(cur_rows)

    if df_ref.empty and df_cur.empty:
        return pd.DataFrame(columns=[
            "Capitol", "Descriere_Ref", "Descriere_Curent",
            "Val_Ref", "Val_Curent", "Diferenta", "Pct_Variatie",
        ])

    if df_ref.empty:
        df_ref = pd.DataFrame(columns=["Capitol", "Descriere_ref", "Valoare_ref"])
    if df_cur.empty:
        df_cur = pd.DataFrame(columns=["Capitol", "Descriere_cur", "Valoare_cur"])

    merged = pd.merge(
        df_ref, df_cur,
        on="Capitol",
        how="outer",
    )

    # Fill NaN Decimal columns with ZERO
    for col in ["Valoare_ref", "Valoare_cur"]:
        if col in merged.columns:
            merged[col] = merged[col].map(lambda v: to_decimal(v) if pd.notna(v) else ZERO)

    # Calculate differences
    diferente = []
    pct_variatii = []
    for idx in merged.index:
        val_ref = to_decimal(merged.at[idx, "Valoare_ref"]) if "Valoare_ref" in merged.columns else ZERO
        val_cur = to_decimal(merged.at[idx, "Valoare_cur"]) if "Valoare_cur" in merged.columns else ZERO
        diff = q(val_cur - val_ref)
        diferente.append(diff)
        if val_ref != ZERO:
            pct_var = q((diff / val_ref) * Decimal("100"))
        else:
            pct_var = Decimal("100") if val_cur != ZERO else ZERO
        pct_variatii.append(pct_var)

    merged["Diferenta"] = diferente
    merged["Pct_Variatie"] = pct_variatii

    # Rename for display
    col_map = {
        "Descriere_ref": "Descriere_Ref",
        "Descriere_cur": "Descriere_Curent",
        "Valoare_ref": "Val_Ref",
        "Valoare_cur": "Val_Curent",
    }
    merged = merged.rename(columns={k: v for k, v in col_map.items() if k in merged.columns})

    display_cols = [
        "Capitol", "Descriere_Ref", "Descriere_Curent",
        "Val_Ref", "Val_Curent", "Diferenta", "Pct_Variatie",
    ]
    for col in display_cols:
        if col not in merged.columns:
            merged[col] = "" if "Descriere" in col else ZERO

    return merged[display_cols]


def _flatten_deviz(deviz: DevizGeneral, suffix: str) -> List[Dict]:
    """Flatten a DevizGeneral into rows with Capitol, Descriere, Valoare."""
    rows: List[Dict] = []

    for cap_code, cap in deviz.capitole.items():
        cap_val = cap.total_verificat if cap.total_verificat != ZERO else cap.valoare_fara_tva
        rows.append({
            "Capitol": cap_code,
            f"Descriere{suffix}": cap.denumire,
            f"Valoare{suffix}": cap_val,
        })

        for sub_code, sub in cap.subcapitole.items():
            rows.append({
                "Capitol": sub_code,
                f"Descriere{suffix}": sub.denumire,
                f"Valoare{suffix}": sub.valoare_fara_tva,
            })

    return rows


def style_diff_dataframe(df: pd.DataFrame) -> str:
    """
    Generate an HTML table with red bold formatting for positive differences (overspending).
    Returns HTML string for rendering with st.markdown(unsafe_allow_html=True).
    """
    if df.empty:
        return "<p>Nu există date de comparat.</p>"

    html_parts = [
        '<div class="tbl-wrap"><table class="nice">',
        "<thead><tr>",
    ]

    display_headers = {
        "Capitol": "Capitol",
        "Descriere_Ref": "Descriere (Ref.)",
        "Descriere_Curent": "Descriere (Curent)",
        "Val_Ref": "Valoare Ref. (lei)",
        "Val_Curent": "Valoare Curent (lei)",
        "Diferenta": "Diferență (lei)",
        "Pct_Variatie": "Variație %",
    }

    for col in df.columns:
        label = display_headers.get(col, col)
        html_parts.append(f"<th>{label}</th>")
    html_parts.append("</tr></thead><tbody>")

    for _, row in df.iterrows():
        html_parts.append("<tr>")
        diff_val = to_decimal(row.get("Diferenta", ZERO))
        is_overspend = diff_val > ZERO

        for col in df.columns:
            val = row[col]
            if col in ("Val_Ref", "Val_Curent", "Diferenta"):
                display_val = f"{to_decimal(val):,.2f}"
            elif col == "Pct_Variatie":
                display_val = f"{to_decimal(val):,.1f}%"
            else:
                display_val = str(val) if pd.notna(val) else ""

            if col == "Diferenta" and is_overspend:
                html_parts.append(
                    f'<td style="color:#f43f5e;font-weight:700;">+{display_val}</td>'
                )
            elif col == "Pct_Variatie" and is_overspend:
                html_parts.append(
                    f'<td style="color:#f43f5e;font-weight:700;">{display_val}</td>'
                )
            else:
                html_parts.append(f"<td>{display_val}</td>")

        html_parts.append("</tr>")

    html_parts.append("</tbody></table></div>")
    return "\n".join(html_parts)
