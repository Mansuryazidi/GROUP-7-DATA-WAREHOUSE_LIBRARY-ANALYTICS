from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from PIL import Image
from common import *
NAVY=RGBColor(0x1f,0x4e,0x79); TEAL=RGBColor(0x2e,0x9e,0x8f); ORANGE=RGBColor(0xe0,0x8a,0x1e); INK=RGBColor(0x22,0x22,0x22); WHITE=RGBColor(255,255,255); SOFT=RGBColor(0xee,0xf3,0xf8)
pr=Presentation(); pr.slide_width,pr.slide_height=Inches(13.333),Inches(7.5); blank=pr.slide_layouts[6]
def rect(s,x,y,w,h,fill,shape=MSO_SHAPE.RECTANGLE):
    r=s.shapes.add_shape(shape,Inches(x),Inches(y),Inches(w),Inches(h)); r.fill.solid(); r.fill.fore_color.rgb=fill; r.line.fill.background(); return r
def text(s,x,y,w,h,lines,size=22,bold=False,color=INK,gap=10):
    tf=s.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h)).text_frame; tf.word_wrap=True
    for i,l in enumerate(lines if isinstance(lines,list) else [lines]):
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph(); p.text=l; p.font.size=Pt(size); p.font.bold=bold; p.font.color.rgb=color; p.space_after=Pt(gap)
def pic(s,path,x,y,mw,mh):
    w,h=Image.open(path).size; sc=min(mw/w,mh/h); s.shapes.add_picture(path,Inches(x),Inches(y),Inches(w*sc),Inches(h*sc))
n=[0]
def base(title,notes):
    s=pr.slides.add_slide(blank); n[0]+=1; rect(s,0,0,13.333,1.1,NAVY); text(s,0.6,0.18,12,0.8,title,34,True,WHITE)
    text(s,12.3,7.0,0.9,0.4,str(n[0]),12,False,RGBColor(0x88,0x88,0x88)); s.notes_slide.notes_text_frame.text=notes; return s
def bullets(s,items,x=0.7,y=1.5,w=12,size=24):
    for i,it in enumerate(items):
        rect(s,x,y+i*1.0+0.12,0.18,0.18,TEAL,MSO_SHAPE.OVAL); text(s,x+0.35,y+i*1.0-0.05,w-0.4,0.9,it,size)
def card(s,x,y,w,h,head,body,color=NAVY):
    rect(s,x,y,w,h,SOFT); rect(s,x,y,w,0.09,color); text(s,x+0.2,y+0.2,w-0.4,0.6,head,22,True,color); text(s,x+0.2,y+0.9,w-0.4,h-1,body,18)
def dash(title,img,points,notes):
    s=base(title,notes); pic(s,os.path.join(ROOT,"06_Dashboards",img),0.4,1.35,8.6,5.8)
    rect(s,9.2,1.35,3.8,5.6,SOFT); text(s,9.4,1.5,3.4,0.5,"What to notice",20,True,TEAL)
    text(s,9.4,2.1,3.4,4.8,["• "+p for p in points],18,gap=14)
# 1 title
s=pr.slides.add_slide(blank); n[0]+=1; rect(s,0,0,13.333,7.5,NAVY); rect(s,0.9,3.55,2.2,0.07,ORANGE)
text(s,0.9,1.7,11.5,1.5,"University Library Analytics",54,True,WHITE); text(s,0.9,3.8,11.5,1,"One clean place for all library data",28,False,RGBColor(0xcf,0xe3,0xf3))
text(s,0.9,5.3,11.5,1.4,["Group 3  |  Data Mining and Data Warehousing (FA1)","Rwanda Polytechnic, Huye College  |  8 December 2026"],18,False,RGBColor(0xcf,0xe3,0xf3))
s.notes_slide.notes_text_frame.text="Greet the class, say your group number and the project name. Say that the numbers in the charts come from practice data we generated to match the brief."
# 2 team
s=base("Our team (Group 3)","Introduce each member by name. Each person says one sentence about the part they worked on.")
names=["UMUGWANEZA Fabiola","ZAYID Yusufu","ISHIMWE Aime","NSHUTI NTIGURIRWA Albert","KAYIHANGWE Allen","HABIMANA Phocus","UMUTONI Josiane"]
for i,nm in enumerate(names):
    col,row=i%2,i//2; x=0.8+col*6.1; y=1.5+row*1.35; rect(s,x,y,5.7,1.1,SOFT); rect(s,x,y,0.12,1.1,TEAL if i%2==0 else ORANGE)
    text(s,x+0.35,y+0.1,0.8,0.8,str(i+1),30,True,NAVY); text(s,x+1.1,y+0.28,4.5,0.8,nm,22,True)
# 3 problem
s=base("The problem","Explain it like a story: the Director has three messy files and spends days joining them by hand.")
bullets(s,["The library keeps data in 3 different places","The Director joins them by hand: 15+ hours every month","Reports take 3+ weeks and often disagree","No history, no live charts, many typing mistakes"],y=1.6)
text(s,0.7,5.8,12,1,"The Library Committee cannot easily answer: Who uses the library? When? Are e-books replacing paper books?",22,True,NAVY)
# 4 what we built
s=base("What we built","One sentence: we copy the three sources into one clean database and show the results in dashboards.")
pic(s,os.path.join(IMG,"architecture.png"),0.5,1.3,8.3,5.3)
rect(s,9.0,1.5,4.0,5.0,SOFT); text(s,9.2,1.6,3.6,4.8,["Step 1: collect the 3 sources","Step 2: clean the data","Step 3: store it in one data warehouse","Step 4: show it in dashboards","Security and backups protect it"],20,gap=16)
# 5 sources
s=base("Where the data comes from","Three systems, three formats. Point out that each one writes dates and names differently.")
card(s,0.6,1.6,3.9,4.6,"1. Book lending","MySQL database\n\nWho borrowed which book, the checkout date and the return date.",NAVY)
card(s,4.7,1.6,3.9,4.6,"2. Digital downloads","Excel file (3 sheets)\n\nE-book and journal downloads, by user type and faculty.",TEAL)
card(s,8.8,1.6,3.9,4.6,"3. Study rooms","CSV export\n\nRoom bookings with room, day, time slot, purpose and length.",ORANGE)
# 6 design
s=base("How we designed the database","Tables have two kinds: fact tables (events like a loan) and dimension tables (details like date or department). Shared dimensions let us compare loans, downloads and bookings together.")
pic(s,os.path.join(IMG,"galaxy_schema.png"),0.4,1.3,8.4,5.6)
rect(s,9.0,1.5,4.0,5.2,SOFT); text(s,9.2,1.6,3.6,5,["3 fact tables: loans, downloads, room bookings","Shared tables: date, department, student","Simple 'star' shape: easy and fast to query","We chose the Kimball way: build quickly, connect through shared tables"],18,gap=14)
# 7 ETL
s=base("How the data is cleaned and loaded (ETL)","ETL means Extract, Transform, Load. We copy the raw data first, then fix it step by step. Bad rows are set aside with a reason, not deleted silently.")
pic(s,os.path.join(IMG,"etl_flow.png"),0.4,1.25,7.6,5.9)
rect(s,8.2,1.5,4.8,5.2,SOFT); text(s,8.4,1.6,4.4,5,["1. Copy raw data into staging tables","2. Fix dates, names and numbers","3. Check for impossible values","4. Remove duplicates","5. Load into the warehouse","Every rejected row is logged with a reason"],19,gap=14)
# 8 messy
s=base("What was messy and how we fixed it","These are real numbers from our run. Duplicates and impossible rows were removed or set aside and logged.")
dups=met('book_transactions','exact_duplicates')+met('book_transactions','logical_duplicates')+met('room_bookings','exact_duplicates')+met('room_bookings','logical_duplicates')
nonIso=met('book_transactions','non_iso_checkout_dates')+met('digital_usage','non_iso_dates')+met('room_bookings','non_iso_dates')
rows=[("Department names",f"{met('book_transactions','department_distinct_spellings')} spellings","6 names"),("Room numbers",f"{met('room_bookings','room_distinct_spellings')} spellings","9 rooms"),("Time slots",f"{met('room_bookings','timeslot_distinct_spellings')} spellings","3 blocks"),("Dates in other formats",f"{nonIso:,}","all YYYY-MM-DD"),("Duplicate records",f"{dups}","removed")]
rect(s,0.7,1.4,12,0.6,NAVY)
for j,h in enumerate(["What","Before","After"]): text(s,0.9+j*4.1,1.45,3.8,0.5,h,20,True,WHITE)
for i,(a,b,c) in enumerate(rows):
    y=2.1+i*0.82; rect(s,0.7,y,12,0.74,SOFT if i%2==0 else WHITE)
    for j,v in enumerate([a,b,c]): text(s,0.9+j*4.1,y+0.12,3.8,0.5,v,20,j==2)
text(s,0.7,6.3,12,0.8,"Missing values are marked, not invented (for example, books not yet returned).",20,True,NAVY)
# 9 questions
s=base("Questions we can answer (OLAP)","OLAP just means looking at the same data from different angles. Show one example of each angle if you can.")
items=[("Drill-down","Year → quarter → month → day"),("Roll-up","Days → weeks → months"),("Slice","Look at one period, like Q1 2024"),("Dice","Several filters: Engineering, March, downloads"),("Pivot","A table comparing departments and resource types")]
for i,(h,b) in enumerate(items):
    x=0.6+(i%3)*4.15; y=1.5+(i//3)*2.75; card(s,x,y,3.95,2.5,h,b,[NAVY,TEAL,ORANGE,NAVY,TEAL][i])
rect(s,8.9,4.25,3.95,2.5,NAVY); text(s,9.1,4.4,3.6,2.3,["Plus 13 more business questions answered with SQL","(top books, busiest rooms, forecast, unusual days)"],19,False,WHITE)
# 10-12 dashboards
q16=RES["Q16"]; q2=RES["Q02"]
dash("Dashboard 1: Executive (for the Director)","executive_dashboard.jpg",[f"Total use: {int(RES['Q06a'].total_usage.sum()):,} loans, downloads and bookings in 2 years",f"Digital share grew from {q16.digital_share_pct.iloc[0]:.0f}% to {q16.digital_share_pct.iloc[-1]:.0f}%",f"{q2.department_name.iloc[0]} and {q2.department_name.iloc[1]} use the library most","Use goes up in teaching months and down in holidays"],"Executive dashboard: the big picture. Read the tiles first, then the trend line, then the department ranking.")
dash("Dashboard 2: Department","department_dashboard.jpg",["Bars show how each department uses books, downloads and rooms","The colour grid shows busy quarters (darker = busier)","Some departments keep books longer than others","In Excel, pick a department from the drop-down"],"Department dashboard: compare academic units. Demo the drop-down in department_dashboard.xlsx if possible.")
dash("Dashboard 3: Operational (for daily work)","operational_dashboard.jpg",["Many books are still not returned after 90+ days","Rooms are busiest Tuesday to Thursday afternoon","Small 4-seat rooms are booked the most","The line shows the last 30 days of activity"],"Operational dashboard: helps staff decide what to do today, like chasing late books and planning room hours.")
# 13 security
s=base("Keeping student data safe","Answer the likely question: how do you protect student privacy? Student IDs are scrambled, and each user type sees only what they need.")
card(s,0.6,1.5,3.9,2.4,"Roles","Admin, ETL, analyst (read only), department head (own department only)",NAVY)
card(s,4.7,1.5,3.9,2.4,"Hidden IDs","Student IDs are scrambled and shown like STU-****-017",TEAL)
card(s,8.8,1.5,3.9,2.4,"Encryption","Data is protected while stored and while travelling",ORANGE)
card(s,0.6,4.2,3.9,2.4,"Audit log","Changes and report views are recorded",TEAL)
card(s,4.7,4.2,3.9,2.4,"No extra data","We never store names, phone numbers, grades or salaries",NAVY)
card(s,8.8,4.2,3.9,2.4,"Checked data","Bad rows are set aside before they reach reports",ORANGE)
# 14 backup
s=base("Backups and growing in the future","Say honestly that the restore test was done on our practice database and the plan must be rehearsed on MySQL.")
bullets(s,["Weekly full backup, daily and 30-minute extra backups","Goal: lose at most 30 minutes of data, recover in under 1 hour",f"Our restore test: data matched exactly after recovery ({BK['tables_checked']} tables checked)","New library branch? Add one new table, nothing is rebuilt","More data? Split big tables by year"],y=1.5,size=23)
# 15 end
s=pr.slides.add_slide(blank); n[0]+=1; rect(s,0,0,13.333,7.5,NAVY)
text(s,0.9,0.9,11.5,1,"Summary",44,True,WHITE)
text(s,0.9,2.1,11.5,3,["• 3 messy sources are now 1 clean data warehouse","• Reports that took weeks can be ready in minutes","• 3 dashboards answer the Library Committee's questions","• Student data is protected and backed up"],26,False,RGBColor(0xdf,0xec,0xf7),gap=14)
text(s,0.9,5.8,11.5,1,"Thank you! Any questions?   Group 3",32,True,ORANGE)
s.notes_slide.notes_text_frame.text="Repeat the four points, thank the class, invite questions."
out="/mnt/user-data/outputs/Group3_Library_Presentation.pptx"; pr.save(out); print(len(pr.slides),"slides")
