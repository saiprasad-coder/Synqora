from sqlalchemy import text
from database.db import engine

with engine.connect() as connection:
    result = connection.execute(text("""
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'public'
        ORDER BY table_name;
    """))

    print("Synqora database tables:")
    for row in result:
        print("-", row[0])