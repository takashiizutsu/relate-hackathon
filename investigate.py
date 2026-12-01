
import os
import requests
import subprocess
import json

DATABASE = "./pipeline.rl"
JOB_ID = 20033385313031


# Execute a Cypher query and return structured data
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


# Retrieve the latest completed job run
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


# Verify that the latest run exists in Relate
records = run_query(f"""
MATCH (r:TaskRun {{job_run_id: '{run_id}'}})
RETURN r.run_id AS task_run_id
""")

if not records:
    raise RuntimeError("Run sync_databricks.py first.")


# Investigate failures
failures = run_query(f"""
MATCH (r:TaskRun {{status: 'FAILED', job_run_id: '{run_id}'}})
      -[:RUN_OF]->(t:Task)
OPTIONAL MATCH (r)-[:USED_COMMIT]->(c:Commit)
      -[ch:CHANGES]->(f:File)-[:IMPLEMENTS]->(t)
RETURN DISTINCT
    t.name AS failed_task,
    r.error_message AS error_message,
    c.sha AS commit_sha,
    c.message AS commit_message,
    f.name AS changed_file,
    ch.patch AS code_change
""")


# Investigate downstream impact
impact = run_query(f"""
MATCH (r:TaskRun {{status: 'FAILED', job_run_id: '{run_id}'}})
      -[:RUN_OF]->(t:Task)-[:WRITES_TO]->(s:Table),
      (d:Table)-[:DEPENDS_ON*1..]->(s)
RETURN DISTINCT
    t.name AS failed_task,
    d.name AS affected_table
""")


# Combine investigation results
report = {
    "job_run_id": run_id,
    "failures": failures,
    "downstream_impact": impact
}


# Generate an investigation report using Gemini
prompt = f"""
You are a senior data engineer investigating a pipeline failure.

Analyze the following evidence retrieved from Neo4j Relate.

Provide a concise report in English with four sections:

1. Root Cause
2. Evidence
3. Downstream Impact
4. Recommended Action

Use only the supplied evidence.
Distinguish confirmed facts from suspected causes.
Do not invent missing information.

Investigation data:
{json.dumps(report, indent=2, ensure_ascii=False)}
"""

response = requests.post(
    "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent",
    headers={
        "x-goog-api-key": os.environ["GEMINI_API_KEY"]
    },
    json={
        "contents": [
            {"parts": [{"text": prompt}]}
        ]
    },
    timeout=120
)

response.raise_for_status()

analysis = response.json()["candidates"][0]["content"]["parts"][0]["text"]


# Return structured results to the Streamlit application
print(json.dumps({
    "job_run_id": run_id,
    "analysis": analysis
}, ensure_ascii=False))
