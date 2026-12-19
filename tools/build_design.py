from pdfkit import *; from common import *
d = Doc(os.path.join(ROOT, "01_Design_Document.pdf"), "01 Design Document - University Library Analytics Data Warehouse")
d.cover("University Library Analytics", "Data Warehouse Design Document", [f"<b>{GROUP}</b> | FA1 Group Work - Data Mining and Data Warehousing", "Rwanda Polytechnic, Huye College", "Issued 01 Dec 2026 | Due 07 Dec 2026 | Presentation 08 Dec 2026", "",
  "Team roles: Data Architect &amp; Database Designer | ETL Specialist &amp; Data Quality Manager | Analytics, Reporting &amp; Security Lead", "", "Version 1.0 - generated from the working repository"])
# 1
d.h1("1. Executive summary")
d.p("The University Library runs three disconnected systems (MySQL lending, Excel digital usage, CSV room bookings). The Director spends 15+ hours a month stitching them together and still produces inconsistent reports that take 3+ weeks. "
    "We designed and implemented a Kimball-style data warehouse, <i>library_dw</i>, that consolidates the three sources through a staged ETL pipeline, cleans and standardises them, stores them in a fact-constellation (galaxy) schema with conformed dimensions, "
    "exposes an OLAP cube, three dashboards, role-based security with masking, and a tested backup/recovery plan.")
d.table([["Result", "Value (reference run)"],
  ["Rows consolidated", f"{met('book_transactions','rows_raw'):,} loans + {met('digital_usage','rows_raw'):,} download records + {met('room_bookings','rows_raw'):,} room bookings (raw)"],
  ["Rows in warehouse", f"{CNT['fact_book_loan']:,} loans, {CNT['fact_digital_download']:,} download records, {CNT['fact_room_booking']:,} bookings; {CNT['dim_student']} students; {CNT['dim_date']:,} calendar days"],
  ["Data quality", f"{met('book_transactions','non_iso_checkout_dates'):,} + {met('digital_usage','non_iso_dates'):,} + {met('room_bookings','non_iso_dates'):,} non-ISO dates converted; department spellings 19 -> 6; room spellings {met('room_bookings','room_distinct_spellings')} -> 9; duplicates removed: {met('book_transactions','exact_duplicates')+met('book_transactions','logical_duplicates')+met('room_bookings','exact_duplicates')+met('room_bookings','logical_duplicates')}"],
  ["Analytics", f"26 SQL statements answering all 16 business questions (13 required + 3 extra); {SUITE}"],
  ["Pipeline run time", "full load of all three sources in under 1 second on the reference data (batch 1)"]], [0.25, 0.75])
d.callout(NOTE_SYNTH)
d.h2("1.1 Scope and success criteria")
d.p("In scope: consolidation, cleansing, dimensional model, OLAP operations, dashboards, RBAC and masking, backup/recovery and scalability planning. "
    "Out of scope: live connection to the production lending database (the ETL reads exports), real-time streaming, and student names or contact data (deliberately never loaded).")
# 2
d.h1("2. Source analysis")
d.table([["Source", "Format / grain", "Natural key", "Known issues handled"],
 ["Book Lending (book_transactions)", "MySQL table, one row per checkout", "TransactionID", "dept spelled 19 ways (CS / Computer Science / CompSci...), ReturnDate NULL (open loans), mixed date formats, duplicate rows"],
 ["Digital Resources (digital_usage.xlsx)", "3 sheets (2024, 2025_H1, 2025_H2); one row per date x user type x resource x faculty", "sheet : row number", "three date formats (one per sheet), E-book/e-Book/ebook, faculty codes, counts stored as text with commas, Duration_Minutes missing"],
 ["Room Bookings (room_bookings.csv)", "one row per booking", "BookingID", "R101 / R-101 / Room101, 11 time-slot spellings, StudentID NULL (walk-ins), exact and logical duplicates, impossible durations"]], [0.22, 0.28, 0.14, 0.36])
d.p("<b>Assumptions we made explicit:</b> (1) slash dates are read as MM/DD/YYYY and the Y-D-M sheet is declared per sheet (documented in transformation_rules.xlsx); (2) student level is derived from the ID prefix (STU = Undergraduate, GRD = Graduate) because no source carries it; "
    "(3) the digital export has no StudentID, so correlation analysis runs at department x month grain; (4) ResourceTitle was added to the digital export so the 'top journals' question is answerable.")
# 3
d.pb(); d.h1("3. Warehouse architecture")
d.p("<b>Approach: Kimball bottom-up.</b> The library has one business domain, three well-understood processes and a 2-week delivery window. Kimball lets us deliver usable marts quickly and still integrate them through conformed dimensions. "
    "Inmon's enterprise-first 3NF hub would add a normalised layer nobody here needs yet; it would be the right choice if the university later integrates HR, finance and timetabling.")
d.p("<b>Four tiers:</b> source tier (3 legacy systems) -> staging tier (raw text copies plus audit columns) -> warehouse tier (dimensions, facts, OLAP cube) -> presentation tier (dashboards, SQL, Excel). ETL control, security and backup cut across all tiers.")
d.img(os.path.join(IMG, "architecture.png"), max_h=11.5*cm)
d.table([["Tier", "Objects", "Purpose"],
 ["Staging", "stg_book_transactions, stg_digital_usage, stg_room_bookings, stg_student_vault, etl_batch, etl_watermark, etl_error_log, dq_metrics", "Raw, untouched, all-TEXT landing; lets the ETL be re-run without re-reading sources; vault holds real StudentIDs (admin/ETL only)"],
 ["Warehouse", "9 dimensions, 3 facts, olap_cube_usage, v_library_usage", "Query-optimised, cleansed, conformed model"],
 ["Presentation", "Executive / Department / Operational dashboards, business_queries.sql, role views", "Self-service for non-technical staff"]], [0.14, 0.46, 0.40])
d.p("<b>Data marts:</b> not physically separated. Each fact table with its dimensions is a logical mart (Lending, Digital, Rooms); a separate physical mart per department is served by row-level views instead, which avoids duplicating data.")
# 4
d.pb(); d.h1("4. Dimensional model")
d.h2("4.1 Schema choice: galaxy (fact constellation) of stars")
d.p("The three processes have different grains and measures, so forcing them into one fact table would create sparse columns and wrong averages. We therefore use <b>three fact tables sharing conformed dimensions</b> (date, department, student). "
    "Each fact is a pure star (denormalised dimensions, one hop), and the shared dimensions enable drill-across reports such as total usage per department per month. The view <i>v_library_usage</i> unions the three facts at the common grain for cross-process questions.")
d.img(os.path.join(IMG, "galaxy_schema.png"), max_h=10*cm)
d.table([["Fact table", "Grain", "Measures", "Degenerate / audit"],
 ["fact_book_loan", "one checkout", "loan_count (1), loan_duration_days (NULL while open), is_returned", "source_transaction_id, dept_imputed, etl_batch_id"],
 ["fact_digital_download", "one date x user type x resource x faculty row", "download_count, duration_minutes (NULL if legacy), duration_missing", "source_key (sheet:row), is_outlier, etl_batch_id"],
 ["fact_room_booking", "one booking", "booking_count (1), duration_hours, is_walk_in", "source_booking_id, etl_batch_id"]], [0.2, 0.22, 0.34, 0.24])
d.h2("4.2 Why Star over Snowflake")
d.bullets(["<b>Simpler, faster joins:</b> every report is fact + at most 4 one-hop dimension joins. Snowflaking department or time into sub-tables would add joins for a few kilobytes of saved storage.",
           "<b>Small dimensions:</b> the largest dimension (dim_date) is 1,096 rows; normalising them gains nothing.",
           "<b>BI-tool friendly:</b> Excel, Power BI, Tableau and Metabase auto-detect star relationships.",
           "<b>Trade-off accepted:</b> some repetition (e.g. month name on each date row). We use a Date dimension so all three systems share one calendar, solving the date-format problem structurally."])
d.h2("4.3 Dimensions")
d.table([["Dimension", "Key attributes", "Notes"],
 ["dim_date", "date_key (yyyymmdd), full_date, day_name, is_weekend, iso_year/week, week_start_date, month, yearmonth, quarter, calendar_year", "Hierarchies Year > Quarter > Month > Day and Week > Day. Generated 2024-2026."],
 ["dim_department", "department_key, department_name", "6 canonical departments + Unknown (key 0)"],
 ["dim_student", "student_key, student_id_hash, student_id_masked, student_level, department_key", "Pseudonymised: real ID only in stg_student_vault. Key 0 = walk-in. Type-1 attributes."],
 ["dim_book / dim_resource", "isbn + category / title + type (E-book, Journal, Article)", "separate because a physical copy and a digital title are different things"],
 ["dim_user_type", "Undergraduate, Graduate, Staff, Faculty, Unknown", "supports undergraduate-vs-graduate analysis for digital use"],
 ["dim_room / dim_time_slot / dim_purpose", "room_number (R101), floor, capacity / Morning, Afternoon, Evening (08-12, 12-16, 16-20) / Study, Group Project, Meeting", "standard blocks replace 11 raw time-slot spellings"]], [0.22, 0.45, 0.33])
d.p("<b>Keys:</b> all dimensions use integer surrogate keys (key 0 reserved for 'Unknown') so late-arriving or missing members never break a foreign key. Facts keep the source natural key under a UNIQUE constraint, which makes loads idempotent. "
    "<b>Slowly changing dimensions:</b> department or level changes overwrite (Type 1) because the brief asks for current-state reporting; moving dim_student to Type 2 needs only valid_from/valid_to columns and does not change the facts' shape.")
d.h2("4.4 Entity-relationship diagram")
d.img(os.path.join(IMG, "erd.png"), max_h=11*cm)
# 5
d.pb(); d.h1("5. Physical design")
d.p("DDL is split exactly as the submission layout requires (01 database, 02 staging, 03 dimensions, 04 facts, 05 indexes, plus 06 security). MySQL 8.0 / InnoDB; every table has a primary key, declared foreign keys, CHECK constraints on measures "
    "(download_count >= 0, 0 < duration_hours <= 8, loan_duration_days >= 0) and UNIQUE constraints on natural keys.")
d.table([["Index", "Table (columns)", "Query it serves"],
 ["ix_fbl_dept_date", "fact_book_loan (department_key, checkout_date_key)", "department ranking, average loan duration by department"],
 ["ix_fbl_book", "fact_book_loan (book_key, loan_count)", "Top-10 borrowed books"],
 ["ix_fdd_date_dept", "fact_digital_download (date_key, department_key)", "dice: department x month"],
 ["ix_fdd_resource", "fact_digital_download (resource_key, download_count)", "Top-10 journals"],
 ["ix_frb_date_slot", "fact_room_booking (date_key, time_slot_key)", "peak-time analysis"],
 ["ix_frb_room", "fact_room_booking (room_key, date_key)", "room popularity"],
 ["ix_cube_dept", "olap_cube_usage (department_key, date_key)", "department dashboards"],
 ["FK indexes", "created automatically by InnoDB on every foreign key", "star joins"]], [0.22, 0.42, 0.36])
d.p("<b>Data dictionary:</b> each table and column is documented in the SQL scripts' comments; the key columns are listed above. Business rules (e.g. Unknown members, outlier flag) live in comments next to the DDL they affect.")
d.callout("<b>Verification status.</b> The SQL scripts 01-05 were translated automatically to SQLite and executed end-to-end (all constraints, foreign keys and the 26 queries ran with zero foreign-key violations). "
          "06_security_rbac.sql and backup_recovery.sh use MySQL-only features and could not be executed here: run them on a MySQL 8 test instance before the demo.")

d.h2("5.1 Data dictionary (all tables and columns)")
DESC = {"date_key":"yyyymmdd integer key","full_date":"calendar date (ISO 8601)","day_of_week":"1=Monday..7=Sunday","iso_week":"ISO-8601 week number","week_start_date":"Monday of the ISO week","yearmonth":"YYYY-MM label","quarter_label":"Q1..Q4",
 "department_key":"surrogate key; 0 = Unknown","department_name":"canonical name (6 departments)","user_type":"Undergraduate/Graduate/Staff/Faculty/Unknown","level_group":"Student / Employee / Unknown",
 "student_id_hash":"SHA-256(salt + StudentID); pseudonym","student_id_masked":"display label, e.g. STU-****-017","student_level":"derived from ID prefix STU/GRD","is_unknown":"1 for the walk-in member (key 0)",
 "isbn":"book identifier from lending system","category":"Textbook, Reference, Fiction, Non-Fiction","resource_title":"digital title / journal name","resource_type":"E-book, Journal, Article",
 "room_number":"standardised R101 form","capacity":"seats","slot_name":"Morning 08-12, Afternoon 12-16, Evening 16-20","purpose_name":"Study, Group Project, Meeting",
 "source_transaction_id":"TransactionID from MySQL (natural key)","checkout_date_key":"FK dim_date","return_date_key":"FK dim_date; NULL while the book is out","loan_count":"always 1 (additive)",
 "loan_duration_days":"return minus checkout; NULL while open","is_returned":"1 if a valid ReturnDate exists","dept_imputed":"1 if department came from student master","etl_batch_id":"batch that loaded the row",
 "source_key":"sheet:row of the Excel record","download_count":"downloads in the record (additive)","duration_minutes":"reading time; NULL when missing","duration_missing":"1 if reading time was missing","is_outlier":"1 if download_count > 500",
 "source_booking_id":"BookingID from CSV (natural key)","booking_count":"always 1 (additive)","duration_hours":"booking length, (0,8]","is_walk_in":"1 when StudentID was missing",
 "user_level":"level label used by the cube","events":"number of source events","usage_units":"loans + downloads + bookings (units)","hours":"booked hours (rooms only)"}
rows = [["Table", "Column", "Type", "Key", "Description"]]
for t in ["dim_date","dim_department","dim_user_type","dim_student","dim_book","dim_resource","dim_room","dim_time_slot","dim_purpose","fact_book_loan","fact_digital_download","fact_room_booking","olap_cube_usage"]:
    fk = {r[3]: r[2] for r in con.execute(f"PRAGMA foreign_key_list({t})")}
    for cid, nm, ty, nn, dflt, pk in con.execute(f"PRAGMA table_info({t})"):
        key = "PK" if pk else ("FK" if nm in fk else ""); rows.append([t if cid == 0 else "", nm, ty.lower(), key, DESC.get(nm, "")])
d.table(rows, [0.19, 0.2, 0.12, 0.06, 0.43])

# 6
d.h1("6. ETL design")
d.img(os.path.join(IMG, "etl_flow.png"), max_h=11.2*cm)
d.h2("6.1 ETL rather than ELT")
d.p("We transform <b>before</b> loading the dimensional tables (ETL), but land everything raw in staging first. Reasons: the volume is tiny, the cleansing logic (fuzzy format detection, lookups) is clearer in Python/pandas than in SQL, "
    "and bad rows must be quarantined with a reason rather than loaded. Staging keeps the ELT benefit of re-runnable transformations without re-reading sources.")
d.h2("6.2 Cleansing and validation rules (summary)")
d.table([["Rule", "Action", "Example"],
 ["R-DATE-*", "Parse 5 formats to ISO 8601; sheet-specific hints; unparseable -> REJECT", "01/15/2024, 2024-15-01, Jan 15, 2024 -> 2024-01-15"],
 ["R-DATE-ORDER", "ReturnDate before CheckoutDate -> REJECT", f"{met('book_transactions','rows_rejected')} loans rejected"],
 ["R-DEPT", "Map all spellings to 6 departments; missing -> look up from student master; still unknown -> Unknown (0)", "CS, CompSci, Computer Science -> Computer Science"],
 ["R-DUP-EXACT / LOGICAL", "same key -> keep first; same business key (student+book+date, room+date+slot+student) -> keep lowest id", f"{met('book_transactions','exact_duplicates')} + {met('book_transactions','logical_duplicates')} loans, {met('room_bookings','exact_duplicates')} + {met('room_bookings','logical_duplicates')} bookings removed"],
 ["R-HOURS-RANGE", "DurationHours outside (0, 8] -> REJECT", f"{met('room_bookings','rows_rejected')} bookings rejected"],
 ["R-ROOM / R-SLOT", "R101 form; 11 slot spellings -> Morning/Afternoon/Evening", "Room101, R-101 -> R101; 2PM-4PM -> Afternoon"],
 ["R-COUNT", "strip commas, cast INT; > 500 in one row -> loaded with is_outlier = 1 and excluded from analytics", "1,204 -> 1204 (flagged)"],
 ["Missing values", "ReturnDate NULL -> is_returned = 0 (not imputed); StudentID NULL -> student 0 (walk-in); Duration_Minutes NULL -> NULL + duration_missing flag", "averages use known values only"]], [0.22, 0.46, 0.32])
d.p("<b>Why NULL rather than imputing the average for missing reading time?</b> 25% of legacy rows are missing; filling them with a mean would invent data and shrink variance. We flag instead and compute averages over known values.")
d.h2("6.3 Load strategy and failure handling")
d.bullets([f"<b>Full load</b> rebuilds the warehouse; <b>incremental load</b> inserts only unseen natural keys (INSERT-IGNORE on UNIQUE keys) and applies late-arriving returns as UPDATEs of open loans. Tested: +25 loans, +15 bookings, +10 downloads and 10 late returns were applied, and an immediate re-run added 0 rows.",
           "<b>Refresh schedule:</b> daily 01:00 incremental (operational dashboard), weekly full reconciliation of open loans (Sunday), monthly full load plus cube rebuild and report snapshot.",
           "<b>Failures:</b> bad rows are quarantined to etl_error_log with rule id, key and the raw record; a fatal error rolls back, marks the batch FAILED and leaves the warehouse consistent; loads are idempotent so the fix is simply to re-run.",
           "<b>Schema drift:</b> before touching the warehouse the extractor checks each source's column list and stops with a SCHEMA DRIFT message if the room-booking system changes its format."])
# 7
d.pb(); d.h1("7. OLAP design and analytics")
d.p("<b>Cube:</b> olap_cube_usage is a pre-aggregated table at day x department x user level x usage type, rebuilt after each batch (MOLAP-style speed on a relational store). The hierarchy Year > Quarter > Month > Day lives in dim_date; Week > Day uses ISO week columns.")
d.table([["Operation", "How it is done", "Query"],
 ["Drill-down", "GROUP BY year -> add quarter -> month -> day", "Q06a-d"], ["Roll-up", "daily bookings -> ISO week -> month -> year subtotal -> grand total", "Q07a-c"],
 ["Slice", "fix one dimension value (Q1 2024)", "Q08"], ["Dice", "restrict several dimensions (Engineering, March 2025, by user type x resource type)", "Q09"],
 ["Pivot", "CASE-based matrix of departments x resource types", "Q10"], ["Cross-process", "v_library_usage union view", "Q01, Q02, Q16"]], [0.16, 0.66, 0.18])
d.h2("7.1 Headline findings (synthetic data - indicative only)")
q16 = RES["Q16"]; q2 = RES["Q02"]; q5b = RES["Q05b"]
d.bullets([f"Digital share of loans+downloads rose from {q16.digital_share_pct.iloc[0]:.0f}% ({q16.yr.iloc[0]} {q16.qtr.iloc[0]}) to {q16.digital_share_pct.iloc[-1]:.0f}% ({q16.yr.iloc[-1]} {q16.qtr.iloc[-1]}); physical loans trend down about {abs(RES['Q12'].trend_per_month.iloc[0]):.1f} loans/month. Digital is replacing - not yet eliminating - physical borrowing.",
           f"{q2.department_name.iloc[0]} and {q2.department_name.iloc[1]} generate {q2.pct_of_total.iloc[0]+q2.pct_of_total.iloc[1]:.0f}% of all usage; {q5b.department_name.iloc[0]} keeps books longest ({q5b.avg_loan_days.iloc[0]} days), {q5b.department_name.iloc[-1]} shortest ({q5b.avg_loan_days.iloc[-1]}).",
           "Room demand peaks Tuesday to Thursday afternoon; Sunday is almost idle. R101 (4 seats) is the most booked room - small rooms are under-supplied relative to demand.",
           f"{len(RES['Q13a'])} days of 1,000+ downloads in a single record (z-scores above 10) look like bulk harvesting or data-entry errors; they are quarantined by the is_outlier flag.",
           "About 84% of unreturned loans are older than 90 days - likely lost or unrecorded returns; worth a library audit."])
# 8
d.h1("8. Dashboards")
d.p("Three dashboards (JPG for the demo, Excel with native charts for hands-on use; the department workbook has a drop-down that re-filters its chart): <b>Executive</b> (KPI tiles, monthly trend, department ranking, digital share), "
    "<b>Department</b> (stacked usage, quarterly heat map, loan efficiency, resource mix) and <b>Operational</b> (30-day activity, room heat map, open-loan ageing, top books). Chart types follow the data: lines for time, bars for ranking, heat maps for two-category intensity, donut only for a 3-part mix.")
d.img(os.path.join(ROOT, "06_Dashboards", "executive_dashboard.jpg"), max_h=8.2*cm)
# 9
d.h1("9. Security and privacy")
d.table([["Control", "Implementation"],
 ["RBAC", "Roles lib_admin (all), lib_etl (load), lib_analyst (read-only, no staging/vault/logs), lib_dept_head (own department only)"],
 ["Row-level access", "Department-head views filter on sec_user_department using the connecting user - no copy of the data"],
 ["Masking / pseudonymisation", "dim_student keeps only salted SHA-256 + masked label (STU-****-017); real IDs live in an admin-only vault table"],
 ["Encryption", "TLS enforced (REQUIRE SSL, require_secure_transport); InnoDB tablespace encryption for dim_student, vault, audit_log"],
 ["Audit", "audit_log fed by triggers (update/delete on sensitive tables) and an audited report procedure; server audit plugin for logins"],
 ["Data minimisation", "no names, contacts, grades or salaries are ever loaded"]], [0.25, 0.75])
# 10
d.h1("10. Backup, recovery and scalability")
d.p(f"<b>Strategy:</b> weekly full logical dump (mysqldump --single-transaction), daily differential (binary logs since last full), 30-minute incremental (binary-log rotation), 35-day retention, checksums verified on restore, one copy off-site. "
    f"<b>Targets:</b> RPO 30 minutes, RTO under 1 hour. <b>Measured drill</b> (reference database, ~2 MB): backup {BK['backup_seconds']} s, restore {BK['restore_seconds']} s, {BK['tables_checked']} tables compared by row count and checksum - identical = {BK['identical']}. These timings only prove the procedure; production RTO must be re-measured on MySQL with real volume.")
d.p("<b>Scalability:</b> surrogate keys and natural-key UNIQUE constraints let new data arrive in any order. At 100x volume the same design holds: partition facts by year on date_key, keep the cube as the dashboard source, move the ETL to scheduled batches. "
    "<b>New library branch:</b> add a conformed dim_branch and a branch_key on each fact (default 0 = Main); no existing table is redesigned.")
# 11
d.h1("11. Stakeholder question preparation")
qa = [("Walk us through your ETL pipeline. How do you handle failures?", "Extract to raw staging, profile, cleanse, validate, deduplicate, enrich, load, rebuild the cube. Bad rows are quarantined with a reason code and the batch continues; a fatal error rolls back, marks the batch FAILED and the idempotent load can simply be re-run. The watermark only advances on success."),
 ("Why Star over Snowflake?", "Dimensions are small, queries are simpler and faster with one-hop joins, and BI tools prefer stars. Snowflaking would save kilobytes. We use a galaxy of stars because the three processes have different grains."),
 ("How are incremental loads handled?", f"Natural-key UNIQUE constraints plus INSERT-IGNORE, and UPDATE for late returns. Tested with a delta: {INC['expected']['new_loans']} new loans, {INC['expected']['new_bookings']} bookings, {INC['expected']['new_downloads']} downloads and {INC['expected']['late_returns_applied']} late returns applied; the repeat run added nothing."),
 ("What indexes and why?", "Composite indexes on the access paths in section 5 (department+date, book, resource, date+slot, room+date, cube department+date) plus automatic FK indexes."),
 ("Can it handle a new library branch?", "Yes: add dim_branch and branch_key (default Main) to the facts; map the new source in the ETL. Existing reports are unchanged."),
 ("How would you add e-book reading-time tracking?", "duration_minutes already exists (nullable). For session-level tracking add fact_reading_session at finer grain reusing the conformed dimensions."),
 ("Most surprising insight?", "Most unreturned loans are older than 90 days (likely lost), a handful of single records report 1,000+ downloads, and digital share climbed from 77% to 94% - all subject to the synthetic-data caveat."),
 ("How long do monthly reports take now vs before?", f"Before: 15+ hours manual work and 3+ weeks elapsed. Now: the load takes seconds and the {SUITE.lower()} on the reference data; with real volumes it remains minutes, and dashboards refresh on schedule."),
 ("How do you protect student privacy?", "Pseudonymised IDs, masking views, vault table, RBAC with department row filters, TLS and at-rest encryption, audit trail, and no names or contacts stored."),
 ("What if the room booking system changes its format?", "The extractor validates the column list and fails fast with a SCHEMA DRIFT error; unknown values are quarantined, not guessed; mapping rules sit in one place, so supporting the new format means adding a rule and re-running from staging."),
 ("Who can access salary information?", "Nobody - salary data is not collected or stored. If HR data were added it would go in a separate restricted schema with its own role."),
 ("How quickly can you recover after a failure?", f"Target RPO 30 min, RTO under 1 hour. The restore drill on the reference database took {BK['restore_seconds']} s with identical checksums; full dump + binary-log replay provides point-in-time recovery on MySQL.")]
for i, (qq, aa) in enumerate(qa, 1): d.p(f"<b>Q{i}. {qq}</b><br/>{aa}")
d.h1("12. Risks, limitations and next steps")
d.bullets(["Synthetic data: validate row counts and findings again on the real exports.", "Time-of-day is only available as three blocks; true hourly peaks need a finer source field.",
           "Student level is inferred from the ID prefix; replace with the registrar's field if available.", "Digital downloads cannot be tied to individual students; correlation is at department-month grain.",
           "06_security_rbac.sql and backup_recovery.sh need a MySQL 8 test run.", "Forecast is a linear baseline without seasonality; extend with seasonal indices once more history exists."])

d.pb(); d.h1("Appendix A - Business question to query map")
qmap = [["#", "Business question", "Level", "Query"], ["1", "Monthly usage trends: books vs digital vs rooms (MoM)", "1", "Q01"], ["2", "Rank departments by total usage", "1", "Q02"], ["3", "Busiest hours/days for study rooms", "1", "Q03a-c"],
 ["4", "Top 10 borrowed books and downloaded journals", "1", "Q04a, Q04b"], ["5", "Average loan duration by department and category", "1", "Q05a, Q05b"], ["6", "Drill-down year > quarter > month > day", "2", "Q06a-d"],
 ["7", "Roll-up daily room bookings to weekly and monthly", "2", "Q07a-c"], ["8", "Slice: Q1 2024 only", "2", "Q08"], ["9", "Dice: Engineering digital downloads in March", "2", "Q09"], ["10", "Pivot: resource types across departments", "2", "Q10"],
 ["11", "Correlation: borrowing vs journal downloads", "3 bonus", "Q11"], ["12", "Forecast future resource needs", "3 bonus", "Q12"], ["13", "Anomaly detection", "3 bonus", "Q13a, Q13b"],
 ["extra", "Which study rooms are most popular and why?", "brief s.2", "Q14"], ["extra", "Undergraduate vs graduate patterns", "brief s.2", "Q15"], ["extra", "Are digital resources replacing physical books?", "brief s.2", "Q16"]]
d.table(qmap, [0.08, 0.6, 0.16, 0.16])
d.h1("Appendix B - Cleansing before and after")
d.table([["Source field", "Before (raw values seen)", "After"],
 ["Department (books)", "CS, Computer Science, CompSci, Comp. Sci, ENG, Engineering, Engr, BUS, Business, Business Admin ... (19 spellings)", "6 canonical names"],
 ["Date (books)", "2024-01-15, 01/15/2024, 15-Jan-2024", "2024-01-15"],
 ["Date (digital)", "01/15/2024 | 2024-15-01 | Jan 15, 2024 (one format per sheet)", "2024-01-15"],
 ["UserType / ResourceType", "Student, student, Grad Student; E-book, e-Book, ebook, JOURNAL", "Undergraduate, Graduate; E-book, Journal"],
 ["RoomNumber", "R101, R-101, Room101, room 101 (36 spellings incl. all rooms)", "R101 ... R204 (9 rooms)"],
 ["TimeSlot", "Morning, AM, 8AM-10AM, 10AM-12PM, 2PM-4PM, Evening ... (11 spellings)", "Morning / Afternoon / Evening"],
 ["DownloadCount", "text such as 1,204", "integer 1204 (flagged outlier)"], ["StudentID (rooms)", "NULL for walk-ins; lowercase / padded IDs", "student_key 0; upper-cased, trimmed"]], [0.2, 0.55, 0.25])
d.h1("Appendix C - Team plan")
d.table([["Phase", "Owner", "Deliverable"], ["1 Design", "All; Architect leads", "this document, ERD, schema justification"], ["2 Database", "Data Architect", "01-05 SQL scripts, README, data dictionary"],
 ["3 ETL", "ETL Specialist", "etl_script.py, DQ report, error log, transformation rules"], ["4 Analytics and security", "Analytics Lead", "queries, OLAP demo, dashboards, RBAC, backup plan"], ["5 Documentation", "All", "user guide, presentation, contribution report"]], [0.22, 0.28, 0.5])
d.h1("Appendix D - Glossary")
d.table([["Term", "Meaning in this project"], ["Conformed dimension", "a dimension (date, department, student) shared by several facts so their results can be combined"],
 ["Galaxy / fact constellation", "several fact tables with different grains that share dimensions"], ["Grain", "what one row of a fact table represents (one checkout, one booking, ...)"],
 ["Surrogate key", "meaningless integer key owned by the warehouse; key 0 is the Unknown member"], ["Staging", "raw landing tables where source data is copied unchanged before cleansing"],
 ["Idempotent load", "running the same load twice leaves the warehouse in the same state"], ["Watermark", "record of how far a source has been loaded (advances only on success)"],
 ["Pseudonymisation", "replacing StudentID with a salted one-way hash so analysts cannot read real IDs"], ["OLAP cube", "pre-aggregated table enabling fast drill-down, roll-up, slice and dice"], ["Outlier flag", "is_outlier = 1: row kept for audit but excluded from analytics"]], [0.28, 0.72])
n = d.build()

