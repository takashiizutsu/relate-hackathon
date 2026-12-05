import subprocess
import json

DATABASE = "./pipeline.rl"

# Define pipeline tables and their implementation files
tasks = {
    "bronze_orders": "01_bronze_orders.py",
    "silver_orders": "02_silver_orders.py",
    "gold_daily_sales": "03_gold_daily_sales.sql",
    "gold_customer_sales": "04_gold_customer_sales.sql"
}

dependencies = [
    ("silver_orders", "bronze_orders"),
    ("gold_daily_sales", "silver_orders"),
    ("gold_customer_sales", "silver_orders")
]


def execute(query):
    subprocess.run(
        ["relate", "--database", DATABASE, query],
        check=True
    )


# Register tables, tasks, and implementation files
for name, filename in tasks.items():
    execute(f"""
    MERGE (t:Table {{name: {json.dumps(name)}}})
    MERGE (k:Task {{name: {json.dumps(name)}}})
    MERGE (f:File {{name: {json.dumps(filename)}}})
    MERGE (k)-[:WRITES_TO]->(t)
    MERGE (f)-[:IMPLEMENTS]->(k)
    """)


# Register table dependencies
for downstream, upstream in dependencies:
    execute(f"""
    MATCH (d:Table {{name: {json.dumps(downstream)}}})
    MATCH (u:Table {{name: {json.dumps(upstream)}}})
    MERGE (d)-[:DEPENDS_ON]->(u)
    """)

print("Relate graph initialization completed.")
