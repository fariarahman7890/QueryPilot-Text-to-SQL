import random
import sqlite3

SCHEMA = """
CREATE TABLE customers(id INTEGER PRIMARY KEY, region TEXT NOT NULL, segment TEXT NOT NULL);
CREATE TABLE sales(id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL REFERENCES customers(id),
 month TEXT NOT NULL, product TEXT NOT NULL, units INTEGER NOT NULL, revenue REAL NOT NULL);
CREATE INDEX idx_sales_month ON sales(month);
CREATE INDEX idx_sales_customer ON sales(customer_id);
"""
def build_db(path="analytics.db", seed=42):
    rng = random.Random(seed)
    with sqlite3.connect(path) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript("DROP TABLE IF EXISTS sales; DROP TABLE IF EXISTS customers;" + SCHEMA)
        db.executemany("INSERT INTO customers VALUES(?,?,?)",
            [(i,rng.choice(["North","South","East","West"]),rng.choice(["SMB","Enterprise"])) for i in range(1,121)])
        rows=[]
        for i in range(1,2401):
            units=rng.randint(1,20)
            rows.append((i,rng.randint(1,120),f"2026-{rng.randint(1,12):02d}",rng.choice(["Cloud","Analytics","Support"]),units,round(units*rng.uniform(25,150),2)))
        db.executemany("INSERT INTO sales VALUES(?,?,?,?,?,?)",rows)
    return path
