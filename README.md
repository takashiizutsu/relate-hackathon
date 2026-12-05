# Pipeline Investigator

Graph-powered root cause analysis for data pipeline failures.

Built for the Neo4j Relate Hackathon.

## Problem

Investigating data pipeline failures often requires engineers to
manually examine execution logs, source code changes, and data
dependencies across multiple systems.

Pipeline Investigator connects these fragmented sources of
information into a unified graph using Neo4j Relate.

## Solution

The application integrates:

- Databricks: pipeline execution history and error messages
- GitHub: actual Git commits and code changes
- Neo4j Relate: persistent connected context and dependency traversal
- Google Gemini: evidence-based investigation reports
- Streamlit: interactive investigation dashboard

## Architecture

Databricks + GitHub
        |
        v
Neo4j Relate
        |
        v
Graph-based Evidence Retrieval
        |
        v
Gemini + Streamlit Dashboard

## Graph Data Model

Nodes:

- Table
- Task
- TaskRun
- Commit
- File

Relationships:

- DEPENDS_ON
- WRITES_TO
- RUN_OF
- USED_COMMIT
- CHANGES
- IMPLEMENTS

Relate connects failed task executions to the actual Git commits,
implementation files, and downstream table dependencies.

## Features

- Select historical Databricks job runs.
- Synchronize task execution results.
- Retrieve the actual Git commits used during execution.
- Identify relevant source code changes.
- Traverse downstream table dependencies.
- Visualize successful, failed, and blocked tasks.
- Generate evidence-based AI investigation reports.
- Skip AI analysis when all pipeline tasks succeed.

## Prerequisites

- Python 3.12
- Neo4j Relate CLI v1.0.2
- Databricks workspace and access token
- Google Gemini API key
- Internet access

## Installation

    git clone https://github.com/takashiizutsu/relate-hackathon.git
    cd relate-hackathon
    python -m pip install -r requirements.txt

Install the Relate CLI separately and verify:

    relate --version

## Configuration

Set the following environment variables:

- DATABRICKS_HOST
- DATABRICKS_TOKEN
- GEMINI_API_KEY

Do not commit credentials to GitHub.

The prototype uses a specific Databricks job ID and GitHub
repository. Update the corresponding configuration values
in the Python scripts when using a different environment.

## Initialize the Graph

    python init_graph.py

This creates a persistent local Relate database named pipeline.rl
and registers the demonstration pipeline dependencies.

## Run the Application

    python -m streamlit run app.py

Select a completed Databricks job run and click
Investigate Pipeline.

## Demonstration Results

### Failed Run

- Total tasks: 4
- Successful tasks: 1
- Failed tasks: 1
- Blocked tasks: 2

The application identified an intentionally introduced RuntimeError
in the silver_orders task, retrieved the corresponding Git commit,
and identified two affected downstream tables.

### Successful Run

- Total tasks: 4
- Successful tasks: 4
- Failed tasks: 0
- Blocked tasks: 0

The application displayed the successful execution summary
without calling Gemini.

## Current Limitations

- Pipeline dependencies are registered manually.
- The prototype targets a predefined Databricks pipeline.
- Live investigations require access to the configured workspace.
- Git evidence depends on available commit metadata.
- AI-generated conclusions should be reviewed by an engineer.

## Future Opportunities

- Automated lineage discovery
- Support for multiple pipelines
- Proactive incident detection
- Integration with enterprise incident management systems
- Human-approved remediation workflows

## Offline Graph Demo

The repository includes demo_pipeline.rl, a persistent Relate
database containing sample execution history, Git commits,
code changes, and pipeline dependencies.

Explore the graph without Databricks or Gemini credentials:

    relate --database ./demo_pipeline.rl --read-only "MATCH (n) RETURN n"

    relate --database ./demo_pipeline.rl --read-only "MATCH (a)-[r]->(b) RETURN a, r, b"

The offline database supports graph exploration.
The live Streamlit investigation workflow requires API credentials.

## Interactive Offline Demo

Run the application without Databricks or Gemini credentials:

    python -m streamlit run app.py

Offline Demo is selected by default.

Select a recorded job run and click Investigate Pipeline to explore
execution statuses, dependency graphs, error messages, Git commits,
code changes, and downstream impact using the bundled Relate database.

Offline reports are generated from graph evidence without calling Gemini.
Select Live Investigation to connect to Databricks, GitHub, and Gemini.
