"""
deviz_parser.py – Parser robust pentru Deviz General (HG 907/2016)
Versiunea 2.0: tolerant la variații de format, suport multi-sheet, TVA validation
"""

import pandas as pd
import re
import json
from typing import Dict, Any, Optional, Tuple, List


class DevizParser:
    """
    Parser robust pentru fișiere Excel de tip Deviz General conform HG 907/2016.
    Tolerant la diferite variante de formatare întâlnite în practică.
    """

    CAPITOL_PATTERNS = [
        r'^CAPITOLUL\s+(\d+)',
        r'^CAP\.?\s*(\d+)',
        r'^Capitol\s+(\d+)',
    ]
    SUBCAPITOL_PATTERN = re.compile(r'^(\d+)\.(\d+)$')
    LINIE_PATTERN = re.compile(r'^(\d+)\.(\d+)\.(\d+)$')
    TOTAL_PATTERNS = [
        r'Total\s+capitol\s+(\d+)',
        r'TOTAL\s+CAP\.?\s*(\d+)',
        r'Total\s+Cap\s*\.?\s*(\d+)',
    ]

    TVA_RATE = 0.19  # Cota standard TVA Romania

    def __init__(self, file_path: str):
        self.file_path = file_path
        self.capitole: Dict[str, Any] = {}
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.raw_data: Optional[pd.DataFrame] = None
        self.tva_discrepante: List[Dict] = []

    # ------------------------------------------------------------------
    # Intrare publică
    # ------------------------------------------------------------------

    def parse(self) -> Dict[str, Any]:
        """Parsează fișierul Excel și returnează structura completă de capitole."""
        sheet_name = self._detect_sheet()
        if sheet_name is None:
            self.errors.append("Nu s-a găsit sheet-ul 'DG' în fișierul Excel.")
            return {}

        try:
            df = pd.read_excel(self.file_path, sheet_name=sheet_name, header=None)
        except Exception as e:
            self.errors.append(f"Eroare la citirea fișierului: {e}")
            return {}

        self.raw_data = df
        start_row = self._find_start_row(df)
        if start_row is None:
            self.errors.append("Nu s-a putut determina rândul de start al tabelului.")
            return {}

        data_df = df.iloc[start_row + 1 :].reset_index(drop=True)
        # Normalizăm coloanele (suportăm 5 sau mai multe coloane)
        if len(data_df.columns) >= 5:
            data_df = data_df.iloc[:, :5]
        data_df.columns = ['Nr_crt', 'Denumire', 'Val_fara_TVA', 'TVA', 'Val_cu_TVA']

        self._process_rows(data_df)
        self._validate_tva()
        return self.capitole

    def get_summary(self) -> Dict[str, float]:
        """Returnează un dict plat {cheie: valoare} pentru compatibilitate cu LogicEngine."""
        summary: Dict[str, float] = {}
        for cap_key, cap_info in self.capitole.items():
            summary[cap_key] = cap_info.get("valoare", 0.0)
            for sub_key, sub_info in cap_info.get("subcapitole", {}).items():
                summary[sub_key] = sub_info.get("valoare", 0.0)
            if "total_verificat" in cap_info:
                summary[f"Total {cap_key}"] = cap_info["total_verificat"]
        return summary

    def get_total_deviz(self) -> float:
        """Calculează totalul devizului fără TVA."""
        return sum(
            info.get("total_verificat", info.get("valoare", 0.0))
            for info in self.capitole.values()
        )

    def get_total_cu_tva(self) -> float:
        """Calculează totalul devizului cu TVA."""
        return sum(
            info.get("total_verificat_cu_tva", 0.0)
            for info in self.capitole.values()
        )

    # ------------------------------------------------------------------
    # Metode interne
    # ------------------------------------------------------------------

    def _detect_sheet(self) -> Optional[str]:
        try:
            xl = pd.ExcelFile(self.file_path)
            sheets = xl.sheet_names
            for candidate in ["DG", "Deviz General", "deviz_general", "Sheet1"]:
                if candidate in sheets:
                    return candidate
            # fallback: primul sheet
            if sheets:
                self.warnings.append(
                    f"Sheet-ul 'DG' nu a fost găsit. Se folosește '{sheets[0]}'."
                )
                return sheets[0]
        except Exception as e:
            self.errors.append(f"Eroare la deschiderea fișierului: {e}")
        return None

    def _find_start_row(self, df: pd.DataFrame) -> Optional[int]:
        """Găsește rândul antet ('Nr. crt.', 'Nr.crt', etc.)."""
        for i, row in df.iterrows():
            row_str = " ".join(str(v) for v in row.values)
            if re.search(r'[Nn]r\.?\s*[Cc]rt', row_str):
                return i
        return None

    def _is_capitol(self, nr_crt: str) -> Optional[str]:
        for pattern in self.CAPITOL_PATTERNS:
            m = re.match(pattern, nr_crt, re.IGNORECASE)
            if m:
                return f"CAPITOLUL {m.group(1)}"
        return None

    def _is_total(self, nr_crt: str, denumire: str) -> Optional[str]:
        for pattern in self.TOTAL_PATTERNS:
            for text in [nr_crt, denumire]:
                m = re.search(pattern, text, re.IGNORECASE)
                if m:
                    return f"CAPITOLUL {m.group(1)}"
        return None

    def _to_float(self, val) -> float:
        try:
            if pd.isna(val):
                return 0.0
            return float(str(val).replace(",", ".").strip())
        except Exception:
            return 0.0

    def _process_rows(self, df: pd.DataFrame):
        current_capitol: Optional[str] = None
        current_subcapitol: Optional[str] = None

        for _, row in df.iterrows():
            nr = str(row["Nr_crt"]).strip() if pd.notna(row["Nr_crt"]) else ""
            den = str(row["Denumire"]).strip() if pd.notna(row["Denumire"]) else ""
            val = self._to_float(row["Val_fara_TVA"])
            tva = self._to_float(row["TVA"])
            val_cu = self._to_float(row["Val_cu_TVA"])

            if not nr and not den:
                continue  # linie goală

            # --- Capitol principal ---
            cap_key = self._is_capitol(nr)
            if cap_key:
                current_capitol = cap_key
                current_subcapitol = None
                self.capitole[cap_key] = {
                    "denumire": den,
                    "valoare": val,
                    "valoare_cu_tva": val_cu,
                    "tva": tva,
                    "subcapitole": {},
                    "total_verificat": 0.0,
                    "total_verificat_cu_tva": 0.0,
                }
                continue

            # --- Total capitol ---
            total_cap = self._is_total(nr, den)
            if total_cap and total_cap in self.capitole:
                self.capitole[total_cap]["total_verificat"] = val
                self.capitole[total_cap]["total_verificat_cu_tva"] = val_cu
                continue

            # --- Subcapitol (ex: 3.5) ---
            if re.match(r'^\d+\.\d+$', nr) and current_capitol:
                current_subcapitol = nr
                self.capitole[current_capitol]["subcapitole"][nr] = {
                    "denumire": den,
                    "valoare": val,
                    "valoare_cu_tva": val_cu,
                    "tva": tva,
                    "linii": [],
                }
                continue

            # --- Linie detaliu (ex: 3.5.1) ---
            if re.match(r'^\d+\.\d+\.\d+$', nr) and current_capitol and current_subcapitol:
                self.capitole[current_capitol]["subcapitole"][current_subcapitol][
                    "linii"
                ].append({
                    "nr_crt": nr,
                    "denumire": den,
                    "valoare": val,
                    "valoare_cu_tva": val_cu,
                    "tva": tva,
                })
                continue

            # --- Linie fără număr (completare subcapitol) ---
            if not nr and den and current_capitol and current_subcapitol:
                self.capitole[current_capitol]["subcapitole"][current_subcapitol][
                    "linii"
                ].append({
                    "nr_crt": "",
                    "denumire": den,
                    "valoare": val,
                    "valoare_cu_tva": val_cu,
                    "tva": tva,
                })

    def _validate_tva(self):
        """Verifică corectitudinea calculelor TVA la nivel de subcapitol."""
        for cap_key, cap in self.capitole.items():
            for sub_key, sub in cap.get("subcapitole", {}).items():
                val = sub.get("valoare", 0.0)
                tva = sub.get("tva", 0.0)
                val_cu = sub.get("valoare_cu_tva", 0.0)

                if val > 0 and tva > 0:
                    expected_tva = round(val * self.TVA_RATE, 2)
                    if abs(tva - expected_tva) > 1.0:  # toleranță 1 leu
                        self.tva_discrepante.append({
                            "subcapitol": sub_key,
                            "denumire": sub.get("denumire", ""),
                            "valoare_fara_tva": val,
                            "tva_declarat": tva,
                            "tva_calculat": expected_tva,
                            "diferenta": round(tva - expected_tva, 2),
                        })


if __name__ == "__main__":
    import sys
    path = sys.argv[1] if len(sys.argv) > 1 else "DGRedeaTVA21%Final20.11.2025redeabun(1).xlsx"
    parser = DevizParser(path)
    result = parser.parse()
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    print(f"\nTotal deviz (fără TVA): {parser.get_total_deviz():,.2f} lei")
    print(f"Erori: {parser.errors}")
    print(f"Avertismente: {parser.warnings}")
    print(f"Discrepanțe TVA: {parser.tva_discrepante}")
