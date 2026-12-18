# 4. Vector Database Creation in Databricks

Checklist (see guide Section 4):

- [ ] V1. End-to-end: Delta table (CDF enabled) → Vector Search endpoint → Delta Sync Index → `similarity_search`
- [ ] V2. Freshness: insert a row after indexing, time until retrievable, document sync behavior
- [ ] V3. Filtered search: metadata column + vector query with filter
- [ ] V4. Index comparison: Delta Sync vs Direct Vector Access, document setup, update behavior, control
- [ ] V5. Query tuning: `top_k=3` vs `top_k=15`, and how you would choose it for RAG

## Files

- `src/V1_V5_vector_search.py` - Databricks notebook covering V1 to V5. It reads the policy corpus from `03-rag/src/corpus`, so it needs the repo checked out with both folders.

## How to run

1. Import `src/V1_V5_vector_search.py` into a workspace with Unity Catalog and Vector Search.
2. Set the widgets: `catalog` and `schema` (the source table and both indexes are written here), `vs_endpoint` (created if missing), `embedding_endpoint`, and `embedding_dimension` (1024 for `databricks-gte-large-en`).
3. Run all cells in order. V2 waits for the index to sync and V4 waits for upserts, so expect a few minutes of waiting.

Design notes for the write-up:
- Delta Sync Index uses a TRIGGERED pipeline, so it only re-embeds when `sync()` is called. V2 measures this.
- Direct Vector Access Index is loaded by `upsert` with embeddings we compute ourselves. V4 compares its setup steps and update latency with the Delta Sync Index.

## Results log

Run on 18 Dec 2026, from `src/V1_V5_vector_search`. Target: `tiger_space.vector_search`; endpoint: `rag_endpoint`; embeddings: `databricks-gte-large-en` (1024 dimensions).

### Setup

The source table `tiger_space.vector_search.policy_chunks` has 10 chunks (100 words, 20 overlap, 6 documents) with Change Data Feed enabled.

### V1. End-to-end Delta Sync Index

The Delta Sync Index `policy_chunks_dsi` (TRIGGERED, primary key `chunk_id`, embeddings computed from `chunk_text`) was ready in 64s.

Query: "How many days do EU customers have to return an item?" (top 3)

| rank | chunk_id | doc_type |
| --- | --- | --- |
| 1 | returns_policy_eu__000 | returns |
| 2 | returns_policy_na__000 | returns |
| 3 | returns_policy_eu__001 | returns |

The expected EU returns chunk is at rank 1.

### V2. Freshness

One row with a unique marker text was inserted into the source table after indexing.

| check | result |
| --- | --- |
| Searchable without `sync()`, after waiting 60s | No |
| Time from calling `sync()` to searchable | 44s |
| Time from the INSERT to searchable | 114s (includes the 60s wait) |

With a TRIGGERED pipeline, the index does not pick up new rows on its own; they become searchable only after `sync()`, here in under a minute.

### V3. Filtered search

Query: "how long do customers have to send an item back"

| rank | unfiltered (top 5) | doc_type = 'returns' |
| --- | --- | --- |
| 1 | returns_policy_na__000 (returns) | returns_policy_na__000 |
| 2 | returns_policy_eu__001 (returns) | returns_policy_eu__001 |
| 3 | returns_policy_eu__000 (returns) | returns_policy_eu__000 |
| 4 | sla_policy__000 (sla) | - |
| 5 | partial_shipments__000 (shipping) | - |

The `returns` filter removes the unrelated sla and shipping chunks and keeps the three returns chunks in the same order. It returns only 3 rows because only 3 returns chunks exist.

The mismatched filter `doc_type = 'reference'` returned 2 rows for this returns question. These are the reference chunks, none of which answers the question. A filter on a value that exists returns its rows even when they are irrelevant, so it does not return an empty result.

### V4. Delta Sync vs Direct Vector Access

| | Delta Sync Index (`policy_chunks_dsi`) | Direct Vector Access Index (`policy_chunks_dai`) |
| --- | --- | --- |
| Setup | Delta table with CDF, then one create call naming the source table, the text column and the embedding endpoint. Databricks computes the embeddings. | Create the index with an explicit schema and embedding dimension, compute the embeddings yourself, then `upsert` the rows. |
| Setup time | 64s until ready | 12s to create and load 11 rows, including the wait for ready |
| Update behavior | Write to the Delta table, then call `sync()`. The new row was searchable 44s after `sync()`. | Call `upsert` with the row and its vector. The new row was searchable 0.7s after the upsert. |
| Control | Embeddings and sync are managed. The Delta table is the source of truth. | Full control over vectors and timing. You must keep the index consistent with the source yourself. |

Top-5 overlap between the two indexes over the 5 eval questions: 1.00. Both indexes use the same embedding model, so they return the same chunks.

Issue seen: for about 20s after creation, the Direct Access index sometimes answered queries with "not ready" or "does not exist", even after its status said ready. The notebook retries these errors.

### V5. Query tuning: top_k 3 vs 15 (Delta Sync Index, 5 eval questions)

| top_k | hit | avg distinct docs | avg context chars |
| --- | --- | --- | --- |
| 3 | 5/5 | 2.2 | 1,343 |
| 15 | 5/5 | 7.0 | 4,665 |

A hit means a chunk from the expected document, containing the expected answer phrase, was returned. With top_k 15 the query returns the whole index (11 rows: 10 policy chunks plus the V2 test row), so the 7 distinct docs include `freshness_test`. top_k 15 gives no extra hits on this corpus and sends about 3.5 times as much context to the LLM.

_To do (submission): say which `top_k` you would use for this corpus and why, and what would change for a larger corpus._
