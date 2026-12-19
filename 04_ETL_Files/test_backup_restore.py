"""Measured backup + restore drill on the reference (SQLite) warehouse: backup -> destroy -> restore -> verify row counts & checksums."""
import sqlite3, os, time, hashlib, shutil, json
HERE = os.path.dirname(os.path.abspath(__file__)); DB = os.path.join(HERE, "library_dw.sqlite")
T = ["fact_book_loan","fact_digital_download","fact_room_booking","dim_student","dim_date","olap_cube_usage"]
def snap(path):
    c = sqlite3.connect(path); r = {}
    for t in T:
        rows = c.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall(); r[t] = (len(rows), hashlib.sha256(repr(rows).encode()).hexdigest()[:16])
    c.close(); return r
before = snap(DB)
t0 = time.time(); src = sqlite3.connect(DB); dst = sqlite3.connect(os.path.join(HERE, "output", "backup_test.sqlite")); src.backup(dst); dst.close(); src.close(); t_backup = time.time() - t0
shutil.copy(DB, DB + ".bak_live"); os.remove(DB)                       # simulate loss of the live database file
t0 = time.time(); shutil.copy(os.path.join(HERE, "output", "backup_test.sqlite"), DB); t_restore = time.time() - t0
after = snap(DB); ok = before == after; os.remove(DB + ".bak_live")
res = {"backup_seconds": round(t_backup, 3), "restore_seconds": round(t_restore, 3), "tables_checked": len(T), "identical": ok, "counts": {t: before[t][0] for t in T}}
open(os.path.join(HERE, "output", "backup_restore_test.json"), "w").write(json.dumps(res, indent=2)); print(res)
