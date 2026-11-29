"""
make_db.py – Creates company.db with a production table and 24 sample rows.
Run once: python make_db.py
"""

import sqlite3

ROWS = [
    # (region, quarter, product, tons)
    ("Southern", "Q1", "Pulp",  1200),
    ("Southern", "Q1", "Paper",  800),
    ("Southern", "Q2", "Pulp",  1500),
    ("Southern", "Q2", "Paper",  900),
    ("Southern", "Q3", "Pulp",  1350),
    ("Southern", "Q3", "Paper",  750),
    ("Southern", "Q4", "Pulp",  1100),
    ("Southern", "Q4", "Paper",  600),
    ("Northern", "Q1", "Pulp",  1050),
    ("Northern", "Q1", "Paper",  700),
    ("Northern", "Q2", "Pulp",  1400),
    ("Northern", "Q2", "Paper",  850),
    ("Northern", "Q3", "Pulp",  1250),
    ("Northern", "Q3", "Paper",  780),
    ("Northern", "Q4", "Pulp",  1000),
    ("Northern", "Q4", "Paper",  650),
    ("Eastern",  "Q1", "Pulp",   980),
    ("Eastern",  "Q2", "Pulp",  1100),
    ("Eastern",  "Q3", "Paper",  500),
    ("Eastern",  "Q4", "Paper",  450),
    ("Western",  "Q1", "Pulp",  1300),
    ("Western",  "Q2", "Paper",  720),
    ("Western",  "Q3", "Pulp",  1150),
    ("Western",  "Q4", "Paper",  680),
]

def main():
    con = sqlite3.connect("company.db")
    cur = con.cursor()
    cur.execute("DROP TABLE IF EXISTS production")
    cur.execute("""
        CREATE TABLE production (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            region  TEXT NOT NULL,
            quarter TEXT NOT NULL,
            product TEXT NOT NULL,
            tons    INTEGER NOT NULL
        )
    """)
    cur.executemany(
        "INSERT INTO production (region, quarter, product, tons) VALUES (?, ?, ?, ?)",
        ROWS,
    )
    con.commit()
    con.close()
    print(f"company.db created with {len(ROWS)} rows in the 'production' table.")

if __name__ == "__main__":
    main()
