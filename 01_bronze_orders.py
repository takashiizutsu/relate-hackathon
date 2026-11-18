# Databricks notebook source
from pyspark.sql import functions as F

# サンプル注文データ
data = [
    (1, 101, "2026-11-01", 120.0),
    (2, 102, "2026-11-01", 85.5),
    (3, 101, "2026-11-02", 200.0),
    (4, 103, "2026-11-02", 45.0),
    (5, 102, "2026-11-03", 150.0),
    (6, 104, "2026-11-03", 75.0),
    (7, 101, "2026-11-04", 300.0),
    (8, 103, "2026-11-04", 90.0),
    (9, 104, "2026-11-05", 110.0),
    (10, 102, "2026-11-05", 250.0)
]

columns = ["order_id", "customer_id", "order_date", "amount"]

df = spark.createDataFrame(data, columns)

# Bronzeテーブルに保存
df.write.mode("overwrite").saveAsTable(
    "workspace.relate_hackathon.bronze_orders"
)

# 保存したデータを確認
display(
    spark.table("workspace.relate_hackathon.bronze_orders")
)