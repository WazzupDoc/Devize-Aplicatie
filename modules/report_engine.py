"""
report_engine.py — Automated Excel Reporting Engine.
Generates .xlsx reports with audit alerts, diffing results, and formatted currency columns.
All values use decimal.Decimal; conversion to float happens only at the xlsx write boundary.
"""

from decimal import Decimal
from io import BytesIO
from typing import List, Optional

import pandas as pd

from modules.decimal_utils import to_decimal, ZERO
from modules.models import AuditAlert


def generate_audit_report(
    alerts: List[AuditAlert],
    diff_df: Optional[pd.DataFrame] = None,
    document_name: str = "Raport Audit",
) -> BytesIO:
    """
    Generate an Excel report (.xlsx) containing:
      - Sheet 1: Audit Alerts (Red Flags)
      - Sheet 2: Diffing Results (if provided)
    Returns a BytesIO buffer ready for st.download_button.
    """
    output = BytesIO()

    with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
        workbook = writer.book

        # --- Formats ---
        header_fmt = workbook.add_format({
            "bold": True,
            "bg_color": "#0F172A",
            "font_color": "#FFFFFF",
            "border": 1,
            "text_wrap": True,
            "valign": "vcenter",
            "font_size": 11,
        })
        currency_fmt = workbook.add_format({
            "num_format": "#,##0.00",
            "border": 1,
        })
        pct_fmt = workbook.add_format({
            "num_format": "0.00%",
            "border": 1,
        })
        text_fmt = workbook.add_format({
            "border": 1,
            "text_wrap": True,
            "valign": "top",
        })
        error_fmt = workbook.add_format({
            "border": 1,
            "text_wrap": True,
            "valign": "top",
            "font_color": "#DC2626",
            "bold": True,
        })
        warning_fmt = workbook.add_format({
            "border": 1,
            "text_wrap": True,
            "valign": "top",
            "font_color": "#D97706",
        })
        ok_fmt = workbook.add_format({
            "border": 1,
            "text_wrap": True,
            "valign": "top",
            "font_color": "#059669",
        })
        red_currency_fmt = workbook.add_format({
            "num_format": "#,##0.00",
            "border": 1,
            "font_color": "#DC2626",
            "bold": True,
        })

        # ===================================================================
        # Sheet 1: Audit Alerts
        # ===================================================================
        _write_alerts_sheet(writer, workbook, alerts, header_fmt, text_fmt,
                           currency_fmt, error_fmt, warning_fmt, ok_fmt,
                           document_name)

        # ===================================================================
        # Sheet 2: Diffing Results
        # ===================================================================
        if diff_df is not None and not diff_df.empty:
            _write_diff_sheet(writer, workbook, diff_df, header_fmt,
                              text_fmt, currency_fmt, pct_fmt,
                              red_currency_fmt)

    output.seek(0)
    return output


def _write_alerts_sheet(
    writer, workbook, alerts, header_fmt, text_fmt,
    currency_fmt, error_fmt, warning_fmt, ok_fmt,
    document_name,
):
    sheet_name = "Audit Alerts"
    alert_data = []
    for a in alerts:
        alert_data.append({
            "Cod": a.cod,
            "Severitate": a.severity.upper(),
            "Capitol": a.capitol,
            "Mesaj": a.mesaj,
            "Detaliu": a.detaliu,
            "Recomandare": a.recomandare,
            "Valoare Actuală": float(a.valoare_actuala),
            "Limită": float(a.limita),
            "Procent": float(a.procent_actual) / 100 if a.procent_actual else 0,
            "Referință": a.referinta,
        })

    if not alert_data:
        alert_data.append({
            "Cod": "N/A", "Severitate": "OK", "Capitol": "-",
            "Mesaj": "Nu s-au găsit probleme.", "Detaliu": "",
            "Recomandare": "", "Valoare Actuală": 0,
            "Limită": 0, "Procent": 0, "Referință": "",
        })

    df_alerts = pd.DataFrame(alert_data)
    df_alerts.to_excel(writer, sheet_name=sheet_name, index=False, startrow=1)

    worksheet = writer.sheets[sheet_name]
    worksheet.write(0, 0, f"Raport Audit — {document_name}", workbook.add_format({
        "bold": True, "font_size": 14, "font_color": "#0F172A",
    }))

    # Write headers with formatting
    for col_num, header in enumerate(df_alerts.columns):
        worksheet.write(1, col_num, header, header_fmt)

    # Column widths
    col_widths = [15, 12, 25, 50, 40, 40, 18, 18, 10, 25]
    for i, w in enumerate(col_widths):
        if i < len(df_alerts.columns):
            worksheet.set_column(i, i, w)

    # Format data rows
    for row_idx in range(len(df_alerts)):
        severity = str(df_alerts.iloc[row_idx]["Severitate"]).upper()
        if severity == "ERROR":
            row_fmt = error_fmt
        elif severity == "WARNING":
            row_fmt = warning_fmt
        elif severity == "OK":
            row_fmt = ok_fmt
        else:
            row_fmt = text_fmt

        for col_idx in range(len(df_alerts.columns)):
            val = df_alerts.iloc[row_idx, col_idx]
            data_row = row_idx + 2  # offset for title + header
            if col_idx in (6, 7):  # currency columns
                worksheet.write_number(data_row, col_idx, float(val), currency_fmt)
            elif col_idx == 8:  # percentage
                worksheet.write_number(data_row, col_idx, float(val),
                                       workbook.add_format({"num_format": "0.00%", "border": 1}))
            else:
                worksheet.write(data_row, col_idx, str(val), row_fmt)


def _write_diff_sheet(
    writer, workbook, diff_df, header_fmt,
    text_fmt, currency_fmt, pct_fmt, red_currency_fmt,
):
    sheet_name = "Comparație Costuri"
    # Convert Decimal columns to float for Excel
    excel_df = diff_df.copy()
    numeric_cols = ["Val_Ref", "Val_Curent", "Diferenta", "Pct_Variatie"]
    for col in numeric_cols:
        if col in excel_df.columns:
            excel_df[col] = excel_df[col].map(lambda v: float(to_decimal(v)))

    excel_df.to_excel(writer, sheet_name=sheet_name, index=False, startrow=0)
    worksheet = writer.sheets[sheet_name]

    # Write headers
    for col_num, header in enumerate(excel_df.columns):
        worksheet.write(0, col_num, header, header_fmt)

    # Column widths
    col_widths = [18, 35, 35, 18, 18, 18, 14]
    for i, w in enumerate(col_widths):
        if i < len(excel_df.columns):
            worksheet.set_column(i, i, w)

    # Format data rows with conditional red for positive differences
    for row_idx in range(len(excel_df)):
        data_row = row_idx + 1
        diff_val = excel_df.iloc[row_idx].get("Diferenta", 0)
        is_overspend = float(diff_val) > 0

        for col_idx, col in enumerate(excel_df.columns):
            val = excel_df.iloc[row_idx, col_idx]
            if col in ("Val_Ref", "Val_Curent"):
                worksheet.write_number(data_row, col_idx, float(val), currency_fmt)
            elif col == "Diferenta":
                fmt = red_currency_fmt if is_overspend else currency_fmt
                worksheet.write_number(data_row, col_idx, float(val), fmt)
            elif col == "Pct_Variatie":
                worksheet.write_number(data_row, col_idx, float(val) / 100, pct_fmt)
            else:
                worksheet.write(data_row, col_idx, str(val) if pd.notna(val) else "", text_fmt)
