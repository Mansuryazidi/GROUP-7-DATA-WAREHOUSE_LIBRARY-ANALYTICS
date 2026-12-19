-- 05_create_indexes.sql : secondary indexes chosen for the query patterns in business_queries.sql
USE library_dw;
-- Foreign keys already create single-column indexes on the MySQL InnoDB engine; these add composites.
CREATE INDEX ix_fbl_dept_date   ON fact_book_loan (department_key, checkout_date_key);     -- dept rankings, loan duration by dept
CREATE INDEX ix_fbl_book        ON fact_book_loan (book_key, loan_count);                  -- top-10 books
CREATE INDEX ix_fdd_date_dept   ON fact_digital_download (date_key, department_key);       -- dice: dept x month
CREATE INDEX ix_fdd_resource    ON fact_digital_download (resource_key, download_count);   -- top journals
CREATE INDEX ix_frb_date_slot   ON fact_room_booking (date_key, time_slot_key);            -- peak times
CREATE INDEX ix_frb_room        ON fact_room_booking (room_key, date_key);                 -- room popularity
CREATE INDEX ix_cube_dept       ON olap_cube_usage (department_key, date_key);
