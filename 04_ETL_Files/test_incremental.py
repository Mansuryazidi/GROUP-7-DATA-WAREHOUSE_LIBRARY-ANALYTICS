"""Incremental-load test on a COPY of the warehouse: new loans/bookings/downloads + late returns arrive; re-run must be idempotent."""
import os, shutil, sqlite3, subprocess, sys, json, pandas as pd, openpyxl
HERE = os.path.dirname(os.path.abspath(__file__)); TMP = os.path.join(HERE, "output", "_delta"); shutil.rmtree(TMP, ignore_errors=True); os.makedirs(TMP)
SRC = os.path.join(HERE, "..", "09_Source_Data"); DB = os.path.join(TMP, "copy.sqlite"); shutil.copy(os.path.join(HERE, "library_dw.sqlite"), DB)
b = pd.read_csv(os.path.join(SRC, "book_transactions.csv"), dtype=str); r = pd.read_csv(os.path.join(SRC, "room_bookings.csv"), dtype=str)
new_b = pd.DataFrame([[9000+i, f"STU-2024-{(i%200)+1:03d}", "978-3832363533", f"2026-01-{(i%20)+5:02d}", None, "CS", "Non-Fiction"] for i in range(25)], columns=b.columns)
open_idx = b[b.ReturnDate.isna()].index[:10]; b.loc[open_idx, "ReturnDate"] = "2025-12-30"            # 10 late-arriving returns
new_r = pd.DataFrame([[9500+i, "R-101", f"2026-01-{(i%20)+5:02d}", "AM", f"STU-2024-{(i%150)+1:03d}", "2.0", "Study"] for i in range(15)], columns=r.columns)
pd.concat([b, new_b]).to_csv(os.path.join(TMP, "book_transactions.csv"), index=False); pd.concat([r, new_r]).to_csv(os.path.join(TMP, "room_bookings.csv"), index=False)
xl = pd.read_excel(os.path.join(SRC, "digital_usage.xlsx"), sheet_name=None, dtype=str)
xl["2026_01"] = pd.DataFrame([[f"Jan {i+5}, 2026", "Student", "e-Book", "ENG", "4", "30", "E-book Title 01"] for i in range(10)], columns=xl["2025_H2"].columns)
with pd.ExcelWriter(os.path.join(TMP, "digital_usage.xlsx")) as xw:
    for k, v in xl.items(): v.to_excel(xw, sheet_name=k, index=False)
def counts():
    c = sqlite3.connect(DB); o = {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("fact_book_loan","fact_digital_download","fact_room_booking")}
    o["open_loans"] = c.execute("SELECT COUNT(*) FROM fact_book_loan WHERE is_returned=0").fetchone()[0]; c.close(); return o
log = {"before": counts()}
for i in (1, 2):
    p = subprocess.run([sys.executable, os.path.join(HERE, "etl_script.py"), "--mode", "incremental", "--db", DB, "--src", TMP, "--out", TMP], capture_output=True, text=True)
    log[f"after_run_{i}"] = counts(); log[f"run_{i}_stdout_last"] = p.stdout.strip().splitlines()[-1]
log["expected"] = {"new_loans": 25, "new_downloads": 10, "new_bookings": 15, "late_returns_applied": 10}
open(os.path.join(HERE, "output", "incremental_test.json"), "w").write(json.dumps(log, indent=2)); print(json.dumps(log, indent=2))
shutil.rmtree(TMP)
