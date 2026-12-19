-- =====================================================================================
-- University Library Analytics - business_queries.sql
-- Portable SQL: runs unchanged on MySQL 8.0+ and SQLite 3.25+ (window functions + CTEs).
-- "Usage units" = loans + digital downloads + room bookings (one unit per event / download).
-- Digital rows flagged is_outlier=1 (single record > 500 downloads) are excluded from v_library_usage and the cube.
-- Department rankings exclude the reserved 'Unknown' member (department_key = 0).
-- Each block starts with a marker "-- [Qnn]" used by run_queries.py to build query_results.xlsx.
-- =====================================================================================

-- [Q01] LEVEL 1 | Monthly usage trends: books vs digital vs rooms, with month-over-month % change
-- Business question 1. Uses the conformed view v_library_usage so all 3 processes share one time axis.
WITH m AS (
  SELECT d.yearmonth AS ym,
         SUM(CASE WHEN u.usage_type = 'Book Loan'        THEN u.usage_units ELSE 0 END) AS book_loans,
         SUM(CASE WHEN u.usage_type = 'Digital Download' THEN u.usage_units ELSE 0 END) AS digital_downloads,
         SUM(CASE WHEN u.usage_type = 'Room Booking'     THEN u.usage_units ELSE 0 END) AS room_bookings
  FROM v_library_usage u JOIN dim_date d ON d.date_key = u.date_key
  GROUP BY d.yearmonth)
SELECT ym, book_loans, digital_downloads, room_bookings,
       ROUND(100.0 * (book_loans - LAG(book_loans) OVER (ORDER BY ym)) / NULLIF(LAG(book_loans) OVER (ORDER BY ym), 0), 1) AS book_mom_pct,
       ROUND(100.0 * (digital_downloads - LAG(digital_downloads) OVER (ORDER BY ym)) / NULLIF(LAG(digital_downloads) OVER (ORDER BY ym), 0), 1) AS digital_mom_pct,
       ROUND(100.0 * (room_bookings - LAG(room_bookings) OVER (ORDER BY ym)) / NULLIF(LAG(room_bookings) OVER (ORDER BY ym), 0), 1) AS room_mom_pct
FROM m ORDER BY ym;

-- [Q02] LEVEL 1 | Department ranking by total library resource usage
-- Business question 2. RANK() + share of total.
WITH t AS (
  SELECT dep.department_name,
         SUM(CASE WHEN u.usage_type = 'Book Loan'        THEN u.usage_units ELSE 0 END) AS book_loans,
         SUM(CASE WHEN u.usage_type = 'Digital Download' THEN u.usage_units ELSE 0 END) AS digital_downloads,
         SUM(CASE WHEN u.usage_type = 'Room Booking'     THEN u.usage_units ELSE 0 END) AS room_bookings,
         SUM(u.usage_units) AS total_usage
  FROM v_library_usage u JOIN dim_department dep ON dep.department_key = u.department_key
  WHERE u.department_key <> 0
  GROUP BY dep.department_name)
SELECT RANK() OVER (ORDER BY total_usage DESC) AS usage_rank, department_name, book_loans, digital_downloads, room_bookings, total_usage,
       ROUND(100.0 * total_usage / SUM(total_usage) OVER (), 1) AS pct_of_total
FROM t ORDER BY usage_rank;

-- [Q03a] LEVEL 1 | Peak times: study-room bookings by weekday x time block (busiest first)
-- Business question 3 (time grain of the source system is a time block, not a clock hour).
SELECT d.day_name, t.slot_name, COUNT(*) AS bookings, ROUND(SUM(f.duration_hours), 1) AS booked_hours
FROM fact_room_booking f
JOIN dim_date d ON d.date_key = f.date_key
JOIN dim_time_slot t ON t.time_slot_key = f.time_slot_key
GROUP BY d.day_name, d.day_of_week, t.slot_name, t.start_hour
ORDER BY bookings DESC LIMIT 10;

-- [Q03b] LEVEL 1 | Peak days: bookings per weekday
SELECT d.day_name, COUNT(*) AS bookings, ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
FROM fact_room_booking f JOIN dim_date d ON d.date_key = f.date_key
GROUP BY d.day_name, d.day_of_week ORDER BY d.day_of_week;

-- [Q03c] LEVEL 1 | Peak time blocks across ALL services (loans have no time-of-day, so rooms only) -> per block
SELECT t.slot_name, t.start_hour, t.end_hour, COUNT(*) AS bookings, ROUND(AVG(f.duration_hours), 2) AS avg_hours
FROM fact_room_booking f JOIN dim_time_slot t ON t.time_slot_key = f.time_slot_key
GROUP BY t.slot_name, t.start_hour, t.end_hour ORDER BY bookings DESC;

-- [Q04a] LEVEL 1 | Top 10 borrowed books
SELECT b.isbn, b.category, SUM(f.loan_count) AS times_borrowed
FROM fact_book_loan f JOIN dim_book b ON b.book_key = f.book_key
GROUP BY b.isbn, b.category ORDER BY times_borrowed DESC, b.isbn LIMIT 10;

-- [Q04b] LEVEL 1 | Top 10 downloaded journals
SELECT r.resource_title, SUM(f.download_count) AS downloads
FROM fact_digital_download f JOIN dim_resource r ON r.resource_key = f.resource_key
WHERE r.resource_type = 'Journal' AND f.is_outlier = 0
GROUP BY r.resource_title ORDER BY downloads DESC, r.resource_title LIMIT 10;

-- [Q05a] LEVEL 1 | Average loan duration (days) by department and book category (returned loans only)
-- Open loans (is_returned = 0) are excluded: their duration is unknown, not zero.
SELECT dep.department_name, b.category, COUNT(*) AS returned_loans, ROUND(AVG(f.loan_duration_days), 1) AS avg_loan_days
FROM fact_book_loan f
JOIN dim_department dep ON dep.department_key = f.department_key
JOIN dim_book b ON b.book_key = f.book_key
WHERE f.is_returned = 1 AND f.department_key <> 0
GROUP BY dep.department_name, b.category ORDER BY dep.department_name, b.category;

-- [Q05b] LEVEL 1 | Average loan duration by department only (+ rank, + open-loan count)
SELECT dep.department_name, COUNT(*) AS loans, SUM(CASE WHEN f.is_returned = 0 THEN 1 ELSE 0 END) AS still_open,
       ROUND(AVG(f.loan_duration_days), 1) AS avg_loan_days,
       RANK() OVER (ORDER BY AVG(f.loan_duration_days) DESC) AS longest_rank
FROM fact_book_loan f JOIN dim_department dep ON dep.department_key = f.department_key
WHERE f.department_key <> 0
GROUP BY dep.department_name ORDER BY avg_loan_days DESC;

-- [Q06a] LEVEL 2 DRILL-DOWN step 1 | Year
-- Business question 6 ("revenue" in the brief is read as usage). Year -> Quarter -> Month -> Day.
SELECT d.calendar_year, SUM(u.usage_units) AS total_usage
FROM v_library_usage u JOIN dim_date d ON d.date_key = u.date_key
GROUP BY d.calendar_year ORDER BY d.calendar_year;

-- [Q06b] LEVEL 2 DRILL-DOWN step 2 | Quarter (within 2024)
SELECT d.calendar_year, d.quarter_label, SUM(u.usage_units) AS total_usage
FROM v_library_usage u JOIN dim_date d ON d.date_key = u.date_key
WHERE d.calendar_year = 2024
GROUP BY d.calendar_year, d.quarter_num, d.quarter_label ORDER BY d.quarter_num;

-- [Q06c] LEVEL 2 DRILL-DOWN step 3 | Month (within 2024 Q1)
SELECT d.yearmonth AS ym, d.month_name, SUM(u.usage_units) AS total_usage
FROM v_library_usage u JOIN dim_date d ON d.date_key = u.date_key
WHERE d.calendar_year = 2024 AND d.quarter_num = 1
GROUP BY d.yearmonth, d.month_num, d.month_name ORDER BY d.yearmonth;

-- [Q06d] LEVEL 2 DRILL-DOWN step 4 | Day (March 2024), by usage type
SELECT d.full_date, d.day_name,
       SUM(CASE WHEN u.usage_type = 'Book Loan'        THEN u.usage_units ELSE 0 END) AS book_loans,
       SUM(CASE WHEN u.usage_type = 'Digital Download' THEN u.usage_units ELSE 0 END) AS digital_downloads,
       SUM(CASE WHEN u.usage_type = 'Room Booking'     THEN u.usage_units ELSE 0 END) AS room_bookings
FROM v_library_usage u JOIN dim_date d ON d.date_key = u.date_key
WHERE d.yearmonth = '2024-03'
GROUP BY d.full_date, d.day_name ORDER BY d.full_date;

-- [Q07a] LEVEL 2 ROLL-UP | Daily room bookings -> WEEKLY summary (ISO weeks, 2025)
-- MySQL users: the same can be written GROUP BY ... WITH ROLLUP; UNION ALL keeps it portable.
SELECT d.iso_year, d.iso_week, d.week_start_date, COUNT(*) AS bookings, ROUND(SUM(f.duration_hours), 1) AS booked_hours,
       COUNT(DISTINCT d.full_date) AS active_days
FROM fact_room_booking f JOIN dim_date d ON d.date_key = f.date_key
WHERE d.calendar_year = 2025
GROUP BY d.iso_year, d.iso_week, d.week_start_date ORDER BY d.iso_year, d.iso_week;

-- [Q07b] LEVEL 2 ROLL-UP | Weekly -> MONTHLY summary (2025) with average per active day
SELECT d.yearmonth AS ym, COUNT(*) AS bookings, ROUND(SUM(f.duration_hours), 1) AS booked_hours,
       ROUND(1.0 * COUNT(*) / COUNT(DISTINCT d.full_date), 1) AS bookings_per_active_day
FROM fact_room_booking f JOIN dim_date d ON d.date_key = f.date_key
WHERE d.calendar_year = 2025
GROUP BY d.yearmonth ORDER BY d.yearmonth;

-- [Q07c] LEVEL 2 ROLL-UP | Month -> Year subtotal -> Grand total (ROLLUP emulated with UNION ALL)
SELECT yr, ym, bookings FROM (
  SELECT d.calendar_year AS yr, d.yearmonth AS ym, COUNT(*) AS bookings, 1 AS lvl
  FROM fact_room_booking f JOIN dim_date d ON d.date_key = f.date_key GROUP BY d.calendar_year, d.yearmonth
  UNION ALL
  SELECT d.calendar_year, 'YEAR TOTAL', COUNT(*), 2 FROM fact_room_booking f JOIN dim_date d ON d.date_key = f.date_key GROUP BY d.calendar_year
  UNION ALL
  SELECT 9999, 'GRAND TOTAL', COUNT(*), 3 FROM fact_room_booking
) x ORDER BY yr, lvl, ym;

-- [Q08] LEVEL 2 SLICE | Q1 2024 only (one value fixed on the Time dimension), by usage type and month
SELECT d.yearmonth AS ym, u.usage_type, SUM(u.usage_units) AS usage_units
FROM v_library_usage u JOIN dim_date d ON d.date_key = u.date_key
WHERE d.calendar_year = 2024 AND d.quarter_num = 1
GROUP BY d.yearmonth, u.usage_type ORDER BY d.yearmonth, u.usage_type;

-- [Q09] LEVEL 2 DICE | Engineering digital downloads in March 2025 by user type and resource type
-- Dice = restrict several dimensions at once: Department = Engineering, Month = 2025-03.
SELECT ut.user_type, r.resource_type, SUM(f.download_count) AS downloads, COUNT(*) AS download_records,
       ROUND(AVG(f.duration_minutes), 1) AS avg_minutes_where_known
FROM fact_digital_download f
JOIN dim_date d ON d.date_key = f.date_key
JOIN dim_department dep ON dep.department_key = f.department_key
JOIN dim_user_type ut ON ut.user_type_key = f.user_type_key
JOIN dim_resource r ON r.resource_key = f.resource_key
WHERE dep.department_name = 'Engineering' AND d.yearmonth = '2025-03' AND f.is_outlier = 0
GROUP BY ut.user_type, r.resource_type ORDER BY downloads DESC;

-- [Q10] LEVEL 2 PIVOT | Resource types (columns) across departments (rows), downloads
SELECT dep.department_name,
       SUM(CASE WHEN r.resource_type = 'E-book'  THEN f.download_count ELSE 0 END) AS e_books,
       SUM(CASE WHEN r.resource_type = 'Journal' THEN f.download_count ELSE 0 END) AS journals,
       SUM(CASE WHEN r.resource_type = 'Article' THEN f.download_count ELSE 0 END) AS articles,
       SUM(f.download_count) AS total_downloads
FROM fact_digital_download f
JOIN dim_department dep ON dep.department_key = f.department_key
JOIN dim_resource r ON r.resource_key = f.resource_key
WHERE f.is_outlier = 0
GROUP BY dep.department_name ORDER BY total_downloads DESC;

-- [Q11] LEVEL 3 CORRELATION | Do departments that borrow more books also download more journals? (Pearson r)
-- The digital source has no StudentID, so the test is at department x month grain (n = 6 depts x 24 months).
-- Pearson r from sums; SQRT is native in MySQL (registered by run_queries.py for SQLite).
WITH b AS (SELECT d.yearmonth AS ym, f.department_key, SUM(f.loan_count) AS x
           FROM fact_book_loan f JOIN dim_date d ON d.date_key = f.checkout_date_key
           WHERE f.department_key <> 0 GROUP BY d.yearmonth, f.department_key),
     j AS (SELECT d.yearmonth AS ym, f.department_key, SUM(f.download_count) AS y
           FROM fact_digital_download f JOIN dim_date d ON d.date_key = f.date_key
           JOIN dim_resource r ON r.resource_key = f.resource_key
           WHERE f.department_key <> 0 AND r.resource_type = 'Journal' AND f.is_outlier = 0 GROUP BY d.yearmonth, f.department_key),
     p AS (SELECT b.x * 1.0 AS x, j.y * 1.0 AS y FROM b JOIN j ON j.ym = b.ym AND j.department_key = b.department_key)
SELECT COUNT(*) AS n_dept_months,
       ROUND((COUNT(*) * SUM(x * y) - SUM(x) * SUM(y)) /
             (SQRT(COUNT(*) * SUM(x * x) - SUM(x) * SUM(x)) * SQRT(COUNT(*) * SUM(y * y) - SUM(y) * SUM(y))), 3) AS pearson_r
FROM p;

-- [Q12] LEVEL 3 PREDICTIVE | 3-month forecast per usage type: least-squares linear trend on monthly totals
-- slope = (n*Σty - Σt*Σy) / (n*Σt² - (Σt)²); intercept = (Σy - slope*Σt)/n.  (Seasonality ignored: simple baseline.)
WITH m AS (SELECT u.usage_type, d.yearmonth AS ym, SUM(u.usage_units) AS y
           FROM v_library_usage u JOIN dim_date d ON d.date_key = u.date_key GROUP BY u.usage_type, d.yearmonth),
     i AS (SELECT usage_type, ym, y * 1.0 AS y, ROW_NUMBER() OVER (PARTITION BY usage_type ORDER BY ym) * 1.0 AS t FROM m),
     s AS (SELECT usage_type, COUNT(*) AS n, SUM(t) AS st, SUM(y) AS sy, SUM(t * y) AS sty, SUM(t * t) AS stt FROM i GROUP BY usage_type),
     r AS (SELECT usage_type, n, st, sy, (n * sty - st * sy) / (n * stt - st * st) AS slope FROM s),
     c AS (SELECT usage_type, n, slope, (sy - slope * st) / n AS intercept FROM r)
SELECT usage_type, n AS months_of_history, ROUND(slope, 2) AS trend_per_month,
       ROUND(intercept + slope * (n + 1), 0) AS forecast_next_month,
       ROUND(intercept + slope * (n + 2), 0) AS forecast_month_2,
       ROUND(intercept + slope * (n + 3), 0) AS forecast_month_3
FROM c ORDER BY usage_type;

-- [Q13a] LEVEL 3 ANOMALY | Daily digital-download totals more than 3 standard deviations above the mean
-- Runs on the raw fact table INCLUDING rows flagged is_outlier=1, so it surfaces the bulk-download days the analytics view hides.
WITH dly AS (SELECT d.full_date, SUM(f.download_count) * 1.0 AS dl
             FROM fact_digital_download f JOIN dim_date d ON d.date_key = f.date_key GROUP BY d.full_date),
     st AS (SELECT AVG(dl) AS mu, SQRT(AVG(dl * dl) - AVG(dl) * AVG(dl)) AS sd FROM dly)
SELECT dly.full_date, dly.dl AS downloads, ROUND(st.mu, 1) AS mean_daily, ROUND((dly.dl - st.mu) / st.sd, 2) AS z_score
FROM dly CROSS JOIN st WHERE (dly.dl - st.mu) / st.sd > 3 ORDER BY z_score DESC;

-- [Q13b] LEVEL 3 ANOMALY | Months whose usage fell >25% versus the SAME month a year earlier (removes seasonality)
WITH m AS (SELECT u.usage_type, d.calendar_year AS yr, d.month_num AS mn, d.yearmonth AS ym, SUM(u.usage_units) AS units
           FROM v_library_usage u JOIN dim_date d ON d.date_key = u.date_key GROUP BY u.usage_type, d.calendar_year, d.month_num, d.yearmonth)
SELECT cur.usage_type, cur.ym, cur.units AS this_year, prev.units AS same_month_last_year,
       ROUND(100.0 * (cur.units - prev.units) / prev.units, 1) AS yoy_change_pct
FROM m cur JOIN m prev ON prev.usage_type = cur.usage_type AND prev.mn = cur.mn AND prev.yr = cur.yr - 1
WHERE 100.0 * (cur.units - prev.units) / prev.units < -25
ORDER BY yoy_change_pct;

-- [Q14] EXTRA | Which study rooms are most popular, and why? (capacity, session length, purpose mix)
SELECT rm.room_number, rm.capacity, COUNT(*) AS bookings, ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_bookings,
       ROUND(AVG(f.duration_hours), 2) AS avg_hours,
       ROUND(100.0 * SUM(CASE WHEN p.purpose_name = 'Group Project' THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_group_project,
       ROUND(100.0 * SUM(f.is_walk_in) / COUNT(*), 1) AS pct_walk_in
FROM fact_room_booking f
JOIN dim_room rm ON rm.room_key = f.room_key
JOIN dim_purpose p ON p.purpose_key = f.purpose_key
GROUP BY rm.room_number, rm.capacity ORDER BY bookings DESC;

-- [Q15] EXTRA | Undergraduate vs Graduate usage patterns (from the OLAP cube table)
SELECT user_level, usage_type, SUM(events) AS events, SUM(usage_units) AS usage_units,
       ROUND(100.0 * SUM(usage_units) / SUM(SUM(usage_units)) OVER (PARTITION BY user_level), 1) AS pct_of_level_usage
FROM olap_cube_usage WHERE user_level IN ('Undergraduate', 'Graduate')
GROUP BY user_level, usage_type ORDER BY user_level, usage_units DESC;

-- [Q16] EXTRA | Are digital resources replacing physical books? Quarterly digital share of (loans + downloads)
WITH q AS (SELECT d.calendar_year AS yr, d.quarter_label AS qtr, d.quarter_num AS qn,
                  SUM(CASE WHEN u.usage_type = 'Book Loan' THEN u.usage_units ELSE 0 END) AS loans,
                  SUM(CASE WHEN u.usage_type = 'Digital Download' THEN u.usage_units ELSE 0 END) AS downloads
           FROM v_library_usage u JOIN dim_date d ON d.date_key = u.date_key GROUP BY d.calendar_year, d.quarter_label, d.quarter_num)
SELECT yr, qtr, loans, downloads, ROUND(100.0 * downloads / (loans + downloads), 1) AS digital_share_pct,
       ROUND(1.0 * downloads / loans, 2) AS downloads_per_loan
FROM q ORDER BY yr, qn;
