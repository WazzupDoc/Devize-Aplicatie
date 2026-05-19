"""
models.py — Pydantic data models for HG 907/2016 General Estimates.
All financial fields use Decimal for exact precision.
"""

from decimal import Decimal
from typing import Dict, List, Optional
from pydantic import BaseModel, field_validator
from modules.decimal_utils import to_decimal, ZERO


class LineItem(BaseModel):
    """A single line item (e.g., 3.5.1) within a subcapitol."""
    nr_crt: str = ""
    denumire: str = ""
    valoare_fara_tva: Decimal = ZERO
    tva: Decimal = ZERO
    valoare_cu_tva: Decimal = ZERO
    vat_rate: str = "19%"

    class Config:
        json_encoders = {Decimal: str}

    @field_validator("valoare_fara_tva", "tva", "valoare_cu_tva", mode="before")
    @classmethod
    def coerce_decimal(cls, v):
        return to_decimal(v)


class SubCapitol(BaseModel):
    """A sub-chapter (e.g., 3.5, 4.1.1) of an HG 907 chapter."""
    cod: str
    denumire: str = ""
    valoare_fara_tva: Decimal = ZERO
    tva: Decimal = ZERO
    valoare_cu_tva: Decimal = ZERO
    linii: List[LineItem] = []

    class Config:
        json_encoders = {Decimal: str}

    @field_validator("valoare_fara_tva", "tva", "valoare_cu_tva", mode="before")
    @classmethod
    def coerce_decimal(cls, v):
        return to_decimal(v)


class Capitol(BaseModel):
    """A main chapter (CAPITOLUL 1-6) of the HG 907 General Estimate."""
    cod: str
    denumire: str = ""
    valoare_fara_tva: Decimal = ZERO
    tva: Decimal = ZERO
    valoare_cu_tva: Decimal = ZERO
    subcapitole: Dict[str, SubCapitol] = {}
    total_verificat: Decimal = ZERO
    total_verificat_cu_tva: Decimal = ZERO

    class Config:
        json_encoders = {Decimal: str}

    @field_validator(
        "valoare_fara_tva", "tva", "valoare_cu_tva",
        "total_verificat", "total_verificat_cu_tva",
        mode="before",
    )
    @classmethod
    def coerce_decimal(cls, v):
        return to_decimal(v)


class FooterTotals(BaseModel):
    """Footer values extracted from the document (Total General, C+M, BS, BL)."""
    total_general: Decimal = ZERO
    total_general_cu_tva: Decimal = ZERO
    din_care_cm: Decimal = ZERO
    din_care_cm_cu_tva: Decimal = ZERO
    buget_stat: Decimal = ZERO
    buget_local: Decimal = ZERO

    class Config:
        json_encoders = {Decimal: str}

    @field_validator(
        "total_general", "total_general_cu_tva",
        "din_care_cm", "din_care_cm_cu_tva",
        "buget_stat", "buget_local",
        mode="before",
    )
    @classmethod
    def coerce_decimal(cls, v):
        return to_decimal(v)


class DevizGeneral(BaseModel):
    """Complete parsed representation of a Deviz General document."""
    titlu: str = ""
    sursa: str = ""  # filename
    capitole: Dict[str, Capitol] = {}
    footer: FooterTotals = FooterTotals()
    errors: List[str] = []
    warnings: List[str] = []

    class Config:
        json_encoders = {Decimal: str}

    def get_capitol_value(self, key: str) -> Decimal:
        """Get value for a specific chapter/sub-chapter code."""
        for cap_code, cap in self.capitole.items():
            if cap_code == key:
                return cap.total_verificat if cap.total_verificat != ZERO else cap.valoare_fara_tva
            for sub_code, sub in cap.subcapitole.items():
                if sub_code == key:
                    return sub.valoare_fara_tva
        return ZERO

    def get_total_fara_tva(self) -> Decimal:
        """Sum of all chapters without VAT."""
        total = ZERO
        for cap in self.capitole.values():
            v = cap.total_verificat if cap.total_verificat != ZERO else cap.valoare_fara_tva
            total += v
        return total

    def get_total_cu_tva(self) -> Decimal:
        """Sum of all chapters with VAT."""
        total = ZERO
        for cap in self.capitole.values():
            v = cap.total_verificat_cu_tva if cap.total_verificat_cu_tva != ZERO else cap.valoare_cu_tva
            total += v
        return total

    def to_flat_dict(self) -> Dict[str, Decimal]:
        """Flatten to {code: value} dict for audit engine compatibility."""
        result: Dict[str, Decimal] = {}
        for cap_code, cap in self.capitole.items():
            result[cap_code] = cap.total_verificat if cap.total_verificat != ZERO else cap.valoare_fara_tva
            for sub_code, sub in cap.subcapitole.items():
                result[sub_code] = sub.valoare_fara_tva
        return result


class AuditAlert(BaseModel):
    """A single audit finding."""
    cod: str
    severity: str  # "error" | "warning" | "ok"
    capitol: str
    mesaj: str
    detaliu: str = ""
    recomandare: str = ""
    valoare_actuala: Decimal = ZERO
    limita: Decimal = ZERO
    procent_actual: Decimal = ZERO
    referinta: str = ""

    class Config:
        json_encoders = {Decimal: str}

    @field_validator("valoare_actuala", "limita", "procent_actual", mode="before")
    @classmethod
    def coerce_decimal(cls, v):
        return to_decimal(v)
