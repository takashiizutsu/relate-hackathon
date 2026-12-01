
import os
import requests
import subprocess
import json

REPO = "takashiizutsu/relate-hackathon"
API_URL = f"https://api.github.com/repos/{REPO}"
DATABASE = "./pipeline.rl"
JOB_ID = 20033385313031

# Retrieve the latest completed Databricks job run
response = requests.get(
    f"{os.environ['DATABRICKS_HOST']}/api/2.2/jobs/runs/list",
    headers={
        "Authorization": f"Bearer {os.environ['DATABRICKS_TOKEN']}"
    },
    params={
        "job_id": JOB_ID,
        "completed_only": "true",
        "limit": 1
    },
    timeout=30
)
response.raise_for_status()

runs = response.json().get("runs", [])
if not runs:
    raise RuntimeError("No completed runs found.")

run_id = str(runs[0]["run_id"])

# Retrieve the actual commits used by the job run
query = f"""
MATCH (r:TaskRun {{job_run_id: '{run_id}'}})
      -[:USED_COMMIT]->(c:Commit)
RETURN DISTINCT c.sha AS sha
"""

result = subprocess.run(
    [
        "relate",
        "--database", DATABASE,
        "--read-only",
        "--mode", "json",
        query
    ],
    capture_output=True,
    encoding="utf-8",
    check=True
)

commits = json.loads(result.stdout)["data"]

if not commits:
    raise RuntimeError("No commits found. Run sync_databricks.py first.")

# Retrieve and register each actual Git commit
for commit in commits:
    sha = commit["sha"]

    response = requests.get(
        f"{API_URL}/commits/{sha}",
        timeout=30
    )
    response.raise_for_status()

    data = response.json()
    message = data["commit"]["message"]

    print(f"Synchronizing commit: {sha[:7]}")

    for file in data["files"]:
        filename = file["filename"]
        patch = file.get("patch") or ""

        query = f"""
        MERGE (c:Commit {{sha: {json.dumps(sha)}}})
        SET c.message = {json.dumps(message)}
        MERGE (f:File {{name: {json.dumps(filename)}}})
        MERGE (c)-[ch:CHANGES]->(f)
        SET ch.patch = {json.dumps(patch, ensure_ascii=False)}
        """

        subprocess.run(
            ["relate", "--database", DATABASE, query],
            check=True
        )

        print(f"Registered: {filename}")

print("GitHub synchronization completed.")
