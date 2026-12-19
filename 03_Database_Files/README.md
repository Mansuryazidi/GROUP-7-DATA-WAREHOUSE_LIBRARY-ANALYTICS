# Database setup - library_dw (MySQL 8.0+)

Run in this order from the `mysql` client (`mysql -u root -p < file.sql`):

1. `01_create_database.sql` - database
2. `02_create_staging_tables.sql` - staging, ETL control, error and DQ tables
3. `03_create_dimension_tables.sql` - 9 conformed dimensions
4. `04_create_fact_tables.sql` - 3 fact tables, OLAP cube table, `v_library_usage` view
5. `05_create_indexes.sql` - composite indexes
6. `sample_data.sql` - loads the full cleaned warehouse produced by the ETL (≈600 KB) and rebuilds the cube
7. `06_security_rbac.sql` - roles, department views, audit log (change the example passwords first; needs TLS configured)

`backup_recovery.sh` - backup/restore helper (see 07_Security_Documentation/backup_recovery_plan.pdf).

Notes
* Key 0 in each dimension is the "Unknown" member; `sample_data.sql` sets `NO_AUTO_VALUE_ON_ZERO` for that.
* Scripts 01-05 were validated by translating them to SQLite and running the full ETL and all queries. `06_security_rbac.sql` and `backup_recovery.sh` were **not** executed on a live MySQL server - test on a non-production instance.
* Quick check after loading: `SELECT COUNT(*) FROM fact_book_loan;` -> 3399, `fact_digital_download` -> 3591, `fact_room_booking` -> 2902.
