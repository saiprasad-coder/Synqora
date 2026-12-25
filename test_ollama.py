from ollama import chat

print("Connecting to Qwen2.5-Coder 7B...")

response = chat(
    model="qwen2.5-coder:7b",
    messages=[
        {
            "role": "user",
            "content": """
            Generate a PostgreSQL query to calculate total revenue
            from order_items.

            Columns: quantity, unit_price.
            Revenue = quantity * unit_price.

            Return only SQL.
            """
        }
    ]
)

print("\nGenerated SQL:")
print(response.message.content)