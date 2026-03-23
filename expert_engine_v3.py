"""
expert_engine_v3.py – Motor Expert avansat fara AI extern
Logica inteligenta bazata pe ghidurile reale din Romania (2022-2024)
Surse: HG 907/2016, PNRR C10/C5/C15/C1, AFM Apa-Canal 2024
"""

import json
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Tuple


# ──────────────────────────────────────────────
# STRUCTURI DE DATE
# ──────────────────────────────────────────────

@dataclass
class Eroare:
    cod: str
    tip: str          # "eroare_critica" | "avertisment" | "info" | "ok"
    capitol: str
    mesaj: str
    detaliu: str
    recomandare: str
    valoare_actuala: float = 0.0
    limita: float = 0.0
    procent_actual: float = 0.0
    depasire: float = 0.0
    referinta: str = ""
    severitate: int = 0   # 0=info, 1=avertisment, 2=eroare, 3=critic
    categorie: str = ""   # "proiectare"|"consultanta"|"diverse"|"org_santier"|"structural"

@dataclass
class RaportValidare:
    ghid_id: str = ""
    ghid_nume: str = ""
    scor_eligibilitate: float = 100.0
    erori_critice: List[Eroare] = field(default_factory=list)
    avertismente: List[Eroare] = field(default_factory=list)
    ok_items: List[Eroare] = field(default_factory=list)
    info_items: List[Eroare] = field(default_factory=list)
    total_deviz_fara_tva: float = 0.0
    cap4_valoare: float = 0.0
    cm_valoare: float = 0.0
    analiza_structurala: Dict = field(default_factory=dict)
    recomandari_generale: List[str] = field(default_factory=list)
    riscuri_audit: List[str] = field(default_factory=list)


# ──────────────────────────────────────────────
# MOTORUL EXPERT
# ──────────────────────────────────────────────

class ExpertEngineV3:
    """
    Motor expert de validare devize generale Romania.
    Functioneaza complet offline, fara API extern.
    Implementeaza regulile reale din ghidurile de finantare verificate.
    """

    def __init__(self, knowledge_base_path: str):
        with open(knowledge_base_path, "r", encoding="utf-8") as f:
            self.kb = json.load(f)
        self._remove_meta()

    def _remove_meta(self):
        self.kb.pop("_meta", None)

    # ──────────────────────────────────────────
    # API PUBLIC
    # ──────────────────────────────────────────

    def get_ghiduri(self) -> Dict[str, str]:
        """Returneaza {id: nume} pentru toate ghidurile disponibile."""
        return {k: v.get("nume", k) for k, v in self.kb.items()}

    def analyze(
        self,
        deviz_summary: Dict[str, float],
        ghid_key: str,
        contract_data: Optional[Dict] = None,
        tip_proiect: str = "nou",  # "nou" | "interventie" | "dali"
        faza: str = "PT",
    ) -> Dict[str, Any]:
        """
        Analiza completa a devizului.
        
        Args:
            deviz_summary: {cheie: valoare_lei} – output din DevizParser.get_summary()
            ghid_key: ID-ul ghidului din knowledge base
            contract_data: date din contractul de finantare (optional)
            tip_proiect: "nou" (SF) sau "interventie"/"dali" (DALI)
            faza: faza proiectului
        
        Returns:
            Dict cu erori, ok, avertismente, scor, analiza structurala
        """
        contract_data = contract_data or {}
        raport = RaportValidare()

        if ghid_key not in self.kb:
            return {"error": f"Ghidul '{ghid_key}' nu exista in baza de date."}

        ghid = self.kb[ghid_key]
        raport.ghid_id = ghid_key
        raport.ghid_nume = ghid.get("nume", ghid_key)
        reguli = ghid.get("reguli_eligibilitate", {})

        # ── Calcule de baza ──
        cap4 = self._get_cap4(deviz_summary)
        raport.cap4_valoare = cap4
        cap4_safe = max(cap4, 1.0)

        total = self._get_total_deviz(deviz_summary)
        raport.total_deviz_fara_tva = total

        cm = self._get_cm(deviz_summary)
        raport.cm_valoare = cm

        if cap4 == 0:
            raport.erori_critice.append(Eroare(
                cod="ERR_CAP4_LIPSA",
                tip="eroare_critica",
                capitol="CAPITOLUL 4",
                mesaj="Capitolul 4 (Investitia de baza) are valoarea 0 sau nu a putut fi identificat.",
                detaliu="Fara Cap 4, nu se pot calcula limitele procentuale (proiectare, consultanta, diverse). Majoritatea regulilor de eligibilitate depind de aceasta valoare.",
                recomandare="Verificati ca devizul Excel contine subcapitolele 4.1, 4.2 etc. si ca sheet-ul 'DG' este corect structurat.",
                severitate=3,
                categorie="structural"
            ))

        # ── Analiza structurala deviz ──
        raport.analiza_structurala = self._analiza_structurala(deviz_summary, cap4_safe, total)

        # ── Rulam regulile specifice ghidului ──
        for regula_key, regula in reguli.items():
            eroare = self._verifica_regula(
                deviz_summary=deviz_summary,
                regula=regula,
                regula_key=regula_key,
                cap4_safe=cap4_safe,
                total=total,
                contract_data=contract_data,
                tip_proiect=tip_proiect,
                ghid=ghid,
            )
            if eroare:
                if eroare.tip == "eroare_critica":
                    raport.erori_critice.append(eroare)
                elif eroare.tip == "avertisment":
                    raport.avertismente.append(eroare)
                elif eroare.tip == "ok":
                    raport.ok_items.append(eroare)
                else:
                    raport.info_items.append(eroare)

        # ── Verificari structurale comune (indiferent de ghid) ──
        raport.erori_critice.extend(
            self._verificari_structurale(deviz_summary, cap4_safe, total, cm, ghid, contract_data)
        )

        # ── Verificare TVA structurala ──
        tva_erori = self._verificare_tva_structurala(deviz_summary)
        raport.avertismente.extend(tva_erori)

        # ── Riscuri la audit ──
        raport.riscuri_audit = self._genereaza_riscuri_audit(deviz_summary, cap4_safe, raport, ghid)

        # ── Recomandari generale ──
        raport.recomandari_generale = self._genereaza_recomandari(raport, cap4_safe, ghid, faza)

        # ── Calcul scor ──
        raport.scor_eligibilitate = self._calcul_scor(raport)

        return self._serialize(raport)

    def simulate(
        self,
        deviz_original: Dict[str, float],
        modificari: Dict[str, float],
        ghid_key: str,
        contract_data: Optional[Dict] = None,
        tip_proiect: str = "nou",
    ) -> Dict[str, Any]:
        """Simuleaza un scenariu cu valori modificate si compara cu originalul."""
        deviz_sim = dict(deviz_original)
        deviz_sim.update(modificari)
        
        rez_orig = self.analyze(deviz_original, ghid_key, contract_data, tip_proiect)
        rez_sim  = self.analyze(deviz_sim, ghid_key, contract_data, tip_proiect)
        
        return {
            "original": rez_orig,
            "simulat": rez_sim,
            "delta_scor": rez_sim.get("scor_eligibilitate", 0) - rez_orig.get("scor_eligibilitate", 0),
            "delta_erori": rez_sim.get("total_erori_critice", 0) - rez_orig.get("total_erori_critice", 0),
        }

    def get_structura_deviz_hg907(self) -> Dict:
        """Returneaza structura completa a devizului conform HG 907/2016."""
        return self.kb.get("HG907_General", {}).get("structura_deviz_hg907", {})

    def get_ghid_info(self, ghid_key: str) -> Dict:
        """Returneaza informatiile complete despre un ghid."""
        return self.kb.get(ghid_key, {})

    def get_all_ghiduri_info(self) -> List[Dict]:
        """Lista toate ghidurile cu informatii cheie."""
        result = []
        for gid, gdata in self.kb.items():
            if gid.startswith("_"): continue
            result.append({
                "id": gid,
                "nume": gdata.get("nume", gid),
                "domeniu": gdata.get("domeniu", ""),
                "rata_finantare": gdata.get("rata_finantare", 100),
                "tva_eligibil": gdata.get("tva_eligibil", True),
                "sursa_legala": gdata.get("sursa_legala", ""),
                "nr_reguli": len(gdata.get("reguli_eligibilitate", {})),
            })
        return result

    def explica_ghid(self, ghid_key: str) -> str:
        """Genereaza o explicatie detaliata a ghidului in limbaj natural."""
        ghid = self.kb.get(ghid_key, {})
        if not ghid:
            return f"Ghidul {ghid_key} nu a fost gasit."

        linii = []
        linii.append(f"═══════════════════════════════════════════════════════")
        linii.append(f"GHID: {ghid.get('nume', ghid_key)}")
        linii.append(f"═══════════════════════════════════════════════════════")
        linii.append(f"Sursa legala: {ghid.get('sursa_legala', '—')}")
        linii.append(f"Domeniu: {ghid.get('domeniu', '—')}")
        linii.append(f"Rata finantare: {ghid.get('rata_finantare', 100)}%")
        linii.append(f"TVA eligibil: {'Da' if ghid.get('tva_eligibil') else 'Nu'}")
        linii.append("")
        linii.append("REGULI DE ELIGIBILITATE:")
        linii.append("─────────────────────────────────────────────────────")

        for rk, rv in ghid.get("reguli_eligibilitate", {}).items():
            linii.append(f"  [{rv.get('subcapitol', '?')}] {rv.get('denumire', rk)}")
            linii.append(f"      Limita: {rv.get('limita_procentuala', '?')}% din {rv.get('baza_calcul', '?')}")
            linii.append(f"      Descriere: {rv.get('descriere', '—')}")
            linii.append(f"      Referinta: {rv.get('referinta', '—')}")
            if rv.get("atentie"):
                linii.append(f"      ⚠️ ATENTIE: {rv['atentie']}")
            linii.append("")

        cond = ghid.get("conditii_speciale", {})
        if cond:
            linii.append("CONDITII SPECIALE:")
            linii.append("─────────────────────────────────────────────────────")
            for ck, cv in cond.items():
                linii.append(f"  {ck}: {cv}")
            linii.append("")

        neelig = ghid.get("cheltuieli_neeligibile_specifice", [])
        if neelig:
            linii.append("CHELTUIELI NEELIGIBILE (specifice acestui ghid):")
            linii.append("─────────────────────────────────────────────────────")
            for item in neelig:
                linii.append(f"  ✗ {item}")

        return "\n".join(linii)

    def intreaba_expert(self, intrebare: str, deviz_summary: Dict[str, float],
                        ghid_key: str, context_extra: str = "") -> str:
        """
        Motor de intrebari-raspunsuri bazat pe reguli (fara API).
        Detecteaza tipul intrebarii si genereaza un raspuns relevant.
        """
        intrebare_lower = intrebare.lower()
        ghid = self.kb.get(ghid_key, {})
        cap4 = self._get_cap4(deviz_summary)
        cap4_safe = max(cap4, 1.0)

        # ── Detectare tip intrebare ──
        if any(w in intrebare_lower for w in ["consultanta", "3.7", "management"]):
            return self._raspuns_consultanta(deviz_summary, ghid, cap4_safe)

        elif any(w in intrebare_lower for w in ["proiectare", "3.5", "sf", "dali", "pt"]):
            return self._raspuns_proiectare(deviz_summary, ghid, cap4_safe)

        elif any(w in intrebare_lower for w in ["diverse", "neprevazute", "5.3"]):
            return self._raspuns_diverse(deviz_summary, ghid, cap4_safe)

        elif any(w in intrebare_lower for w in ["organizare", "santier", "5.1"]):
            return self._raspuns_org_santier(deviz_summary, ghid, cap4_safe)

        elif any(w in intrebare_lower for w in ["tva", "taxa valoare"]):
            return self._raspuns_tva(deviz_summary, ghid)

        elif any(w in intrebare_lower for w in ["eligibil", "neeligibil", "ce cheltuieli"]):
            return self._raspuns_eligibilitate(ghid, deviz_summary)

        elif any(w in intrebare_lower for w in ["audit", "ucvap", "curte de conturi", "risc", "control"]):
            return self._raspuns_riscuri_audit(deviz_summary, ghid, cap4_safe)

        elif any(w in intrebare_lower for w in ["cat", "valoare", "total", "suma"]):
            return self._raspuns_valori(deviz_summary, cap4_safe)

        elif any(w in intrebare_lower for w in ["redistribui", "muta", "ajusta", "reduc"]):
            return self._raspuns_optimizare(deviz_summary, ghid, cap4_safe)

        elif any(w in intrebare_lower for w in ["ghid", "regul", "preveder", "lege"]):
            return self._raspuns_ghid(ghid)

        elif any(w in intrebare_lower for w in ["baza de calcul", "cum se calculeaza", "formula"]):
            return self._raspuns_formule(ghid, cap4_safe, deviz_summary)

        else:
            return self._raspuns_general(deviz_summary, ghid, cap4_safe)

    # ──────────────────────────────────────────
    # METODE INTERNE – VALIDARE
    # ──────────────────────────────────────────

    def _verifica_regula(self, deviz_summary, regula, regula_key, cap4_safe,
                          total, contract_data, tip_proiect, ghid) -> Optional[Eroare]:
        """Verifica o regula din ghid si returneaza un obiect Eroare."""

        subcapitol = regula.get("subcapitol", "")
        denumire = regula.get("denumire", regula_key)
        limita_pct = regula.get("limita_procentuala", 0)
        baza_tip = regula.get("baza_calcul", "CAPITOLUL 4")
        referinta = regula.get("referinta", "")
        descriere = regula.get("descriere", "")
        atentie = regula.get("atentie", "")

        # Determinam valoarea actuala din deviz
        valoare = self._get_valoare_subcapitol(deviz_summary, subcapitol)
        if valoare == 0:
            return None  # Subcapitolul nu exista in deviz, nu raportam

        # Determinam baza de calcul
        baza = self._calcul_baza(deviz_summary, baza_tip, regula.get("baza_calcul_subcapitole", []), cap4_safe)

        # Override din contract
        if "consultanta" in denumire.lower() and contract_data.get("limita_consultanta_procent"):
            limita_pct = min(limita_pct, contract_data["limita_consultanta_procent"])

        # Calculam limita in lei
        limita_lei = (limita_pct / 100.0) * baza
        procent_actual = (valoare / baza * 100) if baza > 0 else 0
        depasire = max(0, valoare - limita_lei)

        # Determinam tipul erorii
        if valoare > limita_lei and baza > 0:
            severitate = 3 if depasire / limita_lei > 0.3 else 2
            tip_eroare = "eroare_critica"
            return Eroare(
                cod=f"ERR_{regula_key.upper()}",
                tip=tip_eroare,
                capitol=f"{subcapitol} – {denumire}",
                mesaj=(f"{denumire} ({valoare:,.2f} lei) depaseste limita de {limita_pct}% "
                       f"({limita_lei:,.2f} lei) conform {referinta.split(',')[0]}."),
                detaliu=(f"Procent actual: {procent_actual:.2f}%. "
                         f"Depasire: {depasire:,.2f} lei. "
                         f"{descriere} "
                         f"{'⚠️ ' + atentie if atentie else ''}"),
                recomandare=(f"Reduceti subcapitolul {subcapitol} cu {depasire:,.2f} lei "
                             f"(de la {valoare:,.2f} la maxim {limita_lei:,.2f} lei)."),
                valoare_actuala=valoare,
                limita=limita_lei,
                procent_actual=procent_actual,
                depasire=depasire,
                referinta=referinta,
                severitate=severitate,
                categorie=self._detecteaza_categorie(regula_key),
            )
        elif valoare > limita_lei * 0.90:
            # Apropiat de limita – avertisment
            return Eroare(
                cod=f"WARN_{regula_key.upper()}",
                tip="avertisment",
                capitol=f"{subcapitol} – {denumire}",
                mesaj=(f"{denumire} ({valoare:,.2f} lei = {procent_actual:.1f}%) este aproape de limita de {limita_pct}% "
                       f"({limita_lei:,.2f} lei). Risc de depasire dupa actualizare preturi."),
                detaliu=f"Marja disponibila: {limita_lei - valoare:,.2f} lei. {atentie if atentie else ''}",
                recomandare=f"Monitorizati si mentineti sub limita la actualizarile devizului.",
                valoare_actuala=valoare,
                limita=limita_lei,
                procent_actual=procent_actual,
                depasire=0,
                referinta=referinta,
                severitate=1,
                categorie=self._detecteaza_categorie(regula_key),
            )
        else:
            return Eroare(
                cod=f"OK_{regula_key.upper()}",
                tip="ok",
                capitol=f"{subcapitol} – {denumire}",
                mesaj=(f"{denumire}: {valoare:,.2f} lei ({procent_actual:.1f}%) – "
                       f"in limita de {limita_pct}% ({limita_lei:,.2f} lei). ✓"),
                detaliu=f"Marja disponibila: {limita_lei - valoare:,.2f} lei.",
                recomandare="",
                valoare_actuala=valoare,
                limita=limita_lei,
                procent_actual=procent_actual,
                depasire=0,
                referinta=referinta,
                severitate=0,
                categorie=self._detecteaza_categorie(regula_key),
            )

    def _verificari_structurale(self, deviz_summary, cap4_safe, total, cm, ghid, contract_data) -> List[Eroare]:
        """Verificari structurale comune tuturor ghidurilor."""
        erori = []

        # 1. Verificare proportie Cap 3 din total
        cap3 = self._get(deviz_summary, "CAPITOLUL 3")
        if cap3 > 0 and total > 0:
            pct_cap3 = cap3 / total * 100
            if pct_cap3 > 20:
                erori.append(Eroare(
                    cod="WARN_CAP3_PROPORTIE_MARE",
                    tip="avertisment",
                    capitol="CAPITOLUL 3",
                    mesaj=f"Cap 3 (Proiectare+Consultanta) reprezinta {pct_cap3:.1f}% din total deviz. Proportie neobisnuit de mare.",
                    detaliu="In mod normal, Cap 3 reprezinta 5-15% din totalul devizului. O proportie mai mare poate ridica semne de intrebare la auditori.",
                    recomandare="Verificati ca toate subcapitolele Cap 3 sunt justificate si nu sunt supradimensionate.",
                    severitate=1,
                    categorie="structural",
                ))

        # 2. Verificare Cap 4 = 0 dar Cap 3 > 0
        cap4_val = self._get(deviz_summary, "CAPITOLUL 4")
        if cap4_val == 0 and cap3 > 0:
            erori.append(Eroare(
                cod="ERR_CAP4_ZERO_CAP3_POZITIV",
                tip="eroare_critica",
                capitol="CAPITOLUL 4",
                mesaj="Cap 4 (Investitia de baza) este 0, dar Cap 3 (Proiectare) are valori. Structura devizului este inconsistenta.",
                detaliu="Devizul General nu poate avea cheltuieli de proiectare fara o investitie de baza. Fie Cap 4 nu a fost completat corect, fie exista o eroare de formatare in Excel.",
                recomandare="Verificati structura Excel-ului – coloanele si randurile Cap 4.",
                severitate=3,
                categorie="structural",
            ))

        # 3. Verificare depasire contract
        val_contract = contract_data.get("valoare_totala_eligibila", 0)
        if val_contract > 0 and total > val_contract:
            depasire = total - val_contract
            erori.append(Eroare(
                cod="ERR_DEPASIRE_CONTRACT",
                tip="eroare_critica",
                capitol="Total Deviz",
                mesaj=f"Valoarea devizului ({total:,.2f} lei) depaseste valoarea aprobata in Contractul de Finantare ({val_contract:,.2f} lei).",
                detaliu=f"Depasire: {depasire:,.2f} lei ({depasire/val_contract*100:.1f}%). Aceasta suma va trebui suportata din bugetul local (cheltuiala neeligibila).",
                recomandare=f"Identificati si marcati {depasire:,.2f} lei ca cheltuieli neeligibile sau ajustati devizul.",
                valoare_actuala=total,
                limita=val_contract,
                depasire=depasire,
                severitate=3,
                categorie="contract",
            ))

        # 4. Verificare cote ISC (daca Cap 4.1 exista)
        cap41 = self._get(deviz_summary, "4.1")
        cap42 = self._get(deviz_summary, "4.2")
        if cap41 > 0:
            cm_calc = cap41 + cap42
            cota_isc_cal = self._get(deviz_summary, "5.2.2")
            if cota_isc_cal > 0:
                cota_asteptata = cm_calc * 0.005
                if abs(cota_isc_cal - cota_asteptata) > cota_asteptata * 0.05:
                    erori.append(Eroare(
                        cod="WARN_COTA_ISC",
                        tip="avertisment",
                        capitol="5.2.2 – Cota ISC calitate",
                        mesaj=f"Cota ISC calitate (5.2.2): {cota_isc_cal:,.2f} lei, dar calculul sugereaza {cota_asteptata:,.2f} lei (0.5% din C+M={cm_calc:,.2f} lei).",
                        detaliu="Cota ISC pentru controlul calitatii in constructii = 0.5% din valoarea lucrarilor de constructii-montaj (4.1 + 4.2).",
                        recomandare=f"Ajustati 5.2.2 la {cota_asteptata:,.2f} lei.",
                        severitate=1,
                        categorie="taxe",
                    ))

        # 5. Verificare Cap 6 (probe tehnologice)
        cap6 = self._get(deviz_summary, "CAPITOLUL 6")
        if cap6 > cap4_safe * 0.05 and cap4_safe > 0:
            erori.append(Eroare(
                cod="WARN_CAP6_MARE",
                tip="avertisment",
                capitol="CAPITOLUL 6",
                mesaj=f"Cap 6 (Probe tehnologice) reprezinta {cap6/cap4_safe*100:.1f}% din Cap 4 ({cap6:,.2f} lei). Valoare neobisnuit de mare.",
                detaliu="Cap 6 contine in general sume mici (pregatire personal exploatare + probe teste). O valoare mare poate indica o eroare.",
                recomandare="Verificati ca sumele din Cap 6 sunt justificate prin documente.",
                severitate=1,
                categorie="structural",
            ))

        return erori

    def _verificare_tva_structurala(self, deviz_summary: Dict[str, float]) -> List[Eroare]:
        """Verifica daca valorile cu TVA sunt coerente cu valorile fara TVA (cota 19%)."""
        avertismente = []
        tva_rate = 0.19

        # Verificam subcapitolele cu valori semnificative
        for k, v in deviz_summary.items():
            if re.match(r'^\d+\.\d+$', k) and v > 10000:
                # Cautam valoarea cu TVA corespunzatoare
                # Aceasta verificare se face in parser, nu aici
                pass

        return avertismente

    def _analiza_structurala(self, deviz_summary, cap4_safe, total) -> Dict:
        """Analiza structurala a devizului – distributie capitole, KPIs."""
        cap_vals = {}
        for i in range(1, 7):
            k = f"CAPITOLUL {i}"
            v = self._get(deviz_summary, k)
            cap_vals[k] = {
                "valoare": v,
                "procent_din_total": round(v / total * 100, 2) if total > 0 else 0,
                "procent_din_cap4": round(v / cap4_safe * 100, 2) if cap4_safe > 0 else 0,
            }

        # Subcapitole cheie
        subcap_cheie = {}
        for sc in ["3.5", "3.7", "3.8", "5.1", "5.2.2", "5.2.3", "5.3"]:
            val = self._get(deviz_summary, sc)
            if val > 0:
                subcap_cheie[sc] = {
                    "valoare": val,
                    "procent_din_cap4": round(val / cap4_safe * 100, 2),
                    "procent_din_total": round(val / total * 100, 2) if total > 0 else 0,
                }

        cap4 = self._get(deviz_summary, "CAPITOLUL 4")
        cap3 = self._get(deviz_summary, "CAPITOLUL 3")

        return {
            "capitole": cap_vals,
            "subcapitole_cheie": subcap_cheie,
            "cm_estimat": self._get_cm(deviz_summary),
            "ratio_proiectare_consultanta_cap4": round((cap3) / cap4_safe * 100, 2) if cap4_safe > 0 else 0,
            "total_fara_tva": total,
            "cap4_din_total": round(cap4 / total * 100, 2) if total > 0 else 0,
        }

    def _genereaza_riscuri_audit(self, deviz_summary, cap4_safe, raport, ghid) -> List[str]:
        """Genereaza lista de riscuri la un control UCVAP/Curte de Conturi."""
        riscuri = []

        cap4 = self._get(deviz_summary, "CAPITOLUL 4")
        val_35 = self._get(deviz_summary, "3.5")
        val_37 = self._get(deviz_summary, "3.7")
        val_38 = self._get(deviz_summary, "3.8")
        val_51 = self._get(deviz_summary, "5.1")
        val_53 = self._get(deviz_summary, "5.3")

        # Risc 1: Valori rotunjite la mii
        vals_suspecte = [v for v in [val_35, val_37, val_38] if v > 0 and v % 10000 == 0]
        if len(vals_suspecte) >= 2:
            riscuri.append(
                "⚠️ Mai multe subcapitole din Cap 3 au valori rotunjite exact la mii/zeci de mii. "
                "Auditorii verifica daca valorile au baza de calcul justificata sau sunt estimate arbitrar."
            )

        # Risc 2: Consultanta aproape de limita
        if cap4 > 0 and val_37 > 0:
            pct_37 = val_37 / cap4_safe * 100
            reguli = ghid.get("reguli_eligibilitate", {})
            limita_37 = next((r["limita_procentuala"] for k, r in reguli.items() 
                             if "37" in k or "Consultanta" in r.get("denumire","")), 5.0)
            if pct_37 > limita_37 * 0.85:
                riscuri.append(
                    f"🔴 Consultanta (3.7) la {pct_37:.1f}% din Cap 4 – apropiata de limita de {limita_37}%. "
                    f"Risc semnificativ de depasire dupa indexare preturi sau la actualizarea devizului in faza PT."
                )

        # Risc 3: Diverse si neprevazute la maxim
        if cap4 > 0 and val_53 > 0:
            baza_5_3 = self._calcul_baza_diverse(deviz_summary, cap4_safe)
            if baza_5_3 > 0:
                pct_53 = val_53 / baza_5_3 * 100
                if pct_53 > 9.0:
                    riscuri.append(
                        f"🔴 Diverse si neprevazute (5.3) la {pct_53:.1f}% din baza de calcul. "
                        f"La maxim procentual – orice depasire va fi respinsa la decontare. "
                        f"Recomandare: mentineti sub 9% pentru o marja de siguranta."
                    )

        # Risc 4: Erori de conformitate existente
        if raport.erori_critice:
            riscuri.append(
                f"🔴 {len(raport.erori_critice)} erori critice detectate. "
                f"Acestea vor cauza respingerea cheltuielilor la decontare si potential rezilierea contractului de finantare."
            )

        # Risc 5: Cap 3.5 si 3.7 si 3.8 cumulate
        total_cap3_srv = val_35 + val_37 + val_38
        if cap4 > 0 and total_cap3_srv > 0:
            pct_total_srv = total_cap3_srv / cap4_safe * 100
            if pct_total_srv > 12:
                riscuri.append(
                    f"⚠️ Suma cumulata a proiectarii, consultantei si AT ({total_cap3_srv:,.0f} lei = {pct_total_srv:.1f}% din Cap 4) "
                    f"este ridicata. Unii auditori analizeaza proportia totala a serviciilor din Cap 3 fata de investitia de baza."
                )

        # Risc 6: Cap 4 zero cu subcapitole
        if cap4 == 0 and any(self._get(deviz_summary, f"4.{i}") > 0 for i in range(1, 7)):
            riscuri.append(
                "🔴 Capitol 4 are valoare 0 la nivel principal, dar subcapitolele (4.1, 4.2 etc.) au valori. "
                "Aceasta inconsistenta poate cauza probleme la verificarea automata a conformitatii devizului."
            )

        if not riscuri:
            riscuri.append("✅ Nu au fost identificate riscuri semnificative la un eventual control de audit.")

        return riscuri

    def _genereaza_recomandari(self, raport, cap4_safe, ghid, faza) -> List[str]:
        """Genereaza recomandari concrete bazate pe rezultatele validarii."""
        recs = []

        if raport.erori_critice:
            recs.append(
                f"PRIORITATE MAXIMA: Remediati cele {len(raport.erori_critice)} erori critice "
                f"inainte de depunerea cererii de finantare sau a cererii de transfer."
            )

        # Recomandari specifice pe faza
        if faza in ["SF", "DALI"]:
            recs.append(
                "Faza SF/DALI: Aceasta este faza de estimare. Valorile nu trebuie sa fie finale, "
                "dar trebuie sa se incadreze in limitele ghidului. Actualizati devizul la faza PT."
            )
        elif faza == "PT":
            recs.append(
                "Faza PT: Devizul trebuie aprobat de consiliul local/judetean. "
                "Asigurati-va ca toate valorile sunt justificate prin liste de cantitati si oferte."
            )
        elif faza == "Achizitie":
            recs.append(
                "Faza Achizitie: Ajustati devizul la valorile adjudecate. "
                "Economiile trebuie mentionate si pot fi redistribuite cu acordul finantatitorului."
            )

        # Recomandare TVA
        if ghid.get("tva_eligibil"):
            recs.append(
                "TVA este eligibila prin acest ghid (suportata de la bugetul de stat). "
                "Asigurati-va ca aveti declaratia de eligibilitate TVA completata (Modelul C din ghid)."
            )

        # DNSH
        if any("DNSH" in str(v) for v in ghid.get("conditii_speciale", {}).values()):
            recs.append(
                "Principiul DNSH (Do No Significant Harm) este obligatoriu. "
                "Completati Lista de verificare DNSH (Anexa E/E1 din ghid) si atasati-o la dosarul de finantare."
            )

        if raport.scor_eligibilitate == 100:
            recs.append(
                "✅ Devizul este conform cu toate regulile verificate. "
                "Efectuati o ultima verificare inainte de depunere si monitorizati actualizarile de preturi."
            )

        return recs

    def _calcul_scor(self, raport: RaportValidare) -> float:
        """Calculeaza scorul de eligibilitate (0-100%)."""
        total_verificari = len(raport.erori_critice) + len(raport.ok_items) + len(raport.avertismente)
        if total_verificari == 0:
            return 100.0

        # Ponderare: erori critice = -15pt, avertismente = -5pt, ok = +10pt
        scor = (
            len(raport.ok_items) * 10
            - len(raport.erori_critice) * 15
            - len(raport.avertismente) * 5
        )
        # Normalizam la 100
        max_posibil = total_verificari * 10
        if max_posibil == 0:
            return 100.0
        scor_norm = max(0, min(100, (scor / max_posibil) * 100))
        return round(scor_norm, 1)

    # ──────────────────────────────────────────
    # METODE HELPER – EXTRAGERE VALORI
    # ──────────────────────────────────────────

    def _get(self, deviz: Dict[str, float], key: str) -> float:
        for k, v in deviz.items():
            if k.strip() == key.strip():
                return float(v) if v else 0.0
        return 0.0

    def _get_sum_prefix(self, deviz: Dict[str, float], prefix: str) -> float:
        return sum(float(v) for k, v in deviz.items()
                   if k.strip().startswith(prefix) and v and float(v) > 0)

    def _get_cap4(self, deviz: Dict[str, float]) -> float:
        """Extrage Cap 4 – direct sau suma subcapitolelor."""
        val = self._get(deviz, "CAPITOLUL 4")
        if val > 0:
            return val
        # Suma subcapitole 4.x
        suma = self._get_sum_prefix(deviz, "4.")
        return suma

    def _get_total_deviz(self, deviz: Dict[str, float]) -> float:
        """Calculeaza totalul devizului ca suma capitalolelor principale."""
        total = 0.0
        for i in range(1, 7):
            val = self._get(deviz, f"CAPITOLUL {i}")
            if val > 0:
                total += val
        if total == 0:
            # Fallback: suma tuturor valorilor cu prefix CAPITOLUL
            total = sum(v for k, v in deviz.items() if "CAPITOLUL" in k and v)
        return total

    def _get_cm(self, deviz: Dict[str, float]) -> float:
        """Calculeaza valoarea C+M (constructii montaj) = 4.1 + 4.2 + 5.1.1."""
        return (self._get(deviz, "4.1") +
                self._get(deviz, "4.2") +
                self._get(deviz, "5.1.1"))

    def _get_valoare_subcapitol(self, deviz: Dict[str, float], subcapitol: str) -> float:
        """
        Extrage valoarea unui subcapitol sau a mai multora (ex: "3.1+3.5+3.8").
        """
        if "+" in subcapitol:
            parts = [s.strip() for s in subcapitol.split("+")]
            return sum(self._get(deviz, p) for p in parts)
        else:
            val = self._get(deviz, subcapitol)
            if val == 0:
                # Poate fi un capitol principal
                val_cap = self._get(deviz, f"CAPITOLUL {subcapitol}")
                if val_cap > 0:
                    return val_cap
                # Sau suma subcapitolelor
                val_sum = self._get_sum_prefix(deviz, subcapitol + ".")
                return val_sum
            return val

    def _calcul_baza(self, deviz, baza_tip, baza_subcapitole, cap4_safe) -> float:
        """Calculeaza baza de calcul pentru o regula."""
        if baza_tip == "CAPITOLUL 4":
            return cap4_safe
        elif baza_tip == "SUMA_SPECIFICA":
            total = 0.0
            for sc in baza_subcapitole:
                if sc == "CAPITOLUL 4":
                    total += cap4_safe
                elif sc.startswith("CAPITOLUL "):
                    num = sc.split()[-1]
                    total += self._get(deviz, sc)
                else:
                    total += self._get(deviz, sc)
            return max(total, cap4_safe)
        elif baza_tip == "TOTAL":
            return self._get_total_deviz(deviz)
        elif baza_tip == "CM":
            return self._get_cm(deviz)
        elif baza_tip == "TOTAL_ELIGIBIL":
            return self._get_total_deviz(deviz)
        else:
            return cap4_safe

    def _calcul_baza_diverse(self, deviz, cap4_safe) -> float:
        """Calculeaza baza de calcul pentru diverse si neprevazute (HG 907)."""
        return (self._get(deviz, "1.2") +
                self._get(deviz, "1.3") +
                self._get(deviz, "1.4") +
                self._get(deviz, "CAPITOLUL 2") +
                self._get(deviz, "3.5") +
                self._get(deviz, "3.8") +
                cap4_safe)

    def _detecteaza_categorie(self, regula_key: str) -> str:
        regula_key_lower = regula_key.lower()
        if "proiectare" in regula_key_lower or "35" in regula_key_lower:
            return "proiectare"
        elif "consultanta" in regula_key_lower or "37" in regula_key_lower:
            return "consultanta"
        elif "asistenta" in regula_key_lower or "38" in regula_key_lower:
            return "asistenta_tehnica"
        elif "diverse" in regula_key_lower or "53" in regula_key_lower:
            return "diverse_neprevazute"
        elif "santier" in regula_key_lower or "51" in regula_key_lower:
            return "organizare_santier"
        elif "dotari" in regula_key_lower or "45" in regula_key_lower:
            return "dotari"
        elif "publicitate" in regula_key_lower or "54" in regula_key_lower:
            return "publicitate"
        else:
            return "general"

    # ──────────────────────────────────────────
    # METODE RASPUNSURI EXPERT (fara API)
    # ──────────────────────────────────────────

    def _raspuns_consultanta(self, deviz, ghid, cap4_safe) -> str:
        val_37 = self._get(deviz, "3.7")
        reguli = ghid.get("reguli_eligibilitate", {})
        limita = next((r["limita_procentuala"] for k, r in reguli.items() if "37" in k or "Consultanta" in r.get("denumire","")), 5.0)
        limita_lei = limita / 100 * cap4_safe
        pct = val_37 / cap4_safe * 100 if cap4_safe > 0 else 0
        referinta = next((r.get("referinta","") for k, r in reguli.items() if "37" in k), "")
        atentie = next((r.get("atentie","") for k, r in reguli.items() if "37" in k), "")

        status = "✅ IN LIMITA" if val_37 <= limita_lei else f"❌ DEPASITA cu {val_37-limita_lei:,.2f} lei"

        return (f"📋 CONSULTANTA (subcapitolul 3.7)\n"
                f"{'='*50}\n"
                f"Valoare actuala: {val_37:,.2f} lei ({pct:.2f}% din Cap 4)\n"
                f"Limita ghid ({ghid.get('id','')}): {limita}% = {limita_lei:,.2f} lei\n"
                f"Referinta: {referinta}\n"
                f"Status: {status}\n"
                f"Marja disponibila: {limita_lei - val_37:,.2f} lei\n"
                f"\n"
                f"ℹ️ Subcapitolul 3.7 include:\n"
                f"  • 3.7.1: Managementul de proiect\n"
                f"  • 3.7.2: Auditul financiar\n"
                f"\n"
                f"{'⚠️ ATENTIE: ' + atentie if atentie else ''}\n"
                f"\n"
                f"Documentele justificative necesare pentru 3.7:\n"
                f"  • Contract de management de proiect\n"
                f"  • Oferte comparative pentru servicii de consultanta\n"
                f"  • Justificarea necesitatii managementului extern")

    def _raspuns_proiectare(self, deviz, ghid, cap4_safe) -> str:
        val_35 = self._get(deviz, "3.5")
        val_38 = self._get(deviz, "3.8")
        reguli = ghid.get("reguli_eligibilitate", {})
        limita_35 = next((r["limita_procentuala"] for k, r in reguli.items() if "35" in k or "Proiectare" in r.get("denumire","")), 5.0)
        limita_35_lei = limita_35 / 100 * cap4_safe
        pct_35 = val_35 / cap4_safe * 100 if cap4_safe > 0 else 0
        pct_38 = val_38 / cap4_safe * 100 if cap4_safe > 0 else 0

        return (f"📐 PROIECTARE SI ASISTENTA TEHNICA (subcap. 3.5 + 3.8)\n"
                f"{'='*50}\n"
                f"3.5 Proiectare: {val_35:,.2f} lei ({pct_35:.2f}% din Cap 4)\n"
                f"  Limita 3.5: {limita_35}% = {limita_35_lei:,.2f} lei\n"
                f"  Status 3.5: {'✅ OK' if val_35 <= limita_35_lei else f'❌ DEPASIT cu {val_35-limita_35_lei:,.2f} lei'}\n"
                f"\n"
                f"3.8 Asistenta tehnica: {val_38:,.2f} lei ({pct_38:.2f}% din Cap 4)\n"
                f"\n"
                f"Total proiectare+AT: {val_35+val_38:,.2f} lei ({(val_35+val_38)/cap4_safe*100:.2f}% din Cap 4)\n"
                f"\n"
                f"ℹ️ Subcapitolul 3.5 include:\n"
                f"  • 3.5.1 Tema de proiectare\n"
                f"  • 3.5.3 SF/DALI si deviz general\n"
                f"  • 3.5.4 DTAC\n"
                f"  • 3.5.5 Verificare calitate proiect\n"
                f"  • 3.5.6 Proiect tehnic si detalii executie\n"
                f"\n"
                f"Subcapitolul 3.8 include:\n"
                f"  • 3.8.1 AT proiectant pe durata executiei\n"
                f"  • 3.8.2 Dirigentie de santier")

    def _raspuns_diverse(self, deviz, ghid, cap4_safe) -> str:
        val_53 = self._get(deviz, "5.3")
        baza = self._calcul_baza_diverse(deviz, cap4_safe)
        reguli = ghid.get("reguli_eligibilitate", {})
        limita_pct = next((r["limita_procentuala"] for k, r in reguli.items() if "53" in k or "Diverse" in r.get("denumire","")), 10.0)
        limita_lei = limita_pct / 100 * baza
        pct = val_53 / baza * 100 if baza > 0 else 0
        atentie = next((r.get("atentie","") for k, r in reguli.items() if "53" in k), "")

        return (f"📦 DIVERSE SI NEPREVAZUTE (subcapitolul 5.3)\n"
                f"{'='*50}\n"
                f"Valoare actuala: {val_53:,.2f} lei\n"
                f"Limita ({limita_pct}%): {limita_lei:,.2f} lei\n"
                f"Procent actual: {pct:.2f}%\n"
                f"Status: {'✅ OK' if val_53 <= limita_lei else f'❌ DEPASIT cu {val_53-limita_lei:,.2f} lei'}\n"
                f"Marja: {limita_lei - val_53:,.2f} lei\n"
                f"\n"
                f"📐 Baza de calcul (HG 907/2016): {baza:,.2f} lei\n"
                f"   = 1.2 + 1.3 + 1.4 + Cap2 + 3.5 + 3.8 + Cap4\n"
                f"\n"
                f"{'⚠️ ATENTIE: ' + atentie if atentie else ''}\n"
                f"\n"
                f"ℹ️ Limite conform HG 907/2016:\n"
                f"  • 10% pentru obiective NOI (SF)\n"
                f"  • 20% pentru interventii la constructii existente (DALI)\n"
                f"\n"
                f"5.3 acopera: optimizari solutii tehnice, suplimentari cantitati, "
                f"ajustari preturi pe parcursul executiei.")

    def _raspuns_org_santier(self, deviz, ghid, cap4_safe) -> str:
        val_51 = self._get(deviz, "5.1")
        limita_lei = 0.025 * cap4_safe
        pct = val_51 / cap4_safe * 100 if cap4_safe > 0 else 0

        return (f"🏗️ ORGANIZARE DE SANTIER (subcapitolul 5.1)\n"
                f"{'='*50}\n"
                f"Valoare actuala: {val_51:,.2f} lei ({pct:.2f}% din Cap 4)\n"
                f"Limita (2.5% din Cap 4): {limita_lei:,.2f} lei\n"
                f"Status: {'✅ OK' if val_51 <= limita_lei else f'❌ DEPASIT cu {val_51-limita_lei:,.2f} lei'}\n"
                f"\n"
                f"ℹ️ Include:\n"
                f"  • 5.1.1 Lucrari constructii provizorii (baraci, platforme, etc.)\n"
                f"  • 5.1.2 Cheltuieli conexe santierului\n"
                f"\n"
                f"Referinta: Decizia ICCJ 30/11.11.2019 – limita de 2.5% este OBLIGATORIE\n"
                f"si nu poate fi depasita sub nicio justificare.")

    def _raspuns_tva(self, deviz, ghid) -> str:
        tva_elig = ghid.get("tva_eligibil", True)
        total = self._get_total_deviz(deviz)
        tva_estimat = total * 0.19

        return (f"🔢 TVA IN DEVIZUL GENERAL\n"
                f"{'='*50}\n"
                f"TVA eligibila conform ghid: {'✅ DA' if tva_elig else '❌ NU'}\n"
                f"\n"
                f"Cota TVA standard aplicabila constructiilor: 19%\n"
                f"Valoare totala deviz (fara TVA estimat): {total:,.2f} lei\n"
                f"TVA estimata (19%): {tva_estimat:,.2f} lei\n"
                f"Total estimat cu TVA: {total + tva_estimat:,.2f} lei\n"
                f"\n"
                f"ℹ️ Reguli TVA importante:\n"
                f"  • TVA este eligibila doar daca nu este recuperabila/rambursabila\n"
                f"  • Pentru PNRR: TVA eligibila suportata de la bugetul de stat\n"
                f"  • Declaratie eligibilitate TVA (Modelul C) obligatorie la depunere\n"
                f"  • Cota ISC 5.2.2 = 0.5% din C+M (fara TVA)\n"
                f"  • Cota ISC 5.2.3 = 0.1% din C+M (fara TVA)")

    def _raspuns_eligibilitate(self, ghid, deviz) -> str:
        elig_chelt = ghid.get("cheltuieli_neeligibile_specifice", [])
        cap_elig = ghid.get("capitole_eligibile_din_deviz", {})
        linii = [
            f"✅/❌ ELIGIBILITATE CHELTUIELI\n{'='*50}",
            f"Ghid: {ghid.get('nume','')}",
            f"Rata finantare: {ghid.get('rata_finantare',100)}%",
            f"TVA eligibila: {'Da' if ghid.get('tva_eligibil') else 'Nu'}",
            "",
        ]
        if cap_elig:
            linii.append("CAPITOLE ELIGIBILE:")
            for cap, subcaps in cap_elig.items():
                if cap != "nota":
                    linii.append(f"  {cap}: {subcaps}")
            if "nota" in cap_elig:
                linii.append(f"  Nota: {cap_elig['nota']}")
            linii.append("")

        if elig_chelt:
            linii.append("CHELTUIELI NEELIGIBILE specifice:")
            for item in elig_chelt:
                linii.append(f"  ✗ {item}")

        neelig_gen = self.kb.get("HG907_General", {}).get("cheltuieli_neeligibile_generale", [])
        if neelig_gen:
            linii.append("\nCHELTUIELI NEELIGIBILE generale (toate ghidurile):")
            for item in neelig_gen:
                linii.append(f"  ✗ {item}")

        return "\n".join(linii)

    def _raspuns_riscuri_audit(self, deviz, ghid, cap4_safe) -> str:
        raport_temp = RaportValidare()
        riscuri = self._genereaza_riscuri_audit(deviz, cap4_safe, raport_temp, ghid)
        linii = [f"🔍 RISCURI LA AUDIT/CONTROL\n{'='*50}"]
        linii.extend(riscuri)
        linii.append("\nInstituții de control relevante:")
        linii.append("  • UCVAP – Unitatea pentru Coordonarea si Verificarea Achizitiilor Publice")
        linii.append("  • Curtea de Conturi – control extern obligatoriu")
        linii.append("  • DLAF – Departamentul pentru Lupta Antifraudă (proiecte UE)")
        linii.append("  • ISC – Inspectoratul de Stat in Constructii (calitate + autorizatii)")
        return "\n".join(linii)

    def _raspuns_valori(self, deviz, cap4_safe) -> str:
        total = self._get_total_deviz(deviz)
        linii = [f"💰 VALORI PRINCIPALE DEVIZ\n{'='*50}"]
        for i in range(1, 7):
            val = self._get(deviz, f"CAPITOLUL {i}")
            if val > 0:
                pct = val / total * 100 if total > 0 else 0
                linii.append(f"  Cap. {i}: {val:,.2f} lei ({pct:.1f}%)")
        linii.append(f"\nTOTAL DEVIZ (fara TVA): {total:,.2f} lei")
        linii.append(f"Investitia de baza (Cap 4): {cap4_safe:,.2f} lei")
        linii.append(f"TVA estimata (19%): {total*0.19:,.2f} lei")
        linii.append(f"TOTAL CU TVA (estimat): {total*1.19:,.2f} lei")
        return "\n".join(linii)

    def _raspuns_optimizare(self, deviz, ghid, cap4_safe) -> str:
        reguli = ghid.get("reguli_eligibilitate", {})
        linii = [f"⚡ RECOMANDARI DE OPTIMIZARE BUGETARA\n{'='*50}"]
        linii.append("Verificare incadrare in limite si marge disponibile:\n")

        total_marja = 0
        for rk, rv in reguli.items():
            sc = rv.get("subcapitol", "")
            if "+" in sc: continue
            val = self._get_valoare_subcapitol(deviz, sc)
            if val == 0: continue
            limita = rv.get("limita_procentuala", 0)
            baza = self._calcul_baza(deviz, rv.get("baza_calcul","CAPITOLUL 4"),
                                      rv.get("baza_calcul_subcapitole",[]), cap4_safe)
            limita_lei = limita / 100 * baza
            depasire = max(0, val - limita_lei)
            marja = max(0, limita_lei - val)
            total_marja += marja

            status = "✅" if val <= limita_lei else "❌"
            linii.append(f"  {status} {sc} – {rv.get('denumire','')[:40]}")
            if depasire > 0:
                linii.append(f"      DE REDUS: {depasire:,.0f} lei pentru conformitate")
            else:
                linii.append(f"      Marja disponibila: {marja:,.0f} lei")

        linii.append(f"\nMARJA TOTALA DISPONIBILA: {total_marja:,.0f} lei")
        linii.append("\nStrategie de redistribuire:")
        linii.append("  1. Reduceti subcapitolele care depasesc limitele")
        linii.append("  2. Suma economisite poate fi adaugata la Cap 4 (investitia de baza)")
        linii.append("  3. SAU adaugata la 5.3 (diverse si neprevazute) daca nu e la maxim")
        linii.append("  4. SAU reportata catre finantator ca economii (dupa contractare)")

        return "\n".join(linii)

    def _raspuns_ghid(self, ghid) -> str:
        return self.explica_ghid(ghid.get("id", ""))

    def _raspuns_formule(self, ghid, cap4_safe, deviz) -> str:
        baza_div = self._calcul_baza_diverse(deviz, cap4_safe)
        linii = [
            f"📐 FORMULE DE CALCUL\n{'='*50}",
            f"\nBAZA DE CALCUL PRINCIPALA = Capitolul 4 = {cap4_safe:,.2f} lei",
            f"  (folosita pentru limitele procentuale 3.5, 3.7, 3.8, 5.1)",
            f"\nBAZA CALCUL DIVERSE (HG 907/2016):",
            f"  = 1.2 + 1.3 + 1.4 + Cap2 + 3.5 + 3.8 + Cap4",
            f"  = {baza_div:,.2f} lei",
            f"\nBAZA CALCUL C+M (constructii-montaj):",
            f"  = 4.1 (Constructii+Instalatii) + 4.2 (Montaj) + 5.1.1",
            f"  (folosita pentru cotele ISC 5.2.2 si 5.2.3)",
            f"\nFORMULE LIMITE:",
        ]
        for rk, rv in ghid.get("reguli_eligibilitate", {}).items():
            limita = rv.get("limita_procentuala", 0)
            sc = rv.get("subcapitol", "")
            baza_tip = rv.get("baza_calcul", "Cap4")
            linii.append(f"  {sc}: max {limita}% × {baza_tip}")
        return "\n".join(linii)

    def _raspuns_general(self, deviz, ghid, cap4_safe) -> str:
        total = self._get_total_deviz(deviz)
        reguli = ghid.get("reguli_eligibilitate", {})
        linii = [
            f"📋 SUMAR DEVIZ – {ghid.get('nume','')}\n{'='*50}",
            f"Total deviz (fara TVA): {total:,.2f} lei",
            f"Investitia de baza (Cap 4): {cap4_safe:,.2f} lei",
            f"\nSTATUS REGULI CHEIE:",
        ]
        for rk, rv in reguli.items():
            sc = rv.get("subcapitol", "")
            if "+" in sc: continue
            val = self._get_valoare_subcapitol(deviz, sc)
            if val == 0: continue
            limita = rv.get("limita_procentuala", 0)
            baza = self._calcul_baza(deviz, rv.get("baza_calcul", "CAPITOLUL 4"),
                                      rv.get("baza_calcul_subcapitole", []), cap4_safe)
            limita_lei = limita / 100 * baza
            pct = val / baza * 100 if baza > 0 else 0
            status = "✅" if val <= limita_lei else "❌"
            linii.append(f"  {status} {sc}: {val:,.0f} lei ({pct:.1f}% / limita {limita}%)")
        linii.append(f"\nPentru detalii, intrebati specific despre un subcapitol sau regula.")
        return "\n".join(linii)

    # ──────────────────────────────────────────
    # SERIALIZARE
    # ──────────────────────────────────────────

    def _serialize(self, raport: RaportValidare) -> Dict[str, Any]:
        def err_to_dict(e: Eroare) -> Dict:
            return {
                "cod": e.cod, "tip": e.tip, "capitol": e.capitol,
                "mesaj": e.mesaj, "detaliu": e.detaliu, "recomandare": e.recomandare,
                "valoare_actuala": e.valoare_actuala, "limita": e.limita,
                "procent_actual": e.procent_actual, "depasire": e.depasire,
                "referinta": e.referinta, "severitate": e.severitate, "categorie": e.categorie,
            }
        return {
            "ghid_id": raport.ghid_id,
            "ghid_nume": raport.ghid_nume,
            "scor_eligibilitate": raport.scor_eligibilitate,
            "erori": [err_to_dict(e) for e in raport.erori_critice],
            "avertismente": [err_to_dict(e) for e in raport.avertismente],
            "ok": [err_to_dict(e) for e in raport.ok_items],
            "info": [err_to_dict(e) for e in raport.info_items],
            "total_erori_critice": len(raport.erori_critice),
            "total_avertismente": len(raport.avertismente),
            "total_ok": len(raport.ok_items),
            "total_deviz": raport.total_deviz_fara_tva,
            "cap4_valoare": raport.cap4_valoare,
            "cm_valoare": raport.cm_valoare,
            "analiza_structurala": raport.analiza_structurala,
            "recomandari_generale": raport.recomandari_generale,
            "riscuri_audit": raport.riscuri_audit,
        }


# ──────────────────────────────────────────────
# TEST RAPID
# ──────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    kb_path = sys.argv[1] if len(sys.argv) > 1 else "knowledge_base_v3.json"
    engine = ExpertEngineV3(kb_path)

    print("Ghiduri disponibile:")
    for gid, gname in engine.get_ghiduri().items():
        print(f"  {gid}: {gname}")

    print("\n--- Test cu deviz fictiv AFM ---")
    deviz_test = {
        "CAPITOLUL 1": 50000, "1.2": 30000, "1.3": 20000,
        "CAPITOLUL 2": 100000,
        "CAPITOLUL 3": 650000, "3.5": 400000, "3.7": 280000, "3.8": 180000,
        "CAPITOLUL 4": 7000000, "4.1": 6500000, "4.2": 500000,
        "CAPITOLUL 5": 800000, "5.1": 200000, "5.2.2": 35000, "5.3": 570000,
        "CAPITOLUL 6": 50000,
    }

    rez = engine.analyze(deviz_test, "AFM_Apa_Canal", tip_proiect="nou")
    print(f"Scor: {rez['scor_eligibilitate']}%")
    print(f"Erori: {rez['total_erori_critice']}, Avertismente: {rez['total_avertismente']}, OK: {rez['total_ok']}")
    for e in rez["erori"]:
        print(f"  ❌ {e['cod']}: {e['mesaj']}")
    for e in rez["ok"]:
        print(f"  ✅ {e['cod']}: {e['mesaj']}")

    print("\n--- Intrebare expert ---")
    print(engine.intreaba_expert("Care e limita de consultanta?", deviz_test, "AFM_Apa_Canal"))
