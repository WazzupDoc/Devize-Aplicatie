"""
parser_engine.py — Robust parser for HG 907/2016 General Estimates.
Supports both PDF (pdfplumber) and Excel (openpyxl) input.
All values are converted to Decimal immediately upon extraction.
"""

import re
from decimal import Decimal
from typing import Optional, List, Tuple

import pandas as pd

from modules.decimal_utils import to_decimal, ZERO, q
from modules.models import (
    DevizGeneral, Capitol, SubCapitol, LineItem, FooterTotals,
)

# ---------------------------------------------------------------------------
# Regex patterns for HG 907 structure
# ---------------------------------------------------------------------------
CAPITOL_PATTERNS = [
    re.compile(r"^CAPITOLUL\s+(\d+)", re.IGNORECASE),
    re.compile(r"^CAP\.?\s*(\d+)", re.IGNORECASE),
    re.compile(r"^Capitol\s+(\d+)", re.IGNORECASE),
]
SUBCAPITOL_RE = re.compile(r"^(\d+)\.(\d+)$")
LINE_ITEM_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
TOTAL_PATTERNS = [
    re.compile(r"Total\s+capitol\s+(\d+)", re.IGNORECASE),
    re.compile(r"TOTAL\s+CAP\.?\s*(\d+)", re.IGNORECASE),
    re.compile(r"Total\s+Cap\s*\.?\s*(\d+)", re.IGNORECASE),
    re.compile(r"TOTAL\s+GENERAL", re.IGNORECASE),
]

FOOTER_KW = {
    "total_general": [
        re.compile(r"TOTAL\s+GENERAL", re.IGNORECASE),
    ],
    "din_care_cm": [
        re.compile(r"din\s+care\s+C\s*\+\s*M", re.IGNORECASE),
        re.compile(r"C\s*\+\s*M", re.IGNORECASE),
    ],
    "buget_stat": [
        re.compile(r"Buget\s+de\s+Stat", re.IGNORECASE),
        re.compile(r"\bBS\b", re.IGNORECASE),
        re.compile(r"buget\s+stat", re.IGNORECASE),
    ],
    "buget_local": [
        re.compile(r"Buget\s+Local", re.IGNORECASE),
        re.compile(r"\bBL\b", re.IGNORECASE),
        re.compile(r"buget\s+local", re.IGNORECASE),
    ],
}


def _match_capitol(text: str) -> Optional[str]:
    for pat in CAPITOL_PATTERNS:
        m = pat.match(text)
        if m:
            return f"CAPITOLUL {m.group(1)}"
    return None


def _match_total(text: str) -> Optional[str]:
    for pat in TOTAL_PATTERNS:
        m = pat.search(text)
        if m:
            groups = m.groups()
            if groups:
                return f"CAPITOLUL {groups[0]}"
            return "__TOTAL_GENERAL__"
    return None


# ---------------------------------------------------------------------------
# Excel parser
# ---------------------------------------------------------------------------
def parse_excel(file_path_or_buffer, filename: str = "") -> DevizGeneral:
    """Parse an Excel file conforming to HG 907/2016 structure."""
    deviz = DevizGeneral(sursa=filename)

    try:
        xl = pd.ExcelFile(file_path_or_buffer)
    except Exception as e:
        deviz.errors.append(f"Eroare la deschiderea fișierului: {e}")
        return deviz

    sheet = _detect_sheet(xl, deviz)
    if sheet is None:
        return deviz

    try:
        df = pd.read_excel(file_path_or_buffer, sheet_name=sheet, header=None)
    except Exception as e:
        deviz.errors.append(f"Eroare la citirea sheet-ului '{sheet}': {e}")
        return deviz

    start_row = _find_header_row(df)
    if start_row is None:
        deviz.warnings.append("Nu s-a găsit rândul antet. Se începe de la rândul 0.")
        start_row = 0

    data_df = df.iloc[start_row + 1:].reset_index(drop=True)
    if len(data_df.columns) >= 5:
        data_df = data_df.iloc[:, :5]
    data_df.columns = ["Nr_crt", "Denumire", "Val_fara_TVA", "TVA", "Val_cu_TVA"]

    _process_rows(data_df, deviz)
    _extract_footer(data_df, deviz)
    return deviz


def _detect_sheet(xl: pd.ExcelFile, deviz: DevizGeneral) -> Optional[str]:
    sheets = xl.sheet_names
    for candidate in ["DG", "Deviz General", "deviz_general", "Sheet1"]:
        if candidate in sheets:
            return candidate
    if sheets:
        deviz.warnings.append(f"Sheet-ul 'DG' nu a fost găsit. Se folosește '{sheets[0]}'.")
        return sheets[0]
    deviz.errors.append("Fișierul Excel nu conține niciun sheet.")
    return None


def _find_header_row(df: pd.DataFrame) -> Optional[int]:
    for i in range(min(30, len(df))):
        row_str = " ".join(str(v) for v in df.iloc[i].values)
        if re.search(r"[Nn]r\.?\s*[Cc]rt", row_str):
            return i
    return None


def _process_rows(df: pd.DataFrame, deviz: DevizGeneral) -> None:
    current_capitol: Optional[str] = None
    current_subcapitol: Optional[str] = None

    for _, row in df.iterrows():
        nr = str(row["Nr_crt"]).strip() if pd.notna(row["Nr_crt"]) else ""
        den = str(row["Denumire"]).strip() if pd.notna(row["Denumire"]) else ""
        val = to_decimal(row["Val_fara_TVA"])
        tva = to_decimal(row["TVA"])
        val_cu = to_decimal(row["Val_cu_TVA"])

        if not nr and not den:
            continue

        combined = f"{nr} {den}"

        # --- Capitol principal ---
        cap_key = _match_capitol(nr) or _match_capitol(den)
        if cap_key:
            current_capitol = cap_key
            current_subcapitol = None
            deviz.capitole[cap_key] = Capitol(
                cod=cap_key, denumire=den,
                valoare_fara_tva=val, tva=tva, valoare_cu_tva=val_cu,
            )
            continue

        # --- Total capitol ---
        total_cap = _match_total(combined)
        if total_cap and total_cap != "__TOTAL_GENERAL__" and total_cap in deviz.capitole:
            deviz.capitole[total_cap].total_verificat = val
            deviz.capitole[total_cap].total_verificat_cu_tva = val_cu
            continue

        # --- Subcapitol (e.g. 3.5) ---
        if SUBCAPITOL_RE.match(nr) and current_capitol:
            current_subcapitol = nr
            if current_capitol in deviz.capitole:
                deviz.capitole[current_capitol].subcapitole[nr] = SubCapitol(
                    cod=nr, denumire=den,
                    valoare_fara_tva=val, tva=tva, valoare_cu_tva=val_cu,
                )
            continue

        # --- Line item (e.g. 3.5.1) ---
        if LINE_ITEM_RE.match(nr) and current_capitol and current_subcapitol:
            if (current_capitol in deviz.capitole
                    and current_subcapitol in deviz.capitole[current_capitol].subcapitole):
                deviz.capitole[current_capitol].subcapitole[current_subcapitol].linii.append(
                    LineItem(nr_crt=nr, denumire=den,
                             valoare_fara_tva=val, tva=tva, valoare_cu_tva=val_cu)
                )
            continue

        # --- Unnamed line under subcapitol ---
        if not nr and den and current_capitol and current_subcapitol:
            if (current_capitol in deviz.capitole
                    and current_subcapitol in deviz.capitole[current_capitol].subcapitole):
                deviz.capitole[current_capitol].subcapitole[current_subcapitol].linii.append(
                    LineItem(nr_crt="", denumire=den,
                             valoare_fara_tva=val, tva=tva, valoare_cu_tva=val_cu)
                )


def _extract_footer(df: pd.DataFrame, deviz: DevizGeneral) -> None:
    """Extract footer totals (Total General, C+M, BS, BL) from bottom rows."""
    footer = FooterTotals()
    search_rows = df.tail(min(30, len(df)))

    for _, row in search_rows.iterrows():
        combined = " ".join(str(v) for v in row.values if pd.notna(v))
        val = to_decimal(row["Val_fara_TVA"]) if "Val_fara_TVA" in row.index else ZERO
        val_cu = to_decimal(row["Val_cu_TVA"]) if "Val_cu_TVA" in row.index else ZERO

        for field_name, patterns in FOOTER_KW.items():
            for pat in patterns:
                if pat.search(combined):
                    if field_name == "total_general":
                        footer.total_general = val
                        footer.total_general_cu_tva = val_cu
                    elif field_name == "din_care_cm":
                        footer.din_care_cm = val
                        footer.din_care_cm_cu_tva = val_cu
                    elif field_name == "buget_stat":
                        footer.buget_stat = val
                    elif field_name == "buget_local":
                        footer.buget_local = val
                    break

    deviz.footer = footer


# ---------------------------------------------------------------------------
# PDF parser (pdfplumber)
# ---------------------------------------------------------------------------
def parse_pdf(file_path_or_buffer, filename: str = "") -> DevizGeneral:
    """Parse a PDF file conforming to HG 907/2016 structure using pdfplumber."""
    try:
        import pdfplumber
    except ImportError:
        deviz = DevizGeneral(sursa=filename)
        deviz.errors.append("pdfplumber nu este instalat. Rulați: pip install pdfplumber")
        return deviz

    deviz = DevizGeneral(sursa=filename)
    all_rows: List[List[str]] = []

    try:
        with pdfplumber.open(file_path_or_buffer) as pdf:
            for page in pdf.pages:
                tables = page.extract_tables()
                for table in tables:
                    for row in table:
                        if row:
                            cleaned = [str(cell).strip() if cell else "" for cell in row]
                            all_rows.append(cleaned)
    except Exception as e:
        deviz.errors.append(f"Eroare la parsarea PDF: {e}")
        return deviz

    if not all_rows:
        deviz.errors.append("Nu s-au găsit tabele în documentul PDF.")
        return deviz

    # Build a DataFrame from extracted rows, then reuse the Excel processing logic
    max_cols = max(len(r) for r in all_rows)
    padded = [r + [""] * (max_cols - len(r)) for r in all_rows]
    df = pd.DataFrame(padded)

    start_row = _find_header_row(df)
    if start_row is None:
        start_row = 0

    data_df = df.iloc[start_row + 1:].reset_index(drop=True)
    if len(data_df.columns) >= 5:
        data_df = data_df.iloc[:, :5]
    data_df.columns = ["Nr_crt", "Denumire", "Val_fara_TVA", "TVA", "Val_cu_TVA"]

    _process_rows(data_df, deviz)
    _extract_footer(data_df, deviz)
    return deviz


# ---------------------------------------------------------------------------
# Unified entry point
# ---------------------------------------------------------------------------
def parse_document(file_path_or_buffer, filename: str = "") -> DevizGeneral:
    """Auto-detect file type and parse accordingly."""
    name_lower = filename.lower()
    if name_lower.endswith(".pdf"):
        return parse_pdf(file_path_or_buffer, filename)
    elif name_lower.endswith((".xlsx", ".xls")):
        return parse_excel(file_path_or_buffer, filename)
    else:
        deviz = DevizGeneral(sursa=filename)
        deviz.errors.append(
            f"Format nesuportat: '{filename}'. Acceptăm doar .xlsx, .xls și .pdf."
        )
        return deviz
