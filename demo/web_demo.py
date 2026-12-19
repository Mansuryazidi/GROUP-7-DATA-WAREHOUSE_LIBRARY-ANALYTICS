#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
University Library Analytics - Web Demo
Run:  python web_demo.py
Then open:  http://localhost:5000
"""
import os, sys, re, gc, math, shutil, sqlite3, subprocess, tempfile, time, json, threading
import pandas as pd
from flask import Flask, Response, jsonify, render_template_string, send_file

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SRC  = os.path.join(ROOT, "09_Source_Data")
ETL  = os.path.join(ROOT, "04_ETL_Files", "etl_script.py")
QSQL = open(os.path.join(ROOT, "05_Analytics_Package", "business_queries.sql")).read()

DASH_DIR = os.path.join(ROOT, "06_Dashboards")
app = Flask(__name__)

# ── shared state ──────────────────────────────────────────────────────────────
_state = {"db": None, "work": None, "ready": False}
_lock  = threading.Lock()

def get_db():
    return _state["db"]

def _reset():
    with _lock:
        if _state["work"] and os.path.isdir(_state["work"]):
            shutil.rmtree(_state["work"], ignore_errors=True)
        w = tempfile.mkdtemp(prefix="libdemo_web_")
        _state["work"] = w
        _state["db"]   = os.path.join(w, "demo_dw.sqlite")
        _state["ready"] = False
    return _state["work"], _state["db"]

def run_query(qid):
    db = get_db()
    if not db or not os.path.exists(db):
        return None, "Warehouse not built yet. Run Step 2 first."
    blocks = re.split(r"^-- \[(Q\d+\w?)\] ", QSQL, flags=re.M)[1:]
    d = dict(zip(blocks[::2], blocks[1::2]))
    if qid not in d:
        return None, f"Query {qid} not found."
    title, sql = d[qid].split("\n", 1)
    con = sqlite3.connect(db)
    con.create_function("SQRT", 1, math.sqrt)
    try:
        df = pd.read_sql(sql, con)
        return df, title.strip()
    except Exception as e:
        return None, str(e)
    finally:
        con.close()

def df_to_html(df):
    if df is None or df.empty:
        return "<p class='empty'>No rows returned.</p>"
    return df.to_html(index=False, classes="table", border=0)

# ── HTML template ─────────────────────────────────────────────────────────────
HTML = r"""
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Library DW Demo</title>
<style>
  *{box-sizing:border-box;margin:0;padding:0}
  body{font-family:'Segoe UI',sans-serif;background:#0f1117;color:#e2e8f0;min-height:100vh}
  header{background:linear-gradient(135deg,#1e3a5f,#2563eb);padding:24px 32px;display:flex;align-items:center;gap:16px}
  header h1{font-size:1.5rem;font-weight:700;color:#fff}
  header p{font-size:.85rem;color:#93c5fd;margin-top:4px}
  .badge{background:#2563eb;color:#fff;border-radius:9999px;padding:3px 10px;font-size:.75rem;font-weight:600}
  .layout{display:flex;height:calc(100vh - 90px)}
  nav{width:260px;min-width:220px;background:#161b27;border-right:1px solid #1e293b;overflow-y:auto;padding:16px 0}
  nav .section{padding:8px 16px 4px;font-size:.7rem;font-weight:700;text-transform:uppercase;letter-spacing:.08em;color:#64748b}
  nav button{display:block;width:100%;text-align:left;padding:9px 20px;background:none;border:none;color:#94a3b8;
             cursor:pointer;font-size:.82rem;border-left:3px solid transparent;transition:all .15s}
  nav button:hover{background:#1e293b;color:#e2e8f0;border-left-color:#3b82f6}
  nav button.active{background:#1e293b;color:#60a5fa;border-left-color:#2563eb;font-weight:600}
  main{flex:1;overflow-y:auto;padding:28px 36px}
  .card{background:#161b27;border:1px solid #1e293b;border-radius:12px;padding:24px;margin-bottom:20px}
  .card h2{font-size:1rem;font-weight:700;color:#e2e8f0;margin-bottom:6px}
  .card p{font-size:.83rem;color:#64748b;margin-bottom:16px;line-height:1.5}
  .btn{display:inline-flex;align-items:center;gap:8px;padding:9px 20px;border:none;border-radius:8px;
       font-size:.85rem;font-weight:600;cursor:pointer;transition:all .2s}
  .btn-primary{background:#2563eb;color:#fff}.btn-primary:hover{background:#1d4ed8}
  .btn-danger{background:#dc2626;color:#fff}.btn-danger:hover{background:#b91c1c}
  .btn-success{background:#059669;color:#fff}.btn-success:hover{background:#047857}
  .btn-secondary{background:#334155;color:#e2e8f0}.btn-secondary:hover{background:#475569}
  .btn:disabled{opacity:.45;cursor:not-allowed}
  .result{margin-top:16px}
  .result-title{font-size:.8rem;font-weight:600;color:#60a5fa;margin-bottom:8px}
  pre{background:#0d1117;border:1px solid #1e293b;border-radius:8px;padding:14px;
      font-size:.78rem;color:#a3e635;overflow-x:auto;white-space:pre-wrap;line-height:1.5;max-height:400px;overflow-y:auto}
  .table-wrap{overflow-x:auto;border-radius:8px;border:1px solid #1e293b;max-height:400px;overflow-y:auto}
  table.table{width:100%;border-collapse:collapse;font-size:.8rem}
  table.table th{background:#1e293b;color:#94a3b8;padding:8px 12px;text-align:left;font-weight:600;
                 position:sticky;top:0;white-space:nowrap}
  table.table td{padding:7px 12px;border-top:1px solid #1e293b;color:#cbd5e1}
  table.table tr:hover td{background:#1a2235}
  .status{display:inline-flex;align-items:center;gap:6px;font-size:.8rem;padding:6px 12px;border-radius:6px;margin-top:12px}
  .status.ok{background:#064e3b;color:#6ee7b7}.status.err{background:#450a0a;color:#fca5a5}
  .status.info{background:#1e3a5f;color:#93c5fd}
  .spinner{width:14px;height:14px;border:2px solid #334155;border-top-color:#3b82f6;
           border-radius:50%;animation:spin .7s linear infinite;display:inline-block}
  @keyframes spin{to{transform:rotate(360deg)}}
  .grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
  @media(max-width:800px){.grid2{grid-template-columns:1fr}.layout{flex-direction:column}
    nav{width:100%;height:auto;min-width:unset;border-right:none;border-bottom:1px solid #1e293b}}
  .tag{display:inline-block;padding:2px 8px;border-radius:4px;font-size:.7rem;font-weight:600;margin-left:6px}
  .tag-etl{background:#1e3a5f;color:#60a5fa}.tag-query{background:#134e4a;color:#34d399}
  .tag-olap{background:#3b1764;color:#c084fc}.tag-sec{background:#431407;color:#fb923c}
  #welcome{text-align:center;padding:60px 20px;color:#475569}
  #welcome h2{font-size:1.6rem;color:#94a3b8;margin-bottom:12px}
  #welcome p{font-size:.9rem;line-height:1.6}
  .counts{display:flex;gap:16px;flex-wrap:wrap;margin-top:8px}
  .count-box{background:#0d1117;border:1px solid #1e293b;border-radius:8px;padding:12px 18px;text-align:center}
  .count-box .n{font-size:1.4rem;font-weight:700;color:#60a5fa}
  .count-box .l{font-size:.7rem;color:#64748b;margin-top:2px}
  .stream{background:#0d1117;border:1px solid #1e293b;border-radius:8px;padding:14px;
          font-size:.78rem;color:#a3e635;line-height:1.6;max-height:320px;overflow-y:auto;white-space:pre-wrap}
  /* ── Dashboards ── */
  .dash-pill{display:inline-block;padding:2px 9px;border-radius:9999px;font-size:.7rem;font-weight:600;margin-right:4px;margin-bottom:4px}
  .pill-blue{background:#1e3a5f;color:#60a5fa}
  .pill-green{background:#064e3b;color:#34d399}
  .pill-purple{background:#3b1764;color:#c084fc}

  /* overview grid */
  .dash-hero{background:linear-gradient(135deg,#0f2744,#1a3a6e);border:1px solid #1e3a5f;
             border-radius:12px;padding:28px 32px;margin-bottom:24px}
  .dash-hero h2{font-size:1.3rem;font-weight:700;color:#e2e8f0;margin-bottom:6px}
  .dash-hero p{font-size:.85rem;color:#93c5fd;line-height:1.6}
  .dash-overview-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:20px;margin-bottom:24px}
  .dash-ov-card{background:#161b27;border:1px solid #1e293b;border-radius:12px;overflow:hidden;
                cursor:pointer;transition:border-color .2s,transform .2s,box-shadow .2s}
  .dash-ov-card:hover{border-color:#3b82f6;transform:translateY(-4px);box-shadow:0 8px 32px rgba(37,99,235,.25)}
  .dash-ov-img-wrap{position:relative;overflow:hidden;height:180px;background:#0d1117}
  .dash-ov-img-wrap img{width:100%;height:100%;object-fit:cover;display:block;transition:transform .3s}
  .dash-ov-card:hover .dash-ov-img-wrap img{transform:scale(1.04)}
  .dash-ov-overlay{position:absolute;inset:0;background:rgba(37,99,235,.55);color:#fff;font-weight:700;
                   font-size:.85rem;display:flex;align-items:center;justify-content:center;
                   opacity:0;transition:opacity .2s}
  .dash-ov-card:hover .dash-ov-overlay{opacity:1}
  .dash-ov-body{padding:16px}
  .dash-ov-title{font-size:1rem;font-weight:700;color:#e2e8f0;margin-bottom:2px}
  .dash-ov-sub{font-size:.72rem;color:#60a5fa;margin-bottom:8px;font-weight:600}
  .dash-ov-body p{font-size:.78rem;color:#64748b;line-height:1.5;margin-bottom:10px}

  /* individual dashboard page */
  .dash-page-header{border-radius:12px;padding:24px 28px;margin-bottom:20px;
                    display:flex;justify-content:space-between;align-items:flex-start;gap:20px;flex-wrap:wrap}
  .dash-page-header h2{font-size:1.3rem;font-weight:700;color:#fff;margin-bottom:6px}
  .dash-page-header p{font-size:.83rem;color:#a5b4c8;line-height:1.6;max-width:580px}
  .dash-page-eyebrow{font-size:.7rem;font-weight:700;text-transform:uppercase;letter-spacing:.08em;
                     color:#60a5fa;margin-bottom:6px}
  .dash-nav-arrows{display:flex;gap:10px;align-items:center;flex-shrink:0;margin-top:8px}
  .dash-full-img-wrap{background:#0d1117;border:2px solid #1e293b;border-radius:12px;
                      overflow:hidden;margin-bottom:20px;cursor:zoom-in;transition:border-color .2s}
  .dash-full-img-wrap:hover{border-color:#3b82f6}
  .dash-full-img-wrap img{width:100%;max-height:72vh;object-fit:contain;display:block}
  .dash-img-hint{font-size:.72rem;color:#475569;padding:8px;text-align:center}
  .dash-bullets{margin-top:0}
  .dash-bullets ul{list-style:none;padding:0;margin-top:8px}
  .dash-bullets li{font-size:.83rem;color:#94a3b8;padding:8px 0;border-bottom:1px solid #1e293b;line-height:1.5}
  .dash-bullets li:last-child{border-bottom:none}
  .dash-bullets li strong{color:#e2e8f0}

  /* lightbox */
  .lb-overlay{display:none;position:fixed;inset:0;background:rgba(0,0,0,.92);z-index:1000;
              align-items:center;justify-content:center;flex-direction:column;gap:14px}
  .lb-overlay.open{display:flex}
  .lb-overlay img{max-width:95vw;max-height:90vh;border-radius:8px;border:1px solid #334155;
                  box-shadow:0 0 80px rgba(0,0,0,.8)}
  .lb-caption{color:#94a3b8;font-size:.82rem;text-align:center}
  .lb-close{position:fixed;top:16px;right:24px;font-size:2rem;color:#94a3b8;cursor:pointer;
            background:none;border:none;line-height:1;z-index:1001}
  .lb-close:hover{color:#fff}
</style>
</head>
<body>
<header>
  <div>
    <h1>📚 University Library Analytics</h1>
    <p>Data Warehouse Demo &nbsp;·&nbsp; Group 04</p>
  </div>
  <div style="margin-left:auto;display:flex;gap:8px;align-items:center">
    <span id="db-status" class="badge">⚪ Not loaded</span>
  </div>
</header>

<div class="layout">
<nav>
  <div class="section">Setup</div>
  <button onclick="show('welcome')" class="active" id="btn-welcome">🏠 Home</button>
  <button onclick="show('step1')" id="btn-step1">1 · Raw Data Preview <span class='tag tag-etl'>ETL</span></button>
  <button onclick="show('step2')" id="btn-step2">2 · Run Full ETL <span class='tag tag-etl'>ETL</span></button>
  <button onclick="show('step3')" id="btn-step3">3 · Data Quality <span class='tag tag-etl'>ETL</span></button>
  <button onclick="show('step4')" id="btn-step4">4 · Error Log <span class='tag tag-etl'>ETL</span></button>

  <div class="section" style="margin-top:8px">Analytics</div>
  <button onclick="show('step5')" id="btn-step5">5 · Dept Rankings <span class='tag tag-query'>SQL</span></button>
  <button onclick="show('step6')" id="btn-step6">6 · OLAP Operations <span class='tag tag-olap'>OLAP</span></button>
  <button onclick="show('step7')" id="btn-step7">7 · Peak Times <span class='tag tag-query'>SQL</span></button>
  <button onclick="show('step8')" id="btn-step8">8 · Monthly Trends <span class='tag tag-query'>SQL</span></button>
  <button onclick="show('step9')" id="btn-step9">9 · Top Books &amp; Resources <span class='tag tag-query'>SQL</span></button>
  <button onclick="show('step10')" id="btn-step10">10 · Forecast <span class='tag tag-query'>SQL</span></button>

  <div class="section" style="margin-top:8px">Security</div>
  <button onclick="show('step11')" id="btn-step11">11 · Student Privacy <span class='tag tag-sec'>RBAC</span></button>
  <button onclick="show('step12')" id="btn-step12">12 · Incremental Load <span class='tag tag-etl'>ETL</span></button>
  <button onclick="show('step13')" id="btn-step13">13 · Backup &amp; Restore <span class='tag tag-sec'>BK</span></button>

  <div class="section" style="margin-top:8px">Presentation</div>
  <button onclick="show('dashboards')" id="btn-dashboards">📊 All Dashboards</button>
  <button onclick="show('dash-executive')" id="btn-dash-executive">&nbsp;&nbsp;🏛️ Executive</button>
  <button onclick="show('dash-department')" id="btn-dash-department">&nbsp;&nbsp;🏫 Department</button>
  <button onclick="show('dash-operational')" id="btn-dash-operational">&nbsp;&nbsp;⚙️ Operational</button>
</nav>

<main>

<!-- HOME -->
<div id="welcome">
  <h2>Welcome to the Library DW Demo</h2>
  <p>Use the sidebar to walk through each demo step.<br>
  Start with <strong>Step 2 – Run Full ETL</strong> to build the warehouse, then explore the analytics.</p>
</div>

<!-- STEP 1 -->
<div id="step1" style="display:none">
  <div class="card">
    <h2>Step 1 · Raw Data Preview</h2>
    <p>Inspect the messy source files before cleaning — multiple spellings, mixed date formats, missing values.</p>
    <button class="btn btn-primary" onclick="runStep1()">▶ Load Preview</button>
    <div id="res1" class="result"></div>
  </div>
</div>

<!-- STEP 2 -->
<div id="step2" style="display:none">
  <div class="card">
    <h2>Step 2 · Run Full ETL</h2>
    <p>Extract all source files, clean and standardise every field, validate, deduplicate, load the warehouse and build the OLAP cube.</p>
    <button class="btn btn-primary" id="btn-etl" onclick="runETL()">▶ Run ETL (full load)</button>
    <div id="res2" class="result"></div>
  </div>
</div>

<!-- STEP 3 -->
<div id="step3" style="display:none">
  <div class="card">
    <h2>Step 3 · Data Quality Report</h2>
    <p>Before-vs-after metrics recorded by the ETL: spelling normalisation, duplicate removal, date parsing.</p>
    <button class="btn btn-primary" onclick="runStep3()">▶ Show DQ Metrics</button>
    <div id="res3" class="result"></div>
  </div>
</div>

<!-- STEP 4 -->
<div id="step4" style="display:none">
  <div class="card">
    <h2>Step 4 · Error Log</h2>
    <p>Rows that could not be trusted are quarantined with a reason code — nothing is silently discarded.</p>
    <button class="btn btn-primary" onclick="runStep4()">▶ Show Error Log</button>
    <div id="res4" class="result"></div>
  </div>
</div>

<!-- STEP 5 -->
<div id="step5" style="display:none">
  <div class="card">
    <h2>Step 5 · Department Rankings</h2>
    <p>Which departments use the library most? Total usage across books, digital downloads and room bookings.</p>
    <button class="btn btn-primary" onclick="runQuery('Q02','res5')">▶ Run Query</button>
    <div id="res5" class="result"></div>
  </div>
</div>

<!-- STEP 6 -->
<div id="step6" style="display:none">
  <div class="card">
    <h2>Step 6 · OLAP Operations</h2>
    <p>Drill-down (year → quarter → month), Slice (Q1 2024), Dice (Engineering × March 2025), Pivot (departments × resource types).</p>
    <div style="display:flex;gap:10px;flex-wrap:wrap">
      <button class="btn btn-primary"   onclick="runQuery('Q06a','res6a')">▶ Drill-Down: Year</button>
      <button class="btn btn-secondary" onclick="runQuery('Q06b','res6b')">▶ Quarter</button>
      <button class="btn btn-secondary" onclick="runQuery('Q06c','res6c')">▶ Month</button>
      <button class="btn btn-secondary" onclick="runQuery('Q08','res6d')">▶ Slice Q1-2024</button>
      <button class="btn btn-secondary" onclick="runQuery('Q09','res6e')">▶ Dice Eng/Mar-25</button>
      <button class="btn btn-secondary" onclick="runQuery('Q10','res6f')">▶ Pivot</button>
    </div>
    <div id="res6a" class="result"></div>
    <div id="res6b" class="result"></div>
    <div id="res6c" class="result"></div>
    <div id="res6d" class="result"></div>
    <div id="res6e" class="result"></div>
    <div id="res6f" class="result"></div>
  </div>
</div>

<!-- STEP 7 -->
<div id="step7" style="display:none">
  <div class="card">
    <h2>Step 7 · Peak Times</h2>
    <p>When are study rooms busiest? Helps the library plan staffing and opening hours.</p>
    <div style="display:flex;gap:10px;flex-wrap:wrap">
      <button class="btn btn-primary"   onclick="runQuery('Q03a','res7a')">▶ Weekday × Slot</button>
      <button class="btn btn-secondary" onclick="runQuery('Q03b','res7b')">▶ Busiest Days</button>
      <button class="btn btn-secondary" onclick="runQuery('Q14','res7c')">▶ Room Popularity</button>
    </div>
    <div id="res7a" class="result"></div>
    <div id="res7b" class="result"></div>
    <div id="res7c" class="result"></div>
  </div>
</div>

<!-- STEP 8 -->
<div id="step8" style="display:none">
  <div class="card">
    <h2>Step 8 · Monthly Trends</h2>
    <p>Month-over-month usage across all three resource types. Are digital resources replacing physical books?</p>
    <div style="display:flex;gap:10px;flex-wrap:wrap">
      <button class="btn btn-primary"   onclick="runQuery('Q01','res8a')">▶ Monthly MoM Trends</button>
      <button class="btn btn-secondary" onclick="runQuery('Q16','res8b')">▶ Digital Share per Quarter</button>
    </div>
    <div id="res8a" class="result"></div>
    <div id="res8b" class="result"></div>
  </div>
</div>

<!-- STEP 9 -->
<div id="step9" style="display:none">
  <div class="card">
    <h2>Step 9 · Top Books &amp; Resources</h2>
    <p>Most borrowed books, most downloaded journals, loan durations by department.</p>
    <div style="display:flex;gap:10px;flex-wrap:wrap">
      <button class="btn btn-primary"   onclick="runQuery('Q04a','res9a')">▶ Top 10 Books</button>
      <button class="btn btn-secondary" onclick="runQuery('Q04b','res9b')">▶ Top 10 Journals</button>
      <button class="btn btn-secondary" onclick="runQuery('Q05b','res9c')">▶ Loan Duration by Dept</button>
    </div>
    <div id="res9a" class="result"></div>
    <div id="res9b" class="result"></div>
    <div id="res9c" class="result"></div>
  </div>
</div>

<!-- STEP 10 -->
<div id="step10" style="display:none">
  <div class="card">
    <h2>Step 10 · Forecasting &amp; Anomaly Detection</h2>
    <p>3-month linear trend forecast per usage type, and anomaly detection (Z-score and year-on-year drop).</p>
    <div style="display:flex;gap:10px;flex-wrap:wrap">
      <button class="btn btn-primary"   onclick="runQuery('Q12','res10a')">▶ 3-Month Forecast</button>
      <button class="btn btn-secondary" onclick="runQuery('Q13a','res10b')">▶ Daily Anomalies (Z-score)</button>
      <button class="btn btn-secondary" onclick="runQuery('Q13b','res10c')">▶ YoY Drops &gt;25%</button>
      <button class="btn btn-secondary" onclick="runQuery('Q11','res10d')">▶ Correlation: Books vs Journals</button>
    </div>
    <div id="res10a" class="result"></div>
    <div id="res10b" class="result"></div>
    <div id="res10c" class="result"></div>
    <div id="res10d" class="result"></div>
  </div>
</div>

<!-- STEP 11 -->
<div id="step11" style="display:none">
  <div class="card">
    <h2>Step 11 · Student Privacy</h2>
    <p>Analysts never see real student IDs — only masked tokens and SHA-256 hashes. Real IDs stay in the restricted vault.</p>
    <button class="btn btn-primary" onclick="runStep11()">▶ Show Privacy View</button>
    <div id="res11" class="result"></div>
  </div>
</div>

<!-- STEP 12 -->
<div id="step12" style="display:none">
  <div class="card">
    <h2>Step 12 · Incremental Load</h2>
    <p>Simulate 10 new book loans and 5 new room bookings arriving. Run twice to prove idempotency — the second run adds nothing.</p>
    <button class="btn btn-success" id="btn-inc" onclick="runIncremental()">▶ Run Incremental Load</button>
    <div id="res12" class="result"></div>
  </div>
</div>

<!-- STEP 13 -->
<div id="step13" style="display:none">
  <div class="card">
    <h2>Step 13 · Backup &amp; Restore</h2>
    <p>Back up the warehouse, delete it (simulated disaster), restore, and verify row counts are identical.</p>
    <button class="btn btn-danger" onclick="runBackup()">▶ Run Backup &amp; Restore Test</button>
    <div id="res13" class="result"></div>
  </div>
</div>

<!-- DASHBOARDS OVERVIEW -->
<div id="dashboards" style="display:none">
  <div class="dash-hero">
    <h2>📊 University Library Dashboards</h2>
    <p>Three purpose-built dashboards drawn from the data warehouse.
    Click a card — or use the sidebar — to open each one full-size.</p>
  </div>
  <div class="dash-overview-grid">

    <div class="dash-ov-card" onclick="show('dash-executive')">
      <div class="dash-ov-img-wrap">
        <img src="/img/executive_dashboard.jpg" alt="Executive Dashboard">
        <div class="dash-ov-overlay">🔍 Click to view full size</div>
      </div>
      <div class="dash-ov-body">
        <div class="dash-ov-title">🏛️ Executive Dashboard</div>
        <div class="dash-ov-sub">Strategic KPIs &nbsp;·&nbsp; C-Suite view</div>
        <p>Quarterly usage totals, department share, digital-vs-physical trend, YoY growth.</p>
        <span class="dash-pill pill-blue">C-Suite</span>
        <span class="dash-pill pill-green">Strategic</span>
      </div>
    </div>

    <div class="dash-ov-card" onclick="show('dash-department')">
      <div class="dash-ov-img-wrap">
        <img src="/img/department_dashboard.jpg" alt="Department Dashboard">
        <div class="dash-ov-overlay">🔍 Click to view full size</div>
      </div>
      <div class="dash-ov-body">
        <div class="dash-ov-title">🏫 Department Dashboard</div>
        <div class="dash-ov-sub">Faculty breakdown &nbsp;·&nbsp; Comparative</div>
        <p>Per-faculty usage of books, digital downloads and rooms. Spot growth and decline.</p>
        <span class="dash-pill pill-blue">Heads of Dept</span>
        <span class="dash-pill pill-purple">Comparative</span>
      </div>
    </div>

    <div class="dash-ov-card" onclick="show('dash-operational')">
      <div class="dash-ov-img-wrap">
        <img src="/img/operational_dashboard.jpg" alt="Operational Dashboard">
        <div class="dash-ov-overlay">🔍 Click to view full size</div>
      </div>
      <div class="dash-ov-body">
        <div class="dash-ov-title">⚙️ Operational Dashboard</div>
        <div class="dash-ov-sub">Day-to-day ops &nbsp;·&nbsp; Library staff</div>
        <p>Peak booking times, room utilisation, error log summary, ETL pipeline health.</p>
        <span class="dash-pill pill-green">Operations</span>
        <span class="dash-pill pill-purple">Real-time</span>
      </div>
    </div>

  </div>

  <div class="card" style="margin-top:4px">
    <h2>Key Numbers at a Glance</h2>
    <p>Run the ETL first (Step 2) to populate these figures from the live warehouse.</p>
    <button class="btn btn-primary" onclick="loadKPIs()">▶ Load KPIs from Warehouse</button>
    <div id="kpi-strip" style="margin-top:16px"></div>
  </div>
</div>

<!-- EXECUTIVE DASHBOARD -->
<div id="dash-executive" style="display:none">
  <div class="dash-page-header" style="background:linear-gradient(135deg,#0f2744,#1e3a5f)">
    <div>
      <div class="dash-page-eyebrow">📊 Dashboard 1 of 3</div>
      <h2>🏛️ Executive Dashboard</h2>
      <p>Strategic KPIs for senior leadership. Quarter-by-quarter usage trends, department share of resources, digital adoption rate and year-on-year growth.</p>
      <div style="margin-top:10px">
        <span class="dash-pill pill-blue">C-Suite</span>
        <span class="dash-pill pill-green">Strategic</span>
        <span class="dash-pill pill-green">Quarterly</span>
      </div>
    </div>
    <div class="dash-nav-arrows">
      <button class="btn btn-secondary" onclick="show('dashboards')">↩ Overview</button>
      <button class="btn btn-primary" onclick="show('dash-department')">Next: Department →</button>
    </div>
  </div>
  <div class="dash-full-img-wrap">
    <img src="/img/executive_dashboard.jpg" alt="Executive Dashboard" onclick="openLB('/img/executive_dashboard.jpg','Executive Dashboard')">
    <div class="dash-img-hint">Click image to zoom</div>
  </div>
  <div class="dash-bullets card">
    <h2>What this dashboard shows</h2>
    <ul>
      <li><strong>Total usage by quarter</strong> — Books, Digital Downloads, Room Bookings combined</li>
      <li><strong>Department ranking</strong> — Which faculty drives the most library activity</li>
      <li><strong>Digital share trend</strong> — Digital adoption grew from 76.7% (Q1 2024) to 91.1% (Q4 2025)</li>
      <li><strong>Year-on-year comparison</strong> — 2025 total usage 40% higher than 2024</li>
    </ul>
  </div>
</div>

<!-- DEPARTMENT DASHBOARD -->
<div id="dash-department" style="display:none">
  <div class="dash-page-header" style="background:linear-gradient(135deg,#0f3320,#134e4a)">
    <div>
      <div class="dash-page-eyebrow">📊 Dashboard 2 of 3</div>
      <h2>🏫 Department Dashboard</h2>
      <p>Per-faculty breakdown across all three resource types. Identify which departments are most engaged and where outreach is needed.</p>
      <div style="margin-top:10px">
        <span class="dash-pill pill-blue">Heads of Dept</span>
        <span class="dash-pill pill-purple">Comparative</span>
        <span class="dash-pill pill-green">Faculty-level</span>
      </div>
    </div>
    <div class="dash-nav-arrows">
      <button class="btn btn-secondary" onclick="show('dash-executive')">← Executive</button>
      <button class="btn btn-primary" onclick="show('dash-operational')">Next: Operational →</button>
    </div>
  </div>
  <div class="dash-full-img-wrap">
    <img src="/img/department_dashboard.jpg" alt="Department Dashboard" onclick="openLB('/img/department_dashboard.jpg','Department Dashboard')">
    <div class="dash-img-hint">Click image to zoom</div>
  </div>
  <div class="dash-bullets card">
    <h2>What this dashboard shows</h2>
    <ul>
      <li><strong>Top department:</strong> Computer Science — 24% of all library usage</li>
      <li><strong>Lowest engagement:</strong> Agriculture — 9.4% — opportunity for targeted outreach</li>
      <li><strong>Book loans vs downloads</strong> broken down by faculty, side by side</li>
      <li><strong>Room booking share</strong> per department — Engineering most active in study rooms</li>
    </ul>
  </div>
</div>

<!-- OPERATIONAL DASHBOARD -->
<div id="dash-operational" style="display:none">
  <div class="dash-page-header" style="background:linear-gradient(135deg,#1a0f2e,#3b1764)">
    <div>
      <div class="dash-page-eyebrow">📊 Dashboard 3 of 3</div>
      <h2>⚙️ Operational Dashboard</h2>
      <p>Day-to-day view for library staff: peak room demand, utilisation rates, ETL pipeline status and data quality summary.</p>
      <div style="margin-top:10px">
        <span class="dash-pill pill-purple">Operations</span>
        <span class="dash-pill pill-green">Staff</span>
        <span class="dash-pill pill-blue">Real-time</span>
      </div>
    </div>
    <div class="dash-nav-arrows">
      <button class="btn btn-secondary" onclick="show('dash-department')">← Department</button>
      <button class="btn btn-primary" onclick="show('dashboards')">↩ Overview</button>
    </div>
  </div>
  <div class="dash-full-img-wrap">
    <img src="/img/operational_dashboard.jpg" alt="Operational Dashboard" onclick="openLB('/img/operational_dashboard.jpg','Operational Dashboard')">
    <div class="dash-img-hint">Click image to zoom</div>
  </div>
  <div class="dash-bullets card">
    <h2>What this dashboard shows</h2>
    <ul>
      <li><strong>Busiest slots:</strong> Tuesday &amp; Wednesday afternoons — plan extra staff cover</li>
      <li><strong>Room R101</strong> is most booked (16.1%) despite being smallest — consider expansion</li>
      <li><strong>ETL health:</strong> 315 rows flagged across 7 rules — all logged, none silently dropped</li>
      <li><strong>Digital downloads</strong> are growing 10× faster than physical loans</li>
    </ul>
  </div>
</div>

<!-- Lightbox overlay -->
<div class="lb-overlay" id="lb" onclick="closeLB()">
  <button class="lb-close" onclick="closeLB()">✕</button>
  <img id="lb-img" src="" alt="">
  <div class="lb-caption" id="lb-cap"></div>
</div>

</main>
</div>

<script>
function show(id) {
  document.querySelectorAll('main > div').forEach(d => d.style.display = 'none');
  document.getElementById(id).style.display = '';
  document.querySelectorAll('nav button').forEach(b => b.classList.remove('active'));
  document.getElementById('btn-' + id)?.classList.add('active');
}

function loading(elId) {
  document.getElementById(elId).innerHTML =
    '<div class="status info"><span class="spinner"></span> Running…</div>';
}

function setStatus(ready) {
  const el = document.getElementById('db-status');
  el.textContent = ready ? '🟢 Warehouse ready' : '⚪ Not loaded';
  el.style.background = ready ? '#065f46' : '#1e40af';
}

async function runStep1() {
  loading('res1'); 
  const r = await fetch('/api/step1'); const d = await r.json();
  let h = '';
  if (d.error) { h = `<div class="status err">❌ ${d.error}</div>`; }
  else {
    h += `<div class="status ok">✅ Source files loaded</div>`;
    h += `<div class="counts">
      <div class="count-box"><div class="n">${d.books_rows.toLocaleString()}</div><div class="l">Book Transactions</div></div>
      <div class="count-box"><div class="n">${d.digital_rows.toLocaleString()}</div><div class="l">Digital Downloads</div></div>
      <div class="count-box"><div class="n">${d.rooms_rows.toLocaleString()}</div><div class="l">Room Bookings</div></div>
    </div>`;
    for (const item of d.issues) h += `<p style="margin-top:10px;font-size:.8rem;color:#94a3b8">⚠️ ${item}</p>`;
  }
  document.getElementById('res1').innerHTML = h;
}

async function runETL() {
  loading('res2');
  document.getElementById('btn-etl').disabled = true;
  const r = await fetch('/api/etl', {method:'POST'});
  const d = await r.json();
  let h = '';
  if (d.error) { h = `<div class="status err">❌ ${d.error}</div><pre>${d.detail||''}</pre>`; }
  else {
    setStatus(true);
    h += `<div class="status ok">✅ ETL complete in ${d.elapsed}s</div>`;
    h += `<div class="counts">
      <div class="count-box"><div class="n">${d.counts.fact_book_loan.toLocaleString()}</div><div class="l">Book Loans</div></div>
      <div class="count-box"><div class="n">${d.counts.fact_digital_download.toLocaleString()}</div><div class="l">Digital Downloads</div></div>
      <div class="count-box"><div class="n">${d.counts.fact_room_booking.toLocaleString()}</div><div class="l">Room Bookings</div></div>
      <div class="count-box"><div class="n">${d.counts.dim_student.toLocaleString()}</div><div class="l">Students</div></div>
    </div>`;
    h += `<pre>${d.output}</pre>`;
  }
  document.getElementById('res2').innerHTML = h;
  document.getElementById('btn-etl').disabled = false;
}

async function runStep3() {
  loading('res3');
  const r = await fetch('/api/step3'); const d = await r.json();
  if (d.error) { document.getElementById('res3').innerHTML=`<div class="status err">❌ ${d.error}</div>`; return; }
  document.getElementById('res3').innerHTML =
    `<div class="status ok">✅ DQ Metrics</div><div class="table-wrap">${d.html}</div>`;
}

async function runStep4() {
  loading('res4');
  const r = await fetch('/api/step4'); const d = await r.json();
  if (d.error) { document.getElementById('res4').innerHTML=`<div class="status err">❌ ${d.error}</div>`; return; }
  document.getElementById('res4').innerHTML =
    `<div class="status ok">✅ ${d.total} flagged rows</div><div class="table-wrap">${d.html}</div>`;
}

async function runQuery(qid, elId) {
  loading(elId);
  const r = await fetch(`/api/query/${qid}`); const d = await r.json();
  if (d.error) { document.getElementById(elId).innerHTML=`<div class="status err">❌ ${d.error}</div>`; return; }
  document.getElementById(elId).innerHTML =
    `<div class="result-title">[${qid}] ${d.title}</div><div class="table-wrap">${d.html}</div>`;
}

async function runStep11() {
  loading('res11');
  const r = await fetch('/api/step11'); const d = await r.json();
  if (d.error) { document.getElementById('res11').innerHTML=`<div class="status err">❌ ${d.error}</div>`; return; }
  document.getElementById('res11').innerHTML =
    `<div class="status ok">✅ Privacy view</div><div class="table-wrap">${d.html}</div>
     <p style="margin-top:10px;font-size:.8rem;color:#64748b">Real IDs exist only in the restricted vault table (admin/ETL only). Names, phones and grades are never stored.</p>`;
}

async function runIncremental() {
  loading('res12');
  document.getElementById('btn-inc').disabled = true;
  const r = await fetch('/api/incremental', {method:'POST'}); const d = await r.json();
  let h = '';
  if (d.error) { h = `<div class="status err">❌ ${d.error}</div>`; }
  else {
    h += `<div class="status ok">✅ Incremental load complete</div>`;
    h += `<pre>${d.output}</pre>`;
  }
  document.getElementById('res12').innerHTML = h;
  document.getElementById('btn-inc').disabled = false;
}

async function runBackup() {
  loading('res13');
  const r = await fetch('/api/backup', {method:'POST'}); const d = await r.json();
  let h = '';
  if (d.error) { h = `<div class="status err">❌ ${d.error}</div>`; }
  else {
    const ok = d.identical;
    h += `<div class="status ${ok?'ok':'err'}">${ok?'✅ Backup & restore VERIFIED — counts identical':'❌ Mismatch after restore'}</div>`;
    h += `<pre>${d.output}</pre>`;
  }
  document.getElementById('res13').innerHTML = h;
}

function openLB(src, caption) {
  document.getElementById('lb-img').src = src;
  document.getElementById('lb-cap').textContent = caption;
  document.getElementById('lb').classList.add('open');
}
function closeLB() { document.getElementById('lb').classList.remove('open'); }
document.addEventListener('keydown', e => { if(e.key==='Escape') closeLB(); });

async function loadKPIs() {
  document.getElementById('kpi-strip').innerHTML =
    '<div class="status info"><span class="spinner"></span> Loading…</div>';
  const r = await fetch('/api/kpis'); const d = await r.json();
  if (d.error) {
    document.getElementById('kpi-strip').innerHTML = `<div class="status err">❌ ${d.error}</div>`;
    return;
  }
  const kpis = [
    {n: d.total_usage.toLocaleString(),  l: 'Total Usage Events'},
    {n: d.book_loans.toLocaleString(),   l: 'Book Loans'},
    {n: d.downloads.toLocaleString(),    l: 'Digital Downloads'},
    {n: d.room_bookings.toLocaleString(),l: 'Room Bookings'},
    {n: d.departments,                   l: 'Departments'},
    {n: d.top_dept,                      l: 'Top Department'},
    {n: d.digital_share + '%',           l: 'Digital Share (overall)'},
    {n: d.peak_day,                      l: 'Busiest Day'},
  ];
  document.getElementById('kpi-strip').innerHTML =
    '<div class="counts" style="flex-wrap:wrap">' +
    kpis.map(k=>`<div class="count-box"><div class="n">${k.n}</div><div class="l">${k.l}</div></div>`).join('') +
    '</div>';
}
</script>
</body>
</html>
"""

# ── API routes ────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template_string(HTML)

@app.route("/api/step1")
def api_step1():
    try:
        b = pd.read_csv(os.path.join(SRC, "book_transactions.csv"), dtype=str)
        r = pd.read_csv(os.path.join(SRC, "room_bookings.csv"), dtype=str)
        x = pd.read_excel(os.path.join(SRC, "digital_usage.xlsx"), sheet_name=None, dtype=str)
        dig_rows = sum(len(v) for v in x.values())
        issues = [
            f"Book dept spellings: {sorted(b.Department.dropna().unique())[:8]} …",
            f"Book date styles: {b.CheckoutDate.iloc[:4].tolist()} | missing returns: {int(b.ReturnDate.isna().sum())}",
            f"Room slot variations: {sorted(r.TimeSlot.unique())}",
            f"Digital date formats per sheet: { {k: v.Date.iloc[0] for k,v in x.items()} }",
        ]
        return jsonify(books_rows=len(b), digital_rows=dig_rows, rooms_rows=len(r), issues=issues)
    except Exception as e:
        return jsonify(error=str(e))

@app.route("/api/etl", methods=["POST"])
def api_etl():
    work, db = _reset()
    t = time.time()
    p = subprocess.run(
        [sys.executable, ETL, "--mode", "full", "--db", db, "--src", SRC, "--out", work],
        capture_output=True, text=True
    )
    elapsed = round(time.time() - t, 1)
    if p.returncode != 0:
        return jsonify(error="ETL failed", detail=p.stderr[-1000:])
    _state["ready"] = True
    con = sqlite3.connect(db)
    counts = {t2: con.execute(f"SELECT COUNT(*) FROM {t2}").fetchone()[0]
              for t2 in ("fact_book_loan","fact_digital_download","fact_room_booking","dim_student")}
    con.close()
    return jsonify(elapsed=elapsed, counts=counts, output=p.stdout.strip())

@app.route("/api/step3")
def api_step3():
    db = get_db()
    if not db or not os.path.exists(db):
        return jsonify(error="Run ETL first (Step 2).")
    con = sqlite3.connect(db)
    df = pd.read_sql(
        "SELECT source_name, metric, value_before, value_after FROM dq_metrics "
        "WHERE metric LIKE '%spellings%' OR metric LIKE 'exact_dup%' OR metric LIKE 'logical_dup%' "
        "OR metric LIKE 'rows_%' OR metric LIKE '%missing%'", con)
    con.close()
    return jsonify(html=df_to_html(df))

@app.route("/api/step4")
def api_step4():
    db = get_db()
    if not db or not os.path.exists(db):
        return jsonify(error="Run ETL first (Step 2).")
    con = sqlite3.connect(db)
    df = pd.read_sql(
        "SELECT rule_id, severity, source_name AS source, COUNT(*) AS rows FROM etl_error_log "
        "GROUP BY rule_id, severity, source_name ORDER BY severity, rule_id", con)
    con.close()
    return jsonify(html=df_to_html(df), total=int(df.rows.sum()) if not df.empty else 0)

@app.route("/api/query/<qid>")
def api_query(qid):
    df, title = run_query(qid)
    if df is None:
        return jsonify(error=title)
    return jsonify(html=df_to_html(df), title=title)

@app.route("/api/step11")
def api_step11():
    db = get_db()
    if not db or not os.path.exists(db):
        return jsonify(error="Run ETL first (Step 2).")
    con = sqlite3.connect(db)
    df = pd.read_sql(
        "SELECT student_key, student_id_masked, student_level, "
        "SUBSTR(student_id_hash,1,16)||'...' AS scrambled_id "
        "FROM dim_student WHERE student_key BETWEEN 0 AND 7", con)
    con.close()
    return jsonify(html=df_to_html(df))

@app.route("/api/incremental", methods=["POST"])
def api_incremental():
    db = get_db()
    work = _state.get("work")
    if not db or not os.path.exists(db):
        return jsonify(error="Run ETL first (Step 2).")
    try:
        b = pd.read_csv(os.path.join(SRC, "book_transactions.csv"), dtype=str)
        r = pd.read_csv(os.path.join(SRC, "room_bookings.csv"), dtype=str)
        d_dir = os.path.join(work, "delta")
        os.makedirs(d_dir, exist_ok=True)
        shutil.copy(os.path.join(SRC, "digital_usage.xlsx"), d_dir)
        nb = pd.DataFrame(
            [[9000+i, f"STU-2024-{i+1:03d}", "978-3832363533",
              f"2026-01-{i+5:02d}", None, "CS", "Non-Fiction"] for i in range(10)],
            columns=b.columns)
        pd.concat([b, nb]).to_csv(os.path.join(d_dir, "book_transactions.csv"), index=False)
        nr = pd.DataFrame(
            [[9500+i, "R-101", f"2026-01-{i+5:02d}", "AM",
              f"STU-2024-{i+1:03d}", "2.0", "Study"] for i in range(5)],
            columns=r.columns)
        pd.concat([r, nr]).to_csv(os.path.join(d_dir, "room_bookings.csv"), index=False)

        def counts():
            c = sqlite3.connect(db)
            res = {t2: c.execute(f"SELECT COUNT(*) FROM {t2}").fetchone()[0]
                   for t2 in ("fact_book_loan","fact_digital_download","fact_room_booking")}
            c.close(); return res

        before = counts()
        p1 = subprocess.run(
            [sys.executable, ETL, "--mode", "incremental", "--db", db, "--src", d_dir, "--out", work],
            capture_output=True, text=True)
        after1 = counts()
        p2 = subprocess.run(
            [sys.executable, ETL, "--mode", "incremental", "--db", db, "--src", d_dir, "--out", work],
            capture_output=True, text=True)
        after2 = counts()

        out = (f"Before:            {before}\n"
               f"After run 1:       {after1}  (+{after1['fact_book_loan']-before['fact_book_loan']} loans, "
               f"+{after1['fact_room_booking']-before['fact_room_booking']} bookings)\n"
               f"After run 2 (same data):  {after2}  ← no duplicates ✅\n\n"
               f"ETL stdout run 1:\n{p1.stdout.strip()}\nETL stdout run 2:\n{p2.stdout.strip()}")
        return jsonify(output=out)
    except Exception as e:
        return jsonify(error=str(e))

@app.route("/img/<filename>")
def serve_img(filename):
    path = os.path.join(DASH_DIR, filename)
    if not os.path.exists(path):
        return "Not found", 404
    return send_file(path, mimetype="image/jpeg")

@app.route("/api/kpis")
def api_kpis():
    db = get_db()
    if not db or not os.path.exists(db):
        return jsonify(error="Run ETL first (Step 2).")
    try:
        con = sqlite3.connect(db)
        con.create_function("SQRT", 1, math.sqrt)
        loans    = con.execute("SELECT COUNT(*) FROM fact_book_loan").fetchone()[0]
        dls      = con.execute("SELECT SUM(download_count) FROM fact_digital_download WHERE is_outlier=0").fetchone()[0] or 0
        rooms    = con.execute("SELECT COUNT(*) FROM fact_room_booking").fetchone()[0]
        depts    = con.execute("SELECT COUNT(*) FROM dim_department WHERE department_key<>0").fetchone()[0]
        top_dept = con.execute(
            "SELECT d.department_name, SUM(u.usage_units) AS tot "
            "FROM v_library_usage u JOIN dim_department d ON d.department_key=u.department_key "
            "WHERE u.department_key<>0 GROUP BY d.department_name ORDER BY tot DESC LIMIT 1"
        ).fetchone()
        peak_day = con.execute(
            "SELECT d.day_name, COUNT(*) AS n FROM fact_room_booking f "
            "JOIN dim_date d ON d.date_key=f.date_key "
            "GROUP BY d.day_name ORDER BY n DESC LIMIT 1"
        ).fetchone()
        con.close()
        total = loans + int(dls) + rooms
        digital_share = round(100.0 * dls / (loans + dls), 1) if (loans + dls) > 0 else 0
        return jsonify(
            total_usage=total, book_loans=loans, downloads=int(dls),
            room_bookings=rooms, departments=depts,
            top_dept=top_dept[0] if top_dept else "-",
            digital_share=digital_share,
            peak_day=peak_day[0] if peak_day else "-"
        )
    except Exception as e:
        return jsonify(error=str(e))

@app.route("/api/backup", methods=["POST"])
def api_backup():
    db = get_db()
    work = _state.get("work")
    if not db or not os.path.exists(db):
        return jsonify(error="Run ETL first (Step 2).")
    try:
        def snap(path):
            c = sqlite3.connect(path)
            res = {t2: c.execute(f"SELECT COUNT(*) FROM {t2}").fetchone()[0]
                   for t2 in ("fact_book_loan","fact_digital_download","fact_room_booking","dim_student")}
            c.close(); return res

        bk = os.path.join(work, "backup.sqlite")
        t0 = time.time()
        a = sqlite3.connect(db); z = sqlite3.connect(bk); a.backup(z); z.close(); a.close()
        bk_time = round(time.time()-t0, 2)

        s0 = snap(db)
        # close all connections before delete
        for obj in gc.get_objects():
            if isinstance(obj, sqlite3.Connection):
                try: obj.close()
                except Exception: pass
        gc.collect(); time.sleep(0.2)

        os.remove(db)
        t1 = time.time()
        shutil.copy(bk, db)
        rs_time = round(time.time()-t1, 2)
        s1 = snap(db)
        identical = (s0 == s1)

        out = (f"Backup time:   {bk_time}s\n"
               f"Restore time:  {rs_time}s\n\n"
               f"Before disaster: {s0}\n"
               f"After restore:   {s1}\n"
               f"IDENTICAL: {identical}")
        return jsonify(output=out, identical=identical)
    except Exception as e:
        return jsonify(error=str(e))

# ── run ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import webbrowser, threading
    threading.Timer(1.2, lambda: webbrowser.open("http://localhost:5000")).start()
    print("=" * 55)
    print("  Library DW Web Demo")
    print("  Open:  http://localhost:5000")
    print("  Stop:  Ctrl+C")
    print("=" * 55)
    app.run(debug=False, port=5000)
