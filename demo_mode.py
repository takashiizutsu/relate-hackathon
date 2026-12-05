import json
import subprocess
from pathlib import Path

import graphviz
import streamlit as st

DATABASE = Path(__file__).resolve().parent / "demo_pipeline.rl"


def query(cypher):
    result = subprocess.run(
        [
            "relate",
            "--database", str(DATABASE),
            "--read-only",
            "--mode", "json",
            cypher
        ],
        capture_output=True,
        encoding="utf-8",
        check=True
    )
    return json.loads(result.stdout)["data"]


def render_demo():
    st.title("Pipeline Investigator")
    st.caption("Powered by Neo4j Relate & Gemini")

    st.info(
        "Offline Demo: Explore recorded pipeline failures "
        "using the persistent Relate graph. "
        "No API credentials required."
    )

    if not DATABASE.exists():
        st.error("Demo database not found.")
        return

    try:
        runs = query("""
        MATCH (r:TaskRun)
        WHERE r.job_run_id IS NOT NULL
        RETURN DISTINCT r.job_run_id AS run_id
        """)

        if not runs:
            st.warning("No recorded job runs found.")
            return

        run_options = {}

        for row in runs:
            rid = str(row["run_id"])

            if not rid.isdecimal():
                continue

            records = query(f"""
            MATCH (r:TaskRun {{job_run_id: '{rid}'}})
                  -[:RUN_OF]->(t:Task)
            RETURN t.name AS task, r.status AS status
            """)

            statuses = {}

            for record in records:
                name = record["task"]
                status = record["status"]

                if statuses.get(name) != "SUCCESS":
                    statuses[name] = status

            if "FAILED" in statuses.values():
                label = "FAILED"
            elif len(statuses) == 4 and all(
                s == "SUCCESS" for s in statuses.values()
            ):
                label = "SUCCESS"
            else:
                label = "OTHER"

            run_options[rid] = (label, statuses)

        if not run_options:
            st.warning("No valid demo runs found.")
            return

        options = sorted(
            run_options,
            key=lambda rid: run_options[rid][0] != "FAILED"
        )

        run_id = st.selectbox(
            "Select a recorded Databricks job run",
            options,
            format_func=lambda rid: (
                f"{run_options[rid][0]} | Run ID: {rid}"
            )
        )

        label, statuses = run_options[run_id]

        if st.button("Investigate Pipeline", type="primary"):
            st.session_state["demo_run"] = run_id

        if st.session_state.get("demo_run") != run_id:
            return

        st.success("Graph investigation completed.")

        values = list(statuses.values())

        columns = st.columns(4)
        columns[0].metric("Total Tasks", len(values))
        columns[1].metric("Successful", values.count("SUCCESS"))
        columns[2].metric("Failed", values.count("FAILED"))
        columns[3].metric(
            "Blocked", values.count("UPSTREAM_FAILED")
        )

        dependencies = query("""
        MATCH (d:Table)-[:DEPENDS_ON]->(u:Table)
        RETURN u.name AS upstream, d.name AS downstream
        """)

        table_records = query(f"""
        MATCH (r:TaskRun {{job_run_id: '{run_id}'}})
              -[:RUN_OF]->(t:Task)-[:WRITES_TO]->(s:Table)
        RETURN DISTINCT s.name AS name, r.status AS status
        """)

        table_status = {}

        for row in table_records:
            name = row["name"]
            if table_status.get(name) != "SUCCESS":
                table_status[name] = row["status"]

        graph = graphviz.Digraph()
        graph.attr(rankdir="TB")
        graph.attr(
            "node",
            shape="box",
            style="rounded,filled",
            fontcolor="black"
        )

        colors = {
            "SUCCESS": "#22C55E",
            "FAILED": "#EF4444",
            "UPSTREAM_FAILED": "#F59E0B"
        }

        names = set(table_status)

        for row in dependencies:
            names.update([row["upstream"], row["downstream"]])

        for name in sorted(names):
            status = table_status.get(name, "UNKNOWN")
            graph.node(
                name,
                label=f"{name}\n{status}",
                fillcolor=colors.get(status, "#9CA3AF")
            )

        for row in dependencies:
            graph.edge(row["upstream"], row["downstream"])

        st.subheader("Pipeline Dependency Graph")
        st.graphviz_chart(graph)

        failures = query(f"""
        MATCH (r:TaskRun {{
            job_run_id: '{run_id}',
            status: 'FAILED'
        }})-[:RUN_OF]->(t:Task)
        OPTIONAL MATCH (r)-[:USED_COMMIT]->(c:Commit)
                       -[ch:CHANGES]->(f:File)
                       -[:IMPLEMENTS]->(t)
        RETURN DISTINCT
            t.name AS failed_task,
            r.error_message AS error_message,
            c.sha AS commit_sha,
            c.message AS commit_message,
            f.name AS changed_file,
            ch.patch AS code_change
        """)

        impact = query(f"""
        MATCH (r:TaskRun {{
            job_run_id: '{run_id}',
            status: 'FAILED'
        }})-[:RUN_OF]->(t:Task)-[:WRITES_TO]->(s:Table),
        (d:Table)-[:DEPENDS_ON*1..]->(s)
        RETURN DISTINCT
            t.name AS failed_task,
            d.name AS affected_table
        """)

        failures = [
            row for row in failures
            if statuses.get(row["failed_task"]) != "SUCCESS"
        ]

        impact = [
            row for row in impact
            if statuses.get(row["failed_task"]) != "SUCCESS"
        ]

        st.divider()
        st.subheader("Graph-Based Investigation Report")

        if label == "SUCCESS":
            st.success("All pipeline tasks completed successfully.")
            st.write("No failure-related downstream impact detected.")

        elif failures:
            for row in failures:
                st.error(f"Failed task: {row['failed_task']}")

                st.markdown("#### Error Evidence")
                st.code(row.get("error_message") or "Unavailable")

                st.markdown("#### GitHub Evidence")
                st.write("Commit:", row.get("commit_sha"))
                st.write("Message:", row.get("commit_message"))
                st.write("File:", row.get("changed_file"))

                st.code(
                    row.get("code_change") or "Unavailable",
                    language="diff"
                )

            st.markdown("#### Downstream Impact")

            for name in sorted({
                row["affected_table"] for row in impact
            }):
                st.write(f"- {name}")

            st.markdown("#### Recommended Action")
            st.write(
                "Review the recorded error and related code changes "
                "before correcting and rerunning the pipeline."
            )

        else:
            st.warning("Insufficient evidence to determine a failure.")

        st.caption(
            "Evidence retrieved directly from Neo4j Relate. "
            "No Gemini API call was made in Offline Demo Mode."
        )

    except Exception as error:
        st.error(f"Demo investigation failed: {error}")
