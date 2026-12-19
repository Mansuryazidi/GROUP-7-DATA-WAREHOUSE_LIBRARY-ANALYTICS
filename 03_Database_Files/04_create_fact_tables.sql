-- 04_create_fact_tables.sql : fact constellation (galaxy): 3 facts sharing conformed dimensions.
USE library_dw;

CREATE TABLE IF NOT EXISTS fact_book_loan (
  loan_key             BIGINT AUTO_INCREMENT PRIMARY KEY,
  source_transaction_id INT NOT NULL UNIQUE,     -- natural key => idempotent / incremental loads
  checkout_date_key    INT NOT NULL,
  return_date_key      INT NULL,                 -- NULL = not yet returned
  student_key          INT NOT NULL,
  book_key             INT NOT NULL,
  department_key       SMALLINT NOT NULL,
  loan_count           TINYINT NOT NULL DEFAULT 1,
  loan_duration_days   SMALLINT NULL,            -- NULL while open
  is_returned          TINYINT(1) NOT NULL,
  dept_imputed         TINYINT(1) NOT NULL DEFAULT 0,
  etl_batch_id         INT NOT NULL,
  CONSTRAINT fk_fbl_cd  FOREIGN KEY (checkout_date_key) REFERENCES dim_date(date_key),
  CONSTRAINT fk_fbl_rd  FOREIGN KEY (return_date_key)   REFERENCES dim_date(date_key),
  CONSTRAINT fk_fbl_stu FOREIGN KEY (student_key)       REFERENCES dim_student(student_key),
  CONSTRAINT fk_fbl_bk  FOREIGN KEY (book_key)          REFERENCES dim_book(book_key),
  CONSTRAINT fk_fbl_dep FOREIGN KEY (department_key)    REFERENCES dim_department(department_key),
  CONSTRAINT ck_fbl_dur CHECK (loan_duration_days IS NULL OR loan_duration_days >= 0)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS fact_digital_download (
  download_key     BIGINT AUTO_INCREMENT PRIMARY KEY,
  source_key       VARCHAR(40) NOT NULL UNIQUE,  -- sheet:row
  date_key         INT NOT NULL,
  user_type_key    SMALLINT NOT NULL,
  resource_key     INT NOT NULL,
  department_key   SMALLINT NOT NULL,
  download_count   INT NOT NULL,
  duration_minutes INT NULL,                     -- NULL = missing (legacy); flagged, not imputed
  duration_missing TINYINT(1) NOT NULL,
  is_outlier       TINYINT(1) NOT NULL DEFAULT 0,   -- DownloadCount > 500: kept for audit, excluded from analytics view/cube
  etl_batch_id     INT NOT NULL,
  CONSTRAINT fk_fdd_dt  FOREIGN KEY (date_key)       REFERENCES dim_date(date_key),
  CONSTRAINT fk_fdd_ut  FOREIGN KEY (user_type_key)  REFERENCES dim_user_type(user_type_key),
  CONSTRAINT fk_fdd_res FOREIGN KEY (resource_key)   REFERENCES dim_resource(resource_key),
  CONSTRAINT fk_fdd_dep FOREIGN KEY (department_key) REFERENCES dim_department(department_key),
  CONSTRAINT ck_fdd_cnt CHECK (download_count >= 0)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS fact_room_booking (
  booking_key        BIGINT AUTO_INCREMENT PRIMARY KEY,
  source_booking_id  INT NOT NULL UNIQUE,
  date_key           INT NOT NULL,
  time_slot_key      SMALLINT NOT NULL,
  room_key           SMALLINT NOT NULL,
  student_key        INT NOT NULL,               -- 0 = Unknown (walk-in)
  department_key     SMALLINT NOT NULL,
  purpose_key        SMALLINT NOT NULL,
  booking_count      TINYINT NOT NULL DEFAULT 1,
  duration_hours     DECIMAL(4,1) NOT NULL,
  is_walk_in         TINYINT(1) NOT NULL,
  etl_batch_id       INT NOT NULL,
  CONSTRAINT fk_frb_dt  FOREIGN KEY (date_key)       REFERENCES dim_date(date_key),
  CONSTRAINT fk_frb_ts  FOREIGN KEY (time_slot_key)  REFERENCES dim_time_slot(time_slot_key),
  CONSTRAINT fk_frb_rm  FOREIGN KEY (room_key)       REFERENCES dim_room(room_key),
  CONSTRAINT fk_frb_stu FOREIGN KEY (student_key)    REFERENCES dim_student(student_key),
  CONSTRAINT fk_frb_dep FOREIGN KEY (department_key) REFERENCES dim_department(department_key),
  CONSTRAINT fk_frb_pur FOREIGN KEY (purpose_key)    REFERENCES dim_purpose(purpose_key),
  CONSTRAINT ck_frb_hrs CHECK (duration_hours > 0 AND duration_hours <= 8)
) ENGINE=InnoDB;

-- OLAP cube (pre-aggregated, rebuilt at the end of every ETL batch).
-- Grain: day x department x user level (Undergraduate/Graduate/Staff/Faculty/Unknown) x usage type.
CREATE TABLE IF NOT EXISTS olap_cube_usage (
  date_key INT NOT NULL, department_key SMALLINT NOT NULL, user_level VARCHAR(20) NOT NULL,
  usage_type VARCHAR(20) NOT NULL,               -- Book Loan / Digital Download / Room Booking
  events INT NOT NULL, usage_units INT NOT NULL, hours DECIMAL(10,1) NOT NULL DEFAULT 0,
  PRIMARY KEY (date_key, department_key, user_level, usage_type),
  CONSTRAINT fk_cube_dt  FOREIGN KEY (date_key) REFERENCES dim_date(date_key),
  CONSTRAINT fk_cube_dep FOREIGN KEY (department_key) REFERENCES dim_department(department_key)
) ENGINE=InnoDB;

-- Unified, conformed view used by cross-process reports
CREATE OR REPLACE VIEW v_library_usage AS
  SELECT 'Book Loan' AS usage_type, checkout_date_key AS date_key, department_key, student_key,
         loan_count AS usage_units FROM fact_book_loan
  UNION ALL
  SELECT 'Digital Download', date_key, department_key, 0, download_count FROM fact_digital_download WHERE is_outlier = 0
  UNION ALL
  SELECT 'Room Booking', date_key, department_key, student_key, booking_count FROM fact_room_booking;
