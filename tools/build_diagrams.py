import os, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
IMG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "img")
NAVY, TEAL, ORANGE, GREY, RED = "#1f4e79", "#2e9e8f", "#e08a1e", "#eef1f5", "#b03a2e"
def box(ax, x, y, w, h, text, fc="white", ec=NAVY, fs=9, tc="#222", bold=False, lw=1.6, ls="-"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12", fc=fc, ec=ec, lw=lw, ls=ls))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=tc, fontweight="bold" if bold else "normal", linespacing=1.35)
def arrow(ax, p, q, color="#444", style="-|>", lw=1.6, rad=0.0, ls="-"):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=14, lw=lw, color=color, connectionstyle=f"arc3,rad={rad}", ls=ls))
def canvas(w, h, size):
    fig, ax = plt.subplots(figsize=size, dpi=140); ax.set_xlim(0, w); ax.set_ylim(0, h); ax.axis("off"); return fig, ax

# 1 ARCHITECTURE ------------------------------------------------------------------------------
fig, ax = canvas(16, 8.2, (12, 6.2))
cols = [(0.2, "SOURCE TIER", "3 legacy systems"), (3.9, "STAGING TIER", "raw landing + audit"), (7.6, "WAREHOUSE TIER", "Kimball galaxy schema"), (11.9, "PRESENTATION TIER", "analytics & BI")]
for x, t, s in cols:
    w = 3.3 if x < 11 else 3.9
    ax.add_patch(plt.Rectangle((x, 1.7), w, 5.6, fc=GREY, ec="none")); ax.text(x + w / 2, 7.0, t, ha="center", fontsize=10, fontweight="bold", color=NAVY); ax.text(x + w / 2, 6.65, s, ha="center", fontsize=8, color="#666")
for i, (n, d) in enumerate([("Book Lending\n(MySQL)", "book_transactions"), ("Digital Resources\n(Excel, 3 sheets)", "digital_usage.xlsx"), ("Study Rooms\n(CSV export)", "room_bookings.csv")]):
    box(ax, 0.5, 5.2 - i * 1.7, 2.7, 1.1, f"{n}\n{d}", fs=8.5)
for i, n in enumerate(["stg_book_transactions", "stg_digital_usage", "stg_room_bookings"]): box(ax, 4.2, 5.2 - i * 1.7, 2.7, 1.1, n, fs=8.5, fc="white")
box(ax, 7.9, 5.0, 3.6, 1.5, "9 conformed DIMENSIONS\ndate, department, student (masked),\nbook, resource, room, time slot,\nuser type, purpose", fs=8, fc="#e7f1fa")
box(ax, 7.9, 3.3, 3.6, 1.4, "3 FACT tables\nfact_book_loan | fact_digital_download\nfact_room_booking", fs=8, fc="#e8f6f3", ec=TEAL)
box(ax, 7.9, 2.0, 3.6, 1.0, "olap_cube_usage + v_library_usage", fs=8.5, fc="#fdf2e3", ec=ORANGE)
for i, n in enumerate(["Executive dashboard", "Department dashboard", "Operational dashboard", "SQL / OLAP queries\n(drill, roll-up, slice, dice, pivot)"]): box(ax, 12.2, 5.7 - i * 1.15, 3.3, 0.95, n, fs=8.5)
for i in range(3): arrow(ax, (3.2, 5.75 - i * 1.7), (4.2, 5.75 - i * 1.7))
arrow(ax, (6.9, 4.4), (7.9, 5.4)); arrow(ax, (6.9, 4.0), (7.9, 4.0)); arrow(ax, (6.9, 2.9), (7.9, 3.6))
arrow(ax, (11.5, 4.2), (12.2, 5.9)); arrow(ax, (11.5, 2.5), (12.2, 3.9))
ax.text(5.55, 1.3, "EXTRACT", ha="center", fontsize=8.5, color=NAVY, fontweight="bold"); ax.text(9.7, 1.3, "TRANSFORM + VALIDATE + LOAD  (Python/pandas ETL)", ha="center", fontsize=8.5, color=NAVY, fontweight="bold")
box(ax, 0.5, 0.15, 15, 0.8, "Cross-cutting:  RBAC roles + row-level department views   |   data masking (SHA-256 pseudonym)   |   TLS + encryption at rest   |   audit log   |   ETL control & error tables   |   full / differential / incremental backup", fs=8, fc="#fdecea", ec=RED)
fig.savefig(os.path.join(IMG, "architecture.png"), bbox_inches="tight"); plt.close(fig)

# 2 GALAXY / STAR -----------------------------------------------------------------------------
fig, ax = canvas(16, 10, (12, 7.5))
fx = [(1.0, "fact_book_loan", "loan_count\nloan_duration_days\nis_returned"), (6.2, "fact_digital_download", "download_count\nduration_minutes\nis_outlier"), (11.4, "fact_room_booking", "booking_count\nduration_hours\nis_walk_in")]
for x, n, m in fx: box(ax, x, 4.0, 3.6, 2.0, f"{n}\n\nmeasures:\n{m}", fc="#e8f6f3", ec=TEAL, fs=8.5, bold=False, lw=2.2)
dims = {"dim_date": (6.7, 8.2), "dim_department": (1.0, 8.2), "dim_student\n(masked)": (11.9, 8.2), "dim_book": (0.4, 0.6), "dim_resource": (5.1, 0.6), "dim_user_type": (8.4, 0.6), "dim_room": (12.2, 0.6), "dim_time_slot": (13.1, 7.2-1.4), "dim_purpose": (13.1, 2.2)}
dims["dim_time_slot"] = (13.1, 6.7); dims["dim_purpose"] = (13.4, 2.1)
for n, (x, y) in dims.items(): box(ax, x, y, 2.5, 1.0, n, fs=8.5, fc="#e7f1fa", bold=True)
c = lambda n: (dims[n][0] + 1.25, dims[n][1] + 0.5)
def link(dn, fi, rad=0.0):
    fx0 = fx[fi][0] + 1.8; src = c(dn); tgt = (fx0, 6.0 if src[1] > 5 else 4.0)
    ax.add_patch(FancyArrowPatch(src, tgt, arrowstyle="-", lw=1.1, color="#777", connectionstyle=f"arc3,rad={rad}"))
for fi in range(3): link("dim_date", fi, 0.0)
for dn, fis in {"dim_department": [0, 1, 2], "dim_student\n(masked)": [0, 2], "dim_book": [0], "dim_resource": [1], "dim_user_type": [1], "dim_room": [2], "dim_time_slot": [2], "dim_purpose": [2]}.items():
    for fi in fis: link(dn, fi)
ax.text(8, 9.75, "Fact constellation (galaxy) schema - 3 facts, conformed dimensions", ha="center", fontsize=12, fontweight="bold", color=NAVY)
ax.text(8, 3.15, "Each fact is a star on its own; dim_date, dim_department and dim_student are CONFORMED (shared), enabling drill-across.", ha="center", fontsize=8.5, color="#555")
fig.savefig(os.path.join(IMG, "galaxy_schema.png"), bbox_inches="tight"); plt.close(fig)

# 3 ERD ------------------------------------------------------------------------------------------
fig, ax = canvas(25.2, 15.5, (15.5, 9.5))
T = {
 "dim_date":        (0.3, 11.2, ["date_key PK", "full_date UQ", "day_name, day_of_week, is_weekend", "iso_year, iso_week, week_start_date", "month_num, month_name, yearmonth", "quarter_num, quarter_label, calendar_year"]),
 "dim_department":  (0.3, 8.6, ["department_key PK", "department_name UQ"]),
 "dim_student":     (0.3, 4.4, ["student_key PK", "student_id_hash UQ (SHA-256)", "student_id_masked", "student_level", "department_key FK", "is_unknown"]),
 "dim_book":        (0.3, 1.2, ["book_key PK", "isbn UQ", "category"]),
 "fact_book_loan":  (7.2, 8.4, ["loan_key PK", "source_transaction_id UQ", "checkout_date_key FK", "return_date_key FK (null)", "student_key FK", "book_key FK", "department_key FK", "loan_count, loan_duration_days", "is_returned, dept_imputed", "etl_batch_id"]),
 "fact_digital_download": (7.2, 3.6, ["download_key PK", "source_key UQ", "date_key FK", "user_type_key FK", "resource_key FK", "department_key FK", "download_count, duration_minutes", "duration_missing, is_outlier", "etl_batch_id"]),
 "fact_room_booking": (14.2, 8.4, ["booking_key PK", "source_booking_id UQ", "date_key FK", "time_slot_key FK", "room_key FK", "student_key FK", "department_key FK", "purpose_key FK", "booking_count, duration_hours", "is_walk_in, etl_batch_id"]),
 "dim_resource":    (14.2, 3.6, ["resource_key PK", "resource_title + resource_type UQ"]),
 "dim_user_type":   (14.2, 1.6, ["user_type_key PK", "user_type UQ, level_group"]),
 "dim_room":        (20.2, 12.4, ["room_key PK", "room_number UQ", "floor_no, capacity"]),
 "dim_time_slot":   (20.2, 9.7, ["time_slot_key PK", "slot_name UQ", "start_hour, end_hour"]),
 "dim_purpose":     (20.2, 7.4, ["purpose_key PK", "purpose_name UQ"]),
 "olap_cube_usage": (20.2, 3.3, ["PK(date_key, department_key,", "   user_level, usage_type)", "events, usage_units, hours"]),
}
pos = {}
for n, (x, y, cols_) in T.items():
    h = 0.8 + 0.42 * len(cols_); w = 5.2 if n.startswith("fact") else 4.7
    isf = n.startswith("fact"); ax.add_patch(plt.Rectangle((x, y), w, h, fc="white", ec=TEAL if isf else NAVY, lw=2))
    ax.add_patch(plt.Rectangle((x, y + h - 0.55), w, 0.55, fc=TEAL if isf else (ORANGE if n.startswith("olap") else NAVY), ec="none"))
    ax.text(x + 0.12, y + h - 0.28, n, color="white", fontsize=8.5, fontweight="bold", va="center")
    for i, t in enumerate(cols_): ax.text(x + 0.12, y + h - 0.55 - 0.3 - i * 0.42, t, fontsize=7, va="center", color="#222", family="DejaVu Sans Mono")
    pos[n] = (x, y, w, h)
def rel(a, b, ya=None):
    xa, ya_, wa, ha = pos[a]; xb, yb, wb, hb = pos[b]
    p = (xa + wa if xa < xb else xa, ya_ + ha / 2); q = (xb if xa < xb else xb + wb, yb + hb / 2)
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-", lw=1, color="#888", connectionstyle="arc3,rad=0.05")); ax.text(q[0], q[1], "1", fontsize=7, color=NAVY); ax.text(p[0], p[1], "N", fontsize=7, color=TEAL)
for a, b in [("fact_book_loan", "dim_date"), ("fact_book_loan", "dim_department"), ("fact_book_loan", "dim_student"), ("fact_book_loan", "dim_book"),
             ("fact_digital_download", "dim_department"), ("fact_digital_download", "dim_date"), ("fact_digital_download", "dim_resource"), ("fact_digital_download", "dim_user_type"),
             ("fact_room_booking", "dim_room"), ("fact_room_booking", "dim_time_slot"), ("fact_room_booking", "dim_purpose"), ("fact_room_booking", "fact_book_loan"), ("dim_student", "dim_department")]:
    if a == "fact_room_booking" and b == "fact_book_loan": continue
    rel(a, b)
ax.text(12, 15.2, "Entity-Relationship Diagram - library_dw (crow's-foot simplified: N = fact side, 1 = dimension side)", ha="center", fontsize=12, fontweight="bold", color=NAVY)
ax.text(8, 0.5, "fact_room_booking also references dim_date, dim_student and dim_department (lines omitted for readability). Key 0 in every dimension = 'Unknown'.", fontsize=8, color="#555")
fig.savefig(os.path.join(IMG, "erd.png"), bbox_inches="tight"); plt.close(fig)

# 4 ETL FLOW ----------------------------------------------------------------------------------------
fig, ax = canvas(14, 11.5, (10, 8.2))
steps = [("1  EXTRACT", "read MySQL export, 3-sheet Excel, CSV\n-> stg_* tables (all TEXT, batch_id)", "#e7f1fa", NAVY),
         ("2  PROFILE", "count raw rows, null rates, distinct spellings,\nnon-ISO dates -> dq_metrics (BEFORE)", "#e7f1fa", NAVY),
         ("3  CLEANSE / STANDARDISE", "dates -> ISO 8601 | departments/user/resource types\nroom numbers -> R101 | slots -> Morning/Afternoon/Evening\ncommas -> int | StudentID trim+upper", "#e8f6f3", TEAL),
         ("4  VALIDATE", "ranges (hours 0-8, return>=checkout), formats, ID pattern", "#e8f6f3", TEAL),
         ("5  DEDUPLICATE", "exact (same key) + logical (business key)", "#e8f6f3", TEAL),
         ("6  ENRICH", "dept lookup from student master | walk-in -> student 0\nSHA-256 pseudonym of StudentID", "#e8f6f3", TEAL),
         ("7  LOAD", "dims (INSERT-IGNORE) -> facts (idempotent on natural key)\nlate returns UPDATE open loans", "#fdf2e3", ORANGE),
         ("8  BUILD CUBE + LOG", "rebuild olap_cube_usage | write dq_metrics (AFTER) + error log", "#fdf2e3", ORANGE)]
y = 10.6
for i, (t, d, fc, ec) in enumerate(steps):
    box(ax, 1.2, y - 0.95, 7.2, 1.05, f"{t}\n{d}", fc=fc, ec=ec, fs=8.3); 
    if i < len(steps) - 1: arrow(ax, (4.8, y - 0.95), (4.8, y - 1.25))
    y -= 1.3
box(ax, 9.3, 7.6, 4.2, 1.6, "REJECT -> etl_error_log\n(bad date, return<checkout,\nhours out of range)\nrow quarantined, batch continues", fc="#fdecea", ec=RED, fs=8)
box(ax, 9.3, 5.2, 4.2, 1.5, "FIX / FLAG -> etl_error_log\n(duplicates dropped, dept looked up,\nunknown dept, count>500)", fc="#fff8e1", ec=ORANGE, fs=8)
box(ax, 9.3, 2.6, 4.2, 1.7, "FAILURE HANDLING\ntransaction rollback, batch FAILED,\nloads idempotent -> safe to re-run;\nwatermark advances only on SUCCESS", fc="#eef1f5", ec="#555", fs=8)
arrow(ax, (8.4, 7.1), (9.3, 8.0), color=RED); arrow(ax, (8.4, 5.6), (9.3, 5.8), color=ORANGE); arrow(ax, (8.4, 2.6), (9.3, 3.2), color="#555")
ax.text(7, 11.3, "ETL pipeline (staging -> transform -> load)", ha="center", fontsize=12, fontweight="bold", color=NAVY)
fig.savefig(os.path.join(IMG, "etl_flow.png"), bbox_inches="tight"); plt.close(fig)
print("diagrams ok", os.listdir(IMG))
