"""
Financial Audit and Lifecycle Management Platform
for General Estimates (Devize Generale conform HG 907/2016)

Production-ready Streamlit application with:
  - High-contrast SaaS-like Dashboard UI
  - PDF/Excel parsing engine (pdfplumber, openpyxl)
  - Hybrid VAT Engine (19% / 21% mixed mode)
  - Deep Audit Engine (BS+BL math, contractual, PNCCRS, HG 907)
  - Diffing Engine (cost evolution with outer merge)
  - Automated Excel reporting

ALL financial calculations use decimal.Decimal — NEVER float.
"""

import streamlit as st

# ──────────────────────────────────────────────
# PAGE CONFIG — must be first Streamlit call
# ──────────────────────────────────────────────
st.set_page_config(
    page_title="Devize Audit Platform — HG 907/2016",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

from decimal import Decimal
from typing import Optional

import pandas as pd

from modules.decimal_utils import to_decimal, q, fmt_lei, fmt_lei_full, ZERO, VAT_19, VAT_21
from modules.models import DevizGeneral, AuditAlert
from modules.parser_engine import parse_document
from modules.vat_engine import build_vat_dataframe, recalculate_vat, get_vat_summary
from modules.audit_engine import run_full_audit
from modules.diffing_engine import build_comparison_df, style_diff_dataframe
from modules.report_engine import generate_audit_report

# ──────────────────────────────────────────────
# CUSTOM CSS — High-contrast light theme
# ──────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&family=JetBrains+Mono:wght@400;500;700&display=swap');

:root {
  --bg:        #F8FAFC;
  --card-bg:   #FFFFFF;
  --navy:      #0F172A;
  --navy-2:    #1E293B;
  --slate-3:   #334155;
  --slate-4:   #475569;
  --slate-5:   #64748B;
  --slate-6:   #94A3B8;
  --border:    #E2E8F0;
  --border-2:  #CBD5E1;
  --indigo:    #4F46E5;
  --indigo-l:  #6366F1;
  --indigo-bg: rgba(79,70,229,.06);
  --green:     #059669;
  --green-bg:  rgba(5,150,105,.06);
  --amber:     #D97706;
  --amber-bg:  rgba(217,119,6,.06);
  --red:       #DC2626;
  --red-bg:    rgba(220,38,38,.06);
  --sky:       #0284C7;
  --sky-bg:    rgba(2,132,199,.06);
  --radius:    10px;
}

html, body, [data-testid="stAppViewContainer"], [data-testid="stApp"] {
  background: var(--bg) !important;
  font-family: 'Inter', -apple-system, sans-serif !important;
  color: var(--navy) !important;
}

/* Hide Streamlit branding */
#MainMenu, footer, header, [data-testid="stToolbar"] {
  visibility: hidden !important; height: 0 !important; position: absolute !important;
}

/* Sidebar */
[data-testid="stSidebar"] {
  background: var(--card-bg) !important;
  border-right: 1px solid var(--border) !important;
}
[data-testid="stSidebar"] * { color: var(--navy) !important; }
section[data-testid="stSidebar"] > div { padding-top: 1rem !important; }

/* Typography */
h1, h2, h3, h4 { font-family: 'Inter', sans-serif !important; letter-spacing: -0.02em; color: var(--navy) !important; }
p, span, div, label { color: var(--slate-3) !important; }

/* Cards */
.audit-card {
  background: var(--card-bg);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 1.5rem;
  margin-bottom: 1rem;
  box-shadow: 0 1px 3px rgba(0,0,0,.04);
}

/* KPI cards */
.kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem; margin: 1.25rem 0; }
.kpi-card {
  background: var(--card-bg);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 1.25rem 1.5rem;
  box-shadow: 0 1px 3px rgba(0,0,0,.04);
}
.kpi-label {
  font-size: .72rem; font-weight: 700; text-transform: uppercase;
  letter-spacing: .08em; color: var(--slate-5) !important; margin-bottom: .25rem;
}
.kpi-value {
  font-family: 'Inter', sans-serif; font-size: 1.75rem; font-weight: 800;
  line-height: 1.2; margin: .15rem 0;
}
.kpi-sub { font-size: .75rem; color: var(--slate-6) !important; }

/* Color classes */
.c-indigo { color: var(--indigo) !important; }
.c-green  { color: var(--green) !important; }
.c-amber  { color: var(--amber) !important; }
.c-red    { color: var(--red) !important; }
.c-sky    { color: var(--sky) !important; }
.c-navy   { color: var(--navy) !important; }

/* Alerts */
.alert-box {
  border-radius: 8px; padding: 1rem 1.25rem; margin: .5rem 0;
  font-size: .875rem; line-height: 1.6; border-left: 4px solid;
}
.alert-error   { background: var(--red-bg);    border-color: var(--red);    }
.alert-ok      { background: var(--green-bg);  border-color: var(--green);  }
.alert-warning { background: var(--amber-bg);  border-color: var(--amber);  }
.alert-info    { background: var(--indigo-bg); border-color: var(--indigo); }

/* Badges */
.badge {
  display: inline-block; font-size: .68rem; font-weight: 700;
  padding: .2rem .6rem; border-radius: 999px; letter-spacing: .04em;
  font-family: 'JetBrains Mono', monospace;
}
.badge-red    { background: var(--red-bg);    color: var(--red);    }
.badge-green  { background: var(--green-bg);  color: var(--green);  }
.badge-amber  { background: var(--amber-bg);  color: var(--amber);  }
.badge-indigo { background: var(--indigo-bg); color: var(--indigo); }

/* Table styling */
.tbl-wrap { overflow-x: auto; border-radius: var(--radius); border: 1px solid var(--border); }
table.nice { width: 100%; border-collapse: collapse; font-size: .85rem; }
table.nice th {
  background: var(--navy); color: #fff !important; padding: .7rem 1rem;
  text-align: left; font-size: .72rem; text-transform: uppercase;
  letter-spacing: .06em; font-weight: 600; border-bottom: 2px solid var(--navy-2);
}
table.nice td {
  padding: .6rem 1rem; border-bottom: 1px solid var(--border);
  color: var(--slate-3) !important;
}
table.nice tr:last-child td { border-bottom: none; }
table.nice tr:hover td { background: var(--indigo-bg); }

/* Page header */
.page-header {
  padding: 1.5rem 0 1.25rem; border-bottom: 2px solid var(--border);
  margin-bottom: 1.5rem;
}
.page-header h1 { font-size: 1.75rem; font-weight: 800; margin: 0 0 .25rem; }
.page-header p { color: var(--slate-5) !important; font-size: .9rem; margin: 0; }

/* Streamlit overrides */
[data-baseweb="tab-list"] { background: var(--card-bg) !important; border-radius: 8px !important; border: 1px solid var(--border) !important; }
[data-baseweb="tab"] { border-radius: 6px !important; font-weight: 500 !important; font-size: .85rem !important; }
.stSelectbox label, .stNumberInput label, .stTextInput label, .stTextArea label {
  color: var(--slate-4) !important; font-size: .8rem !important;
  font-weight: 600 !important; text-transform: uppercase !important;
  letter-spacing: .06em !important;
}
[data-baseweb="input"] > div, [data-baseweb="textarea"] > div {
  background: var(--card-bg) !important; border-color: var(--border) !important;
}
[data-baseweb="select"] > div {
  background: var(--card-bg) !important; border-color: var(--border) !important;
}
.stButton > button {
  font-family: 'Inter', sans-serif !important; font-weight: 600 !important;
  border-radius: 8px !important;
}
[data-testid="stDataFrame"] {
  border: 1px solid var(--border) !important; border-radius: 8px !important;
}
div[data-testid="stMetric"] {
  background: var(--card-bg) !important; border: 1px solid var(--border) !important;
  border-radius: var(--radius) !important; padding: 1rem !important;
}
</style>
""", unsafe_allow_html=True)


# ──────────────────────────────────────────────
# SESSION STATE INITIALIZATION
# ──────────────────────────────────────────────
if "parsed_deviz" not in st.session_state:
    st.session_state.parsed_deviz = None
if "audit_alerts" not in st.session_state:
    st.session_state.audit_alerts = []
if "vat_df" not in st.session_state:
    st.session_state.vat_df = None
if "diff_df" not in st.session_state:
    st.session_state.diff_df = None
if "ref_deviz" not in st.session_state:
    st.session_state.ref_deviz = None
if "cur_deviz" not in st.session_state:
    st.session_state.cur_deviz = None


# ──────────────────────────────────────────────
# SIDEBAR — Navigation + Parameters
# ──────────────────────────────────────────────
with st.sidebar:
    st.markdown("""
    <div style="padding:.5rem 0 1rem;">
        <h2 style="margin:0;font-size:1.3rem;font-weight:800;color:var(--navy) !important;">
        Devize Audit Platform</h2>
        <p style="margin:0;font-size:.75rem;color:var(--slate-5) !important;">
        HG 907/2016 &middot; PNRR &middot; AFM &middot; PNCCRS</p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("---")

    page = st.radio(
        "Navigare",
        ["Dashboard / KPIs", "Parse & Audit", "Diffing / Compare"],
        label_visibility="collapsed",
    )

    st.markdown("---")
    st.markdown("##### Parametri Proiect")

    program = st.selectbox(
        "Program de finanțare",
        ["PNRR", "AFM", "PNCCRS", "Alte surse"],
        index=0,
    )

    vat_mode = st.selectbox(
        "Mod TVA",
        ["TVA 19%", "TVA 21%", "Mod Mixt (per rând)"],
        index=0,
    )

    contract_limit_input = st.number_input(
        "Limită contract BS (lei)",
        min_value=0.0,
        value=0.0,
        step=1000.0,
        format="%.2f",
        help="Introduceți plafonul maxim al Bugetului de Stat conform contractului de finanțare.",
    )
    contract_limit_bs: Optional[Decimal] = (
        to_decimal(contract_limit_input) if contract_limit_input > 0 else None
    )

    st.markdown("---")
    st.markdown("""
    <div style="font-size:.7rem;color:var(--slate-6) !important;padding:.5rem 0;">
        <strong>Versiune:</strong> 1.0.0<br>
        <strong>Legislație:</strong> HG 907/2016<br>
        <strong>Precizie:</strong> decimal.Decimal<br>
        <strong>Deadline PNRR:</strong> 30 Iunie 2026
    </div>
    """, unsafe_allow_html=True)


# ══════════════════════════════════════════════
# PAGE 1: Dashboard / KPIs
# ══════════════════════════════════════════════
if page == "Dashboard / KPIs":
    st.markdown("""
    <div class="page-header">
        <h1>Dashboard</h1>
        <p>Indicatori cheie de performanță financiară și conformitate</p>
    </div>
    """, unsafe_allow_html=True)

    deviz: Optional[DevizGeneral] = st.session_state.parsed_deviz
    alerts = st.session_state.audit_alerts

    if deviz is None:
        st.info("Încărcați un document în secțiunea **Parse & Audit** pentru a vedea KPI-urile.")
    else:
        total_fara = deviz.get_total_fara_tva()
        total_cu = deviz.get_total_cu_tva()
        footer = deviz.footer
        nr_errors = sum(1 for a in alerts if a.severity == "error")
        nr_warnings = sum(1 for a in alerts if a.severity == "warning")
        nr_ok = sum(1 for a in alerts if a.severity == "ok")

        # KPI Grid
        st.markdown(f"""
        <div class="kpi-grid">
            <div class="kpi-card">
                <div class="kpi-label">Total General (fără TVA)</div>
                <div class="kpi-value c-navy">{fmt_lei(total_fara)}</div>
                <div class="kpi-sub">{fmt_lei_full(total_fara)}</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Total General (cu TVA)</div>
                <div class="kpi-value c-indigo">{fmt_lei(total_cu)}</div>
                <div class="kpi-sub">{fmt_lei_full(total_cu)}</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Buget de Stat (BS)</div>
                <div class="kpi-value c-sky">{fmt_lei(footer.buget_stat)}</div>
                <div class="kpi-sub">{fmt_lei_full(footer.buget_stat)}</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Buget Local (BL)</div>
                <div class="kpi-value c-amber">{fmt_lei(footer.buget_local)}</div>
                <div class="kpi-sub">{fmt_lei_full(footer.buget_local)}</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">din care C+M</div>
                <div class="kpi-value c-green">{fmt_lei(footer.din_care_cm)}</div>
                <div class="kpi-sub">{fmt_lei_full(footer.din_care_cm)}</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Audit Status</div>
                <div class="kpi-value {'c-green' if nr_errors == 0 else 'c-red'}">
                    {'CONFORM' if nr_errors == 0 else f'{nr_errors} ERORI'}
                </div>
                <div class="kpi-sub">{nr_ok} OK &middot; {nr_warnings} avertismente</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Chapters breakdown
        st.markdown("#### Structură pe Capitole")
        cap_rows = []
        for cap_code, cap in deviz.capitole.items():
            val = cap.total_verificat if cap.total_verificat != ZERO else cap.valoare_fara_tva
            cap_rows.append({
                "Capitol": cap_code,
                "Denumire": cap.denumire,
                "Valoare fără TVA (lei)": f"{val:,.2f}",
                "Valoare cu TVA (lei)": f"{(cap.total_verificat_cu_tva if cap.total_verificat_cu_tva != ZERO else cap.valoare_cu_tva):,.2f}",
            })
        if cap_rows:
            st.dataframe(pd.DataFrame(cap_rows), use_container_width=True, hide_index=True)

        # Audit Summary
        if alerts:
            st.markdown("#### Rezumat Audit")
            for alert in alerts:
                css_class = {
                    "error": "alert-error",
                    "warning": "alert-warning",
                    "ok": "alert-ok",
                }.get(alert.severity, "alert-info")
                badge_class = {
                    "error": "badge-red",
                    "warning": "badge-amber",
                    "ok": "badge-green",
                }.get(alert.severity, "badge-indigo")
                st.markdown(f"""
                <div class="alert-box {css_class}">
                    <span class="badge {badge_class}">{alert.severity.upper()}</span>
                    &nbsp; <strong>{alert.capitol}</strong>: {alert.mesaj}
                    {f'<br><em>{alert.recomandare}</em>' if alert.recomandare else ''}
                </div>
                """, unsafe_allow_html=True)

        # Download report
        if alerts or st.session_state.diff_df is not None:
            report_buf = generate_audit_report(
                alerts,
                st.session_state.diff_df,
                document_name=deviz.sursa or "Document",
            )
            st.download_button(
                label="Descarcă Raport Audit (.xlsx)",
                data=report_buf,
                file_name=f"audit_report_{deviz.sursa or 'document'}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                type="primary",
            )


# ══════════════════════════════════════════════
# PAGE 2: Parse & Audit New Document
# ══════════════════════════════════════════════
elif page == "Parse & Audit":
    st.markdown("""
    <div class="page-header">
        <h1>Parse & Audit Document</h1>
        <p>Încărcați un Deviz General (Excel sau PDF) pentru parsare, validare TVA și audit legislativ</p>
    </div>
    """, unsafe_allow_html=True)

    uploaded_file = st.file_uploader(
        "Încărcați Deviz General",
        type=["xlsx", "xls", "pdf"],
        help="Acceptăm fișiere Excel (.xlsx/.xls) sau PDF conform structurii HG 907/2016.",
    )

    if uploaded_file is not None:
        with st.spinner("Se parsează documentul..."):
            deviz = parse_document(uploaded_file, filename=uploaded_file.name)
            st.session_state.parsed_deviz = deviz

        # Show errors/warnings from parsing
        if deviz.errors:
            for err in deviz.errors:
                st.error(f"Eroare parsare: {err}")
        if deviz.warnings:
            for warn in deviz.warnings:
                st.warning(f"Avertisment: {warn}")

        if deviz.capitole:
            st.success(f"Document parsat cu succes: **{len(deviz.capitole)} capitole** identificate.")

            # ── Parsed Data Overview ──
            st.markdown("#### Date Parsate")
            overview_rows = []
            for cap_code, cap in deviz.capitole.items():
                val = cap.total_verificat if cap.total_verificat != ZERO else cap.valoare_fara_tva
                overview_rows.append({
                    "Capitol": cap_code,
                    "Denumire": cap.denumire,
                    "Val. fără TVA": f"{val:,.2f}",
                    "TVA": f"{cap.tva:,.2f}",
                    "Val. cu TVA": f"{(cap.total_verificat_cu_tva if cap.total_verificat_cu_tva != ZERO else cap.valoare_cu_tva):,.2f}",
                    "Subcapitole": len(cap.subcapitole),
                })
            st.dataframe(pd.DataFrame(overview_rows), use_container_width=True, hide_index=True)

            # ── Footer Totals ──
            ft = deviz.footer
            st.markdown("#### Totaluri Footer")
            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Total General", fmt_lei_full(ft.total_general))
            col2.metric("din care C+M", fmt_lei_full(ft.din_care_cm))
            col3.metric("Buget de Stat", fmt_lei_full(ft.buget_stat))
            col4.metric("Buget Local", fmt_lei_full(ft.buget_local))

            # ── Hybrid VAT Engine ──
            st.markdown("---")
            st.markdown("#### Motor TVA Hibrid")

            vat_df = build_vat_dataframe(deviz)

            if vat_mode == "Mod Mixt (per rând)" and not vat_df.empty:
                st.info(
                    "**Mod Mixt activ**: Selectați cota TVA (19% sau 21%) pentru fiecare rând. "
                    "Totalurile se recalculează automat."
                )
                # Configure column for data_editor
                edited_df = st.data_editor(
                    vat_df,
                    column_config={
                        "Capitol": st.column_config.TextColumn("Capitol", disabled=True),
                        "Descriere": st.column_config.TextColumn("Descriere", disabled=True),
                        "Valoare_Fara_TVA": st.column_config.NumberColumn(
                            "Valoare fără TVA", format="%.2f", disabled=True,
                        ),
                        "Cota_TVA": st.column_config.SelectboxColumn(
                            "Cotă TVA", options=["19%", "21%"], required=True,
                        ),
                        "TVA": st.column_config.NumberColumn("TVA", format="%.2f", disabled=True),
                        "Valoare_Cu_TVA": st.column_config.NumberColumn(
                            "Val. cu TVA", format="%.2f", disabled=True,
                        ),
                    },
                    use_container_width=True,
                    num_rows="fixed",
                    hide_index=True,
                    key="vat_editor",
                )

                # Recalculate on change
                recalc_df = recalculate_vat(edited_df)
                st.session_state.vat_df = recalc_df

                summary = get_vat_summary(recalc_df)
                st.markdown("##### Totaluri Recalculate")
                rc1, rc2, rc3 = st.columns(3)
                rc1.metric("Total fără TVA", fmt_lei_full(summary["total_fara_tva"]))
                rc2.metric("Total TVA", fmt_lei_full(summary["total_tva"]))
                rc3.metric("Total cu TVA", fmt_lei_full(summary["total_cu_tva"]))

            elif not vat_df.empty:
                # Single VAT rate mode — recalculate all rows at selected rate
                rate_key = "21%" if vat_mode == "TVA 21%" else "19%"
                vat_df["Cota_TVA"] = rate_key
                recalc_df = recalculate_vat(vat_df)
                st.session_state.vat_df = recalc_df

                st.dataframe(
                    recalc_df[["Capitol", "Descriere", "Valoare_Fara_TVA", "Cota_TVA", "TVA", "Valoare_Cu_TVA"]],
                    use_container_width=True,
                    hide_index=True,
                )

                summary = get_vat_summary(recalc_df)
                rc1, rc2, rc3 = st.columns(3)
                rc1.metric("Total fără TVA", fmt_lei_full(summary["total_fara_tva"]))
                rc2.metric("Total TVA", fmt_lei_full(summary["total_tva"]))
                rc3.metric("Total cu TVA", fmt_lei_full(summary["total_cu_tva"]))

            # ── Deep Audit Engine ──
            st.markdown("---")
            st.markdown("#### Audit Legislativ Profund")

            # Historical traceability inputs
            with st.expander("Parametri Traceabilitate Istorică (opțional)"):
                doc_type_input = st.selectbox(
                    "Tip document curent",
                    ["", "PT (Proiect Tehnic)", "Situație de Lucrări", "Deviz General"],
                )
                doc_name_input = st.text_input(
                    "Denumire document (ex: SL5, Situația de Lucrări nr. 5)",
                    value="",
                )
                prev_phases_input = st.text_area(
                    "Faze decontate anterior (una per linie)",
                    value="",
                    help="Introduceți fazele decontate anterior, câte una pe linie. "
                         "Ex: 'organizare șantier', 'fundații', etc.",
                )
                previous_phases = (
                    [p.strip() for p in prev_phases_input.strip().split("\n") if p.strip()]
                    if prev_phases_input.strip()
                    else None
                )

            if st.button("Rulează Audit Complet", type="primary"):
                with st.spinner("Se rulează auditul..."):
                    alerts = run_full_audit(
                        deviz=deviz,
                        program=program,
                        contract_limit_bs=contract_limit_bs,
                        doc_type=doc_type_input if doc_type_input else None,
                        doc_name=doc_name_input if doc_name_input else None,
                        previous_decontaminated_phases=previous_phases,
                    )
                    st.session_state.audit_alerts = alerts

                st.markdown(f"##### Rezultate Audit — {len(alerts)} verificări")

                for alert in alerts:
                    css_class = {
                        "error": "alert-error",
                        "warning": "alert-warning",
                        "ok": "alert-ok",
                    }.get(alert.severity, "alert-info")
                    badge_class = {
                        "error": "badge-red",
                        "warning": "badge-amber",
                        "ok": "badge-green",
                    }.get(alert.severity, "badge-indigo")

                    detail_html = ""
                    if alert.detaliu:
                        detail_html += f"<br><small>{alert.detaliu}</small>"
                    if alert.recomandare:
                        detail_html += f"<br><em>Recomandare: {alert.recomandare}</em>"
                    if alert.referinta:
                        detail_html += f"<br><small>Ref: {alert.referinta}</small>"

                    st.markdown(f"""
                    <div class="alert-box {css_class}">
                        <span class="badge {badge_class}">{alert.severity.upper()}</span>
                        &nbsp; <strong>[{alert.cod}]</strong> {alert.capitol}: {alert.mesaj}
                        {detail_html}
                    </div>
                    """, unsafe_allow_html=True)

                # Download audit report
                report_buf = generate_audit_report(
                    alerts,
                    document_name=deviz.sursa or "Document",
                )
                st.download_button(
                    label="Descarcă Raport Audit (.xlsx)",
                    data=report_buf,
                    file_name=f"audit_{deviz.sursa or 'document'}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    type="primary",
                )


# ══════════════════════════════════════════════
# PAGE 3: Diffing / Compare Phases
# ══════════════════════════════════════════════
elif page == "Diffing / Compare":
    st.markdown("""
    <div class="page-header">
        <h1>Comparare Faze / Cost Evolution</h1>
        <p>Încărcați un document de referință și unul curent pentru a analiza evoluția costurilor</p>
    </div>
    """, unsafe_allow_html=True)

    col_ref, col_cur = st.columns(2)

    with col_ref:
        st.markdown("##### Document Referință")
        st.caption("Ex: Proiect Tehnic (PT) sau Contract")
        ref_file = st.file_uploader(
            "Încărcați documentul de referință",
            type=["xlsx", "xls", "pdf"],
            key="ref_upload",
        )

    with col_cur:
        st.markdown("##### Document Curent")
        st.caption("Ex: Situație de Lucrări")
        cur_file = st.file_uploader(
            "Încărcați documentul curent",
            type=["xlsx", "xls", "pdf"],
            key="cur_upload",
        )

    if ref_file and cur_file:
        with st.spinner("Se parsează documentele..."):
            ref_deviz = parse_document(ref_file, filename=ref_file.name)
            cur_deviz = parse_document(cur_file, filename=cur_file.name)
            st.session_state.ref_deviz = ref_deviz
            st.session_state.cur_deviz = cur_deviz

        # Show parsing status
        for label, d in [("Referință", ref_deviz), ("Curent", cur_deviz)]:
            if d.errors:
                for err in d.errors:
                    st.error(f"{label}: {err}")
            if d.capitole:
                st.success(f"{label}: {len(d.capitole)} capitole parsate din '{d.sursa}'")

        if ref_deviz.capitole and cur_deviz.capitole:
            st.markdown("---")

            if st.button("Generează Comparație", type="primary"):
                with st.spinner("Se calculează diferențele..."):
                    diff_df = build_comparison_df(ref_deviz, cur_deviz)
                    st.session_state.diff_df = diff_df

                st.markdown("#### Rezultate Comparație")

                # Summary metrics
                if not diff_df.empty:
                    total_ref = ZERO
                    total_cur = ZERO
                    for idx in diff_df.index:
                        total_ref += to_decimal(diff_df.at[idx, "Val_Ref"])
                        total_cur += to_decimal(diff_df.at[idx, "Val_Curent"])

                    total_diff = q(total_cur - total_ref)
                    sm1, sm2, sm3 = st.columns(3)
                    sm1.metric("Total Referință", fmt_lei_full(total_ref))
                    sm2.metric("Total Curent", fmt_lei_full(total_cur))
                    delta_color = "inverse" if total_diff > ZERO else "normal"
                    sm3.metric(
                        "Diferență Totală",
                        fmt_lei_full(total_diff),
                        delta=f"{total_diff:+,.2f} lei",
                        delta_color=delta_color,
                    )

                # Styled table with red highlights for overspending
                diff_html = style_diff_dataframe(diff_df)
                st.markdown(diff_html, unsafe_allow_html=True)

                # Download diff + audit report
                alerts = st.session_state.audit_alerts or []
                report_buf = generate_audit_report(
                    alerts,
                    diff_df=diff_df,
                    document_name=f"{ref_deviz.sursa} vs {cur_deviz.sursa}",
                )
                st.download_button(
                    label="Descarcă Raport Comparativ (.xlsx)",
                    data=report_buf,
                    file_name=f"diff_{ref_deviz.sursa}_vs_{cur_deviz.sursa}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    type="primary",
                )
    elif ref_file or cur_file:
        st.info("Încărcați ambele documente (referință + curent) pentru comparație.")
