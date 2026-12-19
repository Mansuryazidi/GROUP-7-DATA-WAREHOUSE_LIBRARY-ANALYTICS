#!/usr/bin/env python3
"""
LIVE DEMO - University Library Analytics (runs in ~3 minutes, no database server needed)
Usage:  python run_demo.py          (press Enter between steps, good for presenting)
        python run_demo.py --auto   (no pauses)
Run it from the Group04_LibraryDW/demo folder. Needs: pandas, openpyxl.
"""
import os, sys, math, shutil, sqlite3, subprocess, time, tempfile
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..")
SRC = os.path.join(ROOT, "09_Source_Data"); ETL = os.path.join(ROOT, "04_ETL_Files", "etl_script.py")
QSQL = open(os.path.join(ROOT, "05_Analytics_Package", "business_queries.sql")).read()
AUTO = "--auto" in sys.argv
WORK = tempfile.mkdtemp(prefix="libdemo_"); DB = os.path.join(WORK, "demo_dw.sqlite")
pd.set_option("display.width", 200); pd.set_option("display.max_columns", 20)

def step(n, title, say):
    print("\n" + "=" * 78 + f"\nSTEP {n}: {title}\n" + "=" * 78 + f"\nSay:  {say}\n")
    if not AUTO: input("   [press Enter to run] ")
def show(df, n=8): print(df.head(n).to_string(index=False)); print()
def query(qid):
    import re; blocks = re.split(r"^-- \[(Q\d+\w?)\] ", QSQL, flags=re.M)[1:]
    d = dict(zip(blocks[::2], blocks[1::2])); title, sql = d[qid].split("\n", 1)
    print(f"[{qid}] {title.strip()}"); return pd.read_sql(sql, sqlite3.connect(DB))
def etl(mode, src=SRC, extra=()):
    t = time.time(); p = subprocess.run([sys.executable, ETL, "--mode", mode, "--db", DB, "--src", src, "--out", WORK, *extra], capture_output=True, text=True)
    print("\n".join(p.stdout.strip().splitlines()[-2:])); print(f"(took {time.time()-t:.1f} seconds)\n")
    if p.returncode: print(p.stderr); sys.exit(1)
def counts():
    c = sqlite3.connect(DB); return {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("fact_book_loan", "fact_digital_download", "fact_room_booking")}

step(1, "Look at the MESSY raw data", "These are the 3 original files. See how the same thing is written in different ways.")
b = pd.read_csv(os.path.join(SRC, "book_transactions.csv"), dtype=str); r = pd.read_csv(os.path.join(SRC, "room_bookings.csv"), dtype=str); x = pd.read_excel(os.path.join(SRC, "digital_usage.xlsx"), sheet_name=None, dtype=str)
print("Book lending - department written many ways:", sorted(b.Department.dropna().unique())[:10], "...")
print("Book lending - date styles:", b.CheckoutDate.iloc[:4].tolist(), "| returns missing:", int(b.ReturnDate.isna().sum()))
print("Room bookings - room written many ways:", sorted(r.RoomNumber.unique())[:8], "...")
print("Room bookings - time slot written many ways:", sorted(r.TimeSlot.unique()))
print("Digital downloads - date style per Excel sheet:", {k: v.Date.iloc[0] for k, v in x.items()}, "\n")
print(f"Raw rows: books={len(b):,}  downloads={sum(len(v) for v in x.values()):,}  rooms={len(r):,}")

step(2, "Run the ETL: clean everything and load the warehouse", "One command collects, cleans, checks, removes duplicates and loads. Watch the time.")
etl("full"); print("Warehouse rows:", counts())

step(3, "Prove the data is clean (before vs after)", "19 department spellings became 6, and all dates are now one format.")
c = sqlite3.connect(DB)
print(pd.read_sql("SELECT department_name AS clean_departments FROM dim_department WHERE department_key<>0", c).to_string(index=False))
print("\nSample clean dates in the date table:", [r[0] for r in c.execute("SELECT full_date FROM dim_date WHERE date_key IN (20240115,20250301,20251231)")])
print("\nMetrics recorded by the ETL:"); show(pd.read_sql("SELECT source_name, metric, value_before, value_after FROM dq_metrics WHERE metric LIKE '%spellings%' OR metric LIKE 'exact_dup%' OR metric LIKE 'logical_dup%'", c), 12)

step(4, "Bad rows are NOT lost: they are logged with a reason", "Rows that cannot be trusted are set aside. Here are some examples.")
show(pd.read_sql("SELECT severity, source_name AS source, rule_id AS rule, message FROM etl_error_log WHERE rule_id IN ('R-DATE-ORDER','R-HOURS-RANGE','R-DUP-EXACT','R-DUP-LOGICAL') GROUP BY rule_id", c), 10)
print(pd.read_sql("SELECT rule_id, severity, COUNT(*) AS rows FROM etl_error_log GROUP BY 1,2", c).to_string(index=False))

step(5, "Answer business questions with SQL", "Question: which departments use the library most?")
show(query("Q02")); print("Question: are digital resources replacing books? (digital share per quarter)"); show(query("Q16"), 8)

step(6, "OLAP: drill-down, slice, dice, pivot", "Drill-down = zoom in from year to quarter to month. Slice, dice and pivot = different angles.")
show(query("Q06a")); show(query("Q06b")); show(query("Q06c")); print("SLICE (only Q1 2024):"); show(query("Q08"), 6)
print("DICE (Engineering, March 2025):"); show(query("Q09"), 6); print("PIVOT (departments x resource types):"); show(query("Q10"), 6)

step(7, "Peak times: when are study rooms busiest?", "This helps the library plan staff and room opening hours.")
show(query("Q03a"), 5); show(query("Q14"), 5)

step(8, "Add NEW data (incremental load)", "New loans and bookings arrive. We load only the new ones, and the second run adds nothing.")
D = os.path.join(WORK, "delta"); os.makedirs(D); shutil.copy(os.path.join(SRC, "digital_usage.xlsx"), D)
nb = pd.DataFrame([[9000 + i, f"STU-2024-{i+1:03d}", "978-3832363533", f"2026-01-{i+5:02d}", None, "CS", "Non-Fiction"] for i in range(10)], columns=b.columns); pd.concat([b, nb]).to_csv(os.path.join(D, "book_transactions.csv"), index=False)
nr = pd.DataFrame([[9500 + i, "R-101", f"2026-01-{i+5:02d}", "AM", f"STU-2024-{i+1:03d}", "2.0", "Study"] for i in range(5)], columns=r.columns); pd.concat([r, nr]).to_csv(os.path.join(D, "room_bookings.csv"), index=False)
before = counts(); print("Before:", before); etl("incremental", D); after1 = counts(); print("After 10 new loans + 5 new bookings:", after1)
etl("incremental", D); print("Run again, nothing new:", counts(), "<- no duplicates\n")

step(9, "Student privacy", "Analysts never see real student IDs, only scrambled and masked ones.")
show(pd.read_sql("SELECT student_key, student_id_masked, student_level, SUBSTR(student_id_hash,1,16)||'...' AS scrambled_id FROM dim_student WHERE student_key IN (0,1,2,3,4)", sqlite3.connect(DB)), 5)
print("Real IDs exist only in the restricted vault table (admin/ETL only). Names, phones and grades are never stored.")

step(10, "Backup and recovery test", "We back up the warehouse, destroy it, restore it, and prove nothing changed.")
def snap(p):
    k = sqlite3.connect(p); return {t: k.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("fact_book_loan", "fact_digital_download", "fact_room_booking", "dim_student")}
s0 = snap(DB); bk = os.path.join(WORK, "backup.sqlite"); t = time.time()
a = sqlite3.connect(DB); z = sqlite3.connect(bk); a.backup(z); z.close(); a.close()
print(f"Backup done in {time.time()-t:.2f}s")
# On Windows, SQLite file locks persist until all connection objects are GC'd.
# Force-close every connection by clearing all sqlite3 objects, then GC.
import gc
for obj in gc.get_objects():
    if isinstance(obj, sqlite3.Connection):
        try: obj.close()
        except Exception: pass
gc.collect(); time.sleep(0.2)
os.remove(DB); print("!! Database deleted (simulated disaster) !!", os.path.exists(DB)); t = time.time(); shutil.copy(bk, DB); print(f"Restored in {time.time()-t:.2f}s")
print("Before disaster:", s0); print("After restore:  ", snap(DB)); print("IDENTICAL:", s0 == snap(DB))
print("\nDEMO COMPLETE. Now show the 3 dashboards in ../06_Dashboards (JPG) and the Excel drop-down in department_dashboard.xlsx.")
shutil.rmtree(WORK, ignore_errors=True)
