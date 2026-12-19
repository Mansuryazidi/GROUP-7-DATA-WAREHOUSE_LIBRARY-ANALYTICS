-- 02_create_staging_tables.sql : raw landing area. All columns are text so nothing is lost on extract.
USE library_dw;

CREATE TABLE IF NOT EXISTS stg_book_transactions (
  stg_id         INT AUTO_INCREMENT PRIMARY KEY,
  batch_id       INT NOT NULL,
  loaded_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  TransactionID  VARCHAR(30), StudentID VARCHAR(40), BookISBN VARCHAR(30),
  CheckoutDate   VARCHAR(30), ReturnDate VARCHAR(30), Department VARCHAR(60), BookCategory VARCHAR(60)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS stg_digital_usage (
  stg_id          INT AUTO_INCREMENT PRIMARY KEY,
  batch_id        INT NOT NULL,
  loaded_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  source_sheet    VARCHAR(30), source_row INT,
  `Date` VARCHAR(30), UserType VARCHAR(40), ResourceType VARCHAR(40), Faculty VARCHAR(60),
  DownloadCount VARCHAR(20), Duration_Minutes VARCHAR(20), ResourceTitle VARCHAR(120)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS stg_room_bookings (
  stg_id        INT AUTO_INCREMENT PRIMARY KEY,
  batch_id      INT NOT NULL,
  loaded_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  BookingID VARCHAR(30), RoomNumber VARCHAR(30), BookingDate VARCHAR(30), TimeSlot VARCHAR(30),
  StudentID VARCHAR(40), DurationHours VARCHAR(20), Purpose VARCHAR(60)
) ENGINE=InnoDB;

-- ETL control + audit tables
CREATE TABLE IF NOT EXISTS etl_batch (
  batch_id INT AUTO_INCREMENT PRIMARY KEY, started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  finished_at TIMESTAMP NULL, mode ENUM('full','incremental') NOT NULL, status VARCHAR(20) DEFAULT 'RUNNING'
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS etl_watermark (
  source_name VARCHAR(40) PRIMARY KEY, last_loaded_date DATE NULL, last_batch_id INT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS etl_error_log (
  error_id INT AUTO_INCREMENT PRIMARY KEY, batch_id INT NOT NULL, source_name VARCHAR(40) NOT NULL,
  source_key VARCHAR(60), rule_id VARCHAR(20) NOT NULL, severity ENUM('REJECT','FIX','FLAG') NOT NULL,
  message VARCHAR(255), raw_record TEXT, logged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_err_batch (batch_id), INDEX ix_err_rule (rule_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS dq_metrics (
  metric_id INT AUTO_INCREMENT PRIMARY KEY, batch_id INT NOT NULL, source_name VARCHAR(40) NOT NULL,
  metric VARCHAR(60) NOT NULL, value_before DECIMAL(14,2), value_after DECIMAL(14,2)
) ENGINE=InnoDB;

-- Restricted raw-ID vault (admin/ETL only): maps student_key to the real StudentID.
CREATE TABLE IF NOT EXISTS stg_student_vault (
  student_key INT PRIMARY KEY, student_id VARCHAR(20) NOT NULL UNIQUE
) ENGINE=InnoDB;
