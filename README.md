# Devize Audit Platform — HG 907/2016

**Financial Audit and Lifecycle Management Platform for General Estimates**
*(Devize Generale conform HG 907/2016)*

A production-ready Streamlit application for managing Romanian municipal projects
under PNRR, AFM, and PNCCRS funding programs. Enforces absolute mathematical
precision using `decimal.Decimal` and deep legislative auditing.

## Features

| Module | Description |
|--------|-------------|
| **Dashboard / KPIs** | Real-time financial indicators with high-contrast SaaS UI |
| **Parse & Audit** | PDF/Excel parser for HG 907 chapter structures with regex-based extraction |
| **Hybrid VAT Engine** | Supports both 19% and 21% Romanian VAT rates with per-row mixed mode |
| **Deep Audit Engine** | Math audit (BS+BL), contractual limits, PNCCRS (Legea 212/2022), HG 907 rules |
| **Diffing Engine** | Cost evolution analysis via outer merge with red-highlighted overspending |
| **Automated Reporting** | Excel export with formatted currency columns and audit alerts |

## Tech Stack

- **Frontend/UI**: Streamlit with custom CSS (high-contrast light theme)
- **Data Processing**: pandas (`.map()` only, never `.applymap()`), pydantic validation
- **Financial Math**: `decimal.Decimal` exclusively — **float is forbidden** for financial values
- **PDF Parsing**: pdfplumber
- **Excel Parsing**: openpyxl
- **Export**: xlsxwriter via `pandas.to_excel`

## Quick Start

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Project Structure

```
├── app.py                    # Main Streamlit application (3 pages)
├── modules/
│   ├── __init__.py
│   ├── decimal_utils.py      # Decimal arithmetic utilities
│   ├── models.py             # Pydantic models (DevizGeneral, Capitol, etc.)
│   ├── parser_engine.py      # PDF/Excel parsing engine
│   ├── vat_engine.py         # Hybrid VAT engine (19%/21%)
│   ├── audit_engine.py       # Business rules & deep audit
│   ├── diffing_engine.py     # Cost evolution / comparison
│   └── report_engine.py      # Automated Excel reporting
├── requirements.txt
└── README.md
```

## Audit Rules

1. **Math Audit**: BS + BL must equal Total General exactly (to the penny)
2. **Contractual Audit**: BS must not exceed the contract limit
3. **PNCCRS (Legea 212/2022)**: Cap 4.1.1 (Intervention Works) >= 50% of Total General
4. **HG 907**: Cap 5.3 (Diverse) <= 10% of sum(Chapters 1.2 + 2 + 3 + 4)
5. **Historical Traceability**: Suport topo decontamination check, SL naming validation

## License

Proprietary — Internal use only.
