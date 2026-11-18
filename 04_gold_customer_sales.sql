-- Databricks notebook source
CREATE OR REPLACE TABLE
    workspace.relate_hackathon.gold_customer_sales
AS
SELECT
    customer_id,
    SUM(amount) AS total_sales
FROM workspace.relate_hackathon.silver_orders
GROUP BY customer_id;

-- COMMAND ----------

SELECT *
FROM workspace.relate_hackathon.gold_customer_sales
ORDER BY customer_id;