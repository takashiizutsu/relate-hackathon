
import streamlit as st
import subprocess
import sys
import json
from visualize import build_graph

st.set_page_config(
    page_title="Pipeline Investigator",
    page_icon="🔍",
    layout="wide"
)

st.title("Pipeline Investigator")
st.caption("Powered by Neo4j Relate & Gemini")

st.markdown(
    "Investigate Databricks pipeline failures "
    "using GitHub code changes and graph-based analysis."
)


# Execute an existing Python script
def run_script(filename):
    result = subprocess.run(
        [sys.executable, filename],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=True
    )
    return result.stdout


# Run the investigation workflow
if st.button("Investigate Pipeline", type="primary"):

    # Clear previous investigation results
    for key in ["report", "graph", "run_id"]:
        st.session_state.pop(key, None)

    try:
        with st.status("Investigating pipeline...", expanded=True) as status:

            st.write("Synchronizing Databricks...")
            run_script("sync_databricks.py")

            st.write("Synchronizing GitHub...")
            run_script("sync_github.py")

            st.write("Analyzing failures with Relate and Gemini...")
            result = json.loads(run_script("investigate.py"))

            # Retrieve structured investigation results
            run_id = result["job_run_id"]
            report = result["analysis"]

            # Generate the dependency graph
            st.write("Generating pipeline dependency graph...")
            graph = build_graph(run_id)

            # Store investigation results
            st.session_state["run_id"] = run_id
            st.session_state["report"] = report
            st.session_state["graph"] = graph

            status.update(
                label="Investigation completed",
                state="complete"
            )

    except subprocess.CalledProcessError as e:
        st.error("Investigation failed.")
        st.code(e.stderr or "Unknown error")

    except Exception as e:
        st.error(f"Investigation failed: {e}")


# Display the investigated job run ID
if "run_id" in st.session_state:
    st.caption(f"Job Run ID: {st.session_state['run_id']}")


# Display the pipeline dependency graph
if "graph" in st.session_state:
    st.divider()
    st.subheader("Pipeline Dependency Graph")
    st.graphviz_chart(st.session_state["graph"])
    st.caption("Colors indicate task execution status.")


# Display the investigation report
if "report" in st.session_state:
    st.divider()
    st.subheader("AI Investigation Report")
    st.markdown(st.session_state["report"])
