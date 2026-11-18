import os
import requests
import subprocess

# 1. Databricksから実行結果を取得
host = os.environ["DATABRICKS_HOST"]
token = os.environ["DATABRICKS_TOKEN"]

response = requests.get(
    f"{host}/api/2.2/jobs/runs/get",
    headers={"Authorization": f"Bearer {token}"},
    params={"run_id": 174841441222909},
    timeout=30,
)
response.raise_for_status()
run = response.json()

# 2. 各Taskの実行結果をRelateに登録
for task in run["tasks"]:
    name = task["task_key"]
    status = task["state"].get("result_state", "UNKNOWN")
    task_run_id = task["run_id"]

    query = f"""
    MERGE (t:Task {{name: '{name}'}})
    MERGE (r:TaskRun {{run_id: '{task_run_id}'}})
    SET r.status = '{status}'
    MERGE (r)-[:RUN_OF]->(t)
    """

    subprocess.run(
        ["relate", "--database", "./pipeline.rl", query],
        check=True,
    )

    print(f"{name}: {status}")

print("Databricksの実行結果をRelateに登録しました。")