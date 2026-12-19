from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from common import *
NAVY, TEAL, GREY = RGBColor(0x1f,0x4e,0x79), RGBColor(0x2e,0x9e,0x8f), RGBColor(0x55,0x55,0x55)
pr = Presentation(); pr.slide_width, pr.slide_height = Inches(13.333), Inches(7.5); blank = pr.slide_layouts[6]
def tb(s, x, y, w, h, text, size=18, bold=False, color=RGBColor(0x22,0x22,0x22)):
    t = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame; t.word_wrap = True
    for i, line in enumerate(text if isinstance(text, list) else [text]):
        p = t.paragraphs[0] if i == 0 else t.add_paragraph(); p.text = line; p.font.size = Pt(size); p.font.bold = bold; p.font.color.rgb = color; p.space_after = Pt(8)
    return t
def slide(title, notes="", bullets=None, img=None, imgw=None, bsize=24):
    s = pr.slides.add_slide(blank); bar = s.shapes.add_shape(1, 0, 0, pr.slide_width, Inches(0.12)); bar.fill.solid(); bar.fill.fore_color.rgb = NAVY; bar.line.fill.background()
    tb(s, 0.6, 0.35, 12, 0.9, title, 30, True, NAVY)
    if bullets: tb(s, 0.7, 1.4, 5.6 if img else 12, 5.5, ["• " + b for b in bullets], bsize)
    if img:
        from PIL import Image; w, h = Image.open(img).size; mw, mh = (6.4 if bullets else 12.1), 5.7; sc = min(mw / (w/100), mh / (h/100)); iw, ih = w/100*sc, h/100*sc
        s.shapes.add_picture(img, Inches((6.6 if bullets else 0.6)), Inches(1.4), Inches(iw), Inches(ih))
    s.notes_slide.notes_text_frame.text = notes; return s
s = pr.slides.add_slide(blank); bg = s.shapes.add_shape(1, 0, 0, pr.slide_width, pr.slide_height); bg.fill.solid(); bg.fill.fore_color.rgb = NAVY; bg.line.fill.background()
tb(s, 0.9, 2.3, 11.5, 1.2, "University Library Analytics", 48, True, RGBColor(255,255,255)); tb(s, 0.9, 3.5, 11.5, 1, "Data Warehouse for three legacy library systems", 26, False, RGBColor(0xcf,0xe3,0xf3))
tb(s, 0.9, 5.2, 11.5, 1, [f"{GROUP}  |  FA1 Data Mining and Data Warehousing", "Rwanda Polytechnic, Huye College  |  8 December 2026"], 16, False, RGBColor(0xcf,0xe3,0xf3))
s.notes_slide.notes_text_frame.text = "Introduce the team and the three roles. Say up front that figures come from a synthetic data set built to match the brief (replace with real exports if provided)."
slide("The problem", "15+ hours a month, 3+ weeks to report, contradictory numbers. Three systems, three formats.", ["Three disconnected systems: MySQL lending, Excel digital usage, CSV room bookings", "Director combines them by hand: 15+ hours monthly", "Reports take 3+ weeks and contradict each other", "No history, no dashboards, manual-entry errors", "Committee cannot answer: who uses the library, when, and is digital replacing print?"])
slide("Our solution at a glance", "Walk the tiers left to right. Stress staging and the cross-cutting security.", img=os.path.join(IMG, "architecture.png"))
slide("Design decisions", "Kimball bottom-up, galaxy of stars, ETL with raw staging.", ["Kimball bottom-up: deliver value fast, integrate via conformed dimensions", "Galaxy schema: 3 facts (loans, downloads, bookings) with different grains", "Shared dimensions: date, department, student", "Star not snowflake: tiny dimensions, one-hop joins, BI-friendly", "ETL with raw staging: re-runnable, auditable, bad rows quarantined"])
slide("Dimensional model", "Explain grain of each fact and why key 0 = Unknown.", img=os.path.join(IMG, "galaxy_schema.png"))
slide("ETL pipeline", "Failure handling: quarantine, rollback, idempotent re-run, watermark only on success.", img=os.path.join(IMG, "etl_flow.png"))
rows = [("Department spellings", f"{met('book_transactions','department_distinct_spellings')} -> 6"), ("Room spellings", f"{met('room_bookings','room_distinct_spellings')} -> 9"), ("Time-slot spellings", f"{met('room_bookings','timeslot_distinct_spellings')} -> 3"),
        ("Non-ISO dates fixed", f"{met('book_transactions','non_iso_checkout_dates')+met('digital_usage','non_iso_dates')+met('room_bookings','non_iso_dates'):,}"), ("Duplicates removed", str(met('book_transactions','exact_duplicates')+met('book_transactions','logical_duplicates')+met('room_bookings','exact_duplicates')+met('room_bookings','logical_duplicates'))),
        ("Rows quarantined", str(sum(met(x,'rows_rejected') for x in ['book_transactions','digital_usage','room_bookings'])))]
slide("Data quality: before and after", "Every dropped row has a logged reason. Missing values are flagged, not invented.", [f"{a}: {b}" for a, b in rows] + ["Missing values flagged, never imputed"])
slide("OLAP operations", "Show live: drill-down, roll-up, slice, dice, pivot on the SQL queries (Q06-Q10).", ["Drill-down: year > quarter > month > day (Q06)", "Roll-up: daily bookings > week > month > year (Q07)", "Slice: Q1 2024 only (Q08)", "Dice: Engineering, March 2025, by user type x resource (Q09)", "Pivot: resource types across departments (Q10)", "olap_cube_usage = pre-aggregated cube"])
slide("Executive dashboard", "Digital share rising, department ranking, calendar seasonality.", img=os.path.join(ROOT, "06_Dashboards", "executive_dashboard.jpg"))
slide("Department dashboard", "Demo the dropdown in the Excel version.", img=os.path.join(ROOT, "06_Dashboards", "department_dashboard.jpg"))
slide("Operational dashboard", "Open loans over 90 days, room heat map.", img=os.path.join(ROOT, "06_Dashboards", "operational_dashboard.jpg"))
q16 = RES["Q16"]; q2 = RES["Q02"]
slide("Insights (synthetic data)", "Be explicit that figures are indicative because data is synthetic.", [f"Digital share {q16.digital_share_pct.iloc[0]:.0f}% -> {q16.digital_share_pct.iloc[-1]:.0f}% over 8 quarters; loans trend down", f"{q2.department_name.iloc[0]} and {q2.department_name.iloc[1]} = {q2.pct_of_total.iloc[0]+q2.pct_of_total.iloc[1]:.0f}% of usage", "Rooms peak Tue-Thu afternoon; small rooms most requested", "Most unreturned loans are over 90 days old: probable losses", "A few single records show 1,000+ downloads: flagged outliers", f"Department-month correlation of loans vs journal downloads: r = {RES['Q11'].pearson_r.iloc[0]}"])
slide("Security and privacy", "Answer 'how do you ensure student privacy' here.", ["RBAC: admin, ETL, analyst (read-only), department head (own rows)", "StudentID pseudonymised (salted SHA-256) and masked; vault admin-only", "TLS in transit, tablespace encryption at rest", "Audit log: changes, report reads, ETL runs", "No names, contacts, grades or salaries stored"])
slide("Backup, recovery, scalability", "RPO 30 min, RTO < 1 hour targets; drill proved the procedure.", ["Weekly full, daily differential, 30-minute incremental, off-site encrypted copy", "RPO 30 min, RTO under 1 hour (targets)", f"Restore drill: identical counts and checksums on 6 tables ({BK['restore_seconds']} s restore on reference DB)", "New branch = add dim_branch; partition facts by year at scale", f"Incremental load tested: +{INC['expected']['new_loans']} loans, +{INC['expected']['new_bookings']} bookings, repeat run adds 0"])
slide("Results and next steps", "Close with value delivered and honest limitations.", ["15+ hours manual work replaced by an automatic load (seconds on reference data)", "All 13 required and bonus questions plus 3 extras answered with SQL", "Next: run on real exports, test security scripts on MySQL 8, add seasonality to forecast", "Thank you - questions?"])
pr.save(os.path.join(ROOT, "02_Final_Presentation.pptx")); print("slides", len(pr.slides))
