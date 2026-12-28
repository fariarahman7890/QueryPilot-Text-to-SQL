"""Constrained natural-language planner and SQLite sandbox."""
import json
import os
import sqlite3
import urllib.request
from pathlib import Path

TEMPLATES = {
 "revenue by region": "SELECT c.region, ROUND(SUM(s.revenue),2) AS revenue FROM sales s JOIN customers c ON s.customer_id=c.id GROUP BY c.region ORDER BY revenue DESC",
 "monthly revenue": "SELECT month, ROUND(SUM(revenue),2) AS revenue FROM sales GROUP BY month ORDER BY month",
 "top products": "SELECT product, ROUND(SUM(revenue),2) AS revenue FROM sales GROUP BY product ORDER BY revenue DESC",
 "customer segments": "SELECT segment, COUNT(*) AS customers FROM customers GROUP BY segment ORDER BY customers DESC",
 "total revenue": "SELECT ROUND(SUM(revenue),2) AS revenue FROM sales",
}
SCHEMA_HINT = "customers(id,region,segment); sales(id,customer_id,month,product,units,revenue). sales.customer_id references customers.id."
def plan(question, mode="template"):
    q=" ".join(question.lower().split())
    if mode=="template":
        for key,sql in TEMPLATES.items():
            if key in q:
                return sql
        raise ValueError("Try one of the supported questions: "+", ".join(TEMPLATES))
    if mode!="deepseek": raise ValueError("Unknown planning mode")
    token=os.environ.get("DEEPSEEK_API_KEY")
    if not token: raise ValueError("DEEPSEEK_API_KEY is not configured")
    body={"model":"deepseek-chat","temperature":0,"max_tokens":500,"messages":[
         {"role":"system","content":"Return only a single read-only SQLite SELECT query. No prose. Schema: "+SCHEMA_HINT},
         {"role":"user","content":question}]}
    req=urllib.request.Request("https://api.deepseek.com/chat/completions",data=json.dumps(body).encode(),
        headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req,timeout=15) as response:
            return json.load(response)["choices"][0]["message"]["content"].strip()
    except Exception as exc:
        raise ValueError("The optional remote planner is unavailable") from exc

def execute_readonly(path, sql, max_rows=100):
    if not isinstance(sql,str) or len(sql)>4000 or not sql.lstrip().lower().startswith(("select ","with ")):
        raise ValueError("Only a SELECT or read-only CTE is accepted")
    uri=Path(path).resolve().as_uri()+"?mode=ro"
    safe_functions={"sum","count","avg","min","max","round","coalesce","lower","upper","abs","strftime","date","length","substr","total","ifnull"}
    tables={"customers","sales"}
    def authorizer(action,arg1,arg2,*_):
        if action==sqlite3.SQLITE_SELECT: return sqlite3.SQLITE_OK
        if action==sqlite3.SQLITE_READ and arg1 in tables: return sqlite3.SQLITE_OK
        if action==sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() in safe_functions: return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    with sqlite3.connect(uri,uri=True) as db:
        db.execute("PRAGMA query_only=ON")
        db.set_authorizer(authorizer)
        ticks=0
        def progress():
            nonlocal ticks
            ticks+=1
            return ticks>200
        db.set_progress_handler(progress,1000)
        try:
            cursor=db.execute(sql)
            cols=[col[0] for col in cursor.description]
            result=cursor.fetchmany(max_rows+1)
            return {"columns":cols,"rows":[list(x) for x in result[:max_rows]],"truncated":len(result)>max_rows}
        except sqlite3.Error as exc:
            raise ValueError("Query rejected or invalid: "+str(exc)) from exc

