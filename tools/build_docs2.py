from pdfkit import *; from common import *
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
def dft(d, df, n=None, widths=None):
    df = df.head(n) if n else df; rows = [list(df.columns)] + [[("" if (isinstance(v, float) and v != v) else (f"{v:,.1f}" if isinstance(v, float) and v != int(v) else (f"{int(v):,}" if isinstance(v, float) else v))) for v in r] for r in df.itertuples(index=False)]
    d.table(rows, widths)
P = lambda *a: os.path.join(ROOT, *a)

# ======================================================= DATA QUALITY REPORT
d = Doc(P("04_ETL_Files", "data_quality_report.pdf"), "Data Quality Report - University Library Analytics")
d.cover("Data Quality Report", "Before and after ETL - batch 1 (reference run)", [f"<b>{GROUP}</b> | ETL Specialist &amp; Data Quality Manager deliverable", "Source: dq_metrics and etl_error_log tables in library_dw"])
d.h1("1. Summary"); d.callout(NOTE_SYNTH)
tot_raw = sum(met(s, "rows_raw") for s in ["book_transactions", "digital_usage", "room_bookings"]); tot_ld = sum(met(s, "rows_loaded") for s in ["book_transactions", "digital_usage", "room_bookings"]); tot_rj = sum(met(s, "rows_rejected") for s in ["book_transactions", "digital_usage", "room_bookings"])
d.table([["Source", "Raw rows", "Loaded", "Rejected (quarantined)", "Duplicates removed"],
 ["book_transactions", f"{met('book_transactions','rows_raw'):,}", f"{met('book_transactions','rows_loaded'):,}", met('book_transactions','rows_rejected'), met('book_transactions','exact_duplicates') + met('book_transactions','logical_duplicates')],
 ["digital_usage (3 sheets)", f"{met('digital_usage','rows_raw'):,}", f"{met('digital_usage','rows_loaded'):,}", met('digital_usage','rows_rejected'), met('digital_usage','exact_duplicates')],
 ["room_bookings", f"{met('room_bookings','rows_raw'):,}", f"{met('room_bookings','rows_loaded'):,}", met('room_bookings','rows_rejected'), met('room_bookings','exact_duplicates') + met('room_bookings','logical_duplicates')],
 ["<b>Total</b>", f"<b>{tot_raw:,}</b>", f"<b>{tot_ld:,}</b>", f"<b>{tot_rj}</b>", f"<b>{met('book_transactions','exact_duplicates')+met('book_transactions','logical_duplicates')+met('digital_usage','exact_duplicates')+met('room_bookings','exact_duplicates')+met('room_bookings','logical_duplicates')}</b>"]], [0.28, 0.14, 0.14, 0.24, 0.2])
d.p("Every dropped row is accounted for: raw rows = loaded rows + rejected rows + duplicates removed, and each rejection or removal has a line in etl_error_log with its rule id and raw record.")
d.h1("2. Inconsistency metrics (distinct spellings before -> after)")
rows = [["Field", "Before", "After", "Rule"]]
for lab, s, m, rule in [("Department (books)", "book_transactions", "department_distinct_spellings", "R-DEPT"), ("Faculty (digital)", "digital_usage", "faculty_distinct_spellings", "R-DEPT"), ("UserType (digital)", "digital_usage", "usertype_distinct_spellings", "R-USERTYPE"),
                        ("ResourceType (digital)", "digital_usage", "resourcetype_distinct_spellings", "R-RESTYPE"), ("RoomNumber (rooms)", "room_bookings", "room_distinct_spellings", "R-ROOM"), ("TimeSlot (rooms)", "room_bookings", "timeslot_distinct_spellings", "R-SLOT")]:
    rows.append([lab, met(s, m), met(s, m, "value_after"), rule])
d.table(rows, [0.38, 0.14, 0.14, 0.34])
fig, ax = plt.subplots(figsize=(7.5, 3), dpi=130); lab = [r[0] for r in rows[1:]]; b = [r[1] for r in rows[1:]]; a = [r[2] for r in rows[1:]]
x = range(len(lab)); ax.bar([i - .2 for i in x], b, .4, label="before", color="#c0392b"); ax.bar([i + .2 for i in x], a, .4, label="after", color="#2e9e8f"); ax.set_xticks(list(x)); ax.set_xticklabels([l.split(" (")[0] for l in lab], fontsize=8, rotation=15)
ax.spines[["top", "right"]].set_visible(False); ax.legend(frameon=False); ax.set_title("Distinct spellings per field", fontsize=10, loc="left"); fig.tight_layout(); fig.savefig(P("tools", "img", "dq_spellings.png")); plt.close(fig)
d.img(P("tools", "img", "dq_spellings.png"), width=14*cm)
d.h1("3. Format, completeness and type metrics")
d.table([["Metric", "Before", "After", "Handling"],
 ["Non-ISO dates - books", f"{met('book_transactions','non_iso_checkout_dates'):,} of {met('book_transactions','rows_raw'):,}", "0", "converted to YYYY-MM-DD"],
 ["Non-ISO dates - digital", f"{met('digital_usage','non_iso_dates'):,} of {met('digital_usage','rows_raw'):,}", "0", "sheet-specific format hints"],
 ["Non-ISO dates - rooms", f"{met('room_bookings','non_iso_dates'):,} of {met('room_bookings','rows_raw'):,}", "0", "DD-Mon-YYYY converted"],
 ["Department missing (books)", f"{met('book_transactions','department_missing')}", f"{met('book_transactions','department_missing_after_dedup','value_after')}", "looked up from student master"],
 ["ReturnDate NULL (books)", f"{met('book_transactions','return_date_missing')}", f"{met('book_transactions','return_date_null_flagged_open')} open loans", "kept as NULL, is_returned = 0"],
 ["StudentID NULL (rooms)", f"{met('room_bookings','studentid_missing_walkins')}", f"{met('room_bookings','studentid_missing_walkins')} walk-ins", "mapped to Unknown student (key 0)"],
 ["Duration_Minutes NULL (digital)", f"{met('digital_usage','duration_missing')}", f"{met('digital_usage','duration_missing')} flagged", "NULL + duration_missing flag (no imputation)"],
 ["DownloadCount with commas", f"{met('digital_usage','downloadcount_with_text_commas')}", "0", "commas removed, cast to INT"]], [0.3, 0.2, 0.2, 0.3])
d.p("Why walk-ins and missing durations are <i>not</i> imputed: filling them with averages would manufacture data. Unknown members and NULL flags keep the totals correct and let analysts choose how to treat the gap.")
d.h1("4. Rule activity (error log, batch 1)")
er = pd.read_sql("SELECT rule_id AS Rule, severity AS Severity, COUNT(*) AS Entries FROM etl_error_log WHERE batch_id=1 GROUP BY 1,2 ORDER BY 1", con); dft(d, er)
d.p("REJECT = row quarantined, not loaded. FIX = row repaired or duplicate dropped. FLAG = loaded with a marker for review. Full detail: error_log_sample.txt.")
d.h1("5. Post-load validation checks")
chk = [("Duplicate natural keys in facts", "SELECT COUNT(*) FROM (SELECT source_transaction_id FROM fact_book_loan GROUP BY 1 HAVING COUNT(*)>1)"),
       ("Orphan foreign keys (PRAGMA foreign_key_check)", None), ("Loans with return before checkout", "SELECT COUNT(*) FROM fact_book_loan WHERE loan_duration_days < 0"),
       ("Room bookings with hours outside (0,8]", "SELECT COUNT(*) FROM fact_room_booking WHERE duration_hours<=0 OR duration_hours>8"), ("Negative download counts", "SELECT COUNT(*) FROM fact_digital_download WHERE download_count<0"),
       ("Non-standard department names in dim_department", "SELECT COUNT(*) FROM dim_department WHERE department_name NOT IN ('Unknown','Computer Science','Engineering','Business Administration','Education','Health Sciences','Agriculture')"),
       ("Cube total = analytics view total", "SELECT (SELECT SUM(usage_units) FROM olap_cube_usage) - (SELECT SUM(usage_units) FROM v_library_usage)")]
rows = [["Check", "Result", "Pass?"]]
for n, sql in chk:
    r = len(con.execute("PRAGMA foreign_key_check").fetchall()) if sql is None else con.execute(sql).fetchone()[0]; rows.append([n, r, "PASS" if r == 0 else "REVIEW"])
d.table(rows, [0.6, 0.2, 0.2]); d.build()

# ======================================================= OLAP DEMO
d = Doc(P("05_Analytics_Package", "olap_operations_demo.pdf"), "OLAP Operations Demo - University Library Analytics")
d.cover("OLAP Operations Demo", "Drill-down, roll-up, slice, dice and pivot on library_dw", [f"<b>{GROUP}</b> | Analytics, Reporting &amp; Security Lead deliverable", "Every result is produced by business_queries.sql (query ids in brackets)."])
d.h1("How the cube is organised"); d.p("Dimensions: Time (Year > Quarter > Month > Day, and Week), Department, User level, Usage type (book loan / digital download / room booking), Resource type, Room, Time block. Measures: events, usage units, booked hours. The table olap_cube_usage stores the day x department x user level x usage type aggregation; v_library_usage unions the three facts."); d.callout(NOTE_SYNTH)
d.h1("1. Drill-down: Year > Quarter > Month > Day"); d.p("Start at the whole period and keep adding a finer level of the Time hierarchy.")
d.p("<b>Year [Q06a]</b>"); dft(d, RES["Q06a"]); d.p("<b>Quarter within 2024 [Q06b]</b>"); dft(d, RES["Q06b"]); d.p("<b>Month within 2024 Q1 [Q06c]</b>"); dft(d, RES["Q06c"]); d.p("<b>Day, March 2024 [Q06d] (first 10 of 31 days)</b>"); dft(d, RES["Q06d"], 10)
d.p("<i>Reading it:</i> 2025 is almost double 2024, driven by digital downloads; Q3 2024 is the low point (academic break) and usage climbs through March.")
d.h1("2. Roll-up: daily room bookings > week > month > year"); d.p("<b>Weekly summary, 2025 [Q07a] (first 8 weeks)</b>"); dft(d, RES["Q07a"], 8); d.p("<b>Monthly summary [Q07b]</b>"); dft(d, RES["Q07b"]); d.p("<b>Month, year subtotal, grand total [Q07c] (excerpt)</b>"); q = RES["Q07c"]; dft(d, pd.concat([q.head(3), q[q.ym.isin(["YEAR TOTAL", "GRAND TOTAL"])]]))
d.h1("3. Slice: Q1 2024 only [Q08]"); d.p("Fixing Year = 2024 and Quarter = Q1 cuts one 'slab' from the cube."); dft(d, RES["Q08"])
d.h1("4. Dice: Engineering digital downloads, March 2025 [Q09]"); d.p("Department = Engineering and Month = 2025-03, viewed by user type and resource type (top 10 rows)."); dft(d, RES["Q09"])
d.h1("5. Pivot: resource types across departments [Q10]"); dft(d, RES["Q10"])
d.p("<i>Reading it:</i> Computer Science leads on e-books, Engineering on articles; every department's downloads are dominated by e-books.")
d.h1("6. Bonus analytics"); d.p("<b>Correlation [Q11]</b>"); dft(d, RES["Q11"]); d.p("A Pearson r of about 0.44 on 140 department-months is a moderate positive relationship: months where a department borrows more books also tend to show more journal downloads (both follow the academic calendar, so this is association, not proof of cause).")
d.p("<b>Forecast [Q12]</b> - linear trend baseline"); dft(d, RES["Q12"]); d.p("<b>Anomalies [Q13a, Q13b]</b>"); dft(d, RES["Q13a"]); dft(d, RES["Q13b"]); d.build()

# ======================================================= DASHBOARD GUIDE
d = Doc(P("06_Dashboards", "dashboard_guide.pdf"), "Dashboard Guide - University Library Analytics")
d.cover("Dashboard Guide", "How to read and use the three library dashboards", [f"<b>{GROUP}</b>", "Files: executive / department / operational dashboard (.jpg for viewing, .xlsx for interactive use)"])
for nm, f, desc, kp in [("Executive Dashboard", "executive_dashboard", "For the Library Director and Committee: is usage growing, who uses the library, is digital replacing print?", ["Tiles: total usage, loans, downloads, bookings, average loan days", "Line chart: monthly usage by service - look for the academic-calendar pattern (peaks Mar-Apr and Oct-Nov, dips Jul-Aug and Dec)", "Department ranking bar chart - total usage units", "Digital share line - share of (loans + downloads) that is digital"]),
    ("Department Dashboard", "department_dashboard", "For department heads and the analyst: compare academic units.", ["Stacked bars: usage by service per department", "Heat map: usage per department per quarter (darker = more)", "Loan efficiency: average days a department keeps books", "Donut: mix of e-books, journals and articles", "Excel version: pick a department in cell B3 to redraw the chart"]),
    ("Operational Dashboard", "operational_dashboard", "For library staff, daily: what needs attention now?", ["Tiles: open loans, loans open more than 90 days, last-30-day volumes", "30-day activity line", "Room heat map (weekday x time block) for staffing and room allocation", "Room popularity and top borrowed books", "Open-loan ageing: bars show how long unreturned books have been out"])]:
    d.h1(nm); d.p(desc); d.img(P("06_Dashboards", f + ".jpg"), max_h=9*cm); d.bullets(kp); d.pb()
d.h1("Using the Excel versions"); d.bullets(["Open the .xlsx and enable editing; charts are native Excel charts and update when data cells change.", "Department dashboard: click the yellow cell B3 and choose a department (or 'All departments'); the table and chart recalculate with SUMIFS formulas.", "Refresh: replace the Data sheet with a fresh export of the warehouse (query Q01/Q02 style) or reconnect Power BI / Metabase to library_dw.", "If you use Power BI, connect to the views v_library_usage and olap_cube_usage, not to the raw fact tables."])
d.h2("KPI definitions"); d.table([["KPI", "Definition"], ["Usage unit", "one loan, one download, or one room booking"], ["Digital share", "downloads / (loans + downloads)"], ["Average loan days", "mean of ReturnDate - CheckoutDate over returned loans only"], ["Open loan", "checkout with no valid return date"], ["Excluded", "digital records flagged is_outlier (>500 downloads in one record)"]], [0.25, 0.75]); d.build()

# ======================================================= SECURITY DOCS
rb = Doc(P("07_Security_Documentation", "RBAC_policy.pdf"), "RBAC Policy - library_dw")
rb.cover("Role-Based Access Control Policy", "library_dw - University Library Analytics", [f"<b>{GROUP}</b> | Security Lead deliverable", "Policy owner: Library Director | Technical owner: Data Warehouse Administrator", "Review: every 6 months and on any role change"])
rb.h1("1. Principles"); rb.bullets(["<b>Least privilege:</b> each role receives only the objects it needs.", "<b>Separation of duties:</b> the account that loads data (ETL) cannot administer security; analysts cannot read staging or the identity vault.", "<b>Privacy by design:</b> real StudentIDs are never exposed outside admin/ETL; analysts see masked labels.", "<b>Accountability:</b> every account is personal (no shared logins) and activity is audited."])
rb.h1("2. Roles"); rb.table([["Role", "Who", "Access"], ["lib_admin", "DW administrator (max 2 people)", "ALL PRIVILEGES on library_dw incl. vault, security tables and audit log"], ["lib_etl", "ETL service account (not a person)", "SELECT/INSERT/UPDATE/DELETE on staging, dimensions, facts, cube and logs; no access to security tables"],
 ["lib_analyst", "Library analysts, committee reporting", "Read-only: dimensions, facts, cube, v_library_usage, vw_student_masked. No staging, vault, audit or security tables"], ["lib_dept_head", "Heads of department", "Read-only on shared dimensions and the vw_dept_* views, which return only rows of their own department"]], [0.16, 0.3, 0.54])
rb.h1("3. Access matrix"); rb.table([["Object", "Admin", "ETL", "Analyst", "Dept head"], ["stg_* (staging), etl_* logs", "RW", "RW", "-", "-"], ["stg_student_vault (real StudentID)", "RW", "RW", "-", "-"], ["dim_* (shared dimensions)", "RW", "RW", "R", "R"], ["dim_student", "RW", "RW", "via vw_student_masked", "-"],
 ["fact_*, olap_cube_usage, v_library_usage", "RW", "RW", "R", "-"], ["vw_dept_* (own department only)", "R", "-", "-", "R"], ["audit_log, sec_user_department", "RW", "-", "-", "-"], ["EXECUTE sp_audited_usage_report", "X", "-", "X", "-"]], [0.4, 0.12, 0.12, 0.2, 0.16])
rb.h1("4. Account lifecycle"); rb.bullets(["Request approved by the Library Director; account created by an administrator using personal named accounts (e.g. head_engineering).", "Department heads are mapped to exactly one department in sec_user_department; changing department = update that row, no GRANT change.", "Passwords: minimum 14 characters, expire every 90 days, 5 failed attempts lock the account for 1 day, TLS is mandatory (REQUIRE SSL).", "Leavers: account locked the same day and role revoked; quarterly access review compares accounts with the staff list."])
rb.h1("5. Acceptance tests (run after deployment)"); rb.table([["Test", "Expected result"], ["Log in as head_engineering and SELECT * FROM vw_dept_usage", "only Engineering rows"], ["Same user: SELECT * FROM fact_book_loan", "ERROR 1142 - access denied"], ["dw_analyst: SELECT * FROM stg_student_vault", "ERROR 1142"], ["dw_analyst: SELECT * FROM vw_student_masked", "masked IDs (STU-****-017) only"], ["dw_analyst: UPDATE dim_department ...", "ERROR 1142 - read-only"], ["Connect without TLS", "connection refused"], ["Delete a row in fact_book_loan as admin", "row appears in audit_log"]], [0.55, 0.45]); rb.callout("These tests use MySQL privileges; 06_security_rbac.sql could not be executed on a live MySQL server in the authoring environment, so run this checklist on a test instance and record the results before the demo."); rb.build()

si = Doc(P("07_Security_Documentation", "security_implementation.pdf"), "Security Implementation - library_dw")
si.cover("Security Implementation and Policy", "Masking, encryption, audit logging and operational controls", [f"<b>{GROUP}</b> | Security Lead deliverable", "Implementation script: 03_Database_Files/06_security_rbac.sql"])
si.h1("1. Security policy statement"); si.p("The library data warehouse contains behavioural data about identifiable students. It is classified <b>Confidential</b>. Data is collected for library planning only, minimised (no names, contacts, grades or salaries), protected by role, masked by default, encrypted in transit and at rest, audited, retained for 5 academic years then aggregated, and backed up under the plan in backup_recovery_plan.pdf.")
si.h1("2. Student privacy: pseudonymisation and masking"); si.bullets(["During ETL each StudentID is trimmed, upper-cased and replaced by <b>SHA-256(salt + StudentID)</b>; the salt is supplied through the LIB_DW_SALT environment variable, never stored in code or the database.", "dim_student stores the hash and a masked label such as STU-****-017 - the digits kept are enough to disambiguate, not to identify.", "The only table with real IDs is stg_student_vault, restricted to lib_admin and lib_etl and encrypted at rest.", "Analysts query vw_student_masked; walk-in bookings map to student_key 0 (no identity)."])
si.h1("3. Encryption"); si.table([["Layer", "Control", "How"], ["In transit", "TLS 1.2+", "require_secure_transport=ON, ssl_ca/ssl_cert/ssl_key in my.cnf; all accounts REQUIRE SSL"], ["At rest", "InnoDB tablespace encryption", "keyring component enabled; ALTER TABLE dim_student, stg_student_vault, audit_log ENCRYPTION='Y'"], ["Backups", "encrypted archives", "gpg --symmetric or openssl enc on each dump before off-site copy; key kept apart from backups"], ["Dashboards", "no embedded credentials", "Excel/Power BI use the analyst account over TLS; files contain no student identifiers"]], [0.16, 0.24, 0.6]); si.code("# my.cnf (server)\n[mysqld]\nrequire_secure_transport = ON\ntls_version = TLSv1.2,TLSv1.3\nssl_ca = /etc/mysql/ca.pem\nssl_cert = /etc/mysql/server-cert.pem\nssl_key = /etc/mysql/server-key.pem\nlog_bin = binlog\nbinlog_expire_logs_seconds = 1209600")
si.h1("4. Audit logging"); si.bullets(["<b>Changes:</b> triggers write to audit_log (user, action, object, key) on update/delete of dim_student and delete of facts.", "<b>Reads:</b> dashboard queries go through sp_audited_usage_report, which logs user and parameters before returning data.", "<b>Connections/queries:</b> enable the MySQL Enterprise Audit (or Percona Audit Log) plugin; ship logs to a write-once location.", "<b>ETL:</b> etl_batch, etl_error_log and dq_metrics record every load, rejection and result.", "<b>Review:</b> the administrator reviews audit_log weekly for deletes, off-hours access and repeated failed logins."])
si.h1("5. Operational controls and incident response"); si.table([["Area", "Control"], ["Secrets", "salt and passwords in a secret manager / environment, never committed to GitHub"], ["Patching", "monthly MySQL and OS patching window"], ["Network", "database port reachable only from the university network/VPN"], ["Incident", "suspected leak: lock affected accounts, preserve audit_log, restore from last clean backup if data altered, notify the Library Director and the university data-protection officer"]], [0.2, 0.8])
si.h1("6. Data masking verification"); mk = pd.read_sql("SELECT student_key, student_id_masked, student_level, department_key FROM dim_student WHERE student_key IN (0,1,2,3,250,300)", con); dft(si, mk); si.p("Sample rows of the analyst-visible view. Note there is no raw StudentID column."); si.build()

bk = Doc(P("07_Security_Documentation", "backup_recovery_plan.pdf"), "Backup and Recovery Plan - library_dw")
bk.cover("Backup, Disaster Recovery and Scalability Plan", "library_dw - University Library Analytics", [f"<b>{GROUP}</b> | Security Lead deliverable", "Script: 03_Database_Files/backup_recovery.sh | Drill: 04_ETL_Files/test_backup_restore.py"])
bk.h1("1. Objectives"); bk.table([["Objective", "Target"], ["Recovery Point Objective (RPO)", "30 minutes (binary-log rotation)"], ["Recovery Time Objective (RTO)", "under 1 hour for full restore + log replay"], ["Retention", "35 days of full dumps; binary logs 14 days; month-end snapshot kept 5 years"], ["Verification", "SHA-256 checksum on every dump; monthly restore drill"]], [0.4, 0.6])
bk.h1("2. Strategy"); bk.table([["Type", "Frequency", "Method", "Covers"], ["Full", "weekly, Sunday 01:00", "mysqldump --single-transaction --routines --triggers, gzip, checksum", "complete database state"], ["Differential", "daily 01:00 Mon-Sat", "copy all binary logs since last full", "changes since last full"], ["Incremental", "every 30 minutes", "FLUSH BINARY LOGS + copy new log", "changes since last log"], ["Off-site copy", "after each full", "encrypted copy to a second location", "site loss"]], [0.14, 0.2, 0.4, 0.26])
bk.p("Because the warehouse is rebuilt from source exports by an idempotent ETL, source files are also archived (09_Source_Data and monthly exports): the worst case is rebuild from sources, not data loss.")
bk.h1("3. Disaster recovery scenarios"); bk.table([["Scenario", "Response", "Expected recovery"], ["Accidental delete / bad ETL batch", "restore latest full into library_dw_restore, replay logs to the minute before the incident, swap schemas", "< 1 hour"], ["Corrupt table", "restore that table from the dump; re-run ETL batch for the period", "< 30 minutes"], ["Server loss", "provision new MySQL 8, apply 01-06 scripts, restore full + binary logs from off-site copy", "< 4 hours"], ["Security incident", "isolate server, restore a pre-incident backup, rotate all credentials and the pseudonymisation salt only after impact assessment", "per incident plan"]], [0.25, 0.55, 0.2])
bk.h1("4. Restore procedure"); bk.code("./backup_recovery.sh restore /var/backups/library_dw/full/library_dw_full_<ts>.sql.gz\n# replay changes up to just before the failure\nmysqlbinlog /var/backups/library_dw/binlog/binlog.* \\\n   --start-datetime='<full backup time>' --stop-datetime='<time before failure>' | mysql library_dw_restore\n./backup_recovery.sh verify      # row counts live vs restored\n# swap: RENAME TABLE per table or repoint the application to library_dw_restore")
bk.h1("5. Tested restore drill (reference database)"); bk.table([["Step", "Result"], ["Snapshot row counts + checksums of 6 tables", ", ".join(f"{k}={v:,}" for k, v in BK['counts'].items())], ["Backup (SQLite online backup API)", f"{BK['backup_seconds']} s"], ["Simulate loss: delete live database file", "done"], ["Restore from backup", f"{BK['restore_seconds']} s"], ["Compare counts and checksums", "identical" if BK['identical'] else "MISMATCH"]], [0.4, 0.6])
bk.callout("The drill proves the procedure and verification method on the reference (SQLite) database. The MySQL commands in backup_recovery.sh must be rehearsed on a MySQL test server, and real RTO measured with production volume.")
bk.h1("6. Scalability plan"); bk.bullets(["<b>Volume:</b> partition fact tables by year on date_key; keep dashboards on olap_cube_usage; add summary tables per month if the cube grows.", "<b>New sources / branches:</b> add conformed dimensions (dim_branch) and map new sources in the ETL; existing facts unchanged.", "<b>Concurrency:</b> read replica for dashboards; ETL only on the primary.", "<b>Growth monitoring:</b> track table sizes and ETL run time per batch (etl_batch) and review quarterly."]); bk.build()

# ======================================================= TRANSFORMATION RULES XLSX
import xlsxwriter
wb = xlsxwriter.Workbook(P("04_ETL_Files", "transformation_rules.xlsx")); hd = wb.add_format({"bold": True, "bg_color": "#1f4e79", "font_color": "white", "border": 1, "text_wrap": True, "valign": "top"}); wr = wb.add_format({"text_wrap": True, "valign": "top", "border": 1})
rules = [("R-DATE-ISO", "all", "date fields", "5+ formats", "Parse ISO, MM/DD/YYYY (DD/MM fallback if first part > 12), DD-Mon-YYYY, Mon D, YYYY and sheet-declared Y-D-M; output ISO 8601", "01/15/2024 -> 2024-01-15; 2024-15-01 (2025_H1) -> 2025-01-15", "REJECT if unparseable", "parse_date()"),
 ("R-DATE-ORDER", "book_transactions", "ReturnDate", "return before checkout", "ReturnDate must be >= CheckoutDate", "2025-03-02 < 2025-03-20", "REJECT (quarantine)", "transform_books()"),
 ("R-DEPT", "books, digital", "Department / Faculty", "19 spellings", "lower-case, strip punctuation, map via dictionary to 6 canonical names", "CS, CompSci, Comp. Sci -> Computer Science", "unmapped -> Unknown", "DEPT_MAP"),
 ("R-DEPT-LOOKUP", "book_transactions", "Department NULL", "3% missing", "take the student's most frequent department from other loans", "NULL + STU-2024-017 -> Engineering", "FLAG R-DEPT-IMPUTED / R-DEPT-UNKNOWN", "transform_books()"),
 ("R-USERTYPE", "digital_usage", "UserType", "8 spellings", "map student->Undergraduate, grad student->Graduate, staff, faculty", "Grad Student -> Graduate", "else Unknown", "USER_TYPE_MAP"),
 ("R-RESTYPE", "digital_usage", "ResourceType", "case/hyphen variants", "lower-case, drop non-letters, map", "e-Book, ebook -> E-book", "REJECT if unknown", "RES_TYPE_MAP"),
 ("R-COUNT", "digital_usage", "DownloadCount", "text with commas", "remove commas, cast INT, must be >= 0; > 500 flagged", "1,204 -> 1204 (is_outlier=1)", "REJECT invalid / FLAG outlier", "to_int()"),
 ("R-DUR-NULL", "digital_usage", "Duration_Minutes", "25% legacy NULL", "keep NULL, set duration_missing=1, never impute", "NULL -> NULL, flag 1", "FLAG (metric)", "load()"),
 ("R-ROOM", "room_bookings", "RoomNumber", "R101/R-101/Room101/room 101", "extract the 3 digits -> R### ", "Room101 -> R101", "REJECT if none", "std_room()"),
 ("R-SLOT", "room_bookings", "TimeSlot", "11 spellings", "Morning/AM, Afternoon/PM, Evening; ranges classified by start hour (<12, <16, else)", "8AM-10AM -> Morning; 4PM-6PM -> Evening", "REJECT if unknown", "std_slot()"),
 ("R-HOURS-RANGE", "room_bookings", "DurationHours", "text; impossible values", "numeric, 0 < hours <= 8", "24 -> rejected", "REJECT", "to_float()"),
 ("R-WALKIN", "room_bookings", "StudentID NULL", "8% walk-ins", "map to student_key 0 (Unknown), is_walk_in=1", "NULL -> 0", "keep", "load()"),
 ("R-ID", "books, rooms", "StudentID", "case / spaces", "strip, upper-case, pattern (STU|GRD)-YYYY-NNN, hash with salt", "' stu-2024-001 ' -> STU-2024-001", "REJECT loan / FLAG booking if malformed", "clean_sid()"),
 ("R-DUP-EXACT", "all", "natural key", "same key twice", "keep first occurrence", "TransactionID repeated", "FIX (dropped, logged)", "drop_duplicates"),
 ("R-DUP-LOGICAL", "books, rooms", "business key", "same student/book/date; same room/date/slot/student/duration/purpose", "keep lowest source id", "", "FIX (dropped, logged)", "transform_*()"),
 ("R-OPEN-LOAN", "book_transactions", "ReturnDate NULL", "15% open", "keep NULL; is_returned=0; excluded from average duration", "", "keep", "load()"),
 ("R-DRIFT", "all", "column layout", "source format change", "column list checked before load; mismatch aborts with SCHEMA DRIFT", "", "ABORT batch", "extract()")]
ws = wb.add_worksheet("Rules"); cols = ["Rule ID", "Source", "Field", "Issue", "Transformation rule", "Example", "Action on failure", "Code"]
for j, c in enumerate(cols): ws.write(0, j, c, hd)
for i, r in enumerate(rules, 1):
    for j, v in enumerate(r): ws.write(i, j, v, wr)
for j, w in enumerate([14, 18, 20, 22, 60, 38, 26, 18]): ws.set_column(j, j, w)
ws.freeze_panes(1, 0)
from importlib import import_module
import sys; sys.path.insert(0, P("04_ETL_Files")); E = import_module("etl_script")
ws = wb.add_worksheet("Mappings"); r = 0
for title, mp in [("Department", E.DEPT_MAP), ("UserType", E.USER_TYPE_MAP), ("ResourceType", E.RES_TYPE_MAP)]:
    ws.write(r, 0, f"{title}: raw (normalised) -> standard", hd); ws.write(r, 1, "Standard value", hd); r += 1
    for k, v in sorted(mp.items(), key=lambda x: x[1]): ws.write(r, 0, k, wr); ws.write(r, 1, v, wr); r += 1
    r += 1
ws.set_column(0, 0, 40); ws.set_column(1, 1, 28)
ws = wb.add_worksheet("DQ_Metrics"); mm = M[M.batch_id == 1]
for j, c in enumerate(["source", "metric", "before", "after"]): ws.write(0, j, c, hd)
for i, rr in enumerate(mm.itertuples(), 1): ws.write(i, 0, rr.source_name); ws.write(i, 1, rr.metric); ws.write(i, 2, rr.value_before); ws.write(i, 3, rr.value_after if rr.value_after == rr.value_after else "")
ws.set_column(0, 1, 34); wb.close(); print("rules xlsx ok")
