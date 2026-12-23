
import ollama

MODEL_NAME = "qwen2.5-coder:7b"

DATABASE_SCHEMA = """
Database: PostgreSQL
Project: Synqora - Pulp and Paper Manufacturing Analytics

Table: regions
- region_id (INTEGER, PRIMARY KEY)
- region_name (VARCHAR)

Table: plants
- plant_id (INTEGER, PRIMARY KEY)
- plant_name (VARCHAR)
- region_id (INTEGER, FOREIGN KEY)
- location (VARCHAR)

Table: production
- production_id (INTEGER, PRIMARY KEY)
- plant_id (INTEGER, FOREIGN KEY)
- product_type (VARCHAR)
- quantity_tons (DECIMAL)
- produced_at (DATE)

Relationships:
- regions.region_id = plants.region_id
- plants.plant_id = production.plant_id

Business rules:
- Total production = SUM(production.quantity_tons)
- Regional production must be calculated by joining
  production -> plants -> regions.
- Product categories are Pulp, Paper, Board, and Tissue.
"""

def generate_sql(question: str, schema: str = DATABASE_SCHEMA) -> str:

    prompt = f"""
You are an expert PostgreSQL SQL developer for Synqora,
a pulp and paper manufacturing analytics system.

DATABASE SCHEMA:
{schema}

USER QUESTION:
{question}

STRICT RULES:
1. Generate only PostgreSQL SELECT queries.
2. Use ONLY the tables and columns in the schema.
3. Never use customers, products, orders, or order_items.
4. Use correct JOIN conditions from the schema.
5. Use quantity_tons for production calculations.
6. Use region_name for regional analysis.
7. Do not invent tables or columns.
8. Return only SQL. No Markdown or explanations.
9. Always use unique table aliases.
10. Use r for regions, pl for plants, and prod for production.
11. Never reuse an alias for multiple tables.
12. Join production and plants using:
    prod.plant_id = pl.plant_id
13. For monthly trends, group by year and month.
14. Do not add regional grouping unless the user asks for it.

SQL:
"""

    response = ollama.chat(
        model=MODEL_NAME,
        messages=[
            {"role": "user", "content": prompt}
        ],
        options={"temperature": 0}
    )

    sql = response["message"]["content"].strip()

    sql = sql.replace("```sql", "").replace("```", "").strip()

    return sql
