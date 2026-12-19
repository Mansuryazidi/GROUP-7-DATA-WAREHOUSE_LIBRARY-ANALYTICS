"""Exports the populated warehouse (SQLite reference run) as MySQL INSERT statements -> 03_Database_Files/sample_data.sql"""
import sqlite3, os
HERE = os.path.dirname(os.path.abspath(__file__))
con = sqlite3.connect(os.path.join(HERE, "library_dw.sqlite"))
TABLES = ["dim_date","dim_department","dim_user_type","dim_student","dim_book","dim_resource","dim_room","dim_time_slot","dim_purpose",
          "fact_book_loan","fact_digital_download","fact_room_booking"]
def lit(v):
    if v is None: return "NULL"
    if isinstance(v, (int, float)): return repr(v)
    return "'" + str(v).replace("\\", "\\\\").replace("'", "''") + "'"
out = ["-- sample_data.sql : full warehouse content produced by etl_script.py (batch 1, reference run).",
       "-- Run AFTER 01..05 scripts.  Key 0 rows are the 'Unknown' members, so NO_AUTO_VALUE_ON_ZERO is needed.",
       "USE library_dw;", "SET SESSION sql_mode = CONCAT(@@sql_mode, ',NO_AUTO_VALUE_ON_ZERO');", "SET FOREIGN_KEY_CHECKS = 0;", "START TRANSACTION;"]
for t in TABLES:
    cols = [r[1] for r in con.execute(f"PRAGMA table_info({t})")]
    rows = con.execute(f"SELECT {','.join(cols)} FROM {t} ORDER BY 1").fetchall()
    out.append(f"-- {t}: {len(rows)} rows")
    for i in range(0, len(rows), 200):
        out.append(f"INSERT INTO {t} ({','.join(cols)}) VALUES\n" + ",\n".join("(" + ",".join(lit(v) for v in r) + ")" for r in rows[i:i+200]) + ";")
out += ["COMMIT;", "SET FOREIGN_KEY_CHECKS = 1;", "",
 "-- Rebuild the OLAP cube from the loaded facts (same logic as ETL step 4)",
 "DELETE FROM olap_cube_usage;",
 "INSERT INTO olap_cube_usage SELECT f.checkout_date_key, f.department_key, s.student_level, 'Book Loan', COUNT(*), SUM(f.loan_count), 0 FROM fact_book_loan f JOIN dim_student s ON s.student_key=f.student_key GROUP BY f.checkout_date_key, f.department_key, s.student_level;",
 "INSERT INTO olap_cube_usage SELECT f.date_key, f.department_key, u.user_type, 'Digital Download', COUNT(*), SUM(f.download_count), 0 FROM fact_digital_download f JOIN dim_user_type u ON u.user_type_key=f.user_type_key WHERE f.is_outlier=0 GROUP BY f.date_key, f.department_key, u.user_type;",
 "INSERT INTO olap_cube_usage SELECT f.date_key, f.department_key, s.student_level, 'Room Booking', COUNT(*), SUM(f.booking_count), SUM(f.duration_hours) FROM fact_room_booking f JOIN dim_student s ON s.student_key=f.student_key GROUP BY f.date_key, f.department_key, s.student_level;"]
p = os.path.join(HERE, "..", "03_Database_Files", "sample_data.sql")
open(p, "w").write("\n".join(out) + "\n"); print("written", os.path.getsize(p) // 1024, "KB")
