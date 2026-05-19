"""
audit_engine.py — Business Rules & Deep Audit Engine.
Implements hardcoded audit rules for Romanian public procurement:
  - Math Audit (BS + BL == Total General)
  - Contractual Audit (BS <= contract limit)
  - PNCCRS Rule (Legea 212/2022): Cap 4.1.1 >= 50% of Total
  - HG 907 Rule: Cap 5.3 <= 10% of sum(1.2 + 2 + 3 + 4)
  - Historical Traceability heuristics (suport topo, naming)
All calculations use decimal.Decimal.
"""

import re
from decimal import Decimal
from typing import List, Optional, Dict

from modules.decimal_utils import to_decimal, q, pct, ZERO, ONE_HUNDRED
from modules.models import DevizGeneral, AuditAlert


def run_full_audit(
    deviz: DevizGeneral,
    program: str = "",
    contract_limit_bs: Optional[Decimal] = None,
    doc_type: Optional[str] = None,
    doc_name: Optional[str] = None,
    previous_decontaminated_phases: Optional[List[str]] = None,
) -> List[AuditAlert]:
    """
    Run all audit checks and return a list of AuditAlert findings.
    """
    alerts: List[AuditAlert] = []

    alerts.extend(_audit_math(deviz))
    alerts.extend(_audit_contractual(deviz, contract_limit_bs))
    alerts.extend(_audit_pnccrs(deviz, program))
    alerts.extend(_audit_hg907_cap53(deviz))
    alerts.extend(_audit_historical_traceability(
        deviz, doc_type, doc_name, previous_decontaminated_phases
    ))

    return alerts


# ---------------------------------------------------------------------------
# 1. Math Audit: BS + BL == Total General
# ---------------------------------------------------------------------------
def _audit_math(deviz: DevizGeneral) -> List[AuditAlert]:
    alerts: List[AuditAlert] = []
    footer = deviz.footer
    bs = footer.buget_stat
    bl = footer.buget_local
    tg = footer.total_general

    if tg == ZERO:
        return alerts

    suma = q(bs + bl)
    if suma != tg:
        diff = q(suma - tg)
        alerts.append(AuditAlert(
            cod="MATH_BS_BL_MISMATCH",
            severity="error",
            capitol="Footer — Total General",
            mesaj=(
                f"BS ({bs:,.2f}) + BL ({bl:,.2f}) = {suma:,.2f} lei "
                f"≠ Total General ({tg:,.2f} lei). "
                f"Diferență: {diff:,.2f} lei."
            ),
            detaliu="Conform regulilor de finanțare, suma BS + BL trebuie să fie egală exact cu Total General.",
            recomandare="Verificați și corectați valorile BS/BL din documentul sursă.",
            valoare_actuala=suma,
            limita=tg,
            referinta="Regulament finanțare PNRR / AFM / PNCCRS",
        ))
    else:
        alerts.append(AuditAlert(
            cod="MATH_BS_BL_OK",
            severity="ok",
            capitol="Footer — Total General",
            mesaj=f"BS ({bs:,.2f}) + BL ({bl:,.2f}) = Total General ({tg:,.2f}) ✓",
            referinta="Regulament finanțare",
        ))

    return alerts


# ---------------------------------------------------------------------------
# 2. Contractual Audit: BS <= contract limit
# ---------------------------------------------------------------------------
def _audit_contractual(
    deviz: DevizGeneral,
    contract_limit_bs: Optional[Decimal],
) -> List[AuditAlert]:
    alerts: List[AuditAlert] = []
    if contract_limit_bs is None or contract_limit_bs == ZERO:
        return alerts

    bs = deviz.footer.buget_stat
    if bs == ZERO:
        return alerts

    if bs > contract_limit_bs:
        depasire = q(bs - contract_limit_bs)
        alerts.append(AuditAlert(
            cod="CONTRACT_BS_EXCEEDED",
            severity="error",
            capitol="Buget de Stat",
            mesaj=(
                f"Buget de Stat solicitat ({bs:,.2f} lei) "
                f"DEPĂȘEȘTE limita contractuală ({contract_limit_bs:,.2f} lei). "
                f"Depășire: {depasire:,.2f} lei."
            ),
            detaliu="Valoarea BS din deviz nu poate depăși plafonul contractual.",
            recomandare=f"Reduceți BS cu minim {depasire:,.2f} lei sau renegociați contractul.",
            valoare_actuala=bs,
            limita=contract_limit_bs,
            referinta="Contract de Finanțare",
        ))
    else:
        alerts.append(AuditAlert(
            cod="CONTRACT_BS_OK",
            severity="ok",
            capitol="Buget de Stat",
            mesaj=(
                f"BS ({bs:,.2f} lei) ≤ Limita contractuală ({contract_limit_bs:,.2f} lei) ✓"
            ),
            valoare_actuala=bs,
            limita=contract_limit_bs,
            referinta="Contract de Finanțare",
        ))

    return alerts


# ---------------------------------------------------------------------------
# 3. PNCCRS Rule (Legea 212/2022): Cap 4.1.1 >= 50% of Total General
# ---------------------------------------------------------------------------
def _audit_pnccrs(deviz: DevizGeneral, program: str) -> List[AuditAlert]:
    alerts: List[AuditAlert] = []
    if program.upper() != "PNCCRS":
        return alerts

    cap_411 = deviz.get_capitol_value("4.1.1")
    if cap_411 == ZERO:
        cap_411 = deviz.get_capitol_value("4.1")

    total = deviz.get_total_fara_tva()
    if total == ZERO:
        total = deviz.footer.total_general

    if total == ZERO:
        alerts.append(AuditAlert(
            cod="PNCCRS_NO_TOTAL",
            severity="warning",
            capitol="4.1.1 — Lucrări de intervenție",
            mesaj="Nu se poate verifica regula PNCCRS: Total General = 0.",
            referinta="Legea 212/2022",
        ))
        return alerts

    procent = pct(cap_411, total)
    threshold = Decimal("50")

    if procent < threshold:
        alerts.append(AuditAlert(
            cod="PNCCRS_CAP411_BELOW_50",
            severity="error",
            capitol="4.1.1 — Lucrări de intervenție",
            mesaj=(
                f"BLOCARE PNCCRS: Cap 4.1.1 ({cap_411:,.2f} lei) reprezintă "
                f"doar {procent}% din Total ({total:,.2f} lei). "
                f"Minim necesar: 50%."
            ),
            detaliu=(
                "Conform Legea 212/2022, pentru programul PNCCRS, "
                "valoarea lucrărilor de intervenție (Cap 4.1.1) trebuie "
                "să fie cel puțin 50% din valoarea totală a investiției."
            ),
            recomandare="Majorați valoarea Cap 4.1.1 sau reduceți alte capitole.",
            valoare_actuala=cap_411,
            limita=q(total * Decimal("0.5")),
            procent_actual=procent,
            referinta="Legea 212/2022, Art. 10",
        ))
    else:
        alerts.append(AuditAlert(
            cod="PNCCRS_CAP411_OK",
            severity="ok",
            capitol="4.1.1 — Lucrări de intervenție",
            mesaj=f"Cap 4.1.1 = {procent}% din Total (≥ 50%) ✓",
            valoare_actuala=cap_411,
            limita=q(total * Decimal("0.5")),
            procent_actual=procent,
            referinta="Legea 212/2022",
        ))

    return alerts


# ---------------------------------------------------------------------------
# 4. HG 907 Rule: Cap 5.3 <= 10% of (1.2 + 2 + 3 + 4)
# ---------------------------------------------------------------------------
def _audit_hg907_cap53(deviz: DevizGeneral) -> List[AuditAlert]:
    alerts: List[AuditAlert] = []

    cap_53 = deviz.get_capitol_value("5.3")
    if cap_53 == ZERO:
        return alerts

    # Sum of chapters 1.2 + CAPITOLUL 2 + CAPITOLUL 3 + CAPITOLUL 4
    val_12 = deviz.get_capitol_value("1.2")
    val_2 = deviz.get_capitol_value("CAPITOLUL 2")
    val_3 = deviz.get_capitol_value("CAPITOLUL 3")
    val_4 = deviz.get_capitol_value("CAPITOLUL 4")

    baza = q(val_12 + val_2 + val_3 + val_4)
    if baza == ZERO:
        return alerts

    limita = q(baza * Decimal("0.10"))
    procent = pct(cap_53, baza)

    if cap_53 > limita:
        depasire = q(cap_53 - limita)
        alerts.append(AuditAlert(
            cod="HG907_CAP53_EXCEEDED",
            severity="error",
            capitol="5.3 — Diverse și neprevăzute",
            mesaj=(
                f"Cap 5.3 ({cap_53:,.2f} lei, {procent}%) "
                f"DEPĂȘEȘTE limita de 10% din baza ({baza:,.2f} lei). "
                f"Limită: {limita:,.2f} lei. Depășire: {depasire:,.2f} lei."
            ),
            detaliu=(
                "Conform HG 907/2016, cheltuielile diverse și neprevăzute (Cap 5.3) "
                "nu pot depăși 10% din suma capitolelor 1.2 + 2 + 3 + 4."
            ),
            recomandare=f"Reduceți Cap 5.3 cu minim {depasire:,.2f} lei.",
            valoare_actuala=cap_53,
            limita=limita,
            procent_actual=procent,
            referinta="HG 907/2016, Anexa 7",
        ))
    else:
        alerts.append(AuditAlert(
            cod="HG907_CAP53_OK",
            severity="ok",
            capitol="5.3 — Diverse și neprevăzute",
            mesaj=f"Cap 5.3 = {procent}% din bază (≤ 10%) ✓",
            valoare_actuala=cap_53,
            limita=limita,
            procent_actual=procent,
            referinta="HG 907/2016",
        ))

    return alerts


# ---------------------------------------------------------------------------
# 5. Historical Traceability heuristics
# ---------------------------------------------------------------------------
def _audit_historical_traceability(
    deviz: DevizGeneral,
    doc_type: Optional[str],
    doc_name: Optional[str],
    previous_decontaminated_phases: Optional[List[str]],
) -> List[AuditAlert]:
    """
    Heuristic checks:
      a) 'suport topo' phase decontamination check
      b) Document naming convention validation (SL numbering)
    """
    alerts: List[AuditAlert] = []

    # a) Suport topo decontamination check
    if previous_decontaminated_phases is not None:
        topo_found = any(
            "topo" in phase.lower() or "suport topo" in phase.lower()
            for phase in previous_decontaminated_phases
        )
        if not topo_found:
            alerts.append(AuditAlert(
                cod="HIST_TOPO_NOT_DECONTAMINATED",
                severity="warning",
                capitol="Faze anterioare",
                mesaj=(
                    "Faza 'suport topo' NU a fost decontată anterior. "
                    "Asigurați-vă că este auditată în factura curentă."
                ),
                detaliu=(
                    "Această verificare heuristică semnalează lipsa decontării "
                    "fazei de suport topografic în fazele anterioare. "
                    "Dacă este inclusă în situația curentă, trebuie verificată."
                ),
                recomandare="Includeți și verificați faza 'suport topo' în auditul curent.",
                referinta="Procedură internă de audit faze",
            ))

    # b) Document naming validation
    if doc_name and doc_type:
        # Check for SL naming convention mismatch
        sl_match = re.search(r"SL\s*(\d+)", doc_name, re.IGNORECASE)
        nr_match = re.search(r"Situa[tț]i[ae]\s+de\s+Lucr[aă]ri\s+nr\.?\s*(\d+)", doc_name, re.IGNORECASE)

        if sl_match and nr_match:
            sl_num = int(sl_match.group(1))
            nr_num = int(nr_match.group(1))
            if sl_num != nr_num:
                alerts.append(AuditAlert(
                    cod="HIST_NAMING_MISMATCH",
                    severity="warning",
                    capitol="Convenție denumire",
                    mesaj=(
                        f"Inconsistență denumire: codul indică 'SL{sl_num}' "
                        f"dar textul menționează 'Situația de Lucrări nr. {nr_num}'. "
                        f"Verificați secvența corectă."
                    ),
                    detaliu="Denumirea documentului nu corespunde cu numărul de ordine din secvență.",
                    recomandare=f"Corectați denumirea la 'Situația de Lucrări nr. {nr_num}' sau verificați ordinea.",
                    referinta="Procedură internă",
                ))

        # Check if SL number seems out of sequence (e.g., SL9 when expected SL5)
        if sl_match and not nr_match:
            sl_num = int(sl_match.group(1))
            if sl_num > 1:
                alerts.append(AuditAlert(
                    cod="HIST_SL_SEQUENCE_CHECK",
                    severity="warning",
                    capitol="Convenție denumire",
                    mesaj=(
                        f"Document denumit 'SL{sl_num}'. "
                        f"Verificați că secvența este corectă și nu lipsesc "
                        f"situații de lucrări intermediare."
                    ),
                    recomandare="Verificați registrul de situații de lucrări pentru continuitate.",
                    referinta="Procedură internă",
                ))

    return alerts
