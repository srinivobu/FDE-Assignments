# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "6"
# ///
# MAGIC %md
# MAGIC # V1-V5: Vector Search on the order-fulfillment policy corpus
# MAGIC Import this file as a Python notebook from the Git folder. It reads the policy docs from
# MAGIC `03-rag/src/corpus` (the same corpus as the RAG assignment), so results are comparable.
# MAGIC
# MAGIC Chunk size is counted in words (100 words, 20 overlap), as in 03-RAG.

# COMMAND ----------

# MAGIC %pip install -q --upgrade databricks-vectorsearch databricks-sdk

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

dbutils.widgets.text("catalog", "tiger_space")
dbutils.widgets.text("schema", "vector_search")
dbutils.widgets.text("corpus_path", "")  # blank = ../../03-rag/src/corpus relative to this notebook
dbutils.widgets.text("vs_endpoint", "rag_endpoint")
dbutils.widgets.text("embedding_endpoint", "databricks-gte-large-en")
dbutils.widgets.text("embedding_dimension", "1024")  # gte-large-en returns 1024-dim vectors

# COMMAND ----------

import glob
import os
import re
import time

from databricks.sdk import WorkspaceClient
from databricks.vector_search.client import VectorSearchClient

catalog = dbutils.widgets.get("catalog").strip()
schema = dbutils.widgets.get("schema").strip()
vs_endpoint = dbutils.widgets.get("vs_endpoint").strip()
embedding_endpoint = dbutils.widgets.get("embedding_endpoint").strip()
embedding_dim = int(dbutils.widgets.get("embedding_dimension"))

corpus_path = dbutils.widgets.get("corpus_path").strip()
if not corpus_path:
    nb_path = (
        dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
    )
    corpus_path = os.path.normpath(
        os.path.join("/Workspace", os.path.dirname(nb_path), "..", "..", "03-rag", "src", "corpus")
    )

spark.sql(f"CREATE SCHEMA IF NOT EXISTS {catalog}.{schema}")
vsc = VectorSearchClient(disable_notice=True)
w = WorkspaceClient()
SOURCE_TABLE = f"{catalog}.{schema}.policy_chunks"
DSI_NAME = f"{catalog}.{schema}.policy_chunks_dsi"       # Delta Sync Index (V1-V3, V5)
DAI_NAME = f"{catalog}.{schema}.policy_chunks_dai"       # Direct Vector Access Index (V4)
print(f"corpus: {corpus_path}\nsource: {SOURCE_TABLE}\nendpoint: {vs_endpoint}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Setup: source Delta table with Change Data Feed, and the Vector Search endpoint

# COMMAND ----------

def parse_front_matter(text):
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        raise ValueError("document is missing front matter")
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()
    return meta, m.group(2)


def chunk_words(text, size, overlap):
    words = text.split()
    step = size - overlap
    chunks = []
    for start in range(0, len(words), step):
        chunks.append(" ".join(words[start:start + size]))
        if start + size >= len(words):
            break
    return chunks


if not os.path.isdir(corpus_path) and os.path.isdir("/Workspace" + corpus_path):
    corpus_path = "/Workspace" + corpus_path

rows = []
for f in sorted(glob.glob(os.path.join(corpus_path, "*.md"))):
    with open(f, encoding="utf-8") as fh:
        meta, body = parse_front_matter(fh.read())
    for i, text in enumerate(chunk_words(body.strip(), 100, 20)):
        rows.append({
            "chunk_id": f"{meta['doc_id']}__{i:03d}",
            "doc_id": meta["doc_id"],
            "doc_type": meta["doc_type"],
            "chunk_index": i,
            "chunk_text": text,
        })
if not rows:
    raise ValueError(f"no documents found in {corpus_path}")

(spark.createDataFrame(rows)
    .write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(SOURCE_TABLE))
spark.sql(f"ALTER TABLE {SOURCE_TABLE} SET TBLPROPERTIES (delta.enableChangeDataFeed = true)")
print(f"{SOURCE_TABLE}: {len(rows)} chunks, CDF enabled")

try:
    vsc.get_endpoint(name=vs_endpoint)
except Exception:
    vsc.create_endpoint_and_wait(name=vs_endpoint, endpoint_type="STANDARD")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Helpers

# COMMAND ----------

RETURN_COLS = ["chunk_id", "doc_id", "doc_type", "chunk_text"]


def parse_results(res):
    cols = [c["name"] for c in res["manifest"]["columns"]]
    return [dict(zip(cols, row)) for row in res["result"].get("data_array", [])]


def dsi_search(query, k=5, filters=None):
    idx = vsc.get_index(endpoint_name=vs_endpoint, index_name=DSI_NAME)
    kwargs = {"columns": RETURN_COLS, "query_text": query, "num_results": k}
    if filters:
        kwargs["filters"] = filters
    return parse_results(idx.similarity_search(**kwargs))


def embed(texts):
    resp = w.serving_endpoints.query(name=embedding_endpoint, input=texts)
    return [d.embedding for d in resp.data]


def show(results):
    for i, r in enumerate(results, start=1):
        print(f"  [{i}] {r['chunk_id']:<32} {r['doc_type']:<10} {r['chunk_text'][:90]}...")

# COMMAND ----------

# MAGIC %md
# MAGIC ## V1: End-to-end Delta Sync Index and `similarity_search`
# MAGIC Delta Sync with TRIGGERED pipeline: the index re-embeds only when we call `sync()`.

# COMMAND ----------

try:
    vsc.delete_index(endpoint_name=vs_endpoint, index_name=DSI_NAME)
except Exception:
    pass  # index did not exist yet

t0 = time.time()
vsc.create_delta_sync_index_and_wait(
    endpoint_name=vs_endpoint,
    index_name=DSI_NAME,
    source_table_name=SOURCE_TABLE,
    pipeline_type="TRIGGERED",
    primary_key="chunk_id",
    embedding_source_column="chunk_text",
    embedding_model_endpoint_name=embedding_endpoint,
    columns_to_sync=["chunk_id", "doc_id", "doc_type", "chunk_index", "chunk_text"],
)
print(f"index ready in {time.time() - t0:.0f}s")

v1_results = dsi_search("How many days do EU customers have to return an item?", k=3)
show(v1_results)

# COMMAND ----------

# MAGIC %md
# MAGIC ## V2: Freshness - insert a row, time until it is retrievable
# MAGIC The marker text is unique, so only the new row can match it. First we check whether the index
# MAGIC picks the row up on its own, then we call `sync()` and time it.

# COMMAND ----------

MARKER = "ZEBRA-FRESHNESS-4471 pilot warehouse pickup window test"
NEW_ID = "freshness_test__000"

spark.sql(f"""
  INSERT INTO {SOURCE_TABLE} (chunk_id, doc_id, doc_type, chunk_index, chunk_text) VALUES
  ('{NEW_ID}', 'freshness_test', 'test', 0, '{MARKER}')
""")
insert_time = time.time()


def visible(query, chunk_id):
    return any(r["chunk_id"] == chunk_id for r in dsi_search(query, k=3))


# 1) Without sync: wait 60s and see whether it appeared on its own
auto_visible = False
for _ in range(12):
    if visible(MARKER, NEW_ID):
        auto_visible = True
        break
    time.sleep(5)
print(f"visible without sync after 60s: {auto_visible}")

# 2) Trigger sync and time until visible
idx = vsc.get_index(endpoint_name=vs_endpoint, index_name=DSI_NAME)
sync_start = time.time()
idx.sync()
while not visible(MARKER, NEW_ID):
    if time.time() - sync_start > 900:
        raise TimeoutError("row not retrievable after 15 minutes")
    time.sleep(5)
print(f"visible {time.time() - sync_start:.0f}s after sync() was called "
      f"({time.time() - insert_time:.0f}s after the INSERT)")

# COMMAND ----------

# MAGIC %md
# MAGIC ## V3: Filtered search - vector similarity plus a metadata filter

# COMMAND ----------

QUERY = "how long do customers have to send an item back"
unfiltered = dsi_search(QUERY, k=5)
filtered = dsi_search(QUERY, k=5, filters={"doc_type": "returns"})
no_match = dsi_search(QUERY, k=5, filters={"doc_type": "reference"})

print("Unfiltered top 5:")
show(unfiltered)
print("Filtered to doc_type='returns':")
show(filtered)
print(f"Filter to doc_type='reference' returned {len(no_match)} rows for a returns question")

# COMMAND ----------

# MAGIC %md
# MAGIC ## V4: Direct Vector Access Index over the same chunks
# MAGIC Here we compute the embeddings ourselves and push them with `upsert`. Compare setup effort,
# MAGIC update latency and control against the Delta Sync Index.

# COMMAND ----------

try:
    vsc.delete_index(endpoint_name=vs_endpoint, index_name=DAI_NAME)
except Exception:
    pass
for _ in range(60):
    try:
        vsc.get_index(endpoint_name=vs_endpoint, index_name=DAI_NAME)
    except Exception:
        break
    time.sleep(10)

dai_setup_start = time.time()
vsc.create_direct_access_index(
    endpoint_name=vs_endpoint,
    index_name=DAI_NAME,
    primary_key="chunk_id",
    embedding_dimension=embedding_dim,
    embedding_vector_column="embedding",
    schema={
        "chunk_id": "string",
        "doc_id": "string",
        "doc_type": "string",
        "chunk_text": "string",
        "embedding": "array<float>",
    },
)
dai = vsc.get_index(endpoint_name=vs_endpoint, index_name=DAI_NAME)
while not dai.describe().get("status", {}).get("ready"):
    if time.time() - dai_setup_start > 600:
        raise TimeoutError("direct access index not ready after 10 minutes")
    time.sleep(5)

source_rows = spark.table(SOURCE_TABLE).collect()
vectors = embed([r["chunk_text"] for r in source_rows])
payload = [
    {"chunk_id": r["chunk_id"], "doc_id": r["doc_id"], "doc_type": r["doc_type"],
     "chunk_text": r["chunk_text"], "embedding": v}
    for r, v in zip(source_rows, vectors)
]
dai.upsert(payload)


def dai_query(vec, k):
    # a new direct access index can briefly answer "not ready" or "does not exist"; retry until it serves
    deadline = time.time() + 600
    while True:
        try:
            return parse_results(dai.similarity_search(
                columns=RETURN_COLS, query_vector=vec, num_results=k))
        except Exception as e:
            transient = "not ready" in str(e) or "does not exist" in str(e)
            if not transient or time.time() > deadline:
                raise
            time.sleep(5)


print(f"direct access index: created and loaded {len(payload)} rows "
      f"in {time.time() - dai_setup_start:.0f}s")

# Update latency: upsert one new row, time until a vector query returns it
upsert_start = time.time()
dai.upsert([{"chunk_id": "dai_probe__000", "doc_id": "dai_probe", "doc_type": "test",
             "chunk_text": MARKER, "embedding": embed([MARKER])[0]}])
probe_vec = embed([MARKER])[0]
while True:
    res = dai_query(probe_vec, 3)
    if any(r["chunk_id"] == "dai_probe__000" for r in res):
        break
    if time.time() - upsert_start > 300:
        raise TimeoutError("upserted row not retrievable after 5 minutes")
    time.sleep(2)
print(f"direct access: upserted row retrievable {time.time() - upsert_start:.1f}s after upsert")

# Compare the two indexes on the same questions
EVAL = [
    "What is the fulfillment SLA for electronics orders in North America?",
    "How many days do EU customers have to return an item?",
    "Are customers charged for backordered items in a partial shipment?",
    "What order total qualifies for free shipping in North America?",
    "What is the return window for North America?",
]
overlaps = []
for q in EVAL:
    dsi_ids = {r["chunk_id"] for r in dsi_search(q, k=5)}
    dai_ids = {r["chunk_id"] for r in dai_query(embed([q])[0], 5)}
    overlaps.append(len(dsi_ids & dai_ids) / 5)
print(f"top-5 overlap between the two indexes, averaged over {len(EVAL)} questions: "
      f"{sum(overlaps) / len(overlaps):.2f}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## V5: Query tuning - `top_k` = 3 vs 15
# MAGIC Metric: does the expected chunk appear (hit), how many distinct documents the results cover,
# MAGIC and how many characters would be sent to the LLM as context.

# COMMAND ----------

EVAL_V5 = [
    {"q": "What is the fulfillment SLA for electronics orders in North America?", "doc": "sla_policy", "must": "5 business days"},
    {"q": "How many days do EU customers have to return an item?", "doc": "returns_policy_eu", "must": "30 days"},
    {"q": "Are customers charged for backordered items in a partial shipment?", "doc": "partial_shipments", "must": "not charged"},
    {"q": "What order total qualifies for free shipping in North America?", "doc": "shipping_fees", "must": "$75"},
    {"q": "What is the return window for North America?", "doc": "returns_policy_na", "must": "45 days"},
]

v5_rows = []
for k in (3, 15):
    hits, docs_seen, chars = 0, [], []
    for item in EVAL_V5:
        res = dsi_search(item["q"], k=k)
        if any(r["doc_id"] == item["doc"] and item["must"].lower() in r["chunk_text"].lower() for r in res):
            hits += 1
        docs_seen.append(len({r["doc_id"] for r in res}))
        chars.append(sum(len(r["chunk_text"]) for r in res))
    v5_rows.append({
        "top_k": k,
        "hit": f"{hits}/{len(EVAL_V5)}",
        "avg_distinct_docs": round(sum(docs_seen) / len(docs_seen), 1),
        "avg_context_chars": round(sum(chars) / len(chars)),
    })
display(spark.createDataFrame(v5_rows))

# COMMAND ----------

# MAGIC %md
# MAGIC **Submission:** Paste the outputs for V1-V5 into `04-vector-search/README.md`. For V2, state whether
# MAGIC the row appeared without `sync()`. For V4, list the setup steps and the update behaviour of each index.
# MAGIC For V5, say which `top_k` you would use for this corpus and why, and what would change for a
# MAGIC larger corpus.
