from database.db import test_connection

if test_connection():
    print("SUCCESS: Synqora connected to PostgreSQL!")
else:
    print("FAILED: Could not connect to PostgreSQL.")