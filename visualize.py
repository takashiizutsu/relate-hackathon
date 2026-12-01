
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
    RETURN DISTINCT s.name AS table_name, r.status AS status
    """)

    # Define colors for execution statuses
    colors = {
        "SUCCESS": "#22C55E",
        "FAILED": "#EF4444",
        "UPSTREAM_FAILED": "#F59E0B",
        "UNKNOWN": "#9CA3AF"
    }

    # Create a directed graph
    graph = graphviz.Digraph()

    graph.attr(rankdir="TB")
    graph.attr("node", shape="box", style="rounded,filled",
               fontcolor="black")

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

    # Create nodes
    for name, status in table_statuses.items():
        graph.node(
            name,
            label=f"{name}\n{status}",
            fillcolor=colors.get(status, "#9CA3AF")
        )

    # Create dependency edges
    for row in dependencies:
        graph.edge(row["upstream"], row["downstream"])

    return graph
