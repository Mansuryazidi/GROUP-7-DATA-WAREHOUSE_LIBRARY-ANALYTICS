from pdfkit import *; from common import GROUP
d = Doc("/home/claude/Group04_LibraryDW/demo/Demo_Guide.pdf", "Live Demo Guide - University Library Analytics")
d.cover("Live Demo Guide", "A 5-minute practical demo, step by step, in simple English", [f"<b>{GROUP}</b>", "Script: demo/run_demo.py", "Works on any laptop with Python, pandas and openpyxl. No database server needed."])
d.h1("Before you start (2 minutes, do it before the class)")
d.bullets(["Unzip <b>Group04_LibraryDW.zip</b> on your laptop.", "Install the tools once: <font face='Courier'>pip install pandas openpyxl</font>", "Open a terminal in the <font face='Courier'>demo</font> folder and run <font face='Courier'>python run_demo.py --auto</font> once to test. You should see 'DEMO COMPLETE'.", "Open the three dashboard images in <font face='Courier'>06_Dashboards</font> in another window, ready to show at the end.", "Make the terminal text big (Ctrl and +) so the back of the room can read it."])
d.callout("To present, run <font face='Courier'>python run_demo.py</font> WITHOUT --auto. The program stops after each step and waits for you to press Enter, so you can talk first.")
d.h1("The demo: what to run and what to say")
rows = [["Step", "What appears on screen", "What to say (simple words)", "Time"],
 ["1 Messy data", "Department written as CS, CompSci, Computer Science; dates in 3 styles; rooms R101 / R-101", "\"These are the three original files. The same thing is written in many ways. A computer counts them as different things.\"", "40 s"],
 ["2 Run the ETL", "One command, then SUCCESS in under 1 second and the number of rows loaded", "\"One command collects, cleans and loads everything. What took the Director 15 hours takes about a second.\"", "30 s"],
 ["3 Proof it is clean", "6 clean departments; before/after table (19 to 6, 36 to 9, 11 to 3)", "\"19 ways of writing departments became 6. Every date now has one format.\"", "30 s"],
 ["4 Bad rows logged", "Table of rejected and fixed rows with a reason", "\"We never delete silently. Impossible rows, like a book returned before it was borrowed, are set aside with a reason.\"", "30 s"],
 ["5 Business questions", "Department ranking; digital share rising 77% to 91%", "\"Computer Science and Engineering use the library most. Digital use grows every quarter.\"", "40 s"],
 ["6 OLAP", "Year, then quarter, then month (drill-down); slice, dice, pivot tables", "\"Drill-down is zooming in: year, quarter, month. Slice is one period. Dice is several filters. Pivot is a comparison table.\"", "60 s"],
 ["7 Peak times", "Tuesday to Thursday afternoon on top; room R101 most booked", "\"Rooms are busiest Tuesday to Thursday afternoons. The small 4-seat rooms are in highest demand.\"", "30 s"],
 ["8 New data", "10 new loans + 5 bookings added; running again adds nothing", "\"When new data arrives we add only the new rows. Running it twice never creates duplicates.\"", "40 s"],
 ["9 Privacy", "Masked IDs like GRD-****-001 and scrambled codes", "\"Analysts never see real student IDs. We also never store names or phone numbers.\"", "30 s"],
 ["10 Backup test", "Backup, delete database, restore, IDENTICAL: True", "\"We destroyed the database on purpose and restored it. Everything came back identical.\"", "30 s"],
 ["Finish", "Show the 3 dashboards and the Excel drop-down", "\"Now the results in charts: executive, department and operational.\"", "60 s"]]
d.table(rows, [0.14, 0.3, 0.46, 0.1])
d.h1("Show the dashboards (last minute)")
d.bullets(["Open <b>executive_dashboard.jpg</b>: point to the 4 numbers on top, then the rising digital line.", "Open <b>department_dashboard.xlsx</b> in Excel: click the yellow cell and pick a department. The chart changes live. This is your 'interactive' moment.", "Open <b>operational_dashboard.jpg</b>: the red bar shows books not returned for 90+ days."])
d.h1("If something goes wrong")
d.table([["Problem", "Quick fix"], ["'python' not found", "try <font face='Courier'>python3 run_demo.py</font> or <font face='Courier'>py run_demo.py</font>"], ["ModuleNotFoundError: pandas", "<font face='Courier'>pip install pandas openpyxl</font>"], ["The script cannot find the files", "you must run it from inside the <font face='Courier'>demo</font> folder of the unzipped package"], ["Everything fails on the day", "show the saved output file demo_output_sample.txt and the dashboard images; explain the steps from this guide"]], [0.35, 0.65])
d.h1("Questions the class may ask during the demo")
d.table([["Question", "Short answer"], ["Why is it so fast?", "The practice data set is small (about 10,000 rows). With real data it still takes minutes, not weeks."], ["Is this real library data?", "No. It is practice data built to match the project brief, with the same problems. The same program works on the real files."], ["Does it use MySQL?", "The SQL scripts are for MySQL. For the demo we use SQLite, which needs no installation and gives the same results."], ["What happens to bad rows?", "They are logged in a table with the reason, so someone can correct them in the source."], ["How do you protect student privacy?", "Scrambled and masked IDs, roles, encryption, an audit log, and no names stored."]], [0.35, 0.65])
d.build()
