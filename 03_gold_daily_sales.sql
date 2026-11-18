-- Databricks notebook source
CREATE OR REPLACE TABLE
    workspace.relate_hackathon.gold_daily_sales
AS
SELECT
    order_date,
    SUM(amount) AS total_sales
FROM workspace.relate_hackathon.silver_orders
GROUP BY order_date
ORDER BY order_date;

-- COMMAND ----------

SELECT *
FROM workspace.relate_hackathon.gold_daily_sales
ORDER BY order_date;