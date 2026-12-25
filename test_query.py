from sqlalchemy import text
from database.db import engine

query = text("""
    SELECT
        r.region_name,
        SUM(p.quantity_tons) AS total_production
    FROM production p
    JOIN plants pl ON p.plant_id = pl.plant_id
    JOIN regions r ON pl.region_id = r.region_id
    GROUP BY r.region_name
    ORDER BY total_production DESC;
""")

with engine.connect() as connection:
    results = connection.execute(query)

    print("\nProduction by Region:")
    for row in results:
        print(f"{row.region_name}: {row.total_production} tons")