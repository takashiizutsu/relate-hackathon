import os
import requests
import subprocess
import json
import argparse

host = os.environ["DATABRICKS_HOST"]
token = os.environ["DATABRICKS_TOKEN"]
job_id = 20033385313031

headers = {"Authorization": f"Bearer {token}"}


# Receive the selected job run ID
parser = argparse.ArgumentParser()
parser.add_argument("--run-id", type=int, required=True)
args = parser.parse_args()

run_id = args.run_id

print(f"Selected Run ID: {run_id}")


# 1. Retrieve detailed run information
response = requests.get(
    f"{host}/api/2.2/jobs/runs/get",
    headers=headers,
    params={"run_id": run_id},
    timeout=30
)
response.raise_for_status()

run = response.json()


# Verify that the selected run belongs to the expected job
if run.get("job_id") != job_id:
    raise RuntimeError("The selected run belongs to a different job.")


# Verify that the selected run has completed
if not run.get("state", {}).get("result_state"):
    raise RuntimeError("The selected run has not completed.")


# 2. Register task execution results in Relate
for task in run["tasks"]:

    name = task["task_key"]
    status = task["state"].get("result_state", "UNKNOWN")
    task_run_id = str(task["run_id"])

    # Retrieve the error message for failed tasks
    error_message = ""

    if status == "FAILED":
        output = requests.get(
            f"{host}/api/2.2/jobs/runs/get-output",
            headers=headers,
            params={"run_id": task_run_id},
            timeout=30
        )
        output.raise_for_status()
        error_message = output.json().get("error", "")

    # Retrieve the actual Git commit
    commit_sha = (
        task.get("git_source", {})
        .get("git_snapshot", {})
        .get("used_commit")
    )

    query = f"""
    MERGE (t:Task {{name: {json.dumps(name)}}})
    MERGE (r:TaskRun {{run_id: {json.dumps(task_run_id)}}})
    SET r.status = {json.dumps(status)}
    SET r.error_message = {json.dumps(error_message)}
    SET r.job_run_id = {json.dumps(str(run_id))}
    MERGE (r)-[:RUN_OF]->(t)
    """

    # 3. Link the task run to the actual Git commit
    if commit_sha:
        query += f"""
        MERGE (c:Commit {{sha: {json.dumps(commit_sha)}}})
        MERGE (r)-[:USED_COMMIT]->(c)
        """

    subprocess.run(
        ["relate", "--database", "./pipeline.rl", query],
        check=True
    )

    short_sha = commit_sha[:7] if commit_sha else "N/A"

    print(f"{name}: {status} | Commit: {short_sha}")

print("Databricks synchronization completed.")