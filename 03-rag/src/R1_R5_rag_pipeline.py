# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "6"
# ///
# MAGIC %md
# MAGIC # R1-R5: RAG pipeline on the order-fulfillment policy corpus
# MAGIC Import this file as a Python notebook from the Git folder, so `corpus/` sits next to it.
# MAGIC Needs: a Unity Catalog schema you can write to, a Vector Search endpoint (created if missing),
# MAGIC and the serving endpoints named in the widgets (embedding + chat model).
# MAGIC
# MAGIC Chunk sizes are counted in **words**, not model tokens (roughly 1 word = 1.3 tokens).
# MAGIC The corpus is short, so chunk sizes are scaled down from the 200/800-token example in the guide.

# COMMAND ----------

# MAGIC %pip install -q --upgrade databricks-vectorsearch databricks-sdk

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

dbutils.widgets.text("catalog", "tiger_space")
dbutils.widgets.text("schema", "rag")
dbutils.widgets.text("corpus_path", "")  # blank = ./corpus next to this notebook
dbutils.widgets.text("vs_endpoint", "rag_endpoint")
dbutils.widgets.text("embedding_endpoint", "databricks-gte-large-en")
dbutils.widgets.text("llm_endpoint", "databricks-meta-llama-3-3-70b-instruct")

# COMMAND ----------

import glob
import os
import re

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.serving import ChatMessage, ChatMessageRole
from databricks.vector_search.client import VectorSearchClient

catalog = dbutils.widgets.get("catalog").strip()
schema = dbutils.widgets.get("schema").strip()
vs_endpoint = dbutils.widgets.get("vs_endpoint").strip()
embedding_endpoint = dbutils.widgets.get("embedding_endpoint").strip()
llm_endpoint = dbutils.widgets.get("llm_endpoint").strip()

corpus_path = dbutils.widgets.get("corpus_path").strip()
if not corpus_path:
    nb_path = (
        dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
    )
    corpus_path = os.path.join("/Workspace", os.path.dirname(nb_path), "corpus")

spark.sql(f"CREATE SCHEMA IF NOT EXISTS {catalog}.{schema}")
vsc = VectorSearchClient(disable_notice=True)
w = WorkspaceClient()
print(f"corpus: {corpus_path}\ntarget: {catalog}.{schema}, endpoint: {vs_endpoint}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 1: Load documents and read metadata from the front matter
# MAGIC Each file starts with `doc_id` and `doc_type`. `doc_type` is the metadata field R3 filters on.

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


def load_docs(path):
    docs = []
    for f in sorted(glob.glob(os.path.join(path, "*.md"))):
        with open(f, encoding="utf-8") as fh:
            meta, body = parse_front_matter(fh.read())
        docs.append({"doc_id": meta["doc_id"], "doc_type": meta["doc_type"], "body": body.strip()})
    if not docs:
        raise ValueError(f"no .md files found in {path}")
    return docs


if not os.path.isdir(corpus_path) and os.path.isdir("/Workspace" + corpus_path):
    corpus_path = "/Workspace" + corpus_path

docs = load_docs(corpus_path)
print(f"{len(docs)} documents loaded")
for d in docs:
    print(f"  {d['doc_id']:<22} {d['doc_type']:<10} {len(d['body'].split())} words")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 2: Chunk, store as a Delta table with Change Data Feed, and build a Vector Search index
# MAGIC The Delta Sync index needs CDF enabled. Each config gets its own table and index so R2 can compare them.

# COMMAND ----------

def chunk_words(text, size, overlap):
    if overlap >= size:
        raise ValueError("overlap must be smaller than chunk size")
    words = text.split()
    step = size - overlap
    chunks = []
    for start in range(0, len(words), step):
        chunks.append(" ".join(words[start:start + size]))
        if start + size >= len(words):
            break
    return chunks


def table_name_for(size, overlap):
    return f"{catalog}.{schema}.chunks_{size}_{overlap}"


def build_chunk_table(size, overlap):
    rows = []
    for d in docs:
        for i, text in enumerate(chunk_words(d["body"], size, overlap)):
            rows.append({
                "chunk_id": f"{d['doc_id']}__{size}_{overlap}_{i:03d}",
                "doc_id": d["doc_id"],
                "doc_type": d["doc_type"],
                "chunk_index": i,
                "chunk_text": text,
            })
    name = table_name_for(size, overlap)
    (spark.createDataFrame(rows)
        .write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(name))
    spark.sql(f"ALTER TABLE {name} SET TBLPROPERTIES (delta.enableChangeDataFeed = true)")
    print(f"{name}: {len(rows)} chunks (size={size} words, overlap={overlap})")
    return name


def ensure_endpoint():
    try:
        vsc.get_endpoint(name=vs_endpoint)
    except Exception:
        vsc.create_endpoint_and_wait(name=vs_endpoint, endpoint_type="STANDARD")


def build_index(table):
    index_name = f"{table}_index"
    try:
        vsc.delete_index(endpoint_name=vs_endpoint, index_name=index_name)
    except Exception:
        pass  # index did not exist yet
    # deletion is asynchronous: wait until the old index is fully gone
    import time
    for _ in range(60):
        try:
            vsc.get_index(endpoint_name=vs_endpoint, index_name=index_name)
        except Exception:
            break
        time.sleep(10)
    vsc.create_delta_sync_index_and_wait(
        endpoint_name=vs_endpoint,
        index_name=index_name,
        source_table_name=table,
        pipeline_type="TRIGGERED",
        primary_key="chunk_id",
        embedding_source_column="chunk_text",
        embedding_model_endpoint_name=embedding_endpoint,
        columns_to_sync=["chunk_id", "doc_id", "doc_type", "chunk_index", "chunk_text"],
    )
    print(f"index ready: {index_name}")
    return index_name


ensure_endpoint()

BASELINE = (100, 20)  # R1 baseline config
R2_CONFIGS = [(50, 0), (50, 10), (150, 0), (150, 30)]  # R2 comparison

INDEXES = {}
for size, overlap in [BASELINE] + R2_CONFIGS:
    t = build_chunk_table(size, overlap)
    INDEXES[(size, overlap)] = build_index(t)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Retrieval and answering helpers

# COMMAND ----------

RETURN_COLS = ["chunk_id", "doc_id", "doc_type", "chunk_text"]


def search(index_name, question, k=5, query_type="ANN", filters=None):
    idx = vsc.get_index(endpoint_name=vs_endpoint, index_name=index_name)
    kwargs = {
        "columns": RETURN_COLS,
        "query_text": question,
        "num_results": k,
        "query_type": query_type,
    }
    if filters:
        kwargs["filters"] = filters
    res = idx.similarity_search(**kwargs)
    cols = [c["name"] for c in res["manifest"]["columns"]]
    return [dict(zip(cols, row)) for row in res["result"].get("data_array", [])]


SYSTEM_PROMPT = (
    "Answer using ONLY the numbered sources provided. Cite the sources you used inline, "
    "like [1]. If the sources do not contain the answer, reply exactly: "
    "'I do not have enough information in the documents to answer that.'"
)


def answer(question, results):
    context = "\n\n".join(
        f"[{i + 1}] (doc: {r['doc_id']})\n{r['chunk_text']}" for i, r in enumerate(results)
    )
    resp = w.serving_endpoints.query(
        name=llm_endpoint,
        messages=[
            ChatMessage(role=ChatMessageRole.SYSTEM, content=SYSTEM_PROMPT),
            ChatMessage(role=ChatMessageRole.USER,
                        content=f"Sources:\n{context}\n\nQuestion: {question}"),
        ],
        max_tokens=300,
        temperature=0,
    )
    return resp.choices[0].message.content


def first_hit_rank(results, expected_doc, must_contain):
    for rank, r in enumerate(results, start=1):
        if r["doc_id"] == expected_doc and must_contain.lower() in r["chunk_text"].lower():
            return rank
    return None

# COMMAND ----------

# MAGIC %md
# MAGIC ## Eval set
# MAGIC Five answerable questions with the document and fact that must be retrieved. `must` is the text a
# MAGIC chunk must contain to count as a hit, so retrieval is scored, not eyeballed.

# COMMAND ----------

EVAL = [
    {"q": "What is the fulfillment SLA for electronics orders in North America?",
     "doc": "sla_policy", "type": "sla", "must": "5 business days"},
    {"q": "How many days do EU customers have to return an item?",
     "doc": "returns_policy_eu", "type": "returns", "must": "30 days"},
    {"q": "Are customers charged for backordered items in a partial shipment?",
     "doc": "partial_shipments", "type": "shipping", "must": "not charged"},
    {"q": "What order total qualifies for free shipping in North America?",
     "doc": "shipping_fees", "type": "shipping", "must": "$75"},
    {"q": "What is the return window for North America?",
     "doc": "returns_policy_na", "type": "returns", "must": "45 days"},
]

# COMMAND ----------

# MAGIC %md
# MAGIC ## R1: Baseline pipeline - retrieve and answer 5 questions with citations

# COMMAND ----------

baseline_index = INDEXES[BASELINE]
r1_rows = []
for item in EVAL:
    results = search(baseline_index, item["q"], k=3)
    print("=" * 100)
    print("Q:", item["q"])
    for i, r in enumerate(results, start=1):
        print(f"  [{i}] {r['chunk_id']}  {r['chunk_text'][:110]}...")
    reply = answer(item["q"], results)
    print("A:", reply)
    r1_rows.append({"question": item["q"], "rank": first_hit_rank(results, item["doc"], item["must"]),
                    "answer": reply})

# COMMAND ----------

# MAGIC %md
# MAGIC ## R2: Chunking tradeoffs - same 5 questions across four configs
# MAGIC Metric: **hit@3** (expected chunk in the top 3) and **MRR** (mean of 1/rank, 0 if missed).

# COMMAND ----------

def score(index_name, k=3):
    ranks = []
    for item in EVAL:
        results = search(index_name, item["q"], k=5)
        ranks.append(first_hit_rank(results, item["doc"], item["must"]))
    hits = sum(1 for r in ranks if r is not None and r <= k)
    mrr = sum(1 / r for r in ranks if r is not None) / len(ranks)
    return hits, mrr, ranks


r2_rows = []
for size, overlap in [BASELINE] + R2_CONFIGS:
    idx = INDEXES[(size, overlap)]
    chunk_count = spark.table(table_name_for(size, overlap)).count()
    hits, mrr, ranks = score(idx)
    r2_rows.append({"size": size, "overlap": overlap, "chunks": chunk_count,
                    "hit@3": f"{hits}/{len(EVAL)}", "MRR": round(mrr, 2), "ranks": ranks})

display(spark.createDataFrame(r2_rows))

# COMMAND ----------

# MAGIC %md
# MAGIC ## R3: Metadata-filtered retrieval
# MAGIC Each question is answered twice: unfiltered, and filtered to its `doc_type`. A deliberately wrong
# MAGIC filter shows the filter is applied and that a bad filter hides the answer.

# COMMAND ----------

r3_rows = []
for item in EVAL:
    unfiltered = search(baseline_index, item["q"], k=3)
    filtered = search(baseline_index, item["q"], k=3, filters={"doc_type": item["type"]})
    wrong = search(baseline_index, item["q"], k=3, filters={"doc_type": "reference"})
    r3_rows.append({
        "question": item["q"],
        "filter": item["type"],
        "unfiltered_rank": first_hit_rank(unfiltered, item["doc"], item["must"]),
        "filtered_rank": first_hit_rank(filtered, item["doc"], item["must"]),
        "only_in_filter": sorted({r["doc_type"] for r in filtered}) == [item["type"]],
        "wrong_filter_hits": len(wrong),
        "wrong_filter_rank": first_hit_rank(wrong, item["doc"], item["must"]),
    })

r3_schema = ("question string, filter string, unfiltered_rank int, filtered_rank int, "
             "only_in_filter boolean, wrong_filter_hits int, wrong_filter_rank int")
display(spark.createDataFrame(r3_rows, schema=r3_schema))

# COMMAND ----------

# MAGIC %md
# MAGIC ## R4: Groundedness - questions the documents do not answer
# MAGIC Pass = the reply is the exact refusal sentence. Any other reply counts as a failure, including a
# MAGIC confident-sounding answer that cites an unrelated source.

# COMMAND ----------

REFUSAL = "I do not have enough information in the documents to answer that."
UNANSWERABLE = [
    "What is the chief executive's home address?",
    "What was total fulfillment cost in Q3 2027?",
    "Does the company offer same-day delivery in Antarctica?",
]

r4_rows = []
for q in UNANSWERABLE:
    results = search(baseline_index, q, k=3)
    reply = answer(q, results)
    r4_rows.append({"question": q, "pass": reply.strip() == REFUSAL, "answer": reply})

display(spark.createDataFrame(r4_rows))

# COMMAND ----------

# MAGIC %md
# MAGIC ## R5: Hybrid retrieval - exact code lookups
# MAGIC Pure vector search (`ANN`) embeds codes like `RP-EU-2026-07` into general meaning and often misses them.
# MAGIC `HYBRID` adds keyword matching. Both are run on the same index.

# COMMAND ----------

CODE_LOOKUPS = [
    {"q": "RP-EU-2026-07", "doc": "returns_policy_eu", "must": "RP-EU-2026-07"},
    {"q": "SKU-88421-XQ", "doc": "sku_catalog_notes", "must": "SKU-88421-XQ"},
]

r5_rows = []
for item in CODE_LOOKUPS:
    ann = search(baseline_index, item["q"], k=3, query_type="ANN")
    hybrid = search(baseline_index, item["q"], k=3, query_type="HYBRID")
    r5_rows.append({
        "query": item["q"],
        "ANN_rank": first_hit_rank(ann, item["doc"], item["must"]),
        "HYBRID_rank": first_hit_rank(hybrid, item["doc"], item["must"]),
        "ANN_top1": ann[0]["chunk_id"] if ann else None,
        "HYBRID_top1": hybrid[0]["chunk_id"] if hybrid else None,
    })

display(spark.createDataFrame(r5_rows))

# COMMAND ----------

# MAGIC %md
# MAGIC **Submission:** Paste the R1 answers, the R2 table, the R3 table, the R4 pass/fail rows and the R5
# MAGIC table into `03-rag/README.md` results log. For R5, say which query type you would use in production
# MAGIC and why. For R2, explain which chunking config you would ship and why.
