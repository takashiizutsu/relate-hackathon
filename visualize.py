import subprocess
import json
import graphviz

DATABASE = "./pipeline.rl"


# Execute a Cypher query against Relate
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


# Generate a pipeline dependency graph
def build_graph(run_id):

    # Retrieve table dependencies
    dependencies = run_query("""
    MATCH (t:Table)-[:DEPENDS_ON]->(p:Table)
    RETURN p.name AS upstream, t.name AS downstream
    """)

    # Retrieve execution statuses
    statuses = run_query(f"""
    MATCH (r:TaskRun {{job_run_id: '{run_id}'}})
          -[:RUN_OF]->(t:Task)-[:WRITES_TO]->(s:Table)
    RETURN DISTINCT
        s.name AS table_name,
        r.status AS status
    """)

    # Define colors for execution statuses
    colors = {
        "SUCCESS": "#BBF7D0",
        "FAILED": "#FECACA",
        "UPSTREAM_FAILED": "#FDE68A",
        "UNKNOWN": "#E5E7EB"
    }

    border_colors = {
        "SUCCESS": "#16A34A",
        "FAILED": "#DC2626",
        "UPSTREAM_FAILED": "#D97706",
        "UNKNOWN": "#6B7280"
    }

    # Create a directed graph
    graph = graphviz.Digraph()

    # Configure graph layout
    graph.attr(
        rankdir="TB",
        bgcolor="transparent",
        pad="0.3",
        nodesep="0.35",
        ranksep="0.65"
    )

    # Configure node appearance
    graph.attr(
        "node",
        shape="box",
        style="rounded,filled",
        fontname="Arial",
        fontsize="13",
        fontcolor="#111827",
        penwidth="1.8",
        margin="0.18,0.14"
    )

    # Configure dependency arrows
    graph.attr(
        "edge",
        color="#94A3B8",
        penwidth="1.8",
        arrowsize="0.8"
    )

    # Collect table names and execution statuses
    table_statuses = {}

    for row in dependencies:
        table_statuses[row["upstream"]] = "UNKNOWN"
        table_statuses[row["downstream"]] = "UNKNOWN"

    for row in statuses:
        name = row["table_name"]
        status = row["status"]
        current = table_statuses.get(name, "UNKNOWN")

        # Prefer success if a retry eventually succeeded
        if current != "SUCCESS":
            table_statuses[name] = status

    # Create table nodes
    for name, status in table_statuses.items():

        graph.node(
            name,
            label=f"{name}\n{status}",
            fillcolor=colors.get(status, "#E5E7EB"),
            color=border_colors.get(status, "#6B7280")
        )

    # Create dependency edges
    for row in dependencies:
        graph.edge(
            row["upstream"],
            row["downstream"]
        )

    return graph