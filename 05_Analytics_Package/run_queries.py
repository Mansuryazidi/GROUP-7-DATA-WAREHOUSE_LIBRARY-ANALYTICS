"""Runs every block of business_queries.sql against the warehouse and writes query_results.xlsx."""
import re, sqlite3, math, os, sys, json
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "..", "04_ETL_Files", "library_dw.sqlite")
con = sqlite3.connect(DB); con.create_function("SQRT", 1, lambda x: math.sqrt(x) if x is not None and x >= 0 else None)
text = open(os.path.join(HERE, "business_queries.sql")).read()
blocks = re.split(r"^-- \[(Q\d+\w?)\] ", text, flags=re.M)[1:]
results = {}
with pd.ExcelWriter(os.path.join(HERE, "query_results.xlsx"), engine="xlsxwriter") as xw:
    idx = []
    for qid, body in zip(blocks[::2], blocks[1::2]):
        title = body.split("\n", 1)[0].strip()
        sql = body.split("\n", 1)[1]
        df = pd.read_sql(sql, con); results[qid] = df
        df.to_excel(xw, sheet_name=qid, startrow=3, index=False)
        ws = xw.sheets[qid]; wb = xw.book
        ws.write(0, 0, f"{qid}  {title}", wb.add_format({"bold": True, "font_size": 12}))
        ws.write(1, 0, f"{len(df)} row(s)", wb.add_format({"italic": True, "font_color": "#666666"}))
        for i, c in enumerate(df.columns): ws.set_column(i, i, max(12, min(34, len(str(c)) + 4, 40)))
        ws.freeze_panes(4, 0)
        idx.append((qid, title, len(df)))
    ix = pd.DataFrame(idx, columns=["Query", "Description", "Rows"]); ix.to_excel(xw, sheet_name="Index", index=False)
    xw.sheets["Index"].set_column(0, 0, 8); xw.sheets["Index"].set_column(1, 1, 110)
    xw.book.worksheets_objs.insert(0, xw.book.worksheets_objs.pop())   # move Index first
pd.to_pickle(results, os.path.join(HERE, "_results.pkl"))
for q, df in results.items(): print("\n==", q, len(df)); print(df.head(6).to_string(index=False))
