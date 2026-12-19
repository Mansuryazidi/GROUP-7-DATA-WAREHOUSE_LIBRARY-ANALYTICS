#!/usr/bin/env python3
"""
University Library Analytics - ETL pipeline  (Extract -> Stage -> Transform/Validate -> Load -> Cube)

  python etl_script.py --mode full        --db library_dw.sqlite
  python etl_script.py --mode incremental --db library_dw.sqlite --src ../09_Source_Data

The reference implementation runs on SQLite (zero-install, so the marker can run it anywhere).
The warehouse schema is read from ../03_Database_Files/*.sql (the MySQL scripts) and translated on the fly,
so MySQL and SQLite always share ONE source of truth.  For MySQL, run the SQL scripts, then sample_data.sql.
"""
import argparse, csv, datetime as dt, hashlib, json, os, re, sqlite3, sys
from collections import Counter, defaultdict
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SQL_DIR = os.path.join(HERE, "..", "03_Database_Files")
SALT = os.environ.get("LIB_DW_SALT", "change-me-in-production")

# ----------------------------------------------------------------------------- reference mappings
DEPT_MAP = {}
for canon, variants in {
    "Computer Science": ["cs", "computer science", "compsci", "comp sci", "computerscience"],
    "Engineering": ["eng", "engineering", "engr"],
    "Business Administration": ["bus", "business", "business admin", "business administration", "ba"],
    "Education": ["edu", "education", "educ"],
    "Health Sciences": ["hlth", "health sciences", "healthsci", "health science", "health"],
    "Agriculture": ["agr", "agriculture", "agri"]}.items():
    for v in variants: DEPT_MAP[v] = canon
USER_TYPE_MAP = {"student": "Undergraduate", "undergraduate": "Undergraduate", "grad student": "Graduate",
                 "graduate": "Graduate", "staff": "Staff", "faculty": "Faculty"}
RES_TYPE_MAP = {"ebook": "E-book", "e-book": "E-book", "journal": "Journal", "article": "Article"}
ROOM_CAPACITY = {"R101":4,"R102":4,"R103":6,"R104":8,"R105":10,"R201":4,"R202":6,"R203":8,"R204":12}
DATE_FMT_BY_SHEET = {"2024": "us", "2025_H1": "ydm", "2025_H2": "mon_d_y"}   # documented per-sheet formats
MAX_ROOM_HOURS = 8
# ----------------------------------------------------------------------------- helpers
def norm_key(s): return re.sub(r"[^a-z ]", " ", str(s).lower()).split() and " ".join(re.sub(r"[^a-z ]", " ", str(s).lower()).split())

def parse_date(s, hint=None):
    """Return ISO date string or None. Rules documented in transformation_rules.xlsx (R-DATE-*)."""
    if s is None or (isinstance(s, float) and pd.isna(s)): return None
    s = str(s).strip()
    if not s: return None
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
            y, a, b = int(s[:4]), int(s[5:7]), int(s[8:])
            m, d = (b, a) if (hint == "ydm" or a > 12) else (a, b)       # 2024-15-01 style => Y-D-M
            return dt.date(y, m, d).isoformat()
        if re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", s):
            a, b, y = [int(x) for x in re.split("/", s)]
            m, d = (a, b) if a <= 12 else (b, a)                          # rule: MM/DD/YYYY, fall back to DD/MM
            return dt.date(y, m, d).isoformat()
        if re.fullmatch(r"\d{1,2}-[A-Za-z]{3}-\d{4}", s):
            return dt.datetime.strptime(s.title(), "%d-%b-%Y").date().isoformat()
        if re.fullmatch(r"[A-Za-z]{3} \d{1,2}, \d{4}", s):
            return dt.datetime.strptime(s.title(), "%b %d, %Y").date().isoformat()
    except ValueError:
        return None
    return None

def is_iso(s): return isinstance(s, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", s.strip() or "x") is not None
def date_key(iso): return int(iso.replace("-", ""))
def clean_sid(s):
    if s is None or (isinstance(s, float) and pd.isna(s)) or not str(s).strip(): return None
    s = str(s).strip().upper()
    return s if re.fullmatch(r"(STU|GRD)-\d{4}-\d{3}", s) else "INVALID:" + s
def level_of(sid): return "Graduate" if sid.startswith("GRD") else "Undergraduate"
def mask(sid): p, y, n = sid.split("-"); return f"{p}-****-{n}"
def sid_hash(sid): return hashlib.sha256((SALT + sid).encode()).hexdigest()
def std_room(s):
    m = re.search(r"(\d{3})", str(s)); return f"R{m.group(1)}" if m else None
def std_slot(s):
    t = str(s).strip().lower().replace(" ", "")
    if t in ("morning", "am"): return "Morning"
    if t in ("afternoon", "pm"): return "Afternoon"
    if t in ("evening", "eve"): return "Evening"
    m = re.fullmatch(r"(\d{1,2})(am|pm)-(\d{1,2})(am|pm)", t)
    if m:
        h = int(m.group(1)) % 12 + (12 if m.group(2) == "pm" else 0)
        return "Morning" if h < 12 else "Afternoon" if h < 16 else "Evening"
    return None
def to_float(s):
    try: return float(str(s).replace(",", ".").strip())
    except ValueError: return None
def to_int(s):
    try: return int(str(s).replace(",", "").strip())
    except ValueError: return None
def isnull(v): return v is None or (isinstance(v, float) and pd.isna(v)) or str(v).strip() == ""

# ----------------------------------------------------------------------------- schema
def mysql_to_sqlite(sql):
    sql = re.sub(r"--[^\n]*", "", sql)
    sql = re.sub(r"CREATE DATABASE[^;]*;|USE \w+;", "", sql)
    sql = re.sub(r"CREATE OR REPLACE VIEW (\w+)", r"DROP VIEW IF EXISTS \1;\nCREATE VIEW \1", sql)
    sql = re.sub(r"(?:BIG|SMALL|TINY)?INT AUTO_INCREMENT PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT", sql)
    sql = re.sub(r"\n\s*INDEX [^\n]*", "", sql)
    sql = re.sub(r"UNIQUE KEY \w+ \(", "UNIQUE (", sql)
    sql = re.sub(r"ENUM\([^)]*\)", "TEXT", sql)
    sql = re.sub(r"\) ENGINE=InnoDB", ")", sql)
    sql = re.sub(r",\s*\n?\s*\)", "\n)", sql)
    return sql

def init_db(con):
    for f in sorted(os.listdir(SQL_DIR)):
        if re.match(r"0[1-5]_.*\.sql$", f) and f != "05_create_indexes.sql":
            con.executescript(mysql_to_sqlite(open(os.path.join(SQL_DIR, f)).read()))
    con.executescript(mysql_to_sqlite(open(os.path.join(SQL_DIR, "05_create_indexes.sql")).read()).replace("CREATE INDEX", "CREATE INDEX IF NOT EXISTS"))

def seed_static_dims(con, end_year=2026):
    cur = con.cursor()
    cur.execute("INSERT OR IGNORE INTO dim_department(department_key, department_name) VALUES (0,'Unknown')")
    for d in sorted(set(DEPT_MAP.values())): cur.execute("INSERT OR IGNORE INTO dim_department(department_name) VALUES (?)", (d,))
    for k, (u, g) in enumerate([("Unknown","Unknown"),("Undergraduate","Student"),("Graduate","Student"),("Staff","Employee"),("Faculty","Employee")]):
        cur.execute("INSERT OR IGNORE INTO dim_user_type(user_type_key,user_type,level_group) VALUES (?,?,?)", (k, u, g))
    for k, (n, a, b) in enumerate([("Unknown",None,None),("Morning",8,12),("Afternoon",12,16),("Evening",16,20)]):
        cur.execute("INSERT OR IGNORE INTO dim_time_slot(time_slot_key,slot_name,start_hour,end_hour) VALUES (?,?,?,?)", (k, n, a, b))
    for k, p in enumerate(["Unknown", "Study", "Group Project", "Meeting"]):
        cur.execute("INSERT OR IGNORE INTO dim_purpose(purpose_key,purpose_name) VALUES (?,?)", (k, p))
    cur.execute("INSERT OR IGNORE INTO dim_room(room_key,room_number,floor_no,capacity) VALUES (0,'Unknown',NULL,NULL)")
    cur.execute("INSERT OR IGNORE INTO dim_book(book_key,isbn,category) VALUES (0,'Unknown','Unknown')")
    cur.execute("INSERT OR IGNORE INTO dim_resource(resource_key,resource_title,resource_type) VALUES (0,'Unknown','Unknown')")
    cur.execute("INSERT OR IGNORE INTO dim_student(student_key,student_id_hash,student_id_masked,student_level,department_key,is_unknown) VALUES (0,'UNKNOWN','Unknown (walk-in)','Unknown',0,1)")
    d = dt.date(2024, 1, 1)
    while d <= dt.date(end_year, 12, 31):
        iso = d.isocalendar()
        cur.execute("INSERT OR IGNORE INTO dim_date VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
            date_key(d.isoformat()), d.isoformat(), d.day, d.isoweekday(), d.strftime("%A"), int(d.isoweekday() >= 6),
            iso[0], iso[1], (d - dt.timedelta(d.weekday())).isoformat(), d.month, d.strftime("%B"), d.strftime("%Y-%m"),
            (d.month - 1) // 3 + 1, f"Q{(d.month - 1)//3 + 1}", d.year))
        d += dt.timedelta(1)
    con.commit()

# ----------------------------------------------------------------------------- main pipeline
class Etl:
    def __init__(self, con, batch_id): self.con, self.b, self.errors, self.metrics = con, batch_id, [], []
    def err(self, src, key, rule, sev, msg, raw=None):
        self.errors.append((self.b, src, str(key), rule, sev, msg, json.dumps(raw, default=str) if raw is not None else None))
    def metric(self, src, name, before, after=None): self.metrics.append((self.b, src, name, before, after))

    # ---- 1. EXTRACT + STAGE (raw, untouched, all text)
    def extract(self, src_dir):
        books = pd.read_csv(os.path.join(src_dir, "book_transactions.csv"), dtype=str, keep_default_na=False, na_values=[""])
        rooms = pd.read_csv(os.path.join(src_dir, "room_bookings.csv"), dtype=str, keep_default_na=False, na_values=[""])
        xl = pd.read_excel(os.path.join(src_dir, "digital_usage.xlsx"), sheet_name=None, dtype=str)
        # schema-drift guard: fail FAST (before touching the warehouse) if a source changes its column layout
        need = {"books": (books, ["TransactionID","StudentID","BookISBN","CheckoutDate","ReturnDate","Department","BookCategory"]),
                "rooms": (rooms, ["BookingID","RoomNumber","BookingDate","TimeSlot","StudentID","DurationHours","Purpose"])}
        for nm, (df_, cols_) in need.items():
            if list(df_.columns) != cols_: raise ValueError(f"SCHEMA DRIFT in {nm}: expected {cols_}, got {list(df_.columns)}")
        for sh, df_ in xl.items():
            miss_ = {"Date","UserType","ResourceType","Faculty","DownloadCount","Duration_Minutes","ResourceTitle"} - set(df_.columns)
            if miss_: raise ValueError(f"SCHEMA DRIFT in digital sheet {sh}: missing {sorted(miss_)}")
        dig = []
        for sh, df in xl.items():
            df = df.copy(); df.insert(0, "source_row", range(2, len(df) + 2)); df.insert(0, "source_sheet", sh); dig.append(df)
        dig = pd.concat(dig, ignore_index=True)
        cur = self.con.cursor()
        for t in ("stg_book_transactions", "stg_digital_usage", "stg_room_bookings"): cur.execute(f"DELETE FROM {t}")
        cur.executemany("INSERT INTO stg_book_transactions(batch_id,TransactionID,StudentID,BookISBN,CheckoutDate,ReturnDate,Department,BookCategory) VALUES (?,?,?,?,?,?,?,?)",
                        [(self.b, *[None if pd.isna(v) else v for v in r]) for r in books.itertuples(index=False)])
        cur.executemany("INSERT INTO stg_digital_usage(batch_id,source_sheet,source_row,Date,UserType,ResourceType,Faculty,DownloadCount,Duration_Minutes,ResourceTitle) VALUES (?,?,?,?,?,?,?,?,?,?)",
                        [(self.b, *[None if pd.isna(v) else (int(v) if i == 1 else v) for i, v in enumerate(r)]) for r in dig.itertuples(index=False)])
        cur.executemany("INSERT INTO stg_room_bookings(batch_id,BookingID,RoomNumber,BookingDate,TimeSlot,StudentID,DurationHours,Purpose) VALUES (?,?,?,?,?,?,?,?)",
                        [(self.b, *[None if pd.isna(v) else v for v in r]) for r in rooms.itertuples(index=False)])
        self.con.commit()

    # ---- 2. TRANSFORM + VALIDATE
    def transform_books(self):
        s = pd.read_sql("SELECT * FROM stg_book_transactions", self.con)
        src = "book_transactions"; n0 = len(s)
        self.metric(src, "rows_raw", n0)
        self.metric(src, "department_distinct_spellings", s.Department.dropna().nunique(), len(set(DEPT_MAP[norm_key(x)] for x in s.Department.dropna() if norm_key(x) in DEPT_MAP)))
        self.metric(src, "department_missing", s.Department.isna().sum())
        self.metric(src, "return_date_missing", s.ReturnDate.isna().sum())
        self.metric(src, "non_iso_checkout_dates", (~s.CheckoutDate.map(is_iso)).sum(), 0)
        # exact duplicates on TransactionID
        dup = s[s.duplicated("TransactionID", keep="first")]
        for r in dup.itertuples(): self.err(src, r.TransactionID, "R-DUP-EXACT", "FIX", "Same TransactionID repeated - kept first", r._asdict())
        s = s.drop_duplicates("TransactionID", keep="first"); self.metric(src, "exact_duplicates", len(dup), 0)
        out = []
        for r in s.itertuples():
            co, re_ = parse_date(r.CheckoutDate), parse_date(r.ReturnDate)
            sid = clean_sid(r.StudentID)
            if co is None: self.err(src, r.TransactionID, "R-DATE-INVALID", "REJECT", "Unparseable CheckoutDate", r._asdict()); continue
            if sid is None or sid.startswith("INVALID"): self.err(src, r.TransactionID, "R-ID-INVALID", "REJECT", "Missing/invalid StudentID on a loan", r._asdict()); continue
            if not isnull(r.ReturnDate) and re_ is None: self.err(src, r.TransactionID, "R-DATE-INVALID", "REJECT", "Unparseable ReturnDate", r._asdict()); continue
            if re_ and re_ < co: self.err(src, r.TransactionID, "R-DATE-ORDER", "REJECT", f"ReturnDate {re_} before CheckoutDate {co}", r._asdict()); continue
            dept = DEPT_MAP.get(norm_key(r.Department)) if not isnull(r.Department) else None
            out.append(dict(tid=int(r.TransactionID), sid=sid, isbn=str(r.BookISBN).strip(), cat=str(r.BookCategory).strip().title().replace("Non-Fiction", "Non-Fiction"),
                            co=co, ret=re_, dept=dept, raw=r._asdict()))
        df = pd.DataFrame(out)
        for c_ in ('ret', 'dept'): df[c_] = df[c_].astype(object).where(df[c_].notna(), None)
        # logical duplicates: same student, same book, same checkout date
        ld = df[df.duplicated(["sid", "isbn", "co"], keep="first")]
        for r in ld.itertuples(): self.err(src, r.tid, "R-DUP-LOGICAL", "FIX", "Same student+book+checkout date - dropped later TransactionID", r.raw)
        self.metric(src, "logical_duplicates", len(ld), 0)
        df = df.sort_values("tid").drop_duplicates(["sid", "isbn", "co"], keep="first")
        # department lookup from student master (mode of the student's non-null departments)
        master = df.dropna(subset=["dept"]).groupby("sid").dept.agg(lambda x: x.value_counts().index[0]).to_dict()
        miss = df[df.dept.isna()]
        df["dept_imputed"] = df.dept.isna().astype(int)
        df["dept"] = df.apply(lambda r: r.dept if r.dept else master.get(r.sid), axis=1)
        for r in miss.itertuples(): self.err(src, r.tid, "R-DEPT-IMPUTED" if master.get(r.sid) else "R-DEPT-UNKNOWN", "FLAG", "Department missing: looked up from student master" if master.get(r.sid) else "Department missing and student unknown -> Unknown", None)
        self.metric(src, "department_missing_after_dedup", len(miss), int(df.dept.isna().sum()))
        self.metric(src, "return_date_null_flagged_open", int(df.ret.isna().sum()), int(df.ret.isna().sum()))
        self.metric(src, "rows_loaded", len(df)); self.metric(src, "rows_rejected", sum(1 for e in self.errors if e[1] == src and e[4] == "REJECT"))
        self.students_master = master
        return df

    def transform_digital(self):
        s = pd.read_sql("SELECT * FROM stg_digital_usage", self.con); src = "digital_usage"
        self.metric(src, "rows_raw", len(s))
        self.metric(src, "non_iso_dates", (~s.Date.map(is_iso)).sum(), 0)
        self.metric(src, "usertype_distinct_spellings", s.UserType.nunique(), len(set(USER_TYPE_MAP[norm_key(x)] for x in s.UserType.dropna())))
        self.metric(src, "resourcetype_distinct_spellings", s.ResourceType.nunique(), len(set(RES_TYPE_MAP[re.sub(r'[^a-z]', '', x.lower()) if re.sub(r'[^a-z]', '', x.lower()) in RES_TYPE_MAP else x.lower()] for x in s.ResourceType.dropna())))
        self.metric(src, "faculty_distinct_spellings", s.Faculty.nunique(), len(set(DEPT_MAP[norm_key(x)] for x in s.Faculty.dropna() if norm_key(x) in DEPT_MAP)))
        self.metric(src, "downloadcount_with_text_commas", s.DownloadCount.astype(str).str.contains(",").sum(), 0)
        self.metric(src, "duration_missing", s.Duration_Minutes.isna().sum(), s.Duration_Minutes.isna().sum())
        out = []
        for r in s.itertuples():
            key = f"{r.source_sheet}:{r.source_row}"
            d = parse_date(r.Date, DATE_FMT_BY_SHEET.get(r.source_sheet))
            cnt = to_int(r.DownloadCount)
            if d is None: self.err(src, key, "R-DATE-INVALID", "REJECT", "Unparseable Date", r._asdict()); continue
            if cnt is None or cnt < 0: self.err(src, key, "R-COUNT-INVALID", "REJECT", "DownloadCount not numeric / negative", r._asdict()); continue
            if cnt > 500: self.err(src, key, "R-COUNT-OUTLIER", "FLAG", f"DownloadCount {cnt} > 500 - loaded with is_outlier=1 (excluded from analytics view/cube), flagged for review", r._asdict())
            ut = USER_TYPE_MAP.get(norm_key(r.UserType), "Unknown")
            rt = RES_TYPE_MAP.get(re.sub(r"[^a-z]", "", str(r.ResourceType).lower()), None) or RES_TYPE_MAP.get(str(r.ResourceType).lower().strip())
            if rt is None: self.err(src, key, "R-RESTYPE-INVALID", "REJECT", "Unknown ResourceType", r._asdict()); continue
            dept = DEPT_MAP.get(norm_key(r.Faculty)) if not isnull(r.Faculty) else None
            if dept is None: self.err(src, key, "R-DEPT-UNKNOWN", "FLAG", "Faculty missing/unmapped -> Unknown", None); dept = "Unknown"
            dur = to_int(r.Duration_Minutes) if not isnull(r.Duration_Minutes) else None
            if dur is not None and dur < 0: dur = None
            out.append(dict(key=key, d=d, ut=ut, rt=rt, title=r.ResourceTitle if not isnull(r.ResourceTitle) else f"Unspecified {rt}",
                            dept=dept, cnt=cnt, dur=dur, outlier=int(cnt > 500), raw=r._asdict()))
        df = pd.DataFrame(out)
        dd = df[df.duplicated(["d", "ut", "rt", "title", "dept", "cnt", "dur"], keep="first")]
        for r in dd.itertuples(): self.err(src, r.key, "R-DUP-EXACT", "FIX", "Identical row repeated - dropped", r.raw)
        self.metric(src, "exact_duplicates", len(dd), 0)
        df = df.drop(dd.index)
        self.metric(src, "rows_loaded", len(df)); self.metric(src, "rows_rejected", sum(1 for e in self.errors if e[1] == src and e[4] == "REJECT"))
        return df

    def transform_rooms(self):
        s = pd.read_sql("SELECT * FROM stg_room_bookings", self.con); src = "room_bookings"
        self.metric(src, "rows_raw", len(s))
        self.metric(src, "room_distinct_spellings", s.RoomNumber.nunique(), s.RoomNumber.map(std_room).nunique())
        self.metric(src, "timeslot_distinct_spellings", s.TimeSlot.nunique(), s.TimeSlot.map(std_slot).nunique())
        self.metric(src, "non_iso_dates", (~s.BookingDate.map(is_iso)).sum(), 0)
        self.metric(src, "studentid_missing_walkins", s.StudentID.isna().sum(), s.StudentID.isna().sum())
        dup = s[s.duplicated("BookingID", keep="first")]
        for r in dup.itertuples(): self.err(src, r.BookingID, "R-DUP-EXACT", "FIX", "Same BookingID repeated (system error) - kept first", r._asdict())
        s = s.drop_duplicates("BookingID", keep="first"); self.metric(src, "exact_duplicates", len(dup), 0)
        out = []
        for r in s.itertuples():
            d, room, slot, hrs = parse_date(r.BookingDate), std_room(r.RoomNumber), std_slot(r.TimeSlot), to_float(r.DurationHours)
            sid = clean_sid(r.StudentID)
            if d is None: self.err(src, r.BookingID, "R-DATE-INVALID", "REJECT", "Unparseable BookingDate", r._asdict()); continue
            if room is None or slot is None: self.err(src, r.BookingID, "R-ROOM-SLOT-INVALID", "REJECT", "Unrecognised room or time slot", r._asdict()); continue
            if hrs is None or hrs <= 0 or hrs > MAX_ROOM_HOURS: self.err(src, r.BookingID, "R-HOURS-RANGE", "REJECT", f"DurationHours {r.DurationHours} outside (0,{MAX_ROOM_HOURS}]", r._asdict()); continue
            if sid and sid.startswith("INVALID"): self.err(src, r.BookingID, "R-ID-INVALID", "FLAG", "Malformed StudentID -> treated as unknown", r._asdict()); sid = None
            out.append(dict(bid=int(r.BookingID), d=d, room=room, slot=slot, sid=sid, hrs=hrs, purpose=str(r.Purpose).strip().title() if not isnull(r.Purpose) else "Unknown", raw=r._asdict()))
        df = pd.DataFrame(out)
        ld = df[df.duplicated(["d", "room", "slot", "sid", "hrs", "purpose"], keep="first") & df.sid.notna()]
        for r in ld.itertuples(): self.err(src, r.bid, "R-DUP-LOGICAL", "FIX", "Same room/date/slot/student/duration/purpose - dropped later BookingID", r.raw)
        self.metric(src, "logical_duplicates", len(ld), 0)
        df = df.drop(ld.index)
        self.metric(src, "rows_loaded", len(df)); self.metric(src, "rows_rejected", sum(1 for e in self.errors if e[1] == src and e[4] == "REJECT"))
        return df

    # ---- 3. LOAD
    def load(self, books, dig, rooms):
        rooms = rooms.copy(); rooms['sid'] = rooms['sid'].astype(object).where(rooms['sid'].notna(), None)
        cur = self.con.cursor()
        dep = lambda n: cur.execute("SELECT department_key FROM dim_department WHERE department_name=?", (n,)).fetchone()[0] if n else 0
        # students (pseudonymised) + vault
        sids = set(books.sid) | set(x for x in rooms.sid if x)
        for sid in sorted(sids):
            h = sid_hash(sid)
            if cur.execute("SELECT 1 FROM dim_student WHERE student_id_hash=?", (h,)).fetchone(): continue
            cur.execute("INSERT INTO dim_student(student_id_hash,student_id_masked,student_level,department_key) VALUES (?,?,?,?)",
                        (h, mask(sid), level_of(sid), dep(self.students_master.get(sid))))
            cur.execute("INSERT OR IGNORE INTO stg_student_vault VALUES (?,?)", (cur.lastrowid, sid))
        skey = {sid: cur.execute("SELECT student_key FROM dim_student WHERE student_id_hash=?", (sid_hash(sid),)).fetchone()[0] for sid in sids}
        sdept = {k: v for k, v in cur.execute("SELECT student_key, department_key FROM dim_student")}
        # books
        for isbn, cat in books[["isbn", "cat"]].drop_duplicates("isbn").itertuples(index=False):
            cur.execute("INSERT OR IGNORE INTO dim_book(isbn,category) VALUES (?,?)", (isbn, cat))
        bkey = {i: k for k, i in cur.execute("SELECT book_key,isbn FROM dim_book")}
        n_before = cur.execute("SELECT COUNT(*) FROM fact_book_loan").fetchone()[0]
        for r in books.itertuples():
            dur = (dt.date.fromisoformat(r.ret) - dt.date.fromisoformat(r.co)).days if r.ret else None
            cur.execute("INSERT OR IGNORE INTO fact_book_loan(source_transaction_id,checkout_date_key,return_date_key,student_key,book_key,department_key,loan_count,loan_duration_days,is_returned,dept_imputed,etl_batch_id) VALUES (?,?,?,?,?,?,1,?,?,?,?)",
                        (r.tid, date_key(r.co), date_key(r.ret) if r.ret else None, skey[r.sid], bkey[r.isbn], dep(r.dept), dur, int(bool(r.ret)), r.dept_imputed, self.b))
            if r.ret:   # a previously open loan has now been returned -> update (late-arriving return)
                cur.execute("UPDATE fact_book_loan SET return_date_key=?, loan_duration_days=?, is_returned=1 WHERE source_transaction_id=? AND is_returned=0", (date_key(r.ret), dur, r.tid))
        self.metric("book_transactions", "fact_rows_added", cur.execute("SELECT COUNT(*) FROM fact_book_loan").fetchone()[0] - n_before)
        # digital
        for t, rt in dig[["title", "rt"]].drop_duplicates().itertuples(index=False):
            cur.execute("INSERT OR IGNORE INTO dim_resource(resource_title,resource_type) VALUES (?,?)", (t, rt))
        rkey = {(t, ty): k for k, t, ty in cur.execute("SELECT resource_key,resource_title,resource_type FROM dim_resource")}
        ukey = {n: k for k, n in cur.execute("SELECT user_type_key,user_type FROM dim_user_type")}
        n_before = cur.execute("SELECT COUNT(*) FROM fact_digital_download").fetchone()[0]
        for r in dig.itertuples():
            cur.execute("INSERT OR IGNORE INTO fact_digital_download(source_key,date_key,user_type_key,resource_key,department_key,download_count,duration_minutes,duration_missing,is_outlier,etl_batch_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (r.key, date_key(r.d), ukey[r.ut], rkey[(r.title, r.rt)], dep(r.dept), r.cnt, None if pd.isna(r.dur) else int(r.dur), int(pd.isna(r.dur)), r.outlier, self.b))
        self.metric("digital_usage", "fact_rows_added", cur.execute("SELECT COUNT(*) FROM fact_digital_download").fetchone()[0] - n_before)
        # rooms
        for room in sorted(set(rooms.room)):
            cur.execute("INSERT OR IGNORE INTO dim_room(room_number,floor_no,capacity) VALUES (?,?,?)", (room, int(room[1]), ROOM_CAPACITY.get(room)))
        for p in sorted(set(rooms.purpose)): cur.execute("INSERT OR IGNORE INTO dim_purpose(purpose_name) VALUES (?)", (p,))
        rmk = {n: k for k, n in cur.execute("SELECT room_key,room_number FROM dim_room")}
        slk = {n: k for k, n in cur.execute("SELECT time_slot_key,slot_name FROM dim_time_slot")}
        pk = {n: k for k, n in cur.execute("SELECT purpose_key,purpose_name FROM dim_purpose")}
        n_before = cur.execute("SELECT COUNT(*) FROM fact_room_booking").fetchone()[0]
        for r in rooms.itertuples():
            sk = skey.get(r.sid, 0) if r.sid else 0
            cur.execute("INSERT OR IGNORE INTO fact_room_booking(source_booking_id,date_key,time_slot_key,room_key,student_key,department_key,purpose_key,booking_count,duration_hours,is_walk_in,etl_batch_id) VALUES (?,?,?,?,?,?,?,1,?,?,?)",
                        (r.bid, date_key(r.d), slk[r.slot], rmk[r.room], sk, sdept.get(sk, 0), pk[r.purpose], r.hrs, int(sk == 0), self.b))
        self.metric("room_bookings", "fact_rows_added", cur.execute("SELECT COUNT(*) FROM fact_room_booking").fetchone()[0] - n_before)
        self.con.commit()

    # ---- 4. CUBE REFRESH
    def build_cube(self):
        c = self.con
        c.execute("DELETE FROM olap_cube_usage")
        c.execute("""INSERT INTO olap_cube_usage SELECT f.checkout_date_key, f.department_key, s.student_level, 'Book Loan',
                       COUNT(*), SUM(f.loan_count), 0 FROM fact_book_loan f JOIN dim_student s ON s.student_key=f.student_key
                     GROUP BY f.checkout_date_key, f.department_key, s.student_level""")
        c.execute("""INSERT INTO olap_cube_usage SELECT f.date_key, f.department_key, u.user_type, 'Digital Download',
                       COUNT(*), SUM(f.download_count), 0 FROM fact_digital_download f JOIN dim_user_type u ON u.user_type_key=f.user_type_key WHERE f.is_outlier=0
                     GROUP BY f.date_key, f.department_key, u.user_type""")
        c.execute("""INSERT INTO olap_cube_usage SELECT f.date_key, f.department_key, s.student_level, 'Room Booking',
                       COUNT(*), SUM(f.booking_count), SUM(f.duration_hours) FROM fact_room_booking f JOIN dim_student s ON s.student_key=f.student_key
                     GROUP BY f.date_key, f.department_key, s.student_level""")
        c.commit()

    def persist_logs(self):
        c = self.con
        c.executemany("INSERT INTO etl_error_log(batch_id,source_name,source_key,rule_id,severity,message,raw_record) VALUES (?,?,?,?,?,?,?)", self.errors)
        c.executemany("INSERT INTO dq_metrics(batch_id,source_name,metric,value_before,value_after) VALUES (?,?,?,?,?)",
                      [(b, s, m, float(x), None if y is None else float(y)) for b, s, m, x, y in self.metrics])
        c.commit()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["full", "incremental"], default="full")
    ap.add_argument("--db", default=os.path.join(HERE, "library_dw.sqlite"))
    ap.add_argument("--src", default=os.path.join(HERE, "..", "09_Source_Data"))
    ap.add_argument("--out", default=os.path.join(HERE, "output"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.mode == "full" and os.path.exists(a.db): os.remove(a.db)
    con = sqlite3.connect(a.db); con.execute("PRAGMA foreign_keys=ON")
    t0 = dt.datetime.now()
    try:
        init_db(con); seed_static_dims(con)
        b = con.execute("INSERT INTO etl_batch(mode) VALUES (?)", (a.mode,)).lastrowid; con.commit()
        etl = Etl(con, b)
        print(f"[batch {b}] mode={a.mode}  extract ->", a.src); etl.extract(a.src)
        books, dig, rooms = etl.transform_books(), etl.transform_digital(), etl.transform_rooms()
        print(f"[batch {b}] transformed: books={len(books)} digital={len(dig)} rooms={len(rooms)}  errors logged={len(etl.errors)}")
        etl.load(books, dig, rooms); etl.build_cube(); etl.persist_logs()
        for src, col in (("book_transactions", "checkout"), ("digital_usage", "date"), ("room_bookings", "date")):
            con.execute("INSERT OR REPLACE INTO etl_watermark VALUES (?,?,?)", (src, None, b))
        con.execute("UPDATE etl_batch SET finished_at=CURRENT_TIMESTAMP, status='SUCCESS' WHERE batch_id=?", (b,)); con.commit()
        # artefacts
        pd.read_sql("SELECT * FROM dq_metrics WHERE batch_id=%d" % b, con).to_csv(os.path.join(a.out, "dq_metrics.csv"), index=False)
        with open(os.path.join(a.out, "error_log.txt"), "w") as f:
            f.write(f"ETL ERROR LOG  batch={b} mode={a.mode} run={t0:%Y-%m-%d %H:%M:%S}\nFormat: [SEVERITY] source | key | rule | message\n" + "-" * 100 + "\n")
            for e in sorted(etl.errors, key=lambda x: (x[3], x[1], x[2])): f.write(f"[{e[4]}] {e[1]} | {e[2]} | {e[3]} | {e[5]}\n")
        cnt = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("fact_book_loan", "fact_digital_download", "fact_room_booking", "dim_student", "olap_cube_usage")}
        print(f"[batch {b}] SUCCESS in {(dt.datetime.now()-t0).total_seconds():.1f}s ->", cnt)
    except Exception as ex:
        con.rollback()
        try: con.execute("UPDATE etl_batch SET status='FAILED' WHERE batch_id=(SELECT MAX(batch_id) FROM etl_batch)"); con.commit()
        except Exception: pass
        print("ETL FAILED - warehouse left consistent (loads are idempotent, safe to re-run):", ex, file=sys.stderr); raise
    finally: con.close()

if __name__ == "__main__": main()
