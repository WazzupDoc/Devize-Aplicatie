"""
Copilot Devize v5 — Platformă completă de management și validare devize
Multi-pagini: Dashboard · Proiecte · Documente · Validare · Simulator · Rapoarte · Setări
"""
import os, json, re, tempfile, hashlib
from datetime import datetime
from io import BytesIO
from typing import Dict, Any, List, Optional
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import streamlit as st
from deviz_parser import DevizParser
from logic_engine_v2 import LogicEngineV2

# ──────────────────────────────────────────────
# PAGE CONFIG
# ──────────────────────────────────────────────
st.set_page_config(
    page_title="Copilot Devize v5",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ──────────────────────────────────────────────
# GLOBAL CSS — design: industrial precision dark
# ──────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800;900&family=JetBrains+Mono:wght@400;500;700&family=Karla:wght@300;400;500;600&display=swap');

:root {
  --bg:        #080809;
  --s0:        #0f0f11;
  --s1:        #141417;
  --s2:        #1c1c20;
  --s3:        #242428;
  --bd:        #2e2e34;
  --bd2:       #3d3d45;
  --ind:       #6366f1;
  --ind2:      #818cf8;
  --ind-s:     rgba(99,102,241,.12);
  --grn:       #10b981;
  --grn-s:     rgba(16,185,129,.12);
  --amb:       #f59e0b;
  --amb-s:     rgba(245,158,11,.12);
  --red:       #f43f5e;
  --red-s:     rgba(244,63,94,.12);
  --sky:       #38bdf8;
  --sky-s:     rgba(56,189,248,.10);
  --t1:        #f4f4f5;
  --t2:        #a1a1aa;
  --t3:        #71717a;
  --t4:        #52525b;
  --r:         10px;
}

html,body,[data-testid="stAppViewContainer"],[data-testid="stApp"] {
  background: var(--bg) !important;
  font-family: 'Karla', sans-serif;
  color: var(--t1);
}
#MainMenu,footer,header,[data-testid="stToolbar"] { visibility:hidden; height:0; }
[data-testid="stSidebar"] {
  background: var(--s0) !important;
  border-right: 1px solid var(--bd) !important;
}
[data-testid="stSidebar"] * { color: var(--t1) !important; }
section[data-testid="stSidebar"] > div { padding-top:1rem !important; }

/* ── Typography ── */
h1,h2,h3,h4 { font-family:'Outfit',sans-serif; letter-spacing:-.02em; }
.mono { font-family:'JetBrains Mono',monospace; }

/* ── Nav pill ── */
.nav-pill {
  display:flex; align-items:center; gap:.6rem;
  padding:.65rem 1rem; border-radius:8px; cursor:pointer;
  font-size:.875rem; font-weight:500; color:var(--t2);
  transition:all .15s; border:none; width:100%;
  background:transparent; text-align:left; margin-bottom:.2rem;
}
.nav-pill:hover { background:var(--s2); color:var(--t1); }
.nav-pill.active { background:var(--ind-s); color:var(--ind2); border:1px solid rgba(99,102,241,.25); }
.nav-icon { font-size:1rem; min-width:1.4rem; }
.nav-label { flex:1; }
.nav-badge {
  background:var(--ind); color:#fff; font-size:.65rem;
  font-weight:700; padding:.15rem .45rem; border-radius:999px;
  font-family:'JetBrains Mono',monospace;
}

/* ── Card ── */
.card {
  background:var(--s1); border:1px solid var(--bd);
  border-radius:var(--r); padding:1.5rem; margin-bottom:1rem;
}
.card-sm { padding:1rem; }
.card-hover { transition:border-color .15s, box-shadow .15s; }
.card-hover:hover { border-color:var(--ind); box-shadow:0 0 0 1px var(--ind-s); }

/* ── KPI ── */
.kpi-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); gap:1rem; margin:1.25rem 0; }
.kpi {
  background:var(--s1); border:1px solid var(--bd);
  border-radius:var(--r); padding:1.25rem 1.5rem;
}
.kpi-label { font-size:.72rem; font-weight:600; text-transform:uppercase; letter-spacing:.08em; color:var(--t3); }
.kpi-value { font-family:'Outfit',sans-serif; font-size:2rem; font-weight:800; margin:.2rem 0 .1rem; line-height:1; }
.kpi-sub { font-size:.75rem; color:var(--t3); }
.ind   { color:var(--ind2); }
.grn   { color:var(--grn); }
.amb   { color:var(--amb); }
.red   { color:var(--red); }
.sky   { color:var(--sky); }
.white { color:var(--t1); }

/* ── Alerts ── */
.alert { border-radius:8px; padding:1rem 1.25rem; margin:.5rem 0; font-size:.875rem; line-height:1.6; border-left:3px solid; }
.a-err  { background:var(--red-s); border-color:var(--red);  }
.a-ok   { background:var(--grn-s); border-color:var(--grn);  }
.a-warn { background:var(--amb-s); border-color:var(--amb);  }
.a-info { background:var(--ind-s); border-color:var(--ind);  }
.a-sky  { background:var(--sky-s); border-color:var(--sky);  }

/* ── Badge ── */
.badge { display:inline-block; font-size:.67rem; font-weight:700; padding:.15rem .55rem; border-radius:999px; letter-spacing:.05em; font-family:'JetBrains Mono',monospace; }
.b-red  { background:var(--red-s); color:var(--red);  }
.b-grn  { background:var(--grn-s); color:var(--grn);  }
.b-amb  { background:var(--amb-s); color:var(--amb);  }
.b-ind  { background:var(--ind-s); color:var(--ind2); }
.b-sky  { background:var(--sky-s); color:var(--sky);  }

/* ── Progress bar ── */
.prog-wrap { background:var(--s3); border-radius:999px; height:6px; overflow:hidden; margin:.4rem 0; }
.prog-fill  { height:100%; border-radius:999px; transition:width .4s ease; }

/* ── Divider ── */
.div { border:none; border-top:1px solid var(--bd); margin:1.25rem 0; }

/* ── Step indicator ── */
.steps { display:flex; align-items:center; gap:.5rem; margin:1.5rem 0; flex-wrap:wrap; }
.step {
  display:flex; align-items:center; gap:.5rem;
  font-size:.8rem; font-weight:600; padding:.5rem 1rem;
  border-radius:999px; border:1px solid var(--bd);
  color:var(--t3);
}
.step.done    { background:var(--grn-s); border-color:var(--grn); color:var(--grn); }
.step.active  { background:var(--ind-s); border-color:var(--ind); color:var(--ind2); }
.step-num { font-family:'JetBrains Mono',monospace; font-size:.7rem; }
.step-arrow { color:var(--bd2); font-size:.8rem; }

/* ── Upload zone ── */
.upload-zone {
  border:2px dashed var(--bd2); border-radius:var(--r);
  padding:2rem; text-align:center; color:var(--t3);
  transition:border-color .2s;
}
.upload-zone:hover { border-color:var(--ind); color:var(--t2); }

/* ── Table ── */
.tbl-wrap { overflow-x:auto; border-radius:var(--r); border:1px solid var(--bd); }
table.nice { width:100%; border-collapse:collapse; font-size:.85rem; }
table.nice th { background:var(--s2); padding:.65rem 1rem; text-align:left; font-size:.72rem; text-transform:uppercase; letter-spacing:.06em; color:var(--t3); font-weight:600; border-bottom:1px solid var(--bd); }
table.nice td { padding:.6rem 1rem; border-bottom:1px solid var(--bd); color:var(--t2); }
table.nice tr:last-child td { border-bottom:none; }
table.nice tr:hover td { background:var(--s2); color:var(--t1); }

/* ── Chat ── */
.chat-msg { display:flex; gap:.75rem; margin:.75rem 0; }
.chat-avatar { width:32px; height:32px; border-radius:50%; flex-shrink:0; display:flex; align-items:center; justify-content:center; font-size:.85rem; font-weight:700; }
.av-ai   { background:var(--ind-s); color:var(--ind2); border:1px solid rgba(99,102,241,.3); }
.av-user { background:var(--s3); color:var(--t2); border:1px solid var(--bd); }
.chat-body { flex:1; font-size:.875rem; line-height:1.7; padding:.75rem 1rem; border-radius:0 var(--r) var(--r) var(--r); }
.body-ai   { background:var(--s2); border:1px solid var(--bd); }
.body-user { background:var(--s1); border:1px solid var(--bd); margin-left:3rem; border-radius:var(--r) 0 var(--r) var(--r); }

/* ── Simulator slider ── */
.sim-row { display:flex; align-items:center; gap:1rem; padding:.75rem; border-radius:8px; background:var(--s2); margin:.4rem 0; }
.sim-label { flex:1; font-size:.85rem; color:var(--t2); }
.sim-val { font-family:'JetBrains Mono',monospace; font-size:.9rem; color:var(--ind2); min-width:120px; text-align:right; }
.sim-status { min-width:80px; text-align:center; }

/* ── Page header ── */
.page-hdr { padding:1.5rem 0 1.25rem; border-bottom:1px solid var(--bd); margin-bottom:1.5rem; }
.page-hdr h1 { font-size:1.75rem; font-weight:800; margin:0 0 .25rem; }
.page-hdr p  { color:var(--t3); font-size:.9rem; margin:0; }

/* ── Project card ── */
.proj-card {
  background:var(--s1); border:1px solid var(--bd); border-radius:var(--r);
  padding:1.25rem 1.5rem; transition:all .15s; cursor:pointer;
}
.proj-card:hover { border-color:var(--ind); transform:translateY(-1px); box-shadow:0 4px 20px rgba(99,102,241,.1); }
.proj-card.selected { border-color:var(--ind); background:var(--ind-s); }

/* ── Doc card ── */
.doc-card {
  background:var(--s2); border:1px solid var(--bd); border-radius:8px;
  padding:1rem; display:flex; align-items:center; gap:.75rem; margin:.4rem 0;
}
.doc-icon { font-size:1.4rem; min-width:2rem; text-align:center; }
.doc-info { flex:1; }
.doc-name { font-size:.875rem; font-weight:600; color:var(--t1); }
.doc-meta { font-size:.75rem; color:var(--t3); }
.doc-status { font-size:.75rem; font-weight:600; padding:.2rem .6rem; border-radius:999px; }

/* ── Animate in ── */
@keyframes fadeUp { from { opacity:0; transform:translateY(8px); } to { opacity:1; transform:translateY(0); } }
.anim { animation:fadeUp .3s ease forwards; }

/* ── Streamlit overrides ── */
[data-baseweb="tab-list"] { background:var(--s1) !important; border-radius:8px !important; padding:.3rem !important; gap:.3rem !important; }
[data-baseweb="tab"] { border-radius:6px !important; color:var(--t3) !important; font-weight:500 !important; font-size:.85rem !important; padding:.5rem .9rem !important; }
[aria-selected="true"] { background:var(--s3) !important; color:var(--t1) !important; }
.stSelectbox label,.stNumberInput label,.stTextInput label,.stTextArea label { color:var(--t2) !important; font-size:.8rem !important; font-weight:600 !important; text-transform:uppercase !important; letter-spacing:.06em !important; }
[data-baseweb="input"]>div,[data-baseweb="textarea"]>div { background:var(--s2) !important; border-color:var(--bd) !important; color:var(--t1) !important; }
[data-baseweb="select"]>div { background:var(--s2) !important; border-color:var(--bd) !important; }
.stButton>button { font-family:'Karla',sans-serif !important; font-weight:600 !important; }
.stButton>button[kind="primary"] { background:var(--ind) !important; border:none !important; color:#fff !important; }
.stButton>button[kind="primary"]:hover { background:#5254cc !important; }
.stButton>button[kind="secondary"] { background:var(--s2) !important; border:1px solid var(--bd2) !important; color:var(--t2) !important; }
.stButton>button[kind="secondary"]:hover { background:var(--s3) !important; color:var(--t1) !important; }
[data-testid="stDataFrame"] { border:1px solid var(--bd) !important; border-radius:8px !important; }
.stExpander { border:1px solid var(--bd) !important; border-radius:8px !important; background:var(--s1) !important; }
.stExpander header { color:var(--t1) !important; font-weight:600 !important; }
div[data-testid="stMetric"] { background:var(--s1) !important; border:1px solid var(--bd) !important; border-radius:var(--r) !important; padding:1rem !important; }
</style>
""", unsafe_allow_html=True)

# ──────────────────────────────────────────────
# HELPERS & UTILS
# ──────────────────────────────────────────────
KB_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base_v2.json")

@st.cache_data
def load_kb():
    with open(KB_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def fmt_lei(v: float) -> str:
    if v >= 1_000_000: return f"{v/1_000_000:.2f}M lei"
    if v >= 1_000:     return f"{v/1_000:.1f}K lei"
    return f"{v:,.0f} lei"

def fmt_pct(v: float) -> str: return f"{v:.1f}%"

def file_hash(b: bytes) -> str: return hashlib.md5(b).hexdigest()[:8]

def plotly_dark_layout(**kw):
    return dict(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                font_color="#a1a1aa", margin=dict(t=20,b=20,l=10,r=10), **kw)

def gauge(score: float, title="Scor eligibilitate") -> go.Figure:
    c = "#10b981" if score>=80 else "#f59e0b" if score>=50 else "#f43f5e"
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=score,
        number={"suffix":"%","font":{"size":36,"color":c,"family":"Outfit"}},
        gauge={"axis":{"range":[0,100],"tickcolor":"#3d3d45","tickfont":{"color":"#71717a","size":10}},
               "bar":{"color":c,"thickness":.32},
               "bgcolor":"#141417","borderwidth":0,
               "steps":[{"range":[0,50],"color":"rgba(244,63,94,.06)"},
                        {"range":[50,80],"color":"rgba(245,158,11,.06)"},
                        {"range":[80,100],"color":"rgba(16,185,129,.06)"}]},
        title={"text":title,"font":{"color":"#71717a","size":12}},
    ))
    fig.update_layout(**plotly_dark_layout(height=220))
    return fig

def donut(labels, values, colors=None) -> go.Figure:
    if not values or sum(values)==0: return go.Figure()
    colors = colors or ["#6366f1","#10b981","#f59e0b","#38bdf8","#f43f5e","#a78bfa"]
    fig = go.Figure(go.Pie(
        labels=labels, values=values, hole=.58,
        marker_colors=colors[:len(values)],
        textfont={"color":"#fafafa","size":12},
    ))
    fig.update_layout(**plotly_dark_layout(height=300,
        legend=dict(font=dict(color="#a1a1aa",size=11))))
    return fig

def bar_chart(x, y, colors=None, yformat=",.0f") -> go.Figure:
    colors = colors or ["#6366f1"]*len(x)
    fig = go.Figure(go.Bar(x=x, y=y, marker_color=colors,
        text=[fmt_lei(v) for v in y], textposition="outside",
        textfont={"color":"#71717a","size":10}))
    fig.update_layout(**plotly_dark_layout(height=320,
        xaxis=dict(gridcolor="#1c1c20"), yaxis=dict(gridcolor="#1c1c20",tickformat=yformat)))
    return fig

def area_chart(x_list, y_list, name="") -> go.Figure:
    fig = go.Figure(go.Scatter(x=x_list, y=y_list, mode="lines+markers",
        fill="tozeroy", fillcolor="rgba(99,102,241,.07)",
        line=dict(color="#6366f1",width=2), marker=dict(color="#6366f1",size=7)))
    fig.update_layout(**plotly_dark_layout(height=260,
        xaxis=dict(gridcolor="#1c1c20",tickangle=-30),
        yaxis=dict(gridcolor="#1c1c20",tickformat=",.0f")))
    return fig

def hbar(labels, actuals, limits, colors) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Bar(name="Valoare actuală", x=actuals, y=labels,
        orientation="h", marker_color=colors,
        text=[f"{v:,.0f} lei" for v in actuals], textposition="inside",
        textfont=dict(color="#fff",size=10)))
    fig.add_trace(go.Scatter(name="Limită ghid", x=limits, y=labels,
        mode="markers", marker=dict(color="#f59e0b",symbol="line-ns",size=14,line_width=3)))
    fig.update_layout(**plotly_dark_layout(height=max(200,len(labels)*60+60),
        barmode="overlay", xaxis=dict(gridcolor="#1c1c20"),
        legend=dict(font=dict(color="#a1a1aa"))))
    return fig

def call_claude(system_prompt: str, messages: list, api_key: str) -> str:
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)
        resp = client.messages.create(
            model="claude-sonnet-4-20250514", max_tokens=2048,
            system=system_prompt, messages=messages)
        return resp.content[0].text
    except Exception as e:
        return f"⚠️ Eroare API: {e}"

def export_excel(project: dict, results: dict) -> bytes:
    wb_data = {}
    summary = project.get("deviz_summary", {})
    if summary:
        wb_data["Sumar Deviz"] = pd.DataFrame(
            [(k, f"{v:,.2f}") for k, v in sorted(summary.items()) if v>0],
            columns=["Capitol / Subcapitol", "Valoare fără TVA (lei)"])
    erori = results.get("erori", [])
    if erori:
        wb_data["Erori"] = pd.DataFrame([{
            "Cod": e["cod"], "Capitol": e["capitol"],
            "Mesaj": e["mesaj"], "Valoare actuală": e["valoare_actuala"],
            "Limită": e["limita"], "Recomandare": e["recomandare"],
        } for e in erori])
    ok_lst = results.get("ok", [])
    if ok_lst:
        wb_data["Verificări OK"] = pd.DataFrame([{
            "Cod": o["cod"], "Capitol": o["capitol"], "Mesaj": o["mesaj"]
        } for o in ok_lst])
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for sname, df in wb_data.items():
            df.to_excel(writer, sheet_name=sname, index=False)
        # metadata sheet
        meta = pd.DataFrame([
            ("Proiect", project.get("name","")),
            ("Ghid", project.get("ghid","")),
            ("Data export", datetime.now().strftime("%d.%m.%Y %H:%M")),
            ("Scor eligibilitate", f"{results.get('scor_eligibilitate',0)}%"),
            ("Total erori", results.get("total_erori",0)),
        ], columns=["Câmp","Valoare"])
        meta.to_excel(writer, sheet_name="Info", index=False)
    return buf.getvalue()

def run_parse_and_validate(file_bytes: bytes, ghid_key: str, contract_data: dict) -> tuple:
    """Returns (capitole, summary, results, parser_obj)"""
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
        tmp.write(file_bytes)
        tmp_path = tmp.name
    try:
        parser = DevizParser(tmp_path)
        capitole = parser.parse()
        summary = parser.get_summary()
        engine = LogicEngineV2(KB_PATH)
        results = engine.analyze(summary, ghid_key, contract_data)
        return capitole, summary, results, parser
    finally:
        os.unlink(tmp_path)

# ──────────────────────────────────────────────
# SESSION STATE
# ──────────────────────────────────────────────
def init_state():
    defaults = {
        "page": "dashboard",
        "projects": {},          # id -> project dict
        "active_project": None,
        "api_key": "",
        "global_ghid": "PNRR_C10",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_state()
kb = load_kb()

def new_project(name: str, ghid: str, beneficiar: str = "", cod_smis: str = "", localitate: str = "") -> dict:
    pid = hashlib.md5(f"{name}{datetime.now().isoformat()}".encode()).hexdigest()[:10]
    return {
        "id": pid, "name": name, "ghid": ghid, "status": "Activ",
        "beneficiar": beneficiar, "cod_smis": cod_smis, "localitate": localitate,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        # documente
        "devize": [],        # list of {name, bytes, timestamp, faza, summary, capitole, results, tva_disc}
        "contract_pdf": None,   # {name, bytes, timestamp, parsed_data}
        "ghid_pdf": None,
        "cerere_pdf": None,
        "oferte": [],           # [{name, bytes, timestamp, parsed_df}]
        "alte_documente": [],   # [{name, bytes, timestamp, tip}]
        # contract
        "contract_data": {},
        # notes
        "notes": "",
        # chat history per-project
        "chat": [],
        # simulator
        "sim_overrides": {},
    }

def get_active() -> Optional[dict]:
    pid = st.session_state.active_project
    return st.session_state.projects.get(pid) if pid else None

def save_active(proj: dict):
    proj["updated_at"] = datetime.now().isoformat()
    st.session_state.projects[proj["id"]] = proj

# ──────────────────────────────────────────────
# SIDEBAR NAV
# ──────────────────────────────────────────────
with st.sidebar:
    st.markdown("""
    <div style="padding:.5rem .25rem 1.5rem;">
      <div style="font-family:'Outfit',sans-serif;font-size:1.15rem;font-weight:800;color:#f4f4f5;letter-spacing:-.02em;">
        🏗️ Copilot Devize
      </div>
      <div style="font-size:.72rem;color:#52525b;margin-top:.15rem;font-family:'JetBrains Mono',monospace;">v5.0 · AI-Powered</div>
    </div>
    """, unsafe_allow_html=True)

    # Project selector
    projs = st.session_state.projects
    if projs:
        proj_names = {pid: p["name"] for pid, p in projs.items()}
        proj_names_rev = {v: k for k, v in proj_names.items()}
        current_name = proj_names.get(st.session_state.active_project, None)
        sel = st.selectbox("📁 Proiect activ", ["— Selectați —"] + list(proj_names.values()),
                           index=list(proj_names.values()).index(current_name)+1 if current_name else 0,
                           label_visibility="visible")
        if sel != "— Selectați —":
            st.session_state.active_project = proj_names_rev[sel]
        st.markdown('<hr style="border-color:#2e2e34;margin:.75rem 0;">', unsafe_allow_html=True)

    nav_items = [
        ("dashboard", "🏠", "Dashboard", None),
        ("proiecte",  "📁", "Proiecte",  str(len(projs)) if projs else None),
        ("documente", "📤", "Documente", None),
        ("validare",  "✅", "Validare",  None),
        ("simulator", "⚡", "Simulator Bugetar", None),
        ("rapoarte",  "📊", "Rapoarte",  None),
        ("setari",    "⚙️", "Setări",    None),
    ]
    for page_id, icon, label, badge in nav_items:
        is_active = st.session_state.page == page_id
        badge_html = f'<span class="nav-badge">{badge}</span>' if badge else ""
        btn_class = "nav-pill active" if is_active else "nav-pill"
        if st.button(f"{icon}  {label}", key=f"nav_{page_id}",
                     use_container_width=True,
                     type="primary" if is_active else "secondary"):
            st.session_state.page = page_id
            st.rerun()

    st.markdown('<hr style="border-color:#2e2e34;margin:.75rem 0;">', unsafe_allow_html=True)
    st.markdown("**🤖 Claude AI**")
    api_key = st.text_input("Cheie API Anthropic", type="password",
                             value=st.session_state.api_key,
                             placeholder="sk-ant-...",
                             label_visibility="collapsed")
    st.session_state.api_key = api_key
    if api_key:
        st.markdown('<div style="font-size:.75rem;"><span style="color:#10b981;">●</span> AI activ</div>', unsafe_allow_html=True)
    else:
        st.markdown('<div style="font-size:.75rem;color:#52525b;">AI inactiv – introduceți cheia API</div>', unsafe_allow_html=True)

# ──────────────────────────────────────────────
# PAGE ROUTER
# ──────────────────────────────────────────────
page = st.session_state.page

# ════════════════════════════════════════════════════════════════
# PAGE: DASHBOARD
# ════════════════════════════════════════════════════════════════
if page == "dashboard":
    projs = st.session_state.projects
    total_devize = sum(len(p["devize"]) for p in projs.values())
    total_erori  = sum(
        p["devize"][-1]["results"].get("total_erori", 0)
        for p in projs.values() if p["devize"]
    )
    mediu_scor = (
        sum(p["devize"][-1]["results"].get("scor_eligibilitate", 0)
            for p in projs.values() if p["devize"]) /
        max(sum(1 for p in projs.values() if p["devize"]), 1)
    )

    st.markdown("""
    <div class="page-hdr">
      <h1>Dashboard</h1>
      <p>Vedere de ansamblu asupra tuturor proiectelor și devizelor analizate</p>
    </div>
    """, unsafe_allow_html=True)

    # Global KPIs
    st.markdown(f"""
    <div class="kpi-grid">
      <div class="kpi">
        <div class="kpi-label">Proiecte active</div>
        <div class="kpi-value ind">{len(projs)}</div>
        <div class="kpi-sub">în portofoliu</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Devize analizate</div>
        <div class="kpi-value sky">{total_devize}</div>
        <div class="kpi-sub">total sesiune</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Erori critice</div>
        <div class="kpi-value {'red' if total_erori else 'grn'}">{total_erori}</div>
        <div class="kpi-sub">în ultima versiune</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Scor mediu eligib.</div>
        <div class="kpi-value {'grn' if mediu_scor>=80 else 'amb' if mediu_scor>=50 else 'red'}">{mediu_scor:.0f}%</div>
        <div class="kpi-sub">medie portofoliu</div>
      </div>
    </div>
    """, unsafe_allow_html=True)

    if not projs:
        st.markdown("""
        <div style="text-align:center;padding:4rem 0;">
          <div style="font-size:3.5rem;margin-bottom:1rem;">📋</div>
          <div style="font-family:'Outfit',sans-serif;font-size:1.4rem;font-weight:700;color:#f4f4f5;margin-bottom:.5rem;">
            Niciun proiect creat încă
          </div>
          <div style="color:#71717a;font-size:.9rem;">
            Mergeți la secțiunea <b>Proiecte</b> pentru a crea primul proiect.
          </div>
        </div>
        """, unsafe_allow_html=True)
        if st.button("➕ Creează primul proiect", type="primary"):
            st.session_state.page = "proiecte"
            st.rerun()
    else:
        # Projects table
        st.markdown("### Portofoliu proiecte")
        for pid, p in projs.items():
            latest = p["devize"][-1] if p["devize"] else None
            scor = latest["results"].get("scor_eligibilitate", 0) if latest else None
            erori_n = latest["results"].get("total_erori", 0) if latest else 0
            total_v = sum(v for k, v in (latest["summary"].items() if latest else {}).items()
                         if k.startswith("CAPITOLUL"))
            scor_badge = (f'<span class="badge b-grn">{scor:.0f}%</span>' if scor is not None and scor>=80
                         else f'<span class="badge b-amb">{scor:.0f}%</span>' if scor is not None and scor>=50
                         else f'<span class="badge b-red">{scor:.0f}%</span>' if scor is not None
                         else '<span class="badge b-ind">Neprocesate</span>')
            err_badge = (f'<span class="badge b-red">{erori_n} erori</span>' if erori_n
                        else '<span class="badge b-grn">Fără erori</span>' if latest else "")
            st.markdown(f"""
            <div class="proj-card card-hover" style="margin-bottom:.75rem;">
              <div style="display:flex;align-items:center;justify-content:space-between;">
                <div>
                  <div style="font-family:'Outfit',sans-serif;font-weight:700;font-size:1rem;color:#f4f4f5;">{p['name']}</div>
                  <div style="font-size:.8rem;color:#71717a;margin-top:.15rem;">
                    {p.get('beneficiar','') or 'Beneficiar nespecificat'} &nbsp;·&nbsp;
                    {kb.get(p['ghid'],{}).get('nume','')[:40]}
                  </div>
                </div>
                <div style="display:flex;gap:.5rem;align-items:center;">
                  {scor_badge} {err_badge}
                  <span style="font-family:'JetBrains Mono',monospace;font-size:.82rem;color:#6366f1;">{fmt_lei(total_v) if total_v else '—'}</span>
                  <span class="badge b-ind">{len(p['devize'])} devize</span>
                </div>
              </div>
            </div>
            """, unsafe_allow_html=True)

        # Charts (only if some deviz loaded)
        analyzed = [(p["name"], p["devize"][-1]) for p in projs.values() if p["devize"]]
        if analyzed:
            st.markdown("---")
            cc1, cc2 = st.columns(2, gap="large")
            with cc1:
                st.markdown("**Scoruri eligibilitate pe proiecte**")
                names = [a[0] for a in analyzed]
                scores = [a[1]["results"].get("scor_eligibilitate", 0) for a in analyzed]
                colors = ["#10b981" if s>=80 else "#f59e0b" if s>=50 else "#f43f5e" for s in scores]
                st.plotly_chart(bar_chart(names, scores, colors, ".0f"), use_container_width=True,
                               config={"displayModeBar": False})
            with cc2:
                st.markdown("**Distribuție valori totale (lei)**")
                vals = [sum(v for k,v in a[1]["summary"].items() if k.startswith("CAPITOLUL")) for a in analyzed]
                if any(v>0 for v in vals):
                    st.plotly_chart(donut(names, vals), use_container_width=True,
                                   config={"displayModeBar": False})

# ════════════════════════════════════════════════════════════════
# PAGE: PROIECTE
# ════════════════════════════════════════════════════════════════
elif page == "proiecte":
    st.markdown("""
    <div class="page-hdr">
      <h1>Proiecte</h1>
      <p>Gestionați portofoliul de proiecte de finanțare</p>
    </div>
    """, unsafe_allow_html=True)

    tab_list, tab_new, tab_edit = st.tabs(["📋 Listă proiecte", "➕ Proiect nou", "✏️ Editare proiect activ"])

    # ---- Tab listă ----
    with tab_list:
        projs = st.session_state.projects
        if not projs:
            st.markdown('<div class="alert a-info">Niciun proiect creat. Mergeți la <b>Proiect nou</b> pentru a crea primul.</div>', unsafe_allow_html=True)
        else:
            for pid, p in list(projs.items()):
                latest = p["devize"][-1] if p["devize"] else None
                scor = latest["results"].get("scor_eligibilitate", 0) if latest else "—"
                erori_n = latest["results"].get("total_erori", 0) if latest else "—"
                c1, c2, c3, c4, c5 = st.columns([3,2,1,1,1])
                with c1:
                    st.markdown(f"**{p['name']}**  \n<span style='color:#71717a;font-size:.8rem;'>{p.get('beneficiar','') or '—'}</span>", unsafe_allow_html=True)
                with c2:
                    st.markdown(f"<span style='color:#71717a;font-size:.8rem;'>{kb.get(p['ghid'],{}).get('nume','')[:35]}</span>", unsafe_allow_html=True)
                with c3:
                    st.markdown(f"<span style='font-family:monospace;color:#6366f1;'>{scor}{'%' if isinstance(scor,float) else ''}</span>", unsafe_allow_html=True)
                with c4:
                    st.markdown(f"<span style='color:{'#f43f5e' if erori_n else '#10b981'};'>{erori_n} {'erori' if erori_n else 'erori'}</span>", unsafe_allow_html=True)
                with c5:
                    if st.button("Selectează", key=f"sel_{pid}", use_container_width=True):
                        st.session_state.active_project = pid
                        st.success(f"Proiect activ: {p['name']}")
                st.markdown('<hr style="border-color:#1c1c20;margin:.25rem 0;">', unsafe_allow_html=True)

            if st.button("🗑️ Șterge proiect activ", type="secondary"):
                if st.session_state.active_project in projs:
                    del st.session_state.projects[st.session_state.active_project]
                    st.session_state.active_project = None
                    st.success("Proiect șters.")
                    st.rerun()

    # ---- Tab nou ----
    with tab_new:
        st.markdown("#### Date generale proiect")
        c1, c2 = st.columns(2)
        with c1:
            new_name   = st.text_input("Denumire proiect *", placeholder="Ex: Extindere rețea apă Canal Str. Florilor")
            new_benef  = st.text_input("Beneficiar *", placeholder="Ex: UAT Comuna Florești")
            new_loc    = st.text_input("Localitate", placeholder="Ex: Florești, Cluj")
        with c2:
            new_ghid   = st.selectbox("Ghid de finanțare *", options=list(kb.keys()),
                                       format_func=lambda x: kb[x]["nume"])
            new_smis   = st.text_input("Cod MySMIS / SMIS2021+", placeholder="Ex: 12345")
            new_status = st.selectbox("Status", ["Activ","Suspendat","Finalizat","Respins"])

        st.markdown("#### Contract de finanțare (opțional)")
        cc1, cc2 = st.columns(2)
        with cc1:
            new_val_contract    = st.number_input("Valoare totală eligibilă (lei)", min_value=0.0, value=0.0, format="%.2f")
            new_nr_contract     = st.text_input("Număr contract", placeholder="Ex: C10-2024-0001")
        with cc2:
            new_lim_consult     = st.number_input("Limită consultanță din contract (%)", min_value=0.0, max_value=100.0, value=0.0, format="%.1f")
            new_data_contract   = st.date_input("Data semnare contract", value=None)

        st.markdown("#### Note proiect")
        new_notes = st.text_area("Observații, note interne", placeholder="Notați orice informație relevantă...")

        if st.button("✅ Creează proiect", type="primary", use_container_width=True):
            if not new_name.strip():
                st.error("Denumirea proiectului este obligatorie.")
            else:
                p = new_project(new_name.strip(), new_ghid, new_benef, new_smis, new_loc)
                p["status"] = new_status
                p["notes"] = new_notes
                if new_val_contract > 0:
                    p["contract_data"]["valoare_totala_eligibila"] = new_val_contract
                if new_lim_consult > 0:
                    p["contract_data"]["limita_consultanta_procent"] = new_lim_consult
                if new_nr_contract:
                    p["contract_data"]["numar_contract"] = new_nr_contract
                if new_data_contract:
                    p["contract_data"]["data_semnare"] = str(new_data_contract)
                st.session_state.projects[p["id"]] = p
                st.session_state.active_project = p["id"]
                st.success(f"✅ Proiect '{new_name}' creat și selectat ca activ!")
                st.rerun()

    # ---- Tab editare ----
    with tab_edit:
        proj = get_active()
        if not proj:
            st.markdown('<div class="alert a-info">Selectați un proiect activ din lista de proiecte sau din sidebar.</div>', unsafe_allow_html=True)
        else:
            st.markdown(f"#### Editare: {proj['name']}")
            ec1, ec2 = st.columns(2)
            with ec1:
                proj["name"]       = st.text_input("Denumire", value=proj["name"], key="edit_name")
                proj["beneficiar"] = st.text_input("Beneficiar", value=proj.get("beneficiar",""), key="edit_benef")
                proj["localitate"] = st.text_input("Localitate", value=proj.get("localitate",""), key="edit_loc")
            with ec2:
                proj["ghid"]   = st.selectbox("Ghid", options=list(kb.keys()),
                                               format_func=lambda x: kb[x]["nume"],
                                               index=list(kb.keys()).index(proj.get("ghid","PNRR_C10")),
                                               key="edit_ghid")
                proj["cod_smis"] = st.text_input("Cod MySMIS", value=proj.get("cod_smis",""), key="edit_smis")
                proj["status"]   = st.selectbox("Status", ["Activ","Suspendat","Finalizat","Respins"],
                                                  index=["Activ","Suspendat","Finalizat","Respins"].index(proj.get("status","Activ")),
                                                  key="edit_status")

            st.markdown("#### Contract de finanțare")
            cd = proj.get("contract_data", {})
            ec3, ec4 = st.columns(2)
            with ec3:
                val_c = st.number_input("Valoare eligibilă contract (lei)", min_value=0.0,
                                        value=float(cd.get("valoare_totala_eligibila", 0)), key="edit_val_c")
                lim_c = st.number_input("Limită consultanță (%)", min_value=0.0, max_value=100.0,
                                        value=float(cd.get("limita_consultanta_procent", 0)), key="edit_lim_c")
            with ec4:
                nr_c  = st.text_input("Nr. contract", value=cd.get("numar_contract",""), key="edit_nr_c")
            if val_c > 0: cd["valoare_totala_eligibila"] = val_c
            if lim_c > 0: cd["limita_consultanta_procent"] = lim_c
            if nr_c:       cd["numar_contract"] = nr_c
            proj["contract_data"] = cd

            proj["notes"] = st.text_area("Note", value=proj.get("notes",""), key="edit_notes")

            if st.button("💾 Salvează modificările", type="primary"):
                save_active(proj)
                st.success("Proiect actualizat!")

# ════════════════════════════════════════════════════════════════
# PAGE: DOCUMENTE
# ════════════════════════════════════════════════════════════════
elif page == "documente":
    proj = get_active()
    st.markdown("""
    <div class="page-hdr">
      <h1>Documente</h1>
      <p>Încărcați și gestionați toate documentele proiectului activ</p>
    </div>
    """, unsafe_allow_html=True)

    if not proj:
        st.markdown('<div class="alert a-info">⚠️ Selectați sau creați un proiect din secțiunea <b>Proiecte</b> pentru a încărca documente.</div>', unsafe_allow_html=True)
    else:
        st.markdown(f'<div class="alert a-sky"><b>📁 Proiect activ:</b> {proj["name"]} &nbsp;·&nbsp; {kb.get(proj["ghid"],{}).get("nume","")}</div>', unsafe_allow_html=True)

        doc_tabs = st.tabs(["📊 Deviz General", "📄 Contract Finanțare", "📘 Ghid Solicitant", "📋 Cerere Finanțare", "💼 Oferte / Liste Cantități", "📎 Alte Documente"])

        # ── Tab: Deviz General ──
        with doc_tabs[0]:
            st.markdown("#### Încarcă Deviz General (Excel)")
            st.markdown('<div class="alert a-info" style="font-size:.82rem;">Format acceptat: <b>.xlsx</b> sau <b>.xls</b> — structura HG 907/2016 cu sheet <b>DG</b>. Puteți încărca mai multe versiuni (SF, DALI, PT, etc.).</div>', unsafe_allow_html=True)

            dv_col1, dv_col2 = st.columns([3,1])
            with dv_col1:
                dv_file = st.file_uploader("Selectați fișier Excel", type=["xlsx","xls"], key="dv_upload",
                                            label_visibility="collapsed")
            with dv_col2:
                dv_faza = st.selectbox("Faza", ["SF","DALI","PT","Achiziție","Finalizare","Actualizare"], key="dv_faza")

            if dv_file and st.button("⬆️ Procesează și adaugă deviz", type="primary", key="dv_add"):
                with st.spinner("Se parsează devizul..."):
                    file_bytes = dv_file.read()
                    capitole, summary, results, parser = run_parse_and_validate(
                        file_bytes, proj["ghid"], proj.get("contract_data", {}))
                    entry = {
                        "name": dv_file.name,
                        "faza": dv_faza,
                        "timestamp": datetime.now().isoformat(),
                        "fhash": file_hash(file_bytes),
                        "capitole": capitole,
                        "summary": summary,
                        "results": results,
                        "tva_discrepante": parser.tva_discrepante,
                        "parser_errors": parser.errors,
                        "parser_warnings": parser.warnings,
                        "total_deviz": parser.get_total_deviz(),
                        "total_cu_tva": parser.get_total_cu_tva(),
                    }
                    proj["devize"].append(entry)
                    save_active(proj)
                scor = results.get("scor_eligibilitate", 0)
                erori_n = results.get("total_erori", 0)
                st.success(f"✅ Deviz procesat! Scor: {scor}% · {erori_n} erori · {fmt_lei(entry['total_deviz'])}")

            # Lista devize existente
            if proj["devize"]:
                st.markdown("---")
                st.markdown(f"**{len(proj['devize'])} deviz(e) în proiect**")
                for i, dv in enumerate(reversed(proj["devize"])):
                    idx = len(proj["devize"]) - 1 - i
                    scor = dv["results"].get("scor_eligibilitate", 0)
                    erori_n = dv["results"].get("total_erori", 0)
                    scor_class = "b-grn" if scor>=80 else "b-amb" if scor>=50 else "b-red"
                    st.markdown(f"""
                    <div class="doc-card">
                      <div class="doc-icon">📊</div>
                      <div class="doc-info">
                        <div class="doc-name">{dv['name']} &nbsp;<span class="badge b-sky">{dv['faza']}</span></div>
                        <div class="doc-meta">{dv['timestamp'][:16].replace('T',' ')} &nbsp;·&nbsp;
                          <span style="font-family:monospace;">{fmt_lei(dv['total_deviz'])}</span>
                        </div>
                      </div>
                      <span class="badge {scor_class}">{scor:.0f}%</span>
                      {'<span class="badge b-red">'+str(erori_n)+' erori</span>' if erori_n else '<span class="badge b-grn">OK</span>'}
                    </div>
                    """, unsafe_allow_html=True)
                    if st.button("🗑️ Șterge", key=f"del_dv_{idx}", help="Șterge această versiune"):
                        proj["devize"].pop(idx)
                        save_active(proj)
                        st.rerun()

        # ── Tab: Contract Finanțare ──
        with doc_tabs[1]:
            st.markdown("#### Contract de Finanțare (PDF)")
            st.markdown('<div class="alert a-info" style="font-size:.82rem;">Încărcați contractul semnat. Dacă aveți Claude AI activ, sistemul va extrage automat valorile cheie (valoare eligibilă, limite procentuale, termene).</div>', unsafe_allow_html=True)

            cf_file = st.file_uploader("Contract PDF", type=["pdf"], key="cf_upload", label_visibility="collapsed")
            if cf_file:
                cf_bytes = cf_file.read()
                st.markdown(f'<div class="doc-card"><div class="doc-icon">📄</div><div class="doc-info"><div class="doc-name">{cf_file.name}</div><div class="doc-meta">{cf_file.size/1024:.1f} KB</div></div><span class="badge b-grn">Încărcat</span></div>', unsafe_allow_html=True)

                col_cf1, col_cf2 = st.columns(2)
                with col_cf1:
                    if st.button("💾 Salvează contract", type="primary", key="save_cf"):
                        proj["contract_pdf"] = {
                            "name": cf_file.name,
                            "timestamp": datetime.now().isoformat(),
                            "size": cf_file.size,
                        }
                        save_active(proj)
                        st.success("Contract salvat în proiect!")
                with col_cf2:
                    if st.session_state.api_key and st.button("🤖 Extrage date cu AI", key="ai_cf"):
                        with st.spinner("Claude citește contractul..."):
                            try:
                                import PyPDF2
                                reader = PyPDF2.PdfReader(BytesIO(cf_bytes))
                                text = "\n".join(page_obj.extract_text() or "" for page_obj in reader.pages[:10])
                            except:
                                text = "Nu s-a putut extrage textul din PDF."
                            system = """Ești expert în finanțări publice din România. Dintr-un text de contract de finanțare,
extrage EXCLUSIV în format JSON (fără markdown, fără explicații, DOAR JSON):
{
  "valoare_totala_eligibila": <număr float sau null>,
  "limita_consultanta_procent": <număr float sau null>,
  "numar_contract": "<string sau null>",
  "data_semnare": "<YYYY-MM-DD sau null>",
  "perioada_implementare_luni": <int sau null>,
  "rata_cofinantare_procent": <float sau null>,
  "beneficiar": "<string sau null>",
  "obiectiv": "<string scurt sau null>"
}"""
                            raw = call_claude(system, [{"role":"user","content":f"Text contract:\n{text[:4000]}"}], st.session_state.api_key)
                            try:
                                parsed = json.loads(re.sub(r'```[a-z]*','',raw).strip())
                                for k, v in parsed.items():
                                    if v is not None:
                                        proj["contract_data"][k] = v
                                save_active(proj)
                                st.success("✅ Date extrase și salvate în proiect!")
                                st.json(parsed)
                            except:
                                st.warning("Nu s-au putut parsa datele. Răspuns AI:")
                                st.text(raw)

            # Afișare date contract curente
            cd = proj.get("contract_data", {})
            if cd:
                st.markdown("---")
                st.markdown("**Date contract salvate:**")
                rows = [(k.replace("_"," ").title(), str(v)) for k,v in cd.items() if v]
                st.markdown(
                    "<div class='tbl-wrap'><table class='nice'><thead><tr><th>Câmp</th><th>Valoare</th></tr></thead><tbody>"
                    + "".join(f"<tr><td>{r[0]}</td><td style='font-family:monospace;'>{r[1]}</td></tr>" for r in rows)
                    + "</tbody></table></div>", unsafe_allow_html=True)

                st.markdown("**Editare manuală:**")
                mc1, mc2 = st.columns(2)
                with mc1:
                    v_new = st.number_input("Valoare eligibilă (lei)", value=float(cd.get("valoare_totala_eligibila",0)), min_value=0.0, key="cd_val")
                    lim_new = st.number_input("Limită consultanță (%)", value=float(cd.get("limita_consultanta_procent",0)), min_value=0.0, key="cd_lim")
                with mc2:
                    nr_new = st.text_input("Număr contract", value=cd.get("numar_contract",""), key="cd_nr")
                    period_new = st.number_input("Durată implementare (luni)", value=int(cd.get("perioada_implementare_luni",0)), min_value=0, key="cd_per")
                if st.button("💾 Actualizează datele contractului", key="save_cd"):
                    if v_new > 0: proj["contract_data"]["valoare_totala_eligibila"] = v_new
                    if lim_new > 0: proj["contract_data"]["limita_consultanta_procent"] = lim_new
                    if nr_new: proj["contract_data"]["numar_contract"] = nr_new
                    if period_new > 0: proj["contract_data"]["perioada_implementare_luni"] = period_new
                    save_active(proj)
                    st.success("Contract actualizat!")

        # ── Tab: Ghid Solicitant ──
        with doc_tabs[2]:
            st.markdown("#### Ghid Solicitant (PDF)")
            st.markdown('<div class="alert a-info" style="font-size:.82rem;">Încărcați Ghidul Solicitantului specific. Dacă AI este activ, poate răspunde la întrebări specifice din ghid în secțiunea Chat AI.</div>', unsafe_allow_html=True)
            gs_file = st.file_uploader("Ghid PDF", type=["pdf"], key="gs_upload", label_visibility="collapsed")
            if gs_file:
                st.markdown(f'<div class="doc-card"><div class="doc-icon">📘</div><div class="doc-info"><div class="doc-name">{gs_file.name}</div><div class="doc-meta">{gs_file.size/1024:.1f} KB · Ghid Solicitant</div></div></div>', unsafe_allow_html=True)
                if st.button("💾 Salvează ghidul", key="save_gs"):
                    proj["ghid_pdf"] = {"name": gs_file.name, "timestamp": datetime.now().isoformat(), "size": gs_file.size}
                    save_active(proj)
                    st.success("Ghid salvat!")
            if proj.get("ghid_pdf"):
                st.markdown(f'<div class="alert a-ok">✅ Ghid încărcat: <b>{proj["ghid_pdf"]["name"]}</b></div>', unsafe_allow_html=True)

        # ── Tab: Cerere Finanțare ──
        with doc_tabs[3]:
            st.markdown("#### Cerere de Finanțare (PDF)")
            cr_file = st.file_uploader("Cerere PDF", type=["pdf"], key="cr_upload", label_visibility="collapsed")
            if cr_file:
                st.markdown(f'<div class="doc-card"><div class="doc-icon">📋</div><div class="doc-info"><div class="doc-name">{cr_file.name}</div><div class="doc-meta">{cr_file.size/1024:.1f} KB</div></div></div>', unsafe_allow_html=True)
                if st.button("💾 Salvează cererea", key="save_cr"):
                    proj["cerere_pdf"] = {"name": cr_file.name, "timestamp": datetime.now().isoformat()}
                    save_active(proj)
                    st.success("Cerere salvată!")
            if proj.get("cerere_pdf"):
                st.markdown(f'<div class="alert a-ok">✅ Cerere: <b>{proj["cerere_pdf"]["name"]}</b></div>', unsafe_allow_html=True)

        # ── Tab: Oferte / Liste ──
        with doc_tabs[4]:
            st.markdown("#### Oferte & Liste de Cantități (Excel)")
            st.markdown('<div class="alert a-info" style="font-size:.82rem;">Încărcați ofertele comparative sau listele de cantități pentru a compara cu valorile din deviz.</div>', unsafe_allow_html=True)
            of_file = st.file_uploader("Selectați fișier Excel", type=["xlsx","xls"], key="of_upload",
                                        label_visibility="collapsed")
            of_tip = st.selectbox("Tipul documentului", ["Ofertă furnizor","Listă cantități","Deviz ofertant","Caiet de sarcini","Altele"], key="of_tip")
            if of_file and st.button("⬆️ Adaugă", type="primary", key="add_of"):
                of_bytes = of_file.read()
                try:
                    df_of = pd.read_excel(BytesIO(of_bytes), nrows=50)
                    proj["oferte"].append({
                        "name": of_file.name, "tip": of_tip,
                        "timestamp": datetime.now().isoformat(),
                        "preview": df_of.head(10).to_dict("records"),
                    })
                    save_active(proj)
                    st.success(f"✅ '{of_file.name}' adăugat!")
                    st.dataframe(df_of.head(10), use_container_width=True)
                except Exception as e:
                    st.error(f"Eroare la citire: {e}")

            if proj["oferte"]:
                st.markdown(f"**{len(proj['oferte'])} oferte / liste încărcate:**")
                for i, of in enumerate(proj["oferte"]):
                    st.markdown(f"""
                    <div class="doc-card">
                      <div class="doc-icon">💼</div>
                      <div class="doc-info">
                        <div class="doc-name">{of['name']}</div>
                        <div class="doc-meta">{of['timestamp'][:10]} &nbsp;·&nbsp; {of['tip']}</div>
                      </div>
                    </div>
                    """, unsafe_allow_html=True)
                    if st.button(f"🗑️", key=f"del_of_{i}"):
                        proj["oferte"].pop(i); save_active(proj); st.rerun()

        # ── Tab: Alte Documente ──
        with doc_tabs[5]:
            st.markdown("#### Alte Documente")
            st.markdown('<div class="alert a-info" style="font-size:.82rem;">Documente auxiliare: studii de teren, avize, acorduri de mediu, expertize tehnice, audituri energetice etc.</div>', unsafe_allow_html=True)
            ad_file = st.file_uploader("Selectați orice fișier", type=["pdf","xlsx","xls","docx","doc","jpg","png"], key="ad_upload",
                                        label_visibility="collapsed", accept_multiple_files=True)
            ad_tip = st.selectbox("Categoria", ["Studiu de teren","Aviz","Acord de mediu","Expertiză tehnică","Audit energetic","Documentație GIS","Altele"], key="ad_tip")
            if ad_file and st.button("⬆️ Adaugă documentele selectate", type="primary", key="add_ad"):
                for f in ad_file:
                    proj["alte_documente"].append({"name": f.name, "tip": ad_tip, "timestamp": datetime.now().isoformat(), "size": f.size})
                save_active(proj)
                st.success(f"✅ {len(ad_file)} document(e) adăugate!")

            if proj["alte_documente"]:
                st.markdown(f"**{len(proj['alte_documente'])} documente:**")
                for i, ad in enumerate(proj["alte_documente"]):
                    ext = ad["name"].split(".")[-1].upper()
                    icon = {"PDF":"📄","XLSX":"📊","XLS":"📊","DOCX":"📝","DOC":"📝","JPG":"🖼️","PNG":"🖼️"}.get(ext,"📎")
                    st.markdown(f"""
                    <div class="doc-card">
                      <div class="doc-icon">{icon}</div>
                      <div class="doc-info">
                        <div class="doc-name">{ad['name']}</div>
                        <div class="doc-meta">{ad['timestamp'][:10]} &nbsp;·&nbsp; {ad['tip']}</div>
                      </div>
                      <span class="badge b-ind">{ext}</span>
                    </div>
                    """, unsafe_allow_html=True)

# ════════════════════════════════════════════════════════════════
# PAGE: VALIDARE
# ════════════════════════════════════════════════════════════════
elif page == "validare":
    proj = get_active()
    st.markdown("""
    <div class="page-hdr">
      <h1>Validare & Analiză</h1>
      <p>Verificare conformitate deviz față de ghidul de finanțare</p>
    </div>
    """, unsafe_allow_html=True)

    if not proj:
        st.markdown('<div class="alert a-info">Selectați un proiect activ.</div>', unsafe_allow_html=True)
    elif not proj["devize"]:
        st.markdown('<div class="alert a-warn">⚠️ Proiectul nu are niciun deviz procesat. Mergeți la <b>Documente → Deviz General</b> pentru a încărca unul.</div>', unsafe_allow_html=True)
        if st.button("➡️ Mergi la Documente", type="primary"):
            st.session_state.page = "documente"; st.rerun()
    else:
        # Selector versiune deviz
        dv_names = [f"{dv['faza']} — {dv['name']} ({dv['timestamp'][:10]})" for dv in proj["devize"]]
        sel_dv_idx = st.selectbox("Versiune deviz de analizat", range(len(dv_names)),
                                   format_func=lambda i: dv_names[i],
                                   index=len(dv_names)-1)
        dv = proj["devize"][sel_dv_idx]
        results = dv["results"]
        summary = dv["summary"]
        capitole = dv["capitole"]
        scor = results.get("scor_eligibilitate", 0)
        erori = results.get("erori", [])
        ok_list = results.get("ok", [])
        total = dv.get("total_deviz", 0)

        # KPIs
        st.markdown(f"""
        <div class="kpi-grid">
          <div class="kpi">
            <div class="kpi-label">Total deviz</div>
            <div class="kpi-value ind" style="font-size:1.6rem;">{fmt_lei(total)}</div>
            <div class="kpi-sub">fără TVA</div>
          </div>
          <div class="kpi">
            <div class="kpi-label">Scor eligibilitate</div>
            <div class="kpi-value {'grn' if scor>=80 else 'amb' if scor>=50 else 'red'}">{scor:.0f}%</div>
            <div class="kpi-sub">{results.get('total_ok',0)} OK · {results.get('total_erori',0)} erori</div>
          </div>
          <div class="kpi">
            <div class="kpi-label">Capitole procesate</div>
            <div class="kpi-value sky">{len(capitole)}</div>
          </div>
          <div class="kpi">
            <div class="kpi-label">Faza proiect</div>
            <div class="kpi-value white" style="font-size:1.3rem;">{dv['faza']}</div>
          </div>
          <div class="kpi">
            <div class="kpi-label">Disc. TVA</div>
            <div class="kpi-value {'amb' if dv.get('tva_discrepante') else 'grn'}">{len(dv.get('tva_discrepante',[]))}</div>
            <div class="kpi-sub">subcapitole</div>
          </div>
        </div>
        """, unsafe_allow_html=True)

        tabs_val = st.tabs(["🎯 Conformitate", "📊 Structură", "📈 Grafice", "🔢 TVA", "🤖 Analiză AI", "💬 Chat AI"])

        # ── Tab Conformitate ──
        with tabs_val[0]:
            col_g, col_r = st.columns([1,2], gap="large")
            with col_g:
                st.plotly_chart(gauge(scor), use_container_width=True, config={"displayModeBar":False})
                # progress per capita
                st.markdown("**Verificări detaliate:**")
                for item in ok_list + erori:
                    is_err = item in erori
                    pct = item.get("procent_actual", 0)
                    lim = item.get("limita", 0)
                    if lim > 0:
                        fill_w = min(100, pct / (item["limita"] / (item["valoare_actuala"] / pct * 100) * 100 * 100) * 100) if pct > 0 else 0
                        fill_w = min(100, (pct / (item["limita"] / summary.get("CAPITOLUL 4", 1) * 100)) * 100) if pct > 0 else 0
                    color = "#f43f5e" if is_err else "#10b981"
                    st.markdown(f"""
                    <div style="margin:.4rem 0;">
                      <div style="display:flex;justify-content:space-between;font-size:.8rem;color:#a1a1aa;margin-bottom:.2rem;">
                        <span>{item['capitol']}</span>
                        <span style="font-family:monospace;">{pct:.1f}%</span>
                      </div>
                      <div class="prog-wrap">
                        <div class="prog-fill" style="width:{min(100,pct/(item.get('limita',1)/max(summary.get('CAPITOLUL 4',1),1)*100)*100 if item.get('limita',0)>0 else 0):.0f}%;background:{color};"></div>
                      </div>
                    </div>
                    """, unsafe_allow_html=True)

            with col_r:
                if erori:
                    st.markdown("#### ❌ Erori de conformitate")
                    for err in erori:
                        st.markdown(f"""
                        <div class="alert a-err">
                          <span class="badge b-red">{err['cod']}</span>
                          <strong style="display:block;margin:.3rem 0;">{err['capitol']}</strong>
                          {err['mesaj']}<br>
                          <small style="color:#71717a;">{err['detaliu']}</small>
                          <div style="margin-top:.6rem;padding:.6rem .8rem;background:rgba(245,158,11,.08);border-radius:6px;font-size:.82rem;">
                            💡 <b>Recomandare:</b> {err['recomandare']}
                          </div>
                          {'<div style="font-size:.72rem;color:#52525b;margin-top:.3rem;">📖 ' + err.get('referinta','') + '</div>' if err.get('referinta') else ''}
                        </div>
                        """, unsafe_allow_html=True)
                else:
                    st.markdown('<div class="alert a-ok"><strong>✅ Nicio eroare de eligibilitate!</strong><br>Devizul respectă toate regulile din ghidul selectat.</div>', unsafe_allow_html=True)

                if ok_list:
                    with st.expander(f"✅ {len(ok_list)} verificări trecute"):
                        for ok in ok_list:
                            st.markdown(f"""
                            <div class="alert a-ok" style="padding:.65rem 1rem;">
                              <span class="badge b-grn">{ok['cod']}</span> {ok['mesaj']}
                              {'<div style="font-size:.72rem;color:#52525b;">📖 ' + ok.get('referinta','') + '</div>' if ok.get('referinta') else ''}
                            </div>
                            """, unsafe_allow_html=True)

                if dv.get("parser_warnings"):
                    with st.expander("⚠️ Avertismente parser"):
                        for w in dv["parser_warnings"]:
                            st.markdown(f'<div class="alert a-warn">{w}</div>', unsafe_allow_html=True)

        # ── Tab Structură ──
        with tabs_val[1]:
            st.markdown("#### Structura completă a devizului")
            # Summary table
            cap_rows = []
            for cap_key in sorted(capitole.keys()):
                cap = capitole[cap_key]
                val = cap.get("total_verificat", cap.get("valoare", 0.0))
                pct_t = val/total*100 if total > 0 else 0
                cap_rows.append({"Capitol": cap_key, "Denumire": cap.get("denumire","")[:60],
                                  "Valoare fără TVA": val, "% din total": pct_t})
            df_caps = pd.DataFrame(cap_rows)
            st.dataframe(df_caps.style.format({
                "Valoare fără TVA": "{:,.2f}", "% din total": "{:.1f}%"}),
                use_container_width=True, hide_index=True)

            st.markdown("---")
            for cap_key, cap_info in sorted(capitole.items()):
                val = cap_info.get("total_verificat", cap_info.get("valoare", 0.0))
                pct = val/total*100 if total>0 else 0
                with st.expander(f"{cap_key} · {cap_info.get('denumire','')[:50]} · {val:,.2f} lei ({pct:.1f}%)"):
                    subcaps = cap_info.get("subcapitole", {})
                    if subcaps:
                        sub_rows = []
                        for sk, sv in sorted(subcaps.items()):
                            sub_rows.append({
                                "Subcap.": sk, "Denumire": sv.get("denumire","")[:70],
                                "Val. fără TVA": sv.get("valoare",0), "TVA": sv.get("tva",0),
                                "Val. cu TVA": sv.get("valoare_cu_tva",0),
                                "Linii": len(sv.get("linii",[]))
                            })
                        st.dataframe(pd.DataFrame(sub_rows).style.format({
                            "Val. fără TVA":"{:,.2f}","TVA":"{:,.2f}","Val. cu TVA":"{:,.2f}"}),
                            use_container_width=True, hide_index=True)
                        # Show detail lines for first subcap
                        for sk, sv in list(subcaps.items())[:3]:
                            if sv.get("linii"):
                                with st.expander(f"Linii detaliu {sk}: {sv.get('denumire','')[:40]}"):
                                    df_linii = pd.DataFrame(sv["linii"])
                                    if not df_linii.empty:
                                        st.dataframe(df_linii.style.format({
                                            "valoare":"{:,.2f}","tva":"{:,.2f}","valoare_cu_tva":"{:,.2f}"}),
                                            use_container_width=True, hide_index=True)

        # ── Tab Grafice ──
        with tabs_val[2]:
            gc1, gc2 = st.columns(2, gap="large")
            cap_labels = [f"Cap.{i}" for i in range(1,7)]
            cap_vals   = [summary.get(f"CAPITOLUL {i}", 0) for i in range(1,7)]
            non_zero_l = [cap_labels[i] for i,v in enumerate(cap_vals) if v>0]
            non_zero_v = [v for v in cap_vals if v>0]
            with gc1:
                st.markdown("**Distribuție buget pe capitole**")
                st.plotly_chart(donut(non_zero_l, non_zero_v), use_container_width=True, config={"displayModeBar":False})
            with gc2:
                st.markdown("**Valori subcapitole principale**")
                sub_keys = sorted([k for k in summary if re.match(r'^\d+\.\d+$',k) and summary[k]>0])
                sub_vals = [summary[k] for k in sub_keys]
                sub_colors = ["#6366f1"]*len(sub_keys)
                st.plotly_chart(bar_chart(sub_keys, sub_vals, sub_colors), use_container_width=True, config={"displayModeBar":False})

            # Comparare vs limite
            st.markdown("**Subcapitole critice vs. limite ghid (%)**")
            reguli = kb[proj["ghid"]].get("reguli_eligibilitate", {})
            cap4 = max(summary.get("CAPITOLUL 4", 1.0), 1.0)
            h_labels, h_actuals, h_limits, h_colors = [], [], [], []
            for rk, rv in reguli.items():
                mapping = {"Cap_3_5_Proiectare":"3.5","Cap_3_7_Consultanta":"3.7",
                           "Cap_5_3_Diverse_Neprevazute":"5.3","Cap_1_5_Organizare_Santier":"1.5"}
                sk = mapping.get(rk)
                if sk:
                    val = summary.get(sk, 0.0)
                    if val > 0:
                        pct_a = val/cap4*100
                        pct_l = rv["limita_procentuala"]
                        h_labels.append(sk); h_actuals.append(val)
                        h_limits.append(pct_l/100*cap4)
                        h_colors.append("#10b981" if pct_a<=pct_l else "#f43f5e")
            if h_labels:
                st.plotly_chart(hbar(h_labels, h_actuals, h_limits, h_colors),
                               use_container_width=True, config={"displayModeBar":False})

            # Evoluție istorică (dacă mai multe versiuni)
            if len(proj["devize"]) > 1:
                st.markdown("**Evoluție valoare totală deviz pe versiuni**")
                hist_x = [f"{dv['faza']} {dv['timestamp'][:10]}" for dv in proj["devize"]]
                hist_y = [dv.get("total_deviz",0) for dv in proj["devize"]]
                st.plotly_chart(area_chart(hist_x, hist_y), use_container_width=True, config={"displayModeBar":False})

        # ── Tab TVA ──
        with tabs_val[3]:
            st.markdown("#### Verificare TVA – cotă standard 19%")
            tva_disc = dv.get("tva_discrepante", [])
            if tva_disc:
                st.markdown(f'<div class="alert a-warn">⚠️ {len(tva_disc)} discrepanțe TVA detectate față de cota de 19%.</div>', unsafe_allow_html=True)
                df_tva = pd.DataFrame(tva_disc)
                st.dataframe(df_tva.style.format({c:"{:,.2f}" for c in df_tva.select_dtypes("number").columns}),
                             use_container_width=True, hide_index=True)
            else:
                st.markdown('<div class="alert a-ok">✅ Nicio discrepanță TVA – toate valorile respectă cota de 19%.</div>', unsafe_allow_html=True)

            # TVA summary per cap
            st.markdown("---")
            st.markdown("**Rezumat TVA pe capitole:**")
            tva_rows = []
            for cap_key, cap_info in sorted(capitole.items()):
                val   = cap_info.get("total_verificat", cap_info.get("valoare", 0.0))
                val_c = cap_info.get("total_verificat_cu_tva", 0.0)
                tva   = val_c - val if val_c > 0 else 0.0
                expected = round(val * 0.19, 2)
                disc = abs(tva - expected) > 10 and val > 0
                tva_rows.append({"Capitol": cap_key, "Fără TVA (lei)": val,
                                  "TVA declarat (lei)": tva, "TVA calculat 19% (lei)": expected,
                                  "Cu TVA (lei)": val_c, "Status": "⚠️ Disc." if disc else "✅ OK"})
            if tva_rows:
                df_tva2 = pd.DataFrame(tva_rows)
                st.dataframe(df_tva2.style.format({c:"{:,.2f}" for c in ["Fără TVA (lei)","TVA declarat (lei)","TVA calculat 19% (lei)","Cu TVA (lei)"]}),
                             use_container_width=True, hide_index=True)

        # ── Tab Analiză AI ──
        with tabs_val[4]:
            if not st.session_state.api_key:
                st.markdown('<div class="alert a-info">🤖 Introduceți cheia API Anthropic în sidebar pentru a activa analiza AI.</div>', unsafe_allow_html=True)
            else:
                deviz_ctx = json.dumps({k:v for k,v in summary.items() if v>0}, indent=2, ensure_ascii=False)
                ghid_ctx  = json.dumps(kb[proj["ghid"]], indent=2, ensure_ascii=False)
                err_ctx   = json.dumps(erori, indent=2, ensure_ascii=False)
                SYSTEM = f"""Ești un expert senior în finanțări publice din România (PNRR, AFM, POR, HG 907/2016).
Proiect: {proj['name']}
Beneficiar: {proj.get('beneficiar','necunoscut')}
Ghid: {kb[proj['ghid']]['nume']}
Faza: {dv['faza']}
Deviz (lei fără TVA): {deviz_ctx}
Reguli ghid: {ghid_ctx}
Erori detectate: {err_ctx}
Scor eligibilitate: {scor}%
Răspunde în română, structurat, cu sume exacte și referințe legislative."""

                col_ai1, col_ai2 = st.columns(2)
                analyses = {
                    "📋 Raport complet de conformitate": "Generează un raport detaliat de conformitate cu:\n1. Rezumat executiv (stare generală, scor, riscuri principale)\n2. Analiza fiecărei erori detectate (impact juridic, risc la audit)\n3. Recomandări concrete cu sume exacte\n4. Pași următori recomandați",
                    "⚠️ Riscuri la audit UCVAP/Curte de Conturi": "Identifică și explică toate riscurile care pot apărea la un control UCVAP sau audit al Curții de Conturi, chiar dacă nu sunt erori formale. Include: cheltuieli contestabile, documentație insuficientă, ambiguități de eligibilitate.",
                    "💡 Plan de optimizare bugetară": "Propune un plan concret de redistribuire a valorilor din deviz pentru:\n1. Eliminiarea tuturor erorilor de conformitate\n2. Optimizarea încadrării în limitele ghidului\n3. Maximizarea valorii eligibile\nFii specific cu sumele exacte de mutat și între ce capitole.",
                    "📖 Explicație ghid în limbaj simplu": f"Explică în limbaj simplu regulile din ghidul {kb[proj['ghid']]['nume']} aplicabile acestui deviz. Ce înseamnă fiecare limită procentuală, cum se calculează, ce consecințe are nerespectarea lor.",
                }
                for i, (title, prompt) in enumerate(analyses.items()):
                    col = col_ai1 if i % 2 == 0 else col_ai2
                    with col:
                        if st.button(title, use_container_width=True, key=f"ai_btn_{i}"):
                            with st.spinner("Claude analizează..."):
                                resp = call_claude(SYSTEM, [{"role":"user","content":prompt}], st.session_state.api_key)
                            st.session_state[f"ai_resp_{i}"] = resp
                        if st.session_state.get(f"ai_resp_{i}"):
                            with st.expander(f"Răspuns AI: {title}", expanded=True):
                                st.markdown(st.session_state[f"ai_resp_{i}"])

        # ── Tab Chat AI ──
        with tabs_val[5]:
            if not st.session_state.api_key:
                st.markdown('<div class="alert a-info">Introduceți cheia API în sidebar.</div>', unsafe_allow_html=True)
            else:
                deviz_ctx_c = json.dumps({k:v for k,v in summary.items() if v>0}, indent=2, ensure_ascii=False)
                SYSTEM_CHAT = f"""Ești un expert în finanțări publice din România. Ajuți cu Devizul General al proiectului:
Proiect: {proj['name']} | Ghid: {kb[proj['ghid']]['nume']} | Faza: {dv['faza']}
Deviz: {deviz_ctx_c}
Scor: {scor}% | Erori: {len(erori)}
Răspunde în română, concis și precis, cu sume și procente exacte când e relevant."""

                # Display chat
                chat = proj.get("chat", [])
                for msg in chat:
                    if msg["role"] == "user":
                        st.markdown(f"""
                        <div class="chat-msg">
                          <div class="chat-avatar av-user">Tu</div>
                          <div class="chat-body body-user">{msg['content']}</div>
                        </div>""", unsafe_allow_html=True)
                    else:
                        st.markdown(f"""
                        <div class="chat-msg">
                          <div class="chat-avatar av-ai">AI</div>
                          <div class="chat-body body-ai">{msg['content']}</div>
                        </div>""", unsafe_allow_html=True)

                # Suggested questions
                if not chat:
                    st.markdown("**Întrebări sugerate:**")
                    suggestions = [
                        "Care este riscul principal la un control ANAP?",
                        "Cum redistribui cheltuielile de consultanță?",
                        "Ce documente justificative îmi trebuie pentru Cap 3.7?",
                        f"Ce înseamnă limita de {kb[proj['ghid']].get('reguli_eligibilitate',{}).get('Cap_3_7_Consultanta',{}).get('limita_procentuala','5')}% pentru consultanță?",
                    ]
                    sq_cols = st.columns(2)
                    for i, s in enumerate(suggestions):
                        with sq_cols[i%2]:
                            if st.button(f"💬 {s[:50]}...", key=f"sq_{i}", use_container_width=True):
                                proj["chat"].append({"role":"user","content":s})
                                with st.spinner("Se generează răspunsul..."):
                                    resp = call_claude(SYSTEM_CHAT, proj["chat"], st.session_state.api_key)
                                proj["chat"].append({"role":"assistant","content":resp})
                                save_active(proj)
                                st.rerun()

                # Input
                user_input = st.text_input("Întreabă ceva despre deviz...",
                                           placeholder="Ex: Pot muta suma din 3.7 în 3.5? Ce consecințe are?",
                                           key="chat_input_val")
                col_send, col_clear = st.columns([3,1])
                with col_send:
                    if st.button("▶ Trimite", type="primary", use_container_width=True, key="send_chat"):
                        if user_input.strip():
                            proj["chat"].append({"role":"user","content":user_input})
                            with st.spinner("Se generează..."):
                                resp = call_claude(SYSTEM_CHAT, proj["chat"][-10:], st.session_state.api_key)
                            proj["chat"].append({"role":"assistant","content":resp})
                            save_active(proj)
                            st.rerun()
                with col_clear:
                    if st.button("🗑 Reset", use_container_width=True, key="clear_chat"):
                        proj["chat"] = []; save_active(proj); st.rerun()

# ════════════════════════════════════════════════════════════════
# PAGE: SIMULATOR BUGETAR
# ════════════════════════════════════════════════════════════════
elif page == "simulator":
    proj = get_active()
    st.markdown("""
    <div class="page-hdr">
      <h1>Simulator Bugetar</h1>
      <p>Modificați interactiv valorile din deviz și vedeți impactul în timp real asupra eligibilității</p>
    </div>
    """, unsafe_allow_html=True)

    if not proj or not proj["devize"]:
        st.markdown('<div class="alert a-info">Încărcați un deviz în secțiunea <b>Documente</b> pentru a folosi simulatorul.</div>', unsafe_allow_html=True)
    else:
        dv = proj["devize"][-1]
        summary = dv["summary"]
        engine_sim = LogicEngineV2(KB_PATH)

        st.markdown('<div class="alert a-sky">💡 Modificați valorile din slider-e, iar analiza de eligibilitate se actualizează automat. Valorile nu se salvează în devizul original.</div>', unsafe_allow_html=True)

        cap4_orig = summary.get("CAPITOLUL 4", 0.0) or sum(v for k,v in summary.items() if k.startswith("4."))

        # Subcapitole editabile
        edit_keys = {k: summary.get(k, 0.0) for k in ["3.5","3.7","1.5","5.3"] if summary.get(k, 0.0) > 0}
        # Also allow editing capitole
        cap_keys = {k: summary.get(k,0.0) for k in [f"CAPITOLUL {i}" for i in range(1,7)] if summary.get(k,0.0) > 0}

        sim_vals = dict(summary)  # start from original

        st.markdown("### Ajustare subcapitole critice")
        sim_cols = st.columns(2)
        subcap_labels = {"3.5":"3.5 – Proiectare","3.7":"3.7 – Consultanță","1.5":"1.5 – Org. Șantier","5.3":"5.3 – Diverse/Neprevăzute"}
        for i, (sk, sv) in enumerate(edit_keys.items()):
            col = sim_cols[i%2]
            with col:
                reguli = kb[proj["ghid"]].get("reguli_eligibilitate",{})
                for rk, rv in reguli.items():
                    if sk in str(rv.get("baza_calcul","")) or (sk=="3.5" and "Proiectare" in rk) or (sk=="3.7" and "Consultanta" in rk) or (sk=="5.3" and "Diverse" in rk) or (sk=="1.5" and "Santier" in rk):
                        lim_pct = rv["limita_procentuala"]
                        lim_val = lim_pct/100 * cap4_orig
                        break
                else:
                    lim_val = sv * 2
                new_val = st.slider(
                    f"{subcap_labels.get(sk, sk)}",
                    min_value=0.0, max_value=float(max(lim_val*2, sv*2, 100000)),
                    value=float(sv), step=1000.0, format="%.0f",
                    key=f"sim_{sk}",
                )
                sim_vals[sk] = new_val
                # Show limit indicator
                lim_pct_val = new_val / cap4_orig * 100 if cap4_orig > 0 else 0
                for rk, rv in reguli.items():
                    if (sk=="3.5" and "Proiectare" in rk) or (sk=="3.7" and "Consultanta" in rk) or (sk=="5.3" and "Diverse" in rk) or (sk=="1.5" and "Santier" in rk):
                        lim_pct = rv["limita_procentuala"]
                        status_cls = "b-grn" if lim_pct_val <= lim_pct else "b-red"
                        st.markdown(f'<span class="badge {status_cls}">{lim_pct_val:.1f}% / {lim_pct:.0f}% limită</span>', unsafe_allow_html=True)
                        break

        st.markdown("---")
        st.markdown("### Ajustare capitole principale")
        cap_sim_cols = st.columns(3)
        for i, (ck, cv) in enumerate(cap_keys.items()):
            with cap_sim_cols[i%3]:
                new_cap = st.number_input(ck, min_value=0.0, value=float(cv), step=10000.0,
                                           format="%.2f", key=f"sim_cap_{ck}")
                sim_vals[ck] = new_cap

        # Recalculate
        st.markdown("---")
        sim_results = engine_sim.analyze(sim_vals, proj["ghid"], proj.get("contract_data",{}))
        sim_scor = sim_results.get("scor_eligibilitate", 0)
        orig_results = dv["results"]
        orig_scor = orig_results.get("scor_eligibilitate", 0)
        delta_scor = sim_scor - orig_scor
        sim_erori = sim_results.get("erori", [])
        orig_erori = orig_results.get("erori", [])
        delta_erori = len(sim_erori) - len(orig_erori)

        st.markdown("### Impact simulare")
        sc1, sc2, sc3, sc4 = st.columns(4)
        with sc1:
            st.markdown(f"""
            <div class="kpi">
              <div class="kpi-label">Scor original</div>
              <div class="kpi-value ind">{orig_scor:.0f}%</div>
            </div>""", unsafe_allow_html=True)
        with sc2:
            color_class = "grn" if sim_scor >= orig_scor else "red"
            st.markdown(f"""
            <div class="kpi" style="border-color:{'#10b981' if sim_scor>=orig_scor else '#f43f5e'};">
              <div class="kpi-label">Scor simulat</div>
              <div class="kpi-value {color_class}">{sim_scor:.0f}%</div>
              <div class="kpi-sub">{'+' if delta_scor>=0 else ''}{delta_scor:.0f}pp față de original</div>
            </div>""", unsafe_allow_html=True)
        with sc3:
            st.markdown(f"""
            <div class="kpi">
              <div class="kpi-label">Erori original</div>
              <div class="kpi-value {'red' if orig_erori else 'grn'}">{len(orig_erori)}</div>
            </div>""", unsafe_allow_html=True)
        with sc4:
            color_erori = "grn" if len(sim_erori) <= len(orig_erori) else "red"
            st.markdown(f"""
            <div class="kpi" style="border-color:{'#10b981' if len(sim_erori)<=len(orig_erori) else '#f43f5e'};">
              <div class="kpi-label">Erori simulate</div>
              <div class="kpi-value {color_erori}">{len(sim_erori)}</div>
              <div class="kpi-sub">{'+' if delta_erori>=0 else ''}{delta_erori} față de original</div>
            </div>""", unsafe_allow_html=True)

        if sim_erori:
            st.markdown("**Erori în scenariul simulat:**")
            for e in sim_erori:
                st.markdown(f'<div class="alert a-err"><span class="badge b-red">{e["cod"]}</span> {e["mesaj"]}</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="alert a-ok">✅ Scenariul simulat este conform – nicio eroare detectată!</div>', unsafe_allow_html=True)

        # Side by side comparison gauge
        sg1, sg2 = st.columns(2)
        with sg1:
            st.plotly_chart(gauge(orig_scor, "Original"), use_container_width=True, config={"displayModeBar":False})
        with sg2:
            st.plotly_chart(gauge(sim_scor, "Simulat"), use_container_width=True, config={"displayModeBar":False})

        # Save scenario button
        st.markdown("---")
        sc_name = st.text_input("Denumire scenariu", placeholder="Ex: Variantă consultanță redusă")
        if st.button("💾 Salvează ca versiune nouă de deviz", type="primary") and sc_name:
            entry = {
                "name": f"[SIM] {sc_name}",
                "faza": "Simulare",
                "timestamp": datetime.now().isoformat(),
                "fhash": "sim",
                "capitole": dv["capitole"],
                "summary": sim_vals,
                "results": sim_results,
                "tva_discrepante": [],
                "parser_errors": [],
                "parser_warnings": [f"Versiune simulată bazată pe {dv['name']}"],
                "total_deviz": sum(v for k,v in sim_vals.items() if k.startswith("CAPITOLUL")),
                "total_cu_tva": 0,
            }
            proj["devize"].append(entry)
            save_active(proj)
            st.success(f"✅ Scenariu '{sc_name}' salvat ca deviz versiune nouă!")

# ════════════════════════════════════════════════════════════════
# PAGE: RAPOARTE
# ════════════════════════════════════════════════════════════════
elif page == "rapoarte":
    proj = get_active()
    st.markdown("""
    <div class="page-hdr">
      <h1>Rapoarte & Export</h1>
      <p>Generați rapoarte profesionale și exportați datele proiectului</p>
    </div>
    """, unsafe_allow_html=True)

    if not proj or not proj["devize"]:
        st.markdown('<div class="alert a-info">Selectați un proiect cu devize procesate.</div>', unsafe_allow_html=True)
    else:
        dv = proj["devize"][-1]
        results = dv["results"]
        summary = dv["summary"]

        rpt_tabs = st.tabs(["⬇️ Export Date", "📊 Comparație Versiuni", "📈 Analiză Portofoliu"])

        with rpt_tabs[0]:
            st.markdown("#### Exportați datele proiectului")
            r1, r2, r3 = st.columns(3)
            with r1:
                st.markdown('<div class="card">', unsafe_allow_html=True)
                st.markdown("**📊 Raport Excel complet**")
                st.markdown('<div style="font-size:.8rem;color:#71717a;">Include: sumar deviz, erori, verificări OK, metadate proiect</div>', unsafe_allow_html=True)
                excel_b = export_excel(proj, results)
                st.download_button("⬇️ Descarcă Excel",
                    data=excel_b,
                    file_name=f"raport_{proj['name'][:20]}_{datetime.now().strftime('%Y%m%d')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True)
                st.markdown('</div>', unsafe_allow_html=True)

            with r2:
                st.markdown('<div class="card">', unsafe_allow_html=True)
                st.markdown("**📋 Date JSON structurate**")
                st.markdown('<div style="font-size:.8rem;color:#71717a;">Date brute parsate – utile pentru integrare cu sisteme externe</div>', unsafe_allow_html=True)
                json_b = json.dumps({
                    "proiect": proj["name"], "ghid": proj["ghid"],
                    "beneficiar": proj.get("beneficiar",""),
                    "data_export": datetime.now().isoformat(),
                    "summary": summary, "rezultate": results,
                    "contract": proj.get("contract_data",{}),
                }, indent=2, ensure_ascii=False).encode("utf-8")
                st.download_button("⬇️ Descarcă JSON",
                    data=json_b,
                    file_name=f"deviz_{proj['name'][:20]}_{datetime.now().strftime('%Y%m%d')}.json",
                    mime="application/json", use_container_width=True)
                st.markdown('</div>', unsafe_allow_html=True)

            with r3:
                st.markdown('<div class="card">', unsafe_allow_html=True)
                st.markdown("**📑 CSV Deviz (flat)**")
                st.markdown('<div style="font-size:.8rem;color:#71717a;">Tabelul devizului în format CSV pentru prelucrare în Excel / BI tools</div>', unsafe_allow_html=True)
                csv_rows = [{"Cheie": k, "Valoare fara TVA": v} for k,v in sorted(summary.items()) if v>0]
                csv_b = pd.DataFrame(csv_rows).to_csv(index=False, decimal=",", sep=";").encode("utf-8-sig")
                st.download_button("⬇️ Descarcă CSV",
                    data=csv_b,
                    file_name=f"deviz_flat_{datetime.now().strftime('%Y%m%d')}.csv",
                    mime="text/csv", use_container_width=True)
                st.markdown('</div>', unsafe_allow_html=True)

        with rpt_tabs[1]:
            st.markdown("#### Comparație între versiuni de deviz")
            if len(proj["devize"]) < 2:
                st.markdown('<div class="alert a-info">Aveți nevoie de cel puțin 2 versiuni de deviz pentru comparație. Încărcați o versiune nouă sau folosiți Simulatorul.</div>', unsafe_allow_html=True)
            else:
                dv_names = [f"{d['faza']} — {d['name'][:30]} ({d['timestamp'][:10]})" for d in proj["devize"]]
                cv1, cv2 = st.columns(2)
                with cv1:
                    idx1 = st.selectbox("Versiunea A", range(len(dv_names)), format_func=lambda i: dv_names[i], index=0, key="cmp_a")
                with cv2:
                    idx2 = st.selectbox("Versiunea B", range(len(dv_names)), format_func=lambda i: dv_names[i], index=len(dv_names)-1, key="cmp_b")

                dv_a, dv_b = proj["devize"][idx1], proj["devize"][idx2]
                s_a, s_b = dv_a["summary"], dv_b["summary"]

                all_keys = sorted(set(list(s_a.keys()) + list(s_b.keys())))
                cmp_rows = []
                for k in all_keys:
                    va, vb = s_a.get(k,0), s_b.get(k,0)
                    if va > 0 or vb > 0:
                        delta = vb - va
                        delta_pct = (delta/va*100) if va > 0 else 0
                        cmp_rows.append({"Cheie": k, "Versiunea A": va, "Versiunea B": vb,
                                          "Δ (lei)": delta, "Δ (%)": delta_pct})

                df_cmp = pd.DataFrame(cmp_rows)
                st.dataframe(df_cmp.style.format({
                    "Versiunea A":"{:,.2f}","Versiunea B":"{:,.2f}","Δ (lei)":"{:+,.2f}","Δ (%)":"{:+.1f}%"})
                    .applymap(lambda v: "color:#10b981" if isinstance(v,str) and v.startswith("+") else
                              "color:#f43f5e" if isinstance(v,str) and v.startswith("-") else "",
                              subset=["Δ (lei)","Δ (%)"]),
                    use_container_width=True, hide_index=True)

                # Comparison KPIs
                st.markdown("---")
                total_a = dv_a.get("total_deviz",0)
                total_b = dv_b.get("total_deviz",0)
                scor_a  = dv_a["results"].get("scor_eligibilitate",0)
                scor_b  = dv_b["results"].get("scor_eligibilitate",0)
                ck1, ck2, ck3, ck4 = st.columns(4)
                with ck1: st.metric("Total A", fmt_lei(total_a))
                with ck2: st.metric("Total B", fmt_lei(total_b), delta=fmt_lei(total_b-total_a))
                with ck3: st.metric("Scor A", f"{scor_a:.0f}%")
                with ck4: st.metric("Scor B", f"{scor_b:.0f}%", delta=f"{scor_b-scor_a:+.0f}pp")

        with rpt_tabs[2]:
            all_projs = st.session_state.projects
            if not all_projs:
                st.markdown('<div class="alert a-info">Niciun proiect în portofoliu.</div>', unsafe_allow_html=True)
            else:
                st.markdown("#### Analiză portofoliu – toate proiectele")
                rows_port = []
                for pid, p in all_projs.items():
                    last = p["devize"][-1] if p["devize"] else None
                    rows_port.append({
                        "Proiect": p["name"],
                        "Beneficiar": p.get("beneficiar","—"),
                        "Ghid": kb.get(p["ghid"],{}).get("nume","")[:30],
                        "Devize": len(p["devize"]),
                        "Total (lei)": last.get("total_deviz",0) if last else 0,
                        "Scor": last["results"].get("scor_eligibilitate",0) if last else "—",
                        "Erori": last["results"].get("total_erori",0) if last else "—",
                        "Status": p.get("status","Activ"),
                    })
                df_port = pd.DataFrame(rows_port)
                st.dataframe(df_port.style.format({"Total (lei)":"{:,.0f}","Scor":lambda v: f"{v:.0f}%" if isinstance(v,(int,float)) else v}),
                             use_container_width=True, hide_index=True)
                st.download_button("⬇️ Export portofoliu CSV",
                    data=df_port.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                    file_name=f"portofoliu_{datetime.now().strftime('%Y%m%d')}.csv",
                    mime="text/csv")

# ════════════════════════════════════════════════════════════════
# PAGE: SETĂRI
# ════════════════════════════════════════════════════════════════
elif page == "setari":
    st.markdown("""
    <div class="page-hdr">
      <h1>Setări</h1>
      <p>Configurare aplicație, ghiduri personalizate și reguli</p>
    </div>
    """, unsafe_allow_html=True)

    st_tabs = st.tabs(["🔑 API & Integrări", "📚 Ghiduri & Reguli", "💾 Date Sesiune", "ℹ️ Despre"])

    with st_tabs[0]:
        st.markdown("#### Configurare API Anthropic")
        api_key_s = st.text_input("Cheie API Anthropic", type="password",
                                    value=st.session_state.api_key, key="api_key_settings")
        if api_key_s != st.session_state.api_key:
            st.session_state.api_key = api_key_s
        if api_key_s:
            if st.button("🔍 Testează cheia API"):
                with st.spinner("Se testează..."):
                    resp = call_claude("Răspunde cu exact: OK", [{"role":"user","content":"test"}], api_key_s)
                if "OK" in resp or "ok" in resp.lower():
                    st.success("✅ Cheia API funcționează!")
                else:
                    st.error(f"⚠️ Problema cu cheia: {resp[:100]}")
        else:
            st.markdown('<div class="alert a-warn">Fără cheie API, funcționalitățile AI sunt dezactivate.</div>', unsafe_allow_html=True)

    with st_tabs[1]:
        st.markdown("#### Ghiduri de finanțare disponibile")
        for gid, gdata in kb.items():
            with st.expander(f"**{gdata['nume']}** — {gid}"):
                st.markdown(f"**Sursă legală:** {gdata['sursa_legala']}")
                st.markdown(f"**Domeniu:** {gdata['domeniu']}")
                st.markdown(f"**Rată finanțare:** {gdata['rata_finantare']}% | **TVA eligibil:** {'Da' if gdata['tva_eligibil'] else 'Nu'}")
                st.markdown("**Reguli de eligibilitate:**")
                for rk, rv in gdata.get("reguli_eligibilitate",{}).items():
                    st.markdown(f"- `{rk}`: limită **{rv['limita_procentuala']}%** din {rv['baza_calcul']} — _{rv.get('descriere','')[:80]}_")

        st.markdown("---")
        st.markdown("#### Adaugă ghid personalizat (JSON)")
        st.markdown('<div class="alert a-info" style="font-size:.8rem;">Introduceți un ghid personalizat în format JSON conform structurii knowledge_base_v2.json</div>', unsafe_allow_html=True)
        custom_ghid_key = st.text_input("Identificator unic (ex: CUSTOM_GHID_1)", key="cg_key")
        custom_ghid_json = st.text_area("JSON ghid", height=200, key="cg_json",
                                         placeholder='{"nume":"...","sursa_legala":"...","domeniu":"...","rata_finantare":100,"tva_eligibil":true,"reguli_eligibilitate":{}}')
        if st.button("➕ Adaugă ghid", type="primary", key="add_ghid"):
            if custom_ghid_key and custom_ghid_json:
                try:
                    parsed_g = json.loads(custom_ghid_json)
                    kb[custom_ghid_key] = parsed_g
                    with open(KB_PATH, "w", encoding="utf-8") as f:
                        json.dump(kb, f, indent=4, ensure_ascii=False)
                    st.success(f"✅ Ghid '{custom_ghid_key}' adăugat și salvat!")
                    st.rerun()
                except json.JSONDecodeError as e:
                    st.error(f"JSON invalid: {e}")

    with st_tabs[2]:
        st.markdown("#### Gestionare date sesiune")
        projs = st.session_state.projects
        total_dv = sum(len(p["devize"]) for p in projs.values())
        st.markdown(f"""
        <div class="kpi-grid">
          <div class="kpi"><div class="kpi-label">Proiecte</div><div class="kpi-value ind">{len(projs)}</div></div>
          <div class="kpi"><div class="kpi-label">Devize totale</div><div class="kpi-value sky">{total_dv}</div></div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("**Export backup sesiune (JSON):**")
        session_export = json.dumps({
            pid: {k: v for k, v in p.items() if k not in ["devize"] or True}
            for pid, p in projs.items()
        }, indent=2, default=str, ensure_ascii=False)
        st.download_button("⬇️ Exportă backup sesiune",
            data=session_export.encode("utf-8"),
            file_name=f"backup_sesiune_{datetime.now().strftime('%Y%m%d_%H%M')}.json",
            mime="application/json")

        st.markdown("---")
        if st.button("🗑️ Șterge TOATE datele sesiunii", type="secondary"):
            st.session_state.projects = {}
            st.session_state.active_project = None
            st.success("Toate datele au fost șterse.")
            st.rerun()

    with st_tabs[3]:
        st.markdown("""
        <div class="card">
          <h3 style="font-family:'Outfit',sans-serif;margin:0 0 1rem;">Copilot Devize v5</h3>
          <p>Platformă completă de management și validare devize generale pentru proiecte finanțate din fonduri europene și naționale.</p>
          <hr style="border-color:#2e2e34;margin:1rem 0;">
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:.75rem;font-size:.85rem;color:#a1a1aa;">
            <div><b style="color:#f4f4f5;">Motor validare:</b> LogicEngine v2</div>
            <div><b style="color:#f4f4f5;">Parser deviz:</b> DevizParser v2</div>
            <div><b style="color:#f4f4f5;">AI:</b> Claude Sonnet (Anthropic)</div>
            <div><b style="color:#f4f4f5;">Grafice:</b> Plotly</div>
            <div><b style="color:#f4f4f5;">Ghiduri:</b> 5 (PNRR C10/C15/C5, AFM, HG907)</div>
            <div><b style="color:#f4f4f5;">Versiune:</b> 5.0.0</div>
          </div>
          <hr style="border-color:#2e2e34;margin:1rem 0;">
          <div style="font-size:.8rem;color:#52525b;">
            Referințe legislative: HG 907/2016, OUG 133/2021, Regulamentul UE 2021/241, Legea 292/2018
          </div>
        </div>
        """, unsafe_allow_html=True)
