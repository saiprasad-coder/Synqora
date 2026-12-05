import ollama

MODEL_NAME = "qwen2.5-coder:7b"

DATABASE_SCHEMA = """
Database: PostgreSQL

Table: customers
- customer_id (INTEGER, PRIMARY KEY)
- customer_name (VARCHAR)
- email (VARCHAR)
- city (VARCHAR)

Table: products
- product_id (INTEGER, PRIMARY KEY)
- product_name (VARCHAR)
- category (VARCHAR)
- price (DECIMAL)

Table: orders
- order_id (INTEGER, PRIMARY KEY)
- customer_id (INTEGER, FOREIGN KEY)
- order_date (DATE)
- status (VARCHAR)

Table: order_items
- order_item_id (INTEGER, PRIMARY KEY)
- order_id (INTEGER, FOREIGN KEY)
- product_id (INTEGER, FOREIGN KEY)
- quantity (INTEGER)
- unit_price (DECIMAL)

Relationships:
- customers.customer_id = orders.customer_id
- orders.order_id = order_items.order_id
- products.product_id = order_items.product_id

Revenue calculation:
SUM(order_items.quantity * order_items.unit_price)
"""


def generate_sql(question: str, schema: str = DATABASE_SCHEMA) -> str:

    prompt = f"""
You are an expert PostgreSQL SQL developer.

Use ONLY the following database schema:

{schema}

User question:
{question}

Rules:
1. Generate PostgreSQL SELECT queries only.
2. Use only the provided tables and columns.
3. Use correct JOIN conditions.
4. Calculate revenue using quantity * unit_price.
5. Return only SQL without Markdown or explanations.

SQL:
"""

    response = ollama.chat(
        model=MODEL_NAME,
        messages=[
            {"role": "user", "content": prompt}
        ]
    )

    sql = response["message"]["content"].strip()

    sql = sql.replace("```sql", "").replace("```", "").strip()

    return sql