"""Builds the 3 dashboards (JPG + Excel with native/interactive charts) from the warehouse."""
import sqlite3, os, pandas as pd, numpy as np, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, xlsxwriter
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); OUT = os.path.join(ROOT, "06_Dashboards")
con = sqlite3.connect(os.path.join(ROOT, "04_ETL_Files", "library_dw.sqlite"))
q = lambda s: pd.read_sql(s, con)
C = {"Book Loan": "#1f4e79", "Digital Download": "#2e9e8f", "Room Booking": "#e08a1e"}; INK = "#222"; BG = "#f6f7f9"
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False, "axes.titleweight": "bold", "axes.titlesize": 12})

monthly = q("""SELECT d.yearmonth ym, u.usage_type, SUM(u.usage_units) units FROM v_library_usage u JOIN dim_date d ON d.date_key=u.date_key GROUP BY 1,2""")
mp = monthly.pivot(index="ym", columns="usage_type", values="units").fillna(0)
dept = q("""SELECT dep.department_name dept, u.usage_type, SUM(u.usage_units) units FROM v_library_usage u JOIN dim_department dep ON dep.department_key=u.department_key WHERE u.department_key<>0 GROUP BY 1,2""")
dp = dept.pivot(index="dept", columns="usage_type", values="units").fillna(0); dp["Total"] = dp.sum(axis=1); dp = dp.sort_values("Total")
dq = q("""SELECT dep.department_name dept, d.calendar_year||'-'||d.quarter_label qtr, SUM(u.usage_units) units FROM v_library_usage u JOIN dim_department dep ON dep.department_key=u.department_key JOIN dim_date d ON d.date_key=u.date_key WHERE u.department_key<>0 GROUP BY 1,2""")
avgloan = q("""SELECT dep.department_name dept, ROUND(AVG(f.loan_duration_days),1) days FROM fact_book_loan f JOIN dim_department dep ON dep.department_key=f.department_key WHERE f.is_returned=1 AND f.department_key<>0 GROUP BY 1 ORDER BY 2""")
res = q("""SELECT r.resource_type t, SUM(f.download_count) n FROM fact_digital_download f JOIN dim_resource r ON r.resource_key=f.resource_key WHERE f.is_outlier=0 GROUP BY 1""")
share = q("""SELECT d.calendar_year||' '||d.quarter_label qtr, 100.0*SUM(CASE WHEN u.usage_type='Digital Download' THEN u.usage_units END)/SUM(CASE WHEN u.usage_type IN ('Book Loan','Digital Download') THEN u.usage_units END) pct FROM v_library_usage u JOIN dim_date d ON d.date_key=u.date_key GROUP BY d.calendar_year, d.quarter_num ORDER BY d.calendar_year, d.quarter_num""")
kpi = dict(total=int(monthly.units.sum()), loans=int(mp["Book Loan"].sum()), dl=int(mp["Digital Download"].sum()), rooms=int(mp["Room Booking"].sum()),
           avg_days=float(q("SELECT AVG(loan_duration_days) a FROM fact_book_loan WHERE is_returned=1").a[0]),
           open_loans=int(q("SELECT COUNT(*) c FROM fact_book_loan WHERE is_returned=0").c[0]))
slotheat = q("""SELECT d.day_of_week dow, d.day_name, t.slot_name, t.start_hour, COUNT(*) n FROM fact_room_booking f JOIN dim_date d ON d.date_key=f.date_key JOIN dim_time_slot t ON t.time_slot_key=f.time_slot_key GROUP BY 1,2,3,4""")
rooms = q("""SELECT rm.room_number, COUNT(*) n, rm.capacity FROM fact_room_booking f JOIN dim_room rm ON rm.room_key=f.room_key GROUP BY 1,3 ORDER BY 2""")
topb = q("""SELECT b.isbn, b.category, SUM(f.loan_count) n FROM fact_book_loan f JOIN dim_book b ON b.book_key=f.book_key GROUP BY 1,2 ORDER BY 3 DESC LIMIT 10""")
last = q("SELECT MAX(full_date) m FROM dim_date d JOIN fact_room_booking f ON f.date_key=d.date_key").m[0]
daily = q(f"""SELECT d.full_date dt, u.usage_type, SUM(u.usage_units) n FROM v_library_usage u JOIN dim_date d ON d.date_key=u.date_key WHERE d.full_date > date('{last}','-30 day') GROUP BY 1,2""").pivot(index="dt", columns="usage_type", values="n").fillna(0)
aging = q(f"""SELECT CASE WHEN julianday('{last}')-julianday(d.full_date) <= 30 THEN '0-30 d' WHEN julianday('{last}')-julianday(d.full_date) <= 90 THEN '31-90 d' ELSE '90+ d' END age, COUNT(*) n FROM fact_book_loan f JOIN dim_date d ON d.date_key=f.checkout_date_key WHERE f.is_returned=0 GROUP BY 1""")
dl_daily = q("SELECT SUM(download_count) FROM fact_digital_download WHERE date_key=(SELECT MAX(date_key) FROM fact_digital_download)")

def tile(ax, x, label, val, color):
    ax.add_patch(plt.Rectangle((x, 0.05), 0.18, 0.9, color="white", ec="#d5d8dd", lw=1.2, transform=ax.transAxes))
    ax.add_patch(plt.Rectangle((x, 0.05), 0.008, 0.9, color=color, transform=ax.transAxes))
    ax.text(x + .03, .62, val, fontsize=24, fontweight="bold", color=INK, transform=ax.transAxes, va="center")
    ax.text(x + .03, .22, label, fontsize=10.5, color="#555", transform=ax.transAxes, va="center")
def header(fig, title, sub):
    fig.patch.set_facecolor(BG); fig.text(.02, .965, title, fontsize=20, fontweight="bold", color=INK, va="top")
    fig.text(.02, .925, sub, fontsize=10.5, color="#666", va="top")

# ------------------------------------------------------------------ EXECUTIVE
fig = plt.figure(figsize=(16, 9.5), dpi=110); header(fig, "Executive Dashboard - University Library Analytics", "Jan 2024 - Dec 2025 | all departments | source: library_dw (3 legacy systems consolidated)")
gs = fig.add_gridspec(3, 2, left=.13, right=.97, top=.86, bottom=.07, hspace=.5, wspace=.25, height_ratios=[.5, 1.6, 1.5])
ax = fig.add_subplot(gs[0, :]); ax.axis("off")
for i, (l, v, c) in enumerate([("Total usage units (24 months)", f"{kpi['total']:,}", INK), ("Book loans", f"{kpi['loans']:,}", C["Book Loan"]), ("Digital downloads", f"{kpi['dl']:,}", C["Digital Download"]),
                              ("Room bookings", f"{kpi['rooms']:,}", C["Room Booking"]), ("Avg loan duration (days)", f"{kpi['avg_days']:.1f}", "#7a5195")]): tile(ax, i * .2 + .005, l, v, c)
ax = fig.add_subplot(gs[1, :])
for c in mp.columns: ax.plot(range(len(mp)), mp[c], marker="o", ms=4, lw=2.2, color=C[c], label=c)
ax.set_xticks(range(0, len(mp), 2)); ax.set_xticklabels(mp.index[::2], rotation=0, fontsize=8.5); ax.set_title("Monthly usage by service (units)", loc="left"); ax.legend(frameon=False, ncol=3, loc="upper left"); ax.grid(axis="y", alpha=.25)
ax = fig.add_subplot(gs[2, 0]); ax.barh(dp.index, dp["Total"], color="#1f4e79")
for i, v in enumerate(dp["Total"]): ax.text(v + 60, i, f"{int(v):,}", va="center", fontsize=9)
ax.set_title("Department ranking by total usage", loc="left"); ax.set_xlim(0, dp.Total.max() * 1.15)
ax = fig.add_subplot(gs[2, 1]); ax.plot(share.qtr, share.pct, marker="o", color=C["Digital Download"], lw=2.6); ax.set_ylim(70, 100)
for x, y in zip(share.qtr, share.pct): ax.text(x, y + 1.1, f"{y:.0f}%", ha="center", fontsize=9)
ax.set_title("Digital share of loans + downloads (%)", loc="left", fontsize=10.5); ax.tick_params(axis="x", labelsize=8); ax.grid(axis="y", alpha=.25)
fig.savefig(os.path.join(OUT, "executive_dashboard.jpg"), format="jpg", pil_kwargs={"quality": 92}); plt.close(fig)

# ------------------------------------------------------------------ DEPARTMENT
fig = plt.figure(figsize=(16, 9.5), dpi=110); header(fig, "Department Dashboard - usage by academic unit", "Stacked by service | quarterly heat map | loan efficiency | digital resource mix")
gs = fig.add_gridspec(2, 3, left=.13, right=.97, top=.86, bottom=.07, hspace=.38, wspace=.35)
ax = fig.add_subplot(gs[0, :2]); left = np.zeros(len(dp))
for c in ["Book Loan", "Digital Download", "Room Booking"]: ax.barh(dp.index, dp[c], left=left, color=C[c], label=c); left += dp[c].values
ax.set_title("Total usage by department and service", loc="left"); ax.legend(frameon=False, loc="lower right")
ax = fig.add_subplot(gs[0, 2]); ax.pie(res.n, labels=res.t, autopct="%1.0f%%", colors=["#2e9e8f", "#1f4e79", "#e08a1e"], startangle=90, wedgeprops={"width": .45, "edgecolor": "white"}, textprops={"fontsize": 10}); ax.set_title("Digital downloads by resource type", loc="left")
ax = fig.add_subplot(gs[1, :2]); hp = dq.pivot(index="dept", columns="qtr", values="units").loc[dp.index[::-1]]
im = ax.imshow(hp.values, cmap="YlGnBu", aspect="auto"); ax.set_xticks(range(hp.shape[1])); ax.set_xticklabels(hp.columns, fontsize=9); ax.set_yticks(range(hp.shape[0])); ax.set_yticklabels(hp.index)
for i in range(hp.shape[0]):
    for j in range(hp.shape[1]): ax.text(j, i, int(hp.values[i, j]), ha="center", va="center", fontsize=9, color="white" if hp.values[i, j] > hp.values.max() * .6 else INK)
ax.set_title("Heat map: usage units per quarter", loc="left"); ax.spines[:].set_visible(False)
ax = fig.add_subplot(gs[1, 2]); ax.barh(avgloan.dept, avgloan.days, color="#7a5195")
for i, v in enumerate(avgloan.days): ax.text(v + .2, i, f"{v}", va="center", fontsize=9)
ax.set_title("Average loan duration (days)", loc="left"); ax.set_xlim(0, avgloan.days.max() * 1.2)
fig.savefig(os.path.join(OUT, "department_dashboard.jpg"), format="jpg", pil_kwargs={"quality": 92}); plt.close(fig)

# ------------------------------------------------------------------ OPERATIONAL
fig = plt.figure(figsize=(16, 9.5), dpi=110); header(fig, "Operational Dashboard - daily library operations", f"Latest data day: {last} | last 30 days | open loans and room demand")
gs = fig.add_gridspec(3, 3, left=.08, right=.97, top=.86, bottom=.07, hspace=.55, wspace=.4, height_ratios=[.45, 1.4, 1.4])
ax = fig.add_subplot(gs[0, :]); ax.axis("off")
ag = aging.set_index("age").n.to_dict()
for i, (l, v, c) in enumerate([("Open (unreturned) loans", f"{kpi['open_loans']:,}", "#c0392b"), ("Open loans older than 90 days", f"{ag.get('90+ d', 0):,}", "#8e3b2f"), ("Bookings, last 30 days", f"{int(daily['Room Booking'].sum()):,}", C["Room Booking"]),
                              ("Downloads, last 30 days", f"{int(daily['Digital Download'].sum()):,}", C["Digital Download"]), ("Loans, last 30 days", f"{int(daily['Book Loan'].sum()):,}", C["Book Loan"])]): tile(ax, i * .2 + .005, l, v, c)
ax = fig.add_subplot(gs[1, :2])
for c in daily.columns: ax.plot(range(len(daily)), daily[c], lw=2, color=C[c], label=c, marker="o", ms=3)
ax.set_xticks(range(0, len(daily), 3)); ax.set_xticklabels([str(d)[5:] for d in daily.index[::3]], fontsize=8.5); ax.set_title("Daily activity, last 30 days", loc="left"); ax.legend(frameon=False, ncol=3); ax.grid(axis="y", alpha=.25)
ax = fig.add_subplot(gs[1, 2]); hm = slotheat.pivot_table(index="slot_name", columns="dow", values="n").loc[["Morning", "Afternoon", "Evening"]]
ax.imshow(hm.values, cmap="OrRd", aspect="auto"); ax.set_xticks(range(7)); ax.set_xticklabels(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], fontsize=9); ax.set_yticks(range(3)); ax.set_yticklabels(hm.index)
for i in range(3):
    for j in range(7): ax.text(j, i, int(hm.values[i, j]), ha="center", va="center", fontsize=9)
ax.set_title("Room demand heat map (all time)", loc="left"); ax.spines[:].set_visible(False)
ax = fig.add_subplot(gs[2, 0]); ax.barh(rooms.room_number, rooms.n, color="#e08a1e")
for i, (n, cap) in enumerate(zip(rooms.n, rooms.capacity)): ax.text(n + 5, i, f"{n}  (seats {cap})", va="center", fontsize=8.5)
ax.set_title("Room popularity", loc="left"); ax.set_xlim(0, rooms.n.max() * 1.35)
ax = fig.add_subplot(gs[2, 1]); ax.barh([f"..{i[-6:]} {c[:4]}" for i, c in zip(topb.isbn, topb.category)][::-1], topb.n[::-1], color="#1f4e79"); ax.set_title("Top 10 borrowed books (ISBN tail)", loc="left"); ax.tick_params(axis="y", labelsize=8)
ax = fig.add_subplot(gs[2, 2]); order = ["0-30 d", "31-90 d", "90+ d"]; ax.bar(order, [ag.get(o, 0) for o in order], color=["#2e9e8f", "#e08a1e", "#c0392b"])
for i, o in enumerate(order): ax.text(i, ag.get(o, 0) + 4, ag.get(o, 0), ha="center")
ax.set_title("Open-loan ageing", loc="left")
fig.savefig(os.path.join(OUT, "operational_dashboard.jpg"), format="jpg", pil_kwargs={"quality": 92}); plt.close(fig)

# ------------------------------------------------------------------ EXCEL versions (native charts; department one has a dropdown)
def sheet_df(wb, name, df, hdr):
    ws = wb.add_worksheet(name); 
    for j, c in enumerate(df.columns): ws.write(0, j, c, hdr)
    for i, row in enumerate(df.itertuples(index=False), 1):
        for j, v in enumerate(row): ws.write(i, j, v)
    ws.set_column(0, len(df.columns) - 1, 18); return ws
H = lambda wb: wb.add_format({"bold": True, "bg_color": "#1f4e79", "font_color": "white", "border": 1})
T = lambda wb: wb.add_format({"bold": True, "font_size": 16, "font_color": "#1f4e79"})
def chart_line(wb, ws, name, cats, series, pos, title):
    ch = wb.add_chart({"type": "line"}); 
    for nm, ref, color in series: ch.add_series({"name": nm, "categories": cats, "values": ref, "line": {"color": color, "width": 2.25}})
    ch.set_title({"name": title}); ch.set_legend({"position": "bottom"}); ch.set_size({"width": 760, "height": 320}); ws.insert_chart(pos, ch)
# executive
wb = xlsxwriter.Workbook(os.path.join(OUT, "executive_dashboard.xlsx")); h = H(wb)
m2 = mp.reset_index(); m2.columns = ["Month", "Book Loan", "Digital Download", "Room Booking"]; share2 = share.rename(columns={"qtr": "Quarter", "pct": "Digital share %"}).round(1)
dws = wb.add_worksheet("Executive"); sheet_df(wb, "Data_Monthly", m2, h); sheet_df(wb, "Data_Departments", dp.reset_index().rename(columns={"dept": "Department"}), h); sheet_df(wb, "Data_DigitalShare", share2, h)
dws.write("A1", "Executive Dashboard - University Library Analytics", T(wb)); dws.write("A2", "Jan 2024 - Dec 2025. KPIs are live formulas over Data_Monthly.")
kf = wb.add_format({"bold": True, "font_size": 20, "align": "center", "border": 1}); kl = wb.add_format({"align": "center", "font_color": "#555"})
for i, (lab, f) in enumerate([("Total usage", "=SUM(Data_Monthly!B2:D25)"), ("Book loans", "=SUM(Data_Monthly!B2:B25)"), ("Digital downloads", "=SUM(Data_Monthly!C2:C25)"), ("Room bookings", "=SUM(Data_Monthly!D2:D25)")]):
    dws.write_formula(3, i * 3, f, kf); dws.write(4, i * 3, lab, kl)
chart_line(wb, dws, "m", "=Data_Monthly!$A$2:$A$25", [(c, f"=Data_Monthly!${col}$2:${col}$25", C[c]) for c, col in (("Book Loan", "B"), ("Digital Download", "C"), ("Room Booking", "D"))], "A7", "Monthly usage by service")
ch = wb.add_chart({"type": "bar"}); ch.add_series({"name": "Total usage", "categories": "=Data_Departments!$A$2:$A$7", "values": "=Data_Departments!$E$2:$E$7", "fill": {"color": "#1f4e79"}}); ch.set_title({"name": "Department ranking"}); ch.set_legend({"none": True}); ch.set_size({"width": 500, "height": 320}); dws.insert_chart("A24", ch)
ch = wb.add_chart({"type": "line"}); ch.add_series({"name": "Digital share %", "categories": "=Data_DigitalShare!$A$2:$A$9", "values": "=Data_DigitalShare!$B$2:$B$9", "line": {"color": "#2e9e8f", "width": 2.5}, "marker": {"type": "circle"}}); ch.set_title({"name": "Digital share of loans+downloads (%)"}); ch.set_legend({"none": True}); ch.set_size({"width": 500, "height": 320}); dws.insert_chart("H24", ch)
wb.close()
# department (interactive dropdown)
dd = q("""SELECT dep.department_name Department, d.yearmonth Month, u.usage_type UsageType, SUM(u.usage_units) Units FROM v_library_usage u JOIN dim_department dep ON dep.department_key=u.department_key JOIN dim_date d ON d.date_key=u.date_key WHERE u.department_key<>0 GROUP BY 1,2,3""")
wb = xlsxwriter.Workbook(os.path.join(OUT, "department_dashboard.xlsx")); h = H(wb); ws = wb.add_worksheet("Department"); sheet_df(wb, "Data", dd, h)
ws.write("A1", "Department Dashboard - pick a department in B3", T(wb)); ws.write("A3", "Department:", wb.add_format({"bold": True}))
depts = ["All departments"] + sorted(dd.Department.unique()); ws.write("B3", "All departments", wb.add_format({"bg_color": "#fff2cc", "border": 2, "bold": True}))
ws.data_validation("B3", {"validate": "list", "source": depts}); ws.set_column("A:A", 14); ws.set_column("B:E", 18)
for j, c in enumerate(["Month", "Book Loan", "Digital Download", "Room Booking"]): ws.write(4, j, c, h)
months = list(mp.index)
for i, mth in enumerate(months):
    r = 5 + i; ws.write(r, 0, mth)
    for j, ut in enumerate(["Book Loan", "Digital Download", "Room Booking"], 1):
        ws.write_formula(r, j, f'=SUMIFS(Data!$D:$D,Data!$B:$B,$A{r+1},Data!$C:$C,"{ut}",Data!$A:$A,IF($B$3="All departments","*",$B$3))', None, 0)
chart_line(wb, ws, "d", "=Department!$A$6:$A$29", [(c, f"=Department!${col}$6:${col}$29", C[c]) for c, col in (("Book Loan", "B"), ("Digital Download", "C"), ("Room Booking", "D"))], "G3", "Monthly usage for the selected department")
ws.write("A32", "Totals", wb.add_format({"bold": True}))
for j, col in enumerate("BCD", 1): ws.write_formula(31, j, f"=SUM({col}6:{col}29)", wb.add_format({"bold": True}))
wb.close()
# operational
wb = xlsxwriter.Workbook(os.path.join(OUT, "operational_dashboard.xlsx")); h = H(wb); ws = wb.add_worksheet("Operational")
dly = daily.reset_index().rename(columns={"dt": "Date"}); sheet_df(wb, "Data_Daily", dly, h); sheet_df(wb, "Data_Rooms", rooms.rename(columns={"room_number": "Room", "n": "Bookings", "capacity": "Capacity"}), h)
hm2 = hm.reset_index(); hm2.columns = ["Slot", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][:len(hm2.columns)]; sheet_df(wb, "Data_Heatmap", hm2, h)
ws.write("A1", "Operational Dashboard - last 30 days", T(wb)); ws.write("A2", f"Latest data day: {last}")
chart_line(wb, ws, "o", f"=Data_Daily!$A$2:$A${len(dly)+1}", [(c, f"=Data_Daily!${col}$2:${col}${len(dly)+1}", C[c]) for c, col in (("Book Loan", "B"), ("Digital Download", "C"), ("Room Booking", "D"))], "A4", "Daily activity (30 days)")
ch = wb.add_chart({"type": "bar"}); ch.add_series({"name": "Bookings", "categories": f"=Data_Rooms!$A$2:$A${len(rooms)+1}", "values": f"=Data_Rooms!$B$2:$B${len(rooms)+1}", "fill": {"color": "#e08a1e"}}); ch.set_title({"name": "Room popularity"}); ch.set_legend({"none": True}); ch.set_size({"width": 500, "height": 320}); ws.insert_chart("A22", ch)
ws.conditional_format  # heat map via conditional formatting on the data sheet
hws = wb.get_worksheet_by_name("Data_Heatmap"); hws.conditional_format(1, 1, 3, len(hm2.columns) - 1, {"type": "3_color_scale", "min_color": "#fff5eb", "mid_color": "#fdae6b", "max_color": "#d94801"})
ws.write("K4", "Room demand heat map is on sheet Data_Heatmap (colour scale).")
wb.close(); print("dashboards built", kpi)
