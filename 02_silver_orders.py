# Databricks notebook source
raise RuntimeError("Simulated pipeline failure")
from pyspark.sql import functions as F

# Bronzeテーブルを読み込む
df = spark.table(
    "workspace.relate_hackathon.bronze_orders"
)

# データを整える
silver_df = (
    df
    .withColumn("order_date", F.to_date("order_date"))
    .withColumn("amount", F.col("amount").cast("double"))
    .filter(F.col("order_id").isNotNull())
    .filter(F.col("amount").isNotNull())
)

# Silverテーブルに保存
silver_df.write.mode("overwrite").saveAsTable(
    "workspace.relate_hackathon.silver_orders"
)

# 結果を確認
display(silver_df)