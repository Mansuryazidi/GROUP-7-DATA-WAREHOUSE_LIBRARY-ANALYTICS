-- 03_create_dimension_tables.sql : conformed dimensions shared by all three fact tables.
-- Key 0 is reserved in every dimension for the "Unknown" member.
USE library_dw;

CREATE TABLE IF NOT EXISTS dim_date (
  date_key       INT PRIMARY KEY,                -- yyyymmdd
  full_date      DATE NOT NULL UNIQUE,
  day_of_month   TINYINT NOT NULL, day_of_week TINYINT NOT NULL,  -- 1=Mon..7=Sun
  day_name       VARCHAR(10) NOT NULL, is_weekend TINYINT(1) NOT NULL,
  iso_year       SMALLINT NOT NULL, iso_week TINYINT NOT NULL, week_start_date DATE NOT NULL,
  month_num      TINYINT NOT NULL, month_name VARCHAR(10) NOT NULL, yearmonth CHAR(7) NOT NULL,
  quarter_num    TINYINT NOT NULL, quarter_label CHAR(2) NOT NULL, calendar_year SMALLINT NOT NULL,
  INDEX ix_date_ym (yearmonth), INDEX ix_date_yq (calendar_year, quarter_num)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS dim_department (
  department_key  SMALLINT AUTO_INCREMENT PRIMARY KEY,
  department_name VARCHAR(60) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS dim_user_type (
  user_type_key   SMALLINT AUTO_INCREMENT PRIMARY KEY,
  user_type       VARCHAR(20) NOT NULL UNIQUE,   -- Undergraduate, Graduate, Staff, Faculty, Unknown
  level_group     VARCHAR(20) NOT NULL           -- Student / Employee / Unknown
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS dim_student (
  student_key        INT AUTO_INCREMENT PRIMARY KEY,
  student_id_hash    CHAR(64) NOT NULL UNIQUE,   -- SHA-256(salt + StudentID): pseudonymised
  student_id_masked  VARCHAR(20) NOT NULL,       -- e.g. STU-****-017
  student_level      VARCHAR(20) NOT NULL,       -- Undergraduate / Graduate / Unknown
  department_key     SMALLINT NOT NULL,
  is_unknown         TINYINT(1) NOT NULL DEFAULT 0,
  CONSTRAINT fk_student_dept FOREIGN KEY (department_key) REFERENCES dim_department(department_key),
  INDEX ix_student_dept (department_key)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS dim_book (
  book_key  INT AUTO_INCREMENT PRIMARY KEY,
  isbn      VARCHAR(20) NOT NULL UNIQUE,
  category  VARCHAR(30) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS dim_resource (        -- digital resources (title level)
  resource_key   INT AUTO_INCREMENT PRIMARY KEY,
  resource_title VARCHAR(120) NOT NULL,
  resource_type  VARCHAR(20) NOT NULL,           -- E-book / Journal / Article
  UNIQUE KEY uq_resource (resource_title, resource_type)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS dim_room (
  room_key    SMALLINT AUTO_INCREMENT PRIMARY KEY,
  room_number VARCHAR(10) NOT NULL UNIQUE,       -- standard form R101
  floor_no    TINYINT, capacity SMALLINT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS dim_time_slot (
  time_slot_key SMALLINT AUTO_INCREMENT PRIMARY KEY,
  slot_name     VARCHAR(10) NOT NULL UNIQUE,     -- Morning / Afternoon / Evening
  start_hour    TINYINT, end_hour TINYINT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS dim_purpose (
  purpose_key  SMALLINT AUTO_INCREMENT PRIMARY KEY,
  purpose_name VARCHAR(30) NOT NULL UNIQUE
) ENGINE=InnoDB;
