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

Not run yet. Paste the outputs here, one section per checklist item.

- V1 (end-to-end): _pending_
- V2 (freshness, visible without sync / seconds after sync): _pending_
- V3 (filtered vs unfiltered vs empty filter): _pending_
- V4 (Delta Sync vs Direct Access: setup, update latency, top-5 overlap): _pending_
- V5 (`top_k` 3 vs 15: hit rate, distinct docs, context size): _pending_
