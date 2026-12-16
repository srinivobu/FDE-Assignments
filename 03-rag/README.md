# 3. Retrieval-Augmented Generation

Checklist (see guide Section 3):

- [ ] R1. Baseline pipeline: chunk, embed, index, retrieve; answer 5 questions with citations
- [ ] R2. Chunking tradeoffs: 200 vs 800 tokens, with/without overlap, compare on the same 5 questions
- [ ] R3. Metadata-filtered retrieval: add a metadata field and filter before answering
- [ ] R4. Groundedness: ask an unanswerable question; confirm the system says so
- [ ] R5. Hybrid retrieval: keyword + vector on an exact code/ID lookup where pure semantic search fails

## Files

- `src/corpus/` - six fictional order-fulfillment policy documents (SLA, returns, shipping, SKU reference). Each has `doc_id` and `doc_type` front matter; `doc_type` is the metadata field used for R3.
- `src/R1_R5_rag_pipeline.py` - Databricks notebook covering R1 to R5. Import it as a Python notebook from the Git folder so `corpus/` sits beside it.

## How to run

1. Import `src/R1_R5_rag_pipeline.py` into a workspace with Unity Catalog and Vector Search.
2. Set the widgets: `catalog` and `schema` (tables are written here), `vs_endpoint` (created if missing), `embedding_endpoint` and `llm_endpoint`. Check that the default model endpoint names exist in your workspace, and change them if not.
3. Run all cells. Each chunk config writes its own table and Delta Sync index (`chunks_<size>_<overlap>`), so R2 can compare them.

Chunk sizes are counted in words, not model tokens. The corpus is short, so the R2 configs are 50 and 150 words instead of 200 and 800 tokens. At 150 words most documents become a single chunk, so those two configs are close to whole-document retrieval. That is a finding to report, not a bug.

## Results log

Not run yet. Paste the outputs from the notebook here, one section per checklist item.

- R1 (baseline, 100 words / 20 overlap): _pending_
- R2 (chunking comparison): _pending_
- R3 (filtered vs unfiltered vs wrong filter): _pending_
- R4 (groundedness, 3 unanswerable questions): _pending_
- R5 (ANN vs HYBRID on `RP-EU-2026-07` and `SKU-88421-XQ`): _pending_
