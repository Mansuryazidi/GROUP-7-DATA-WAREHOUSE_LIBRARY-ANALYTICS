# Group04_LibraryDW - University Library Analytics data warehouse

FA1 Data Mining and Data Warehousing, Rwanda Polytechnic Huye College. (Rename folder/zip/repo to your real group number.)

**Data note:** the real legacy exports were not provided, so `09_Source_Data` is a *synthetic* data set (seeded generator in `04_ETL_Files/generate_source_data.py`) reproducing every data-quality issue in the brief. Replace those three files with the real exports and re-run the ETL.

## Run it (no database server needed)
```
cd 04_ETL_Files
python etl_script.py --mode full            # builds library_dw.sqlite from 09_Source_Data
python etl_script.py --mode incremental     # idempotent delta load
python ../05_Analytics_Package/run_queries.py   # runs business_queries.sql -> query_results.xlsx
python test_incremental.py && python test_backup_restore.py
```
Requires Python 3.10+, pandas, openpyxl, xlsxwriter. For MySQL use `03_Database_Files/README.md`.

## Contents
| Folder / file | What |
|---|---|
| 01_Design_Document.pdf | architecture, ERD, ETL flow, justifications, stakeholder Q&A (15 pages) |
| 02_Final_Presentation.pptx | 15 slides with speaker notes |
| 03_Database_Files | MySQL DDL, indexes, security, sample data, backup script |
| 04_ETL_Files | ETL, data quality report, rules workbook, error log, tests, data generator |
| 05_Analytics_Package | 26 SQL statements, results workbook, OLAP demo |
| 06_Dashboards | 3 dashboards (.jpg + .xlsx) and guide |
| 07_Security_Documentation | RBAC policy, security implementation, backup/recovery plan |
| 08_User_Guide.pdf | non-technical guide (10 pages) |
| 09_Source_Data | book_transactions.csv, digital_usage.xlsx, room_bookings.csv |
| 10_Team_Contribution_Report.pdf | **fill in names, hours and reflections** |
| tools/ | scripts that regenerate diagrams, dashboards and documents |
