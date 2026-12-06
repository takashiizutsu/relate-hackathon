import requests
import subprocess
import json
import argparse

REPO = "takashiizutsu/relate-hackathon"
API_URL = f"https://api.github.com/repos/{REPO}"
DATABASE = "./pipeline.rl"

parser = argparse.ArgumentParser()
parser.add_argument("--run-id", type=int, required=True)
args = parser.parse_args()

run_id = str(args.run_id)

print(f"Selected Run ID: {run_id}")


def run_query(query):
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
    return json.loads(result.stdout)["data"]


commits = run_query(f"""
MATCH (r:TaskRun {{job_run_id: '{run_id}'}})
      -[:USED_COMMIT]->(c:Commit)
RETURN DISTINCT c.sha AS sha
""")

if not commits:
    print("No Git commits recorded for the selected run.")

for commit in commits:

    sha = commit["sha"]

    # Check whether commit evidence already exists in Relate
    cached = run_query(f"""
    MATCH (c:Commit {{sha: {json.dumps(sha)}}})
          -[ch:CHANGES]->(f:File)
    WHERE c.message IS NOT NULL
      AND ch.patch IS NOT NULL
    RETURN c.message AS message,
           f.name AS filename,
           ch.patch AS patch
    """)

    # Reuse previously stored commit evidence
    if cached:
        print(f"Reusing cached commit from Relate: {sha[:7]}")
        for file in cached:
            print(f"Cached: {file['filename']}")
        continue

    # Retrieve new commit information from GitHub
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
