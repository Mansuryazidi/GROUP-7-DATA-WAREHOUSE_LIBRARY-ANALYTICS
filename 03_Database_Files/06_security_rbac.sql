-- 06_security_rbac.sql : roles, row-level department access, masking, audit logging, encryption (MySQL 8.0+)
-- NOTE: written for MySQL 8; it could not be executed on a live MySQL server in the authoring environment - run on a test instance first.
USE library_dw;

-- ---------------------------------------------------------------- 1. ROLES
CREATE ROLE IF NOT EXISTS 'lib_admin', 'lib_analyst', 'lib_dept_head', 'lib_etl';

-- ---------------------------------------------------------------- 2. DEPARTMENT ACCESS MAP (row-level security)
CREATE TABLE IF NOT EXISTS sec_user_department (
  db_user        VARCHAR(80) PRIMARY KEY,           -- MySQL account name, without @host
  department_key SMALLINT NOT NULL,
  CONSTRAINT fk_sud_dep FOREIGN KEY (department_key) REFERENCES dim_department(department_key)
) ENGINE=InnoDB;

-- Department-scoped views: USER() is the connecting client account even inside DEFINER views.
CREATE OR REPLACE SQL SECURITY DEFINER VIEW vw_dept_book_loans AS
  SELECT f.* FROM fact_book_loan f
  WHERE f.department_key IN (SELECT department_key FROM sec_user_department WHERE db_user = SUBSTRING_INDEX(USER(), '@', 1));
CREATE OR REPLACE SQL SECURITY DEFINER VIEW vw_dept_digital AS
  SELECT f.* FROM fact_digital_download f
  WHERE f.department_key IN (SELECT department_key FROM sec_user_department WHERE db_user = SUBSTRING_INDEX(USER(), '@', 1));
CREATE OR REPLACE SQL SECURITY DEFINER VIEW vw_dept_rooms AS
  SELECT f.* FROM fact_room_booking f
  WHERE f.department_key IN (SELECT department_key FROM sec_user_department WHERE db_user = SUBSTRING_INDEX(USER(), '@', 1));
CREATE OR REPLACE SQL SECURITY DEFINER VIEW vw_dept_usage AS
  SELECT u.* FROM v_library_usage u
  WHERE u.department_key IN (SELECT department_key FROM sec_user_department WHERE db_user = SUBSTRING_INDEX(USER(), '@', 1));
CREATE OR REPLACE SQL SECURITY DEFINER VIEW vw_dept_cube AS
  SELECT c.* FROM olap_cube_usage c
  WHERE c.department_key IN (SELECT department_key FROM sec_user_department WHERE db_user = SUBSTRING_INDEX(USER(), '@', 1));

-- ---------------------------------------------------------------- 3. DATA MASKING (StudentID never exposed)
-- dim_student stores only a salted SHA-256 pseudonym + masked label (STU-****-017). The real ID lives in stg_student_vault (admin/ETL only).
CREATE OR REPLACE SQL SECURITY DEFINER VIEW vw_student_masked AS
  SELECT student_key, student_id_masked, student_level, department_key FROM dim_student;

-- ---------------------------------------------------------------- 4. GRANTS
-- Admin: everything, including the vault and security tables.
GRANT ALL PRIVILEGES ON library_dw.* TO 'lib_admin' WITH GRANT OPTION;
-- ETL service: staging, dims, facts, cube, logs (no security tables).
GRANT SELECT, INSERT, UPDATE, DELETE ON library_dw.* TO 'lib_etl';
REVOKE ALL PRIVILEGES ON library_dw.sec_user_department FROM 'lib_etl';
-- Analyst: read-only on the model; NO staging, vault or logs; student identity only via masked view.
GRANT SELECT ON library_dw.dim_date, library_dw.dim_department, library_dw.dim_user_type, library_dw.dim_book, library_dw.dim_resource,
                library_dw.dim_room, library_dw.dim_time_slot, library_dw.dim_purpose, library_dw.fact_book_loan,
                library_dw.fact_digital_download, library_dw.fact_room_booking, library_dw.olap_cube_usage,
                library_dw.v_library_usage, library_dw.vw_student_masked TO 'lib_analyst';
-- Department head: shared dimensions + own-department views only.
GRANT SELECT ON library_dw.dim_date, library_dw.dim_department, library_dw.dim_user_type, library_dw.dim_book, library_dw.dim_resource,
                library_dw.dim_room, library_dw.dim_time_slot, library_dw.dim_purpose,
                library_dw.vw_dept_book_loans, library_dw.vw_dept_digital, library_dw.vw_dept_rooms,
                library_dw.vw_dept_usage, library_dw.vw_dept_cube TO 'lib_dept_head';

-- ---------------------------------------------------------------- 5. EXAMPLE ACCOUNTS (replace passwords; TLS mandatory)
CREATE USER IF NOT EXISTS 'dw_admin'@'localhost'   IDENTIFIED BY 'ChangeMe#Admin1'   REQUIRE SSL PASSWORD EXPIRE INTERVAL 90 DAY FAILED_LOGIN_ATTEMPTS 5 PASSWORD_LOCK_TIME 1;
CREATE USER IF NOT EXISTS 'dw_etl'@'localhost'     IDENTIFIED BY 'ChangeMe#Etl1'     REQUIRE SSL FAILED_LOGIN_ATTEMPTS 5 PASSWORD_LOCK_TIME 1;
CREATE USER IF NOT EXISTS 'dw_analyst'@'%'         IDENTIFIED BY 'ChangeMe#Analyst1' REQUIRE SSL PASSWORD EXPIRE INTERVAL 90 DAY FAILED_LOGIN_ATTEMPTS 5 PASSWORD_LOCK_TIME 1;
CREATE USER IF NOT EXISTS 'head_engineering'@'%'   IDENTIFIED BY 'ChangeMe#Head1'    REQUIRE SSL PASSWORD EXPIRE INTERVAL 90 DAY FAILED_LOGIN_ATTEMPTS 5 PASSWORD_LOCK_TIME 1;
CREATE USER IF NOT EXISTS 'head_cs'@'%'            IDENTIFIED BY 'ChangeMe#Head2'    REQUIRE SSL PASSWORD EXPIRE INTERVAL 90 DAY FAILED_LOGIN_ATTEMPTS 5 PASSWORD_LOCK_TIME 1;
GRANT 'lib_admin'     TO 'dw_admin'@'localhost';
GRANT 'lib_etl'       TO 'dw_etl'@'localhost';
GRANT 'lib_analyst'   TO 'dw_analyst'@'%';
GRANT 'lib_dept_head' TO 'head_engineering'@'%', 'head_cs'@'%';
SET DEFAULT ROLE ALL TO 'dw_admin'@'localhost', 'dw_etl'@'localhost', 'dw_analyst'@'%', 'head_engineering'@'%', 'head_cs'@'%';
INSERT INTO sec_user_department (db_user, department_key)
  SELECT 'head_engineering', department_key FROM dim_department WHERE department_name = 'Engineering'
  ON DUPLICATE KEY UPDATE department_key = VALUES(department_key);
INSERT INTO sec_user_department (db_user, department_key)
  SELECT 'head_cs', department_key FROM dim_department WHERE department_name = 'Computer Science'
  ON DUPLICATE KEY UPDATE department_key = VALUES(department_key);

-- ---------------------------------------------------------------- 6. AUDIT LOGGING
CREATE TABLE IF NOT EXISTS audit_log (
  audit_id BIGINT AUTO_INCREMENT PRIMARY KEY, event_time TIMESTAMP(3) DEFAULT CURRENT_TIMESTAMP(3),
  db_user VARCHAR(100), action VARCHAR(20), object_name VARCHAR(64), detail VARCHAR(255),
  INDEX ix_audit_time (event_time), INDEX ix_audit_user (db_user)
) ENGINE=InnoDB;

-- (a) change auditing on sensitive tables
DELIMITER //
CREATE TRIGGER trg_audit_dim_student_upd AFTER UPDATE ON dim_student FOR EACH ROW
  INSERT INTO audit_log(db_user, action, object_name, detail) VALUES (USER(), 'UPDATE', 'dim_student', CONCAT('student_key=', OLD.student_key));
//
CREATE TRIGGER trg_audit_dim_student_del AFTER DELETE ON dim_student FOR EACH ROW
  INSERT INTO audit_log(db_user, action, object_name, detail) VALUES (USER(), 'DELETE', 'dim_student', CONCAT('student_key=', OLD.student_key));
//
CREATE TRIGGER trg_audit_fbl_del AFTER DELETE ON fact_book_loan FOR EACH ROW
  INSERT INTO audit_log(db_user, action, object_name, detail) VALUES (USER(), 'DELETE', 'fact_book_loan', CONCAT('loan_key=', OLD.loan_key));
//
CREATE TRIGGER trg_audit_frb_del AFTER DELETE ON fact_room_booking FOR EACH ROW
  INSERT INTO audit_log(db_user, action, object_name, detail) VALUES (USER(), 'DELETE', 'fact_room_booking', CONCAT('booking_key=', OLD.booking_key));
//
-- (b) read auditing: dashboards call this procedure so every report run is recorded
CREATE PROCEDURE sp_audited_usage_report(IN p_year SMALLINT)
BEGIN
  INSERT INTO audit_log(db_user, action, object_name, detail) VALUES (USER(), 'SELECT', 'v_library_usage', CONCAT('usage report year=', p_year));
  SELECT d.yearmonth AS ym, u.usage_type, SUM(u.usage_units) AS usage_units
  FROM v_library_usage u JOIN dim_date d ON d.date_key = u.date_key
  WHERE d.calendar_year = p_year GROUP BY d.yearmonth, u.usage_type ORDER BY d.yearmonth, u.usage_type;
END //
DELIMITER ;
GRANT EXECUTE ON PROCEDURE library_dw.sp_audited_usage_report TO 'lib_analyst', 'lib_admin';
-- (c) server-level: enable the audit_log plugin (Enterprise Audit / Percona Audit Log) for connection + query auditing - see security_implementation.pdf.

-- ---------------------------------------------------------------- 7. ENCRYPTION AT REST (needs keyring component configured)
-- ALTER TABLE dim_student ENCRYPTION = 'Y';
-- ALTER TABLE stg_student_vault ENCRYPTION = 'Y';
-- ALTER TABLE audit_log ENCRYPTION = 'Y';
-- Encryption in transit: set require_secure_transport = ON and ssl_ca/ssl_cert/ssl_key in my.cnf (users above are REQUIRE SSL).
