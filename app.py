import os
import requests
import streamlit as st
import subprocess
import sys
import json
from datetime import datetime
from visualize import build_graph

JOB_ID = 20033385313031

st.set_page_config(
    page_title="Pipeline Investigator",
    page_icon="🔍",
    layout="wide"
)

# Select investigation mode before connecting to external APIs
mode = st.sidebar.radio(
    "Investigation Mode",
    ["Offline Demo", "Live Investigation"],
    index=0
)

if mode == "Offline Demo":
    from demo_mode import render_demo
    render_demo()
    st.stop()


st.title("Pipeline Investigator")
st.caption("Databricks × GitHub × Neo4j Relate × Gemini")

st.markdown(
    "Investigate pipeline failures, identify code changes, "
    "and visualize downstream impact."
)


# Retrieve recent completed Databricks job runs
def get_job_runs():
    response = requests.get(
        f"{os.environ['DATABRICKS_HOST']}/api/2.2/jobs/runs/list",
        headers={
            "Authorization": f"Bearer {os.environ['DATABRICKS_TOKEN']}"
        },
        params={
            "job_id": JOB_ID,
            "completed_only": "true",
            "limit": 25
        },
        timeout=30
    )

    response.raise_for_status()
    return response.json().get("runs", [])


# Format run labels for the selection menu
def format_run(run):
    date = datetime.fromtimestamp(
        run["start_time"] / 1000
    ).strftime("%b %d, %Y %H:%M")

    status = run.get("state", {}).get(
        "result_state", "UNKNOWN"
    )

    return f"{date} | {status} | Run ID: {run['run_id']}"


# Execute a script using the selected run ID
def run_script(filename, run_id):
    result = subprocess.run(
        [
            sys.executable,
            filename,
            "--run-id",
            str(run_id)
        ],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=True
    )

    return result.stdout


# Retrieve available job runs
try:
    runs = get_job_runs()

except Exception as e:
    st.error(f"Unable to retrieve job runs: {e}")
    st.stop()


if not runs:
    st.warning("No completed job runs found.")
    st.stop()


# Select a historical job run
run_options = {
    str(run["run_id"]): run
    for run in runs
}

selected_run_id = st.selectbox(
    "Select a Databricks Job Run",
    options=list(run_options.keys()),
    format_func=lambda run_id: format_run(
        run_options[run_id]
    )
)


# Run the investigation workflow
if st.button("Investigate Pipeline", type="primary"):

    st.session_state.pop("investigation", None)
    st.session_state.pop("graph", None)

    try:
        with st.status(
            "Investigating pipeline...",
            expanded=True
        ) as progress:

            st.write("Synchronizing Databricks...")
            run_script(
                "sync_databricks.py",
                selected_run_id
            )

            st.write("Synchronizing GitHub...")
            run_script(
                "sync_github.py",
                selected_run_id
            )

            st.write("Analyzing pipeline execution...")
            result = json.loads(
                run_script(
                    "investigate.py",
                    selected_run_id
                )
            )

            st.write("Generating dependency graph...")
            graph = build_graph(
                result["job_run_id"]
            )

            st.session_state["investigation"] = result
            st.session_state["graph"] = graph

            progress.update(
                label="Investigation completed",
                state="complete",
                expanded=False
            )

    except subprocess.CalledProcessError as e:
        st.error("Investigation failed.")
        st.code(e.stderr or "Unknown error")

    except Exception as e:
        st.error(f"Investigation failed: {e}")


# Display investigation results
result = st.session_state.get("investigation")

if result and result["job_run_id"] == selected_run_id:

    run_id = result["job_run_id"]
    statuses = result["task_statuses"]
    job_status = result["job_status"]
    ai_skipped = result["ai_skipped"]

    total = len(statuses)

    succeeded = sum(
        status == "SUCCESS"
        for status in statuses.values()
    )

    failed = sum(
        status == "FAILED"
        for status in statuses.values()
    )

    blocked = sum(
        status == "UPSTREAM_FAILED"
        for status in statuses.values()
    )

    other = total - succeeded - failed - blocked

    st.divider()

    st.subheader("Pipeline Overview")
    st.caption(f"Job Run ID: {run_id}")

    if ai_skipped:
        st.success("Pipeline Completed Successfully")

    elif job_status == "FAILED" or failed > 0:
        st.error("Pipeline Failed")

    else:
        st.warning(
            f"Pipeline Requires Attention: {job_status}"
        )

    # Display KPI metrics
    col1, col2, col3, col4, col5 = st.columns(5)

    col1.metric("Total Tasks", total)
    col2.metric("Succeeded", succeeded)
    col3.metric("Failed", failed)
    col4.metric("Blocked", blocked)
    col5.metric("Other", other)

    st.divider()

    # Display dependency graph and report
    graph_col, report_col = st.columns(
        [1, 2],
        gap="large"
    )

    with graph_col:

        st.subheader("Pipeline Dependency Graph")

        st.graphviz_chart(
            st.session_state["graph"]
        )

        st.markdown(
            ":green[●] Succeeded  \n"
            ":red[●] Failed  \n"
            ":orange[●] Blocked  \n"
            ":gray[●] Other / Unknown"
        )

        with st.expander("Task Execution Details"):
            for name, status in statuses.items():
                st.write(f"**{name}**: {status}")

    with report_col:

        if ai_skipped:
            st.subheader("Execution Summary")
        else:
            st.subheader("AI Investigation Report")

        st.markdown(result["analysis"])

    st.divider()

    st.caption(
        "Powered by Databricks, GitHub, "
        "Neo4j Relate, and Google Gemini."
    )

else:

    st.info(
        "Select a completed job run and click "
        "Investigate Pipeline."
    )
