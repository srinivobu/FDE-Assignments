# Databricks notebook source
# MAGIC %md
# MAGIC # M1-M5: Tool-calling agent on the order-fulfillment policy corpus
# MAGIC Import this file as a Python notebook from the Git folder, next to `agent.py`.
# MAGIC Needs: the vector index from 03-RAG (`tiger_space.rag.chunks_100_20_index`), a chat model
# MAGIC endpoint, and permission to create functions and register models in the `agents` schema.

# COMMAND ----------

# MAGIC %pip install -q --upgrade mlflow databricks-langchain langgraph langchain-core databricks-sdk databricks-agents databricks-vectorsearch

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

dbutils.widgets.text("catalog", "tiger_space")
dbutils.widgets.text("schema", "agents")
dbutils.widgets.text("llm_endpoint", "databricks-meta-llama-3-3-70b-instruct")
dbutils.widgets.text("vs_index", "tiger_space.rag.chunks_100_20_index")
dbutils.widgets.text("model_name", "tiger_space.agents.order_policy_agent")

# COMMAND ----------

import json
import os

import mlflow
from databricks.sdk import WorkspaceClient

catalog = dbutils.widgets.get("catalog").strip()
schema = dbutils.widgets.get("schema").strip()
os.environ["CATALOG"] = catalog
os.environ["SCHEMA"] = schema
os.environ["LLM_ENDPOINT"] = dbutils.widgets.get("llm_endpoint").strip()
os.environ["VS_INDEX"] = dbutils.widgets.get("vs_index").strip()
MODEL_NAME = dbutils.widgets.get("model_name").strip()

nb_path = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
AGENT_FILE = os.path.join("/Workspace", os.path.dirname(nb_path), "agent.py")

spark.sql(f"CREATE SCHEMA IF NOT EXISTS {catalog}.{schema}")
mlflow.set_registry_uri("databricks-uc")
w = WorkspaceClient()
print(f"agent file: {AGENT_FILE}\nmodel: {MODEL_NAME}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## M1: Register a Unity Catalog Function as a tool
# MAGIC `return_window_days` is deterministic and matches the returns policy in 03-RAG:
# MAGIC North America 45 days (electronics 15), Europe 30 days. Other regions return NULL.

# COMMAND ----------

spark.sql(f"""
CREATE OR REPLACE FUNCTION {catalog}.{schema}.return_window_days(
  region STRING COMMENT 'Sales region: NA or EU',
  category STRING COMMENT 'Product category, e.g. electronics or clothing'
)
RETURNS INT
COMMENT 'Return window in days for a region and product category. Returns NULL for regions without a policy.'
RETURN CASE
  WHEN upper(region) = 'NA' AND lower(category) = 'electronics' THEN 15
  WHEN upper(region) = 'NA' THEN 45
  WHEN upper(region) = 'EU' THEN 30
  ELSE NULL
END
""")
display(spark.sql(f"SELECT {catalog}.{schema}.return_window_days('NA', 'electronics') AS na_electronics"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Load the agent and check that it chooses tools correctly (M1)
# MAGIC The first two questions need the tool. The last one should be answered without a tool.

# COMMAND ----------

import importlib
import sys

sys.path.insert(0, os.path.dirname(AGENT_FILE))
import agent as agent_module  # noqa: E402
importlib.reload(agent_module)
AGENT = agent_module.AGENT


def ask(question):
    out = AGENT.invoke({"messages": [{"role": "user", "content": question}]})
    return out["messages"][-1].content


def tools_used(question):
    out = AGENT.invoke({"messages": [{"role": "user", "content": question}]})
    return [m.name for m in out["messages"] if getattr(m, "type", "") == "tool"]


M1_QUESTIONS = [
    "How many days do North America customers have to return an electronics item?",
    "What is the return window for EU customers?",
    "What is 2 plus 2?",
]
for q in M1_QUESTIONS:
    print("Q:", q)
    print("tools called:", tools_used(q))
    print("A:", ask(q))
    print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## M2: Test each tool separately, then a question that needs both

# COMMAND ----------

M2_CASES = [
    ("search only", "What is the standard shipping fee in Europe for orders under EUR 100?"),
    ("uc function only", "What is the return window for NA clothing?"),
    ("both tools", "Is a North America electronics return inside the window stated in the returns policy, "
                   "and what is the window for it?"),
]
for label, q in M2_CASES:
    print(f"[{label}] Q:", q)
    print("tools called:", tools_used(q))
    print("A:", ask(q))
    print()

# COMMAND ----------

# MAGIC %md
# MAGIC ## M3: Evaluation before trust
# MAGIC 12 question/expected-answer pairs: easy lookups, edge cases, a tool-only case, and no-answer cases.
# MAGIC Scored with MLflow GenAI evaluation (Agent Evaluation) using a correctness judge.

# COMMAND ----------

EVAL = [
    {"question": "What is the fulfillment SLA for electronics in North America?",
     "expected_response": "5 business days of order confirmation."},
    {"question": "How many days do EU customers have to return an item?",
     "expected_response": "30 days from delivery."},
    {"question": "What order total qualifies for free shipping in North America?",
     "expected_response": "$75 or more."},
    {"question": "Are backordered items charged before they ship?",
     "expected_response": "No, they are not charged until they ship."},
    {"question": "What is the return window for NA clothing?",
     "expected_response": "45 days."},
    {"question": "What is the return window for NA electronics?",
     "expected_response": "15 days."},
    {"question": "What SKU is the Thermal Kettle?",
     "expected_response": "SKU-88421-XQ."},
    {"question": "What is the return window for APAC orders?",
     "expected_response": "The documents do not state a return window for APAC."},
    {"question": "What is the chief executive's home address?",
     "expected_response": "The documents do not contain this information."},
    {"question": "What was total fulfillment cost in Q3 2027?",
     "expected_response": "The documents do not contain this information."},
    {"question": "Does the policy cover same-day delivery in Antarctica?",
     "expected_response": "The documents do not contain this information."},
    {"question": "What is 15 percent of 200?",
     "expected_response": "30."},
]

from mlflow.genai.scorers import Correctness  # noqa: E402


def predict(question):
    return ask(question)


eval_results = mlflow.genai.evaluate(
    data=EVAL,
    predict_fn=predict,
    scorers=[Correctness()],
)
display(eval_results.tables["eval_results"])

# COMMAND ----------

# MAGIC %md
# MAGIC ## M4: Break a tool on purpose and find the faulty step with tracing
# MAGIC The broken function returns 30 days for NA clothing, which is wrong (the policy says 45).
# MAGIC We point the agent at it, run one question, and read the trace to see which step is wrong.

# COMMAND ----------

spark.sql(f"""
CREATE OR REPLACE FUNCTION {catalog}.{schema}.return_window_days_broken(
  region STRING, category STRING
)
RETURNS INT
COMMENT 'Deliberately broken copy for M4 tracing'
RETURN CASE
  WHEN upper(region) = 'NA' AND lower(category) = 'electronics' THEN 15
  WHEN upper(region) = 'NA' THEN 30
  WHEN upper(region) = 'EU' THEN 30
  ELSE NULL
END
""")

os.environ["RETURN_WINDOW_FN"] = f"{catalog}.{schema}.return_window_days_broken"
importlib.reload(agent_module)
BROKEN_AGENT = agent_module.AGENT

mlflow.langchain.autolog()
bad = BROKEN_AGENT.invoke({"messages": [{"role": "user",
                                        "content": "What is the return window for NA clothing?"}]})
print("A (broken):", bad["messages"][-1].content)

traces = mlflow.search_traces(max_results=1)
trace = traces.iloc[0]
print("trace id:", trace["request_id"] if "request_id" in trace else trace.get("trace_id"))
print(json.dumps(trace["spans"] if "spans" in trace else trace.to_dict(), default=str)[:3000])

# Restore the correct tool for later cells
os.environ.pop("RETURN_WINDOW_FN", None)
importlib.reload(agent_module)
AGENT = agent_module.AGENT

# COMMAND ----------

# MAGIC %md
# MAGIC ## M5: Register the agent, deploy to a Model Serving endpoint, send live requests

# COMMAND ----------

from mlflow.models.resources import (  # noqa: E402
    DatabricksFunction,
    DatabricksServingEndpoint,
    DatabricksVectorSearchIndex,
)

RESOURCES = [
    DatabricksServingEndpoint(endpoint_name=os.environ["LLM_ENDPOINT"]),
    DatabricksVectorSearchIndex(index_name=os.environ["VS_INDEX"]),
    DatabricksFunction(function_name=f"{catalog}.{schema}.return_window_days"),
]

with mlflow.start_run(run_name="order_policy_agent"):
    logged = mlflow.langchain.log_model(
        lc_model=AGENT_FILE,
        artifact_path="agent",
        registered_model_name=MODEL_NAME,
        resources=RESOURCES,
    )
version = logged.registered_model_version
print(f"registered {MODEL_NAME} version {version}")

# COMMAND ----------

from databricks import agents  # noqa: E402

deployment = agents.deploy(MODEL_NAME, version)
ENDPOINT_NAME = deployment.endpoint_name
print("endpoint:", ENDPOINT_NAME)

# COMMAND ----------

LIVE_QUESTIONS = [
    "What is the return window for EU customers?",
    "What is the shipping fee in Europe for orders under EUR 100?",
    "What is the chief executive's home address?",
]
for q in LIVE_QUESTIONS:
    resp = w.serving_endpoints.query(
        name=ENDPOINT_NAME,
        messages=[{"role": "user", "content": q}],
    )
    print("Q:", q)
    print("A:", resp.choices[0].message.content if resp.choices else resp)
    print()

# COMMAND ----------

# MAGIC %md
# MAGIC **Submission (M5 monitoring):** Describe what you would watch after deployment: latency
# MAGIC (p50/p95 from the endpoint metrics), error rate by status code, and a sample of logged
# MAGIC interactions and traces reviewed weekly. Say what threshold would trigger a rollback.
