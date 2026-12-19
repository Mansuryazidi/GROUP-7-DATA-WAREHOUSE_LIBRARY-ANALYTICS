"""
Generates SYNTHETIC but realistic source files for the University Library Analytics
warehouse, reproducing every data-quality issue listed in the project scenario.
Run:  python generate_source_data.py   (seeded -> reproducible)
NOTE: the real legacy exports were not supplied with the brief, so this stands in for them.
Extra column ResourceTitle was added to digital_usage.xlsx so "top downloaded journals" is answerable.
"""
import random, datetime as dt, os, csv
import numpy as np, pandas as pd

random.seed(42); np.random.seed(42)
OUT = os.path.join(os.path.dirname(__file__), "..", "09_Source_Data")
START, END = dt.date(2024, 1, 1), dt.date(2025, 12, 31)
ALL_DAYS = [START + dt.timedelta(d) for d in range((END - START).days + 1)]

DEPTS = {  # canonical: (variants, weight)
    "Computer Science":    (["CS", "Computer Science", "CompSci", "Comp. Sci"], 0.24),
    "Engineering":         (["ENG", "Engineering", "Engr"], 0.22),
    "Business Administration": (["BUS", "Business", "Business Admin"], 0.18),
    "Education":           (["EDU", "Education", "Educ"], 0.14),
    "Health Sciences":     (["HLTH", "Health Sciences", "HealthSci"], 0.13),
    "Agriculture":         (["AGR", "Agriculture", "Agri"], 0.09),
}
dnames = list(DEPTS); dweights = [DEPTS[d][1] for d in dnames]

def day_weight(d, trend=0.0):
    """Academic-calendar seasonality x weekday pattern x linear trend."""
    m = {1:.7,2:1.0,3:1.3,4:1.3,5:1.1,6:.9,7:.5,8:.45,9:1.0,10:1.35,11:1.4,12:.6}[d.month]
    wd = {0:1.1,1:1.25,2:1.3,3:1.25,4:1.0,5:.5,6:.2}[d.weekday()]
    t = 1 + trend * ((d - START).days / 730.0)
    return m * wd * max(t, .1)

def pick_days(n, trend):
    w = np.array([day_weight(d, trend) for d in ALL_DAYS]); w /= w.sum()
    return [ALL_DAYS[i] for i in np.random.choice(len(ALL_DAYS), n, p=w)]

# ---------- students ----------
students = []
for i in range(1, 241):
    students.append((f"STU-2024-{i:03d}", random.choices(dnames, dweights)[0], "Undergraduate"))
for i in range(1, 71):
    students.append((f"GRD-2023-{i:03d}", random.choices(dnames, dweights)[0], "Graduate"))
stu_ids = [s[0] for s in students]
stu_dept = {s[0]: s[1] for s in students}
stu_w = np.array([np.random.pareto(2.2) + 0.3 for _ in students]); stu_w /= stu_w.sum()  # heavy users exist

def fmt_date(d, style):
    if style == "iso": return d.isoformat()
    if style == "us":  return d.strftime("%m/%d/%Y")
    if style == "dmy_mon": return d.strftime("%d-%b-%Y")
    if style == "ydm": return f"{d.year}-{d.day:02d}-{d.month:02d}"
    if style == "mon_d_y": return d.strftime("%b ") + str(d.day) + d.strftime(", %Y")
    raise ValueError(style)

def messy_student_id(s):
    r = random.random()
    if r < 0.02: return s.lower()
    if r < 0.03: return " " + s + " "
    return s

# ---------- Source 1: book_transactions.csv ----------
BOOK_CATS = {"Textbook": (21, 7), "Reference": (6, 3), "Fiction": (14, 5), "Non-Fiction": (15, 5)}
books = []
for i in range(150):
    cat = random.choices(list(BOOK_CATS), [.42, .12, .22, .24])[0]
    books.append((f"978-{random.randint(0,9)}{random.randint(100000000,999999999)}"[:14], cat))
books = list(dict.fromkeys(books))
book_w = np.array([1.0 / (k + 1) ** 0.9 for k in range(len(books))]); book_w /= book_w.sum()

N_LOANS = 3400
rows = []
days = pick_days(N_LOANS, trend=-0.35)           # physical lending slowly declines
for k, d in enumerate(days):
    sid = stu_ids[np.random.choice(len(stu_ids), p=stu_w)]
    isbn, cat = books[np.random.choice(len(books), p=book_w)]
    mu, sd = BOOK_CATS[cat]
    dur = max(1, int(np.random.normal(mu, sd)))
    # departments differ slightly: CS borrows quicker, Agriculture keeps longer
    dept = stu_dept[sid]
    dur += {"Agriculture": 3, "Education": 1, "Computer Science": -2}.get(dept, 0); dur = max(1, dur)
    ret = d + dt.timedelta(dur)
    style = random.choices(["iso", "us", "dmy_mon"], [.7, .2, .1])[0]
    ret_s = None if (random.random() < 0.15 or ret > END) else fmt_date(ret, style)
    dept_raw = random.choice(DEPTS[dept][0]) if random.random() > 0.03 else None
    rows.append([1001 + k, messy_student_id(sid), isbn, fmt_date(d, style), ret_s, dept_raw, cat])
# data-issue injection
for _ in range(35):            # exact duplicates (same TransactionID twice)
    rows.append(list(random.choice(rows)))
for _ in range(30):            # logical duplicates (same student/book/date, new id)
    r = list(random.choice(rows[:N_LOANS])); r[0] = 1001 + len(rows) + 5000; rows.append(r)
for _ in range(8):             # impossible: ReturnDate before CheckoutDate
    r = list(random.choice(rows[:N_LOANS]))
    r[0] = 1001 + len(rows) + 9000; r[3] = "2025-03-20"; r[4] = "2025-03-02"; rows.append(r)
random.shuffle(rows)
pd.DataFrame(rows, columns=["TransactionID","StudentID","BookISBN","CheckoutDate","ReturnDate","Department","BookCategory"]) \
  .to_csv(os.path.join(OUT, "book_transactions.csv"), index=False)

# ---------- Source 2: digital_usage.xlsx (3 sheets, 3 date formats) ----------
UT = {"Student": (["Student", "student", "STUDENT"], .62), "Grad Student": (["Grad Student", "grad student"], .14),
      "Staff": (["Staff"], .08), "Faculty": (["Faculty", "faculty"], .16)}
RT = {"E-book": ["E-book", "e-Book", "E-Book", "ebook"], "Journal": ["Journal", "journal", "JOURNAL"],
      "Article": ["Article", "article"]}
titles = {"E-book": [f"E-book Title {i:02d}" for i in range(1, 41)],
          "Journal": [f"Journal of {t}" for t in ["Computing","Engineering Sciences","Applied Business","Education Research","Public Health","Agricultural Science","Data Science","Energy Systems","Management","Rural Development","Information Systems","Nursing Practice"]],
          "Article": [f"Article Collection {i:02d}" for i in range(1, 31)]}
dig_rows = {}
sheets = [("2024", date_range := (dt.date(2024,1,1), dt.date(2024,12,31)), "us"),
          ("2025_H1", (dt.date(2025,1,1), dt.date(2025,6,30)), "ydm"),
          ("2025_H2", (dt.date(2025,7,1), dt.date(2025,12,31)), "mon_d_y")]
seen = set()
N_DIG = 3600
dig_days = pick_days(N_DIG, trend=+1.4)           # digital usage grows strongly
for d in dig_days:
    sheet = next(s for s in sheets if s[1][0] <= d <= s[1][1])
    dept = random.choices(dnames, dweights)[0]
    ut = random.choices(list(UT), [UT[u][1] for u in UT])[0]
    rt = random.choices(list(RT), [.45, .35, .20])[0]
    title = random.choice(titles[rt])
    key = (d, ut, rt, dept, title)
    if key in seen: continue
    seen.add(key)
    cnt = int(np.random.geometric(0.18)); cnt = min(cnt, 60)
    dur = None
    if not (random.random() < (0.45 if d.year == 2024 and d.month < 7 else 0.12)):
        dur = int(max(5, np.random.normal(55 if rt == "E-book" else 25, 20)))
    cnt_s = f"{cnt:,}"
    dig_rows.setdefault(sheet[0], []).append([
        fmt_date(d, sheet[2]), random.choice(UT[ut][0]), random.choice(RT[rt]),
        random.choice(DEPTS[dept][0][:3]) if random.random() > .01 else None,
        cnt_s, dur, title])
# a few bulk-download rows with thousands separator text ("1,204")
for _ in range(4):
    sh = "2025_H2"; r = list(random.choice(dig_rows[sh])); r[4] = f"{random.randint(1000,1500):,}"; dig_rows[sh].append(r)
cols = ["Date","UserType","ResourceType","Faculty","DownloadCount","Duration_Minutes","ResourceTitle"]
with pd.ExcelWriter(os.path.join(OUT, "digital_usage.xlsx")) as xw:
    for name, _, _ in sheets:
        pd.DataFrame(dig_rows[name], columns=cols).to_excel(xw, sheet_name=name, index=False)

# ---------- Source 3: room_bookings.csv ----------
ROOMS = {"R101":(4,.16),"R102":(4,.10),"R103":(6,.14),"R104":(8,.08),"R105":(10,.05),
         "R201":(4,.14),"R202":(6,.12),"R203":(8,.13),"R204":(12,.08)}
def room_variant(r):
    n = r[1:]; return random.choice([r, f"R-{n}", f"Room{n}", f"room {n}"])
SLOTS = {"Morning": ["Morning","AM","8AM-10AM","10AM-12PM"], "Afternoon": ["Afternoon","PM","12PM-2PM","2PM-4PM"],
         "Evening": ["Evening","4PM-6PM","6PM-8PM"]}
rb = []
N_RB = 2900
rdays = pick_days(N_RB, trend=+0.6)
rk = list(ROOMS); rw = [ROOMS[r][1] for r in rk]
for k, d in enumerate(rdays):
    room = random.choices(rk, rw)[0]
    slot = random.choices(list(SLOTS), [.30, .45, .25])[0]
    walk = random.random() < 0.08
    sid = None if walk else stu_ids[np.random.choice(len(stu_ids), p=stu_w)]
    purpose = random.choices(["Study", "Group Project", "Meeting"], [.45, .38, .17])[0]
    hrs = random.choice([1.0, 1.5, 2.0, 2.0, 2.0, 3.0, 3.5]) if purpose != "Study" else random.choice([1.0, 2.0, 2.0, 3.0])
    style = random.choice(["iso", "dmy_mon"])
    rb.append([5001 + k, room_variant(room), fmt_date(d, style), random.choice(SLOTS[slot]),
               None if sid is None else messy_student_id(sid), hrs, purpose])
for _ in range(60):  rb.append(list(random.choice(rb)))                              # exact duplicates
for _ in range(25):                                                                  # logical dups, new id
    r = list(random.choice(rb[:N_RB])); r[0] = 5001 + len(rb) + 7000; rb.append(r)
for _ in range(6):   r = list(random.choice(rb[:N_RB])); r[0] = 5001 + len(rb) + 8000; r[5] = random.choice([0, -1, 24, 15]); rb.append(r)  # invalid hours
random.shuffle(rb)
df = pd.DataFrame(rb, columns=["BookingID","RoomNumber","BookingDate","TimeSlot","StudentID","DurationHours","Purpose"])
df["DurationHours"] = df["DurationHours"].astype(str)
df.to_csv(os.path.join(OUT, "room_bookings.csv"), index=False)
print("books:", len(rows), "digital:", sum(len(v) for v in dig_rows.values()), "rooms:", len(rb))
