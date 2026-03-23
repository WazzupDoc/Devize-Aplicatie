"""
logic_engine_v2.py – Motor de validare cu reguli extinse
Versiunea 2.0: reguli complete HG 907, triangulare multi-document, scor eligibilitate
"""

import json
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field


@dataclass
class ValidationResult:
    cod: str
    tip: str  # "eroare" | "avertisment" | "ok"
    capitol: str
    mesaj: str
    detaliu: str
    recomandare: str
    valoare_actuala: float = 0.0
    limita: float = 0.0
    procent_actual: float = 0.0
    referinta: str = ""


class LogicEngineV2:
    """
    Motor de validare cu reguli extinse și scoring de eligibilitate.
    Suportă triangulare ghid + contract de finanțare.
    """

    def __init__(self, knowledge_base_path: str):
        with open(knowledge_base_path, "r", encoding="utf-8") as f:
            self.kb = json.load(f)
        self.results: List[ValidationResult] = []

    # ------------------------------------------------------------------
    # Interfața publică
    # ------------------------------------------------------------------

    def analyze(
        self,
        deviz_summary: Dict[str, float],
        ghid_key: str,
        contract_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Rulează toate regulile de validare și returnează raportul complet.
        """
        self.results = []
        contract_data = contract_data or {}

        if ghid_key not in self.kb:
            return {"error": f"Ghidul '{ghid_key}' nu există în baza de date."}

        ghid = self.kb[ghid_key]
        reguli = ghid.get("reguli_eligibilitate", {})

        # --- Valori de bază ---
        cap4 = self._get(deviz_summary, "CAPITOLUL 4")
        if cap4 == 0:
            cap4 = self._sum_by_prefix(deviz_summary, "4.")

        cap1 = self._get(deviz_summary, "CAPITOLUL 1")
        cap2 = self._get(deviz_summary, "CAPITOLUL 2")
        cap3 = self._get(deviz_summary, "CAPITOLUL 3")
        cap5 = self._get(deviz_summary, "CAPITOLUL 5")
        cap6 = self._get(deviz_summary, "CAPITOLUL 6")

        if cap4 == 0:
            self.results.append(ValidationResult(
                cod="ERR_CAP4_LIPSA",
                tip="eroare",
                capitol="CAPITOLUL 4",
                mesaj="Valoarea Capitolului 4 (Investiția de bază) este 0 sau lipsește.",
                detaliu="Majoritatea limitelor procentuale se calculează din Cap 4.",
                recomandare="Verificați dacă subcapitolele 4.1–4.6 sunt completate.",
                referinta="HG 907/2016",
            ))
            cap4_safe = 1.0
        else:
            cap4_safe = cap4

        # --- 1. Proiectare (3.5) ---
        if "Cap_3_5_Proiectare" in reguli:
            self._check_rule(
                deviz_summary,
                key="3.5",
                regula=reguli["Cap_3_5_Proiectare"],
                baza=cap4_safe,
                cod="ERR_PROIECTARE",
                capitol="3.5 – Proiectare",
                contract_data=contract_data,
            )

        # --- 2. Consultanță (3.7) ---
        if "Cap_3_7_Consultanta" in reguli:
            limit_pct = contract_data.get(
                "limita_consultanta_procent",
                reguli["Cap_3_7_Consultanta"]["limita_procentuala"],
            )
            self._check_rule(
                deviz_summary,
                key="3.7",
                regula={**reguli["Cap_3_7_Consultanta"], "limita_procentuala": limit_pct},
                baza=cap4_safe,
                cod="ERR_CONSULTANTA",
                capitol="3.7 – Consultanță",
                contract_data=contract_data,
            )

        # --- 3. Diverse și neprevăzute (5.3) ---
        if "Cap_5_3_Diverse_Neprevazute" in reguli:
            baze = reguli["Cap_5_3_Diverse_Neprevazute"].get(
                "baza_calcul", ["1.2", "1.3", "CAPITOLUL 2", "CAPITOLUL 3", "CAPITOLUL 4"]
            )
            baza_diverse = sum(self._get(deviz_summary, b) for b in baze)
            if baza_diverse == 0:
                baza_diverse = cap4_safe
            self._check_rule(
                deviz_summary,
                key="5.3",
                regula=reguli["Cap_5_3_Diverse_Neprevazute"],
                baza=baza_diverse,
                cod="ERR_DIVERSE",
                capitol="5.3 – Diverse și neprevăzute",
                contract_data=contract_data,
            )

        # --- 4. Organizare șantier (1.5) ---
        if "Cap_1_5_Organizare_Santier" in reguli:
            self._check_rule(
                deviz_summary,
                key="1.5",
                regula=reguli["Cap_1_5_Organizare_Santier"],
                baza=cap4_safe,
                cod="ERR_ORG_SANTIER",
                capitol="1.5 – Organizare de șantier",
                contract_data=contract_data,
            )

        # --- 5. Dotări mobilier (C15 specific) ---
        if "Dotari_Mobilier" in reguli:
            self._check_rule(
                deviz_summary,
                key="4.1",
                regula=reguli["Dotari_Mobilier"],
                baza=cap4_safe,
                cod="ERR_DOTARI",
                capitol="4.1 – Dotări",
                contract_data=contract_data,
            )

        # --- 6. Depășire valoare contract ---
        if contract_data.get("valoare_totala_eligibila", 0) > 0:
            total_deviz = sum(
                self._get(deviz_summary, f"CAPITOLUL {i}") for i in range(1, 7)
            )
            limita_contract = contract_data["valoare_totala_eligibila"]
            if total_deviz > limita_contract:
                depasire = total_deviz - limita_contract
                self.results.append(ValidationResult(
                    cod="ERR_DEPASIRE_CONTRACT",
                    tip="eroare",
                    capitol="Total Deviz",
                    mesaj=f"Valoarea totală ({total_deviz:,.2f} lei) depășește contractul ({limita_contract:,.2f} lei).",
                    detaliu=f"Depășire: {depasire:,.2f} lei – vor fi suportate din buget local.",
                    recomandare=f"Identificați {depasire:,.2f} lei ca cheltuieli neeligibile.",
                    valoare_actuala=total_deviz,
                    limita=limita_contract,
                    referinta="Contract de Finanțare",
                ))
            else:
                self.results.append(ValidationResult(
                    cod="OK_CONTRACT",
                    tip="ok",
                    capitol="Total Deviz",
                    mesaj=f"Valoarea devizului ({total_deviz:,.2f} lei) se încadrează în contract ({limita_contract:,.2f} lei).",
                    detaliu="",
                    recomandare="",
                    valoare_actuala=total_deviz,
                    limita=limita_contract,
                ))

        return self._build_report(ghid)

    # ------------------------------------------------------------------
    # Metode interne
    # ------------------------------------------------------------------

    def _check_rule(
        self,
        deviz: Dict[str, float],
        key: str,
        regula: Dict[str, Any],
        baza: float,
        cod: str,
        capitol: str,
        contract_data: Dict,
    ):
        valoare = self._get(deviz, key)
        if valoare == 0:
            valoare = self._sum_by_prefix(deviz, f"{key}.")

        limita_pct = regula["limita_procentuala"]
        limita_val = (limita_pct / 100) * baza
        procent = (valoare / baza * 100) if baza > 0 else 0

        if valoare == 0:
            # Nu raportăm nimic dacă subcapitolul lipsește cu totul
            return

        if valoare > limita_val:
            depasire = valoare - limita_val
            self.results.append(ValidationResult(
                cod=cod + "_DEPASIRE",
                tip="eroare",
                capitol=capitol,
                mesaj=(
                    f"{capitol}: {valoare:,.2f} lei depășește limita de "
                    f"{limita_pct}% ({limita_val:,.2f} lei)."
                ),
                detaliu=f"Procent actual: {procent:.2f}%. {regula.get('descriere', '')}",
                recomandare=f"Reduceți cu {depasire:,.2f} lei pentru conformitate.",
                valoare_actuala=valoare,
                limita=limita_val,
                procent_actual=procent,
                referinta=regula.get("referinta", ""),
            ))
        else:
            self.results.append(ValidationResult(
                cod=cod + "_OK",
                tip="ok",
                capitol=capitol,
                mesaj=f"{capitol}: {valoare:,.2f} lei ({procent:.1f}%) – în limitele de {limita_pct}%.",
                detaliu="",
                recomandare="",
                valoare_actuala=valoare,
                limita=limita_val,
                procent_actual=procent,
                referinta=regula.get("referinta", ""),
            ))

    def _get(self, deviz: Dict[str, float], key: str) -> float:
        for k, v in deviz.items():
            if k.strip() == key.strip():
                return float(v) if v else 0.0
        return 0.0

    def _sum_by_prefix(self, deviz: Dict[str, float], prefix: str) -> float:
        return sum(float(v) for k, v in deviz.items() if k.strip().startswith(prefix) and v)

    def _build_report(self, ghid: Dict) -> Dict[str, Any]:
        erori = [r for r in self.results if r.tip == "eroare"]
        ok_items = [r for r in self.results if r.tip == "ok"]
        avertismente = [r for r in self.results if r.tip == "avertisment"]

        total_checks = len(erori) + len(ok_items)
        scor = round((len(ok_items) / total_checks * 100) if total_checks > 0 else 100, 1)

        return {
            "ghid": ghid.get("nume", ""),
            "scor_eligibilitate": scor,
            "erori": [self._to_dict(r) for r in erori],
            "ok": [self._to_dict(r) for r in ok_items],
            "avertismente": [self._to_dict(r) for r in avertismente],
            "total_erori": len(erori),
            "total_ok": len(ok_items),
        }

    @staticmethod
    def _to_dict(r: ValidationResult) -> Dict[str, Any]:
        return {
            "cod": r.cod,
            "tip": r.tip,
            "capitol": r.capitol,
            "mesaj": r.mesaj,
            "detaliu": r.detaliu,
            "recomandare": r.recomandare,
            "valoare_actuala": r.valoare_actuala,
            "limita": r.limita,
            "procent_actual": r.procent_actual,
            "referinta": r.referinta,
        }
