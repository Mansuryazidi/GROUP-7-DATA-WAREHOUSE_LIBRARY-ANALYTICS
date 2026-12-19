import os, sqlite3, json, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
IMG = os.path.join(ROOT, "tools", "img")
con = sqlite3.connect(os.path.join(ROOT, "04_ETL_Files", "library_dw.sqlite"))
M = pd.read_sql("SELECT * FROM dq_metrics", con)
def met(src, name, col="value_before", nth=0):
    r = M[(M.source_name == src) & (M.metric == name)][col].tolist(); return int(r[nth]) if r and r[nth] == r[nth] else 0
CNT = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ["fact_book_loan", "fact_digital_download", "fact_room_booking", "dim_student", "dim_book", "dim_resource", "dim_date", "olap_cube_usage"]}
RES = pd.read_pickle(os.path.join(ROOT, "05_Analytics_Package", "_results.pkl"))
OUTD = os.path.join(ROOT, "04_ETL_Files", "output")
BK = json.load(open(os.path.join(OUTD, "backup_restore_test.json"))); INC = json.load(open(os.path.join(OUTD, "incremental_test.json")))
SUITE = open(os.path.join(OUTD, "query_suite_timing.txt")).read().strip()
GROUP = "Group 04"
NOTE_SYNTH = ("<b>Data note.</b> The legacy exports were not supplied with the brief, so every figure in this package comes from a <b>synthetic data set</b> "
              "(04_ETL_Files/generate_source_data.py, seeded) that reproduces each data-quality issue listed in section 7 of the brief. "
              "Re-running etl_script.py on the real exports regenerates every table, query result and dashboard.")
